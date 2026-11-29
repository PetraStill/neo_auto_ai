"""Plan-and-Execute граф: planner -> executor -> replanner + HITL routing."""

from __future__ import annotations

import json
import operator
import sqlite3
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field, ValidationError

from .config import build_llm
from .hitl import human_review_node
from .knowledge import search_knowledge
from .tools import RISKY_TOOLS, TOOLS, TOOLS_BY_NAME, safe_invoke


MAX_REPLANS = 3
MAX_TOOL_LOOPS_PER_STEP = 3

ALL_TOOLS = [*TOOLS, search_knowledge]
ALL_TOOLS_BY_NAME = {tool_obj.name: tool_obj for tool_obj in ALL_TOOLS}


class Plan(BaseModel):
    """Structured output моделі для planner."""

    goal: str = Field(description="Головна ціль задачі користувача.")
    steps: list[str] = Field(
        description="Список конкретних кроків для досягнення цілі.",
        min_length=1,
    )


class ReplanDecision(BaseModel):
    """Structured output моделі для replanner."""

    action: Literal["continue", "replan", "finish"] = Field(
        description="continue=виконати наступний крок, replan=оновити план, finish=завершити."
    )
    updated_steps: list[str] | None = Field(
        default=None,
        description="Оновлені залишкові кроки, якщо action='replan'.",
    )
    reasoning: str = Field(description="Коротке пояснення рішення replanner.")
    final_answer: str | None = Field(
        default=None,
        description="Фінальна відповідь користувачу, якщо action='finish'.",
    )


class PlanExecuteState(TypedDict):
    """Повний стан агента між вузлами графа."""

    messages: Annotated[list[AnyMessage], add_messages]
    goal: str
    plan: list[str]
    current_step: int
    results: Annotated[list[str], operator.add]
    completed: bool
    pending_action: dict[str, Any] | None
    approval_log: Annotated[list[dict[str, Any]], operator.add]
    replan_count: int
    final_answer: str
    tool_history: Annotated[list[dict[str, Any]], operator.add]


def _find_user_goal(messages: list[AnyMessage]) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return str(message.content)
    return "Невідома ціль користувача"


def _extract_goal_requirements(goal: str) -> dict[str, bool]:
    # Використовуємо підрядковий збіг для покриття відмінюваних форм.
    g = goal.lower()
    return {
        "needs_weather": "погод" in g or "weather" in g,
        "needs_budget": (
            "бюджет" in g or "budget" in g or "витрат" in g
            or "розрахун" in g or "оцін" in g
        ),
        "needs_conversion": (
            "конверт" in g or "переве" in g or "валют" in g
            or "uah" in g or "грив" in g or "usd" in g
        ),
        "needs_reference": (
            "подат" in g or "збір" in g or "збор" in g or "tax" in g or "tourist" in g
            or "туристичн" in g
            or "віза" in g or "etias" in g or "правил" in g
            or "довідк" in g or "музе" in g or "транспорт" in g
        ),
    }


def _goal_coverage(state: PlanExecuteState) -> tuple[dict[str, bool], dict[str, bool], list[str], list[str]]:
    goal = state.get("goal", "")
    original_request = _find_user_goal(state.get("messages", []))
    req = _extract_goal_requirements(f"{goal}\n{original_request}")
    tool_history = state.get("tool_history", [])
    successful_tools = {
        event.get("tool")
        for event in tool_history
        if isinstance(event, dict) and event.get("success") is True
    }

    covered = {
        "needs_weather": "get_weather" in successful_tools,
        "needs_budget": "estimate_trip_budget" in successful_tools,
        "needs_conversion": "convert_currency" in successful_tools,
        "needs_reference": ("search_knowledge" in successful_tools) or ("search_attractions" in successful_tools),
    }

    missing_parts = [name for name, required in req.items() if required and not covered[name]]
    repair_steps: list[str] = []
    if "needs_reference" in missing_parts:
        repair_steps.append("Знайди довідкові факти через search_knowledge для запиту користувача.")
    if "needs_weather" in missing_parts:
        repair_steps.append("Отримай прогноз погоди через get_weather для потрібного міста та періоду.")
    if "needs_budget" in missing_parts:
        repair_steps.append("Розрахуй орієнтовний бюджет через estimate_trip_budget за заданими параметрами.")
    if "needs_conversion" in missing_parts:
        repair_steps.append("Конвертуй підсумковий бюджет у валюту запиту користувача через convert_currency.")
    return req, covered, missing_parts, repair_steps


def _remaining_steps_cover_missing(remaining_steps: list[str], missing_parts: list[str]) -> bool:
    steps_lc = " ".join(remaining_steps).lower()
    # Stem-based ключові слова (покривають відмінювані форми).
    keyword_map = {
        "needs_reference": ["пошук", "довідк", "search_knowledge", "подат", "збір", "tax", "tourist", "віза", "etias"],
        "needs_weather": ["погод", "weather", "get_weather"],
        "needs_budget": ["бюджет", "budget", "estimate_trip_budget", "розрахун", "оцін", "витрат"],
        "needs_conversion": ["конверт", "валют", "uah", "convert_currency", "грив", "usd"],
    }
    for missing in missing_parts:
        keywords = keyword_map.get(missing, [])
        if keywords and not any(keyword in steps_lc for keyword in keywords):
            return False
    return True


def _planner_structured(llm: Any, prompt: str) -> Plan:
    try:
        planner_llm = llm.with_structured_output(Plan, method="function_calling")
        return planner_llm.invoke(prompt)
    except Exception:  # noqa: BLE001
        raw = llm.invoke(
            prompt
            + "\nПоверни тільки JSON з полями: goal (str), steps (list[str]). Без markdown."
        )
        text = str(raw.content if hasattr(raw, "content") else raw)
        payload = json.loads(text)
        return Plan.model_validate(payload)


def _replanner_structured(llm: Any, prompt: str) -> ReplanDecision:
    try:
        replanner_llm = llm.with_structured_output(ReplanDecision, method="function_calling")
        return replanner_llm.invoke(prompt)
    except Exception:  # noqa: BLE001
        raw = llm.invoke(
            prompt
            + (
                "\nПоверни тільки JSON з полями: action, updated_steps, reasoning, final_answer. "
                "action: continue|replan|finish."
            )
        )
        text = str(raw.content if hasattr(raw, "content") else raw)
        payload = json.loads(text)
        return ReplanDecision.model_validate(payload)


def planner_node(state: PlanExecuteState, llm: Any) -> dict[str, Any]:
    """Згенерувати первинний план з 2-6 кроків."""
    if state.get("plan"):
        return {}

    user_goal = _find_user_goal(state.get("messages", []))
    prompt = (
        "Ти planner у Plan-and-Execute агенті для домену подорожей.\n"
        f"Ціль користувача: {user_goal}\n\n"
        "Сформуй 2-6 кроків, кожен крок має бути конкретним і виконуваним через tools.\n"
        "Для простих запитів з одним фактом (наприклад, лише погода) роби 1-2 кроки.\n"
        "Дані та обчислення навчальні: для орієнтовної оцінки достатньо заданих параметрів.\n"
        "Врахуй tools:\n"
        "- get_weather: погода\n"
        "- search_attractions: місця за категоріями\n"
        "- convert_currency: конвертація валют\n"
        "- estimate_trip_budget: бюджет\n"
        "- search_knowledge: довідкова база знань (візи, податки, політики, готелі)\n"
        "- book_hotel: ризикова дія бронювання (виконується лише після HITL)\n"
        "Якщо потрібно бронювання, залиш його окремим останнім кроком."
    )
    plan = _planner_structured(llm, prompt)
    return {
        "goal": plan.goal,
        "plan": plan.steps,
        "current_step": 0,
        "results": [],
        "completed": False,
        "pending_action": None,
        "final_answer": "",
        "messages": [AIMessage(content=f"План сформовано: {plan.steps}")],
    }


def executor_node(state: PlanExecuteState, llm: Any) -> dict[str, Any]:
    """Виконати один поточний крок плану за міні-ReAct циклом."""
    plan = state.get("plan", [])
    step_idx = int(state.get("current_step", 0))

    if step_idx >= len(plan):
        return {"completed": True}

    current_step = plan[step_idx]
    base_prompt = (
        "Ти executor у Plan-and-Execute агенті.\n"
        f"Глобальна ціль: {state.get('goal', '')}\n"
        f"Поточний крок #{step_idx + 1}: {current_step}\n"
        f"Попередні результати: {state.get('results', [])}\n"
        "Дані в цій системі навчальні, тому достатньо орієнтовних оцінок за доступними інструментами.\n"
        "Виконай крок через tools або дай короткий підсумок, якщо tool не потрібен."
    )
    scratchpad = ""
    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    tool_events: list[dict[str, Any]] = []
    final_text = ""
    current_step_lc = current_step.lower()
    called_tools_step: set[str] = set()

    def required_tools_for_step() -> list[str]:
        required: list[str] = []
        if any(word in current_step_lc for word in ["погод", "weather"]):
            required.append("get_weather")
        if any(word in current_step_lc for word in ["бюджет", "budget"]):
            required.append("estimate_trip_budget")
        if any(word in current_step_lc for word in ["конверт", "uah", "грив", "usd", "валют"]):
            required.append("convert_currency")
        if any(word in current_step_lc for word in ["подат", "віза", "etias", "довідк", "правил"]):
            required.append("search_knowledge")
        return required

    must_use_tools = required_tools_for_step()

    for _ in range(MAX_TOOL_LOOPS_PER_STEP):
        response = llm_with_tools.invoke(f"{base_prompt}\n{scratchpad}")
        response_text = str(response.content) if hasattr(response, "content") else str(response)
        tool_calls = getattr(response, "tool_calls", None) or []

        if not tool_calls and must_use_tools:
            scratchpad = (
                "Ти ще не викликав обов'язкові інструменти для цього кроку: "
                f"{must_use_tools}. Спочатку виклич релевантний tool, потім підсумуй."
            )
            continue

        if not tool_calls:
            final_text = response_text or "Крок виконано без додаткових інструментів."
            break

        observation_lines: list[str] = []
        for tool_call in tool_calls:
            tool_name = str(tool_call.get("name"))
            tool_args = dict(tool_call.get("args", {}))

            if tool_name in RISKY_TOOLS:
                return {
                    "pending_action": {
                        "name": tool_name,
                        "args": tool_args,
                        "step_text": current_step,
                    },
                    "messages": [
                        AIMessage(
                            content=(
                                f"Крок {step_idx + 1}: виявлена ризикова дія {tool_name}, "
                                "очікується підтвердження людини."
                            )
                        )
                    ],
                }

            tool_obj = ALL_TOOLS_BY_NAME.get(tool_name)
            if tool_obj is None:
                tool_result = f"ToolError: Невідомий інструмент '{tool_name}'."
                tool_success = False
            else:
                tool_result = safe_invoke(tool_obj, tool_args)
                tool_success = not (
                    str(tool_result).startswith("ValidationError:")
                    or str(tool_result).startswith("ToolError:")
                )
                called_tools_step.add(tool_name)

            tool_events.append(
                {
                    "step": step_idx + 1,
                    "tool": tool_name,
                    "args": tool_args,
                    "result": tool_result,
                    "success": tool_success,
                    "risky": False,
                    "approved": None,
                }
            )
            observation_lines.append(f"{tool_name}({tool_args}) -> {tool_result}")

        missing_required = [name for name in must_use_tools if name not in called_tools_step]
        if missing_required:
            scratchpad = (
                "Ти виконав лише частину кроку. Обов'язково виклич ще ці інструменти: "
                f"{missing_required}."
            )
            final_text = "; ".join(observation_lines)
            continue

        scratchpad = (
            "Спостереження з tools:\n- "
            + "\n- ".join(observation_lines)
            + "\nСформуй підсумок кроку або виклич ще один релевантний tool за потреби."
        )
        final_text = "; ".join(observation_lines)
        break

    if not final_text:
        final_text = "Не вдалося надійно виконати крок через tools у межах ліміту ітерацій."

    return {
        "current_step": step_idx + 1,
        "results": [f"Крок {step_idx + 1}: {final_text}"],
        "messages": [AIMessage(content=f"Виконано крок {step_idx + 1}: {final_text}")],
        "tool_history": tool_events,
        "pending_action": None,
    }


def replanner_node(state: PlanExecuteState, llm: Any) -> dict[str, Any]:
    """Оцінити прогрес: continue / replan / finish."""
    plan = state.get("plan", [])
    step_idx = int(state.get("current_step", 0))
    results = state.get("results", [])
    replan_count = int(state.get("replan_count", 0))
    approval_log = state.get("approval_log", [])
    tool_history = state.get("tool_history", [])
    requirements, covered, missing_parts, repair_steps = _goal_coverage(state)

    if step_idx >= len(plan) and not missing_parts:
        return {
            "completed": True,
            "final_answer": "\n".join(results[-3:]) if results else "Ціль виконано.",
        }
    if step_idx >= len(plan) and missing_parts:
        if replan_count < MAX_REPLANS:
            return {
                "plan": [*plan, *repair_steps],
                "replan_count": replan_count + 1,
                "messages": [
                    AIMessage(
                        content=(
                            "План розширено для покриття відсутніх частин цілі: "
                            f"{missing_parts}."
                        )
                    )
                ],
            }
        return {
            "completed": True,
            "final_answer": (
                "Зупинка після ліміту перепланувань. Невиконані частини цілі: "
                f"{missing_parts}."
            ),
        }

    remaining_steps = plan[step_idx:]
    if missing_parts and not _remaining_steps_cover_missing(remaining_steps, missing_parts):
        if replan_count < MAX_REPLANS:
            return {
                "plan": [*plan[:step_idx], *repair_steps],
                "replan_count": replan_count + 1,
                "messages": [
                    AIMessage(
                        content=(
                            "Поточні кроки не покривають усі частини цілі. "
                            f"Додаю обов'язкові кроки: {missing_parts}."
                        )
                    )
                ],
            }

    prompt = (
        "Ти replanner у Plan-and-Execute агенті.\n"
        f"Ціль: {state.get('goal', '')}\n"
        f"Весь план: {plan}\n"
        f"Поточний індекс кроку: {step_idx}\n"
        f"Залишкові кроки: {remaining_steps}\n"
        f"Проміжні результати: {results}\n"
        f"Фактична історія tool-викликів: {tool_history}\n"
        f"Покриття цілі: required={requirements}, covered={covered}, missing={missing_parts}\n"
        f"Approval log: {approval_log}\n"
        "Дані та розрахунки навчальні: для орієнтовної оцінки достатньо заданих параметрів.\n"
        "Якщо оператор відхилив ризикову дію, не пропонуй ту саму дію знову.\n"
        "Оціни, що робити далі: continue, replan або finish."
    )
    decision = _replanner_structured(llm, prompt)

    if decision.action == "finish":
        if missing_parts:
            if replan_count < MAX_REPLANS:
                return {
                    "plan": [*plan[:step_idx], *repair_steps],
                    "replan_count": replan_count + 1,
                    "messages": [
                        AIMessage(
                            content=(
                                "Finish відхилено: ще не покрито всі частини цілі. "
                                f"Missing={missing_parts}."
                            )
                        )
                    ],
                }
            return {
                "completed": True,
                "final_answer": (
                    "Спроба finish при неповному покритті цілі. Невиконані частини: "
                    f"{missing_parts}."
                ),
            }
        final_answer = decision.final_answer or decision.reasoning
        return {
            "completed": True,
            "final_answer": final_answer,
            "messages": [AIMessage(content=f"Завершення: {final_answer}")],
        }

    if decision.action == "replan":
        if replan_count >= MAX_REPLANS:
            forced_answer = "Досягнуто ліміт перепланувань. Завершено з поточними результатами."
            return {
                "completed": True,
                "final_answer": forced_answer,
                "messages": [AIMessage(content=forced_answer)],
            }

        updated_steps = decision.updated_steps or remaining_steps
        preserved_prefix = plan[:step_idx]
        new_plan = [*preserved_prefix, *updated_steps]
        return {
            "plan": new_plan,
            "replan_count": replan_count + 1,
            "messages": [AIMessage(content=f"Переплановано: {updated_steps}")],
        }

    return {"messages": [AIMessage(content=f"Продовжуємо план: {decision.reasoning}")]}


def route_after_executor(state: PlanExecuteState) -> Literal["human_review", "replanner"]:
    if state.get("pending_action"):
        return "human_review"
    return "replanner"


def route_after_replanner(state: PlanExecuteState) -> Literal["executor", "__end__"]:
    if state.get("completed"):
        return "__end__"
    return "executor"


def open_checkpointer(db_path: str = "agent_state.db") -> tuple[SqliteSaver, sqlite3.Connection]:
    """Відкрити SQLite checkpointer у файлі для persistence."""
    conn = sqlite3.connect(db_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    return saver, conn


def build_graph(llm: Any | None = None, checkpointer: SqliteSaver | None = None):
    """Побудувати та скомпілювати LangGraph Plan-and-Execute."""
    model = llm or build_llm()
    graph = StateGraph(PlanExecuteState)

    graph.add_node("planner", lambda state: planner_node(state, model))
    graph.add_node("executor", lambda state: executor_node(state, model))
    graph.add_node("human_review", human_review_node)
    graph.add_node("replanner", lambda state: replanner_node(state, model))

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "executor")
    graph.add_conditional_edges("executor", route_after_executor)
    graph.add_edge("human_review", "replanner")
    graph.add_conditional_edges("replanner", route_after_replanner)

    return graph.compile(checkpointer=checkpointer)


def initial_state(user_query: str) -> PlanExecuteState:
    """Створити стартовий стан для нового запуску графа."""
    return {
        "messages": [HumanMessage(content=user_query)],
        "goal": "",
        "plan": [],
        "current_step": 0,
        "results": [],
        "completed": False,
        "pending_action": None,
        "approval_log": [],
        "replan_count": 0,
        "final_answer": "",
        "tool_history": [],
    }
