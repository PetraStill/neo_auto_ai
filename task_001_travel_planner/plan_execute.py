"""Plan-and-Execute агент: planner -> executor -> replanner."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field, model_validator

from .config import build_llm
from .react_agent import build_react_graph, initial_react_state

MAX_REPLANS = 3


class PlanStep(BaseModel):
    description: str = Field(min_length=4, max_length=220)


class Plan(BaseModel):
    goal: str = Field(min_length=3, max_length=300)
    steps: list[PlanStep] = Field(min_length=2, max_length=8)


class ReplanDecision(BaseModel):
    action: Literal["continue", "replan", "finish"] = Field(...)
    updated_steps: list[str] | None = None
    reasoning: str = Field(min_length=3, max_length=1200)
    final_answer: str | None = None

    @model_validator(mode="after")
    def check_payload(self) -> "ReplanDecision":
        if self.action == "replan" and (not self.updated_steps):
            raise ValueError("action=replan потребує updated_steps.")
        if self.action == "finish" and (not self.final_answer or not self.final_answer.strip()):
            raise ValueError("action=finish потребує final_answer.")
        return self


class PlanExecuteState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    goal: str
    plan: list[str]
    current_step: int
    results: list[str]
    completed: bool
    final_answer: str
    replan_count: int
    tool_history: list[str]


def _user_goal(messages: list[AnyMessage]) -> str:
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return "Невідома ціль"


def _extract_requirements(text: str) -> dict[str, bool]:
    query = text.lower()
    return {
        "weather": ("погод" in query) or ("weather" in query),
        "attractions": ("визначн" in query) or ("attraction" in query) or ("місц" in query),
        "budget": ("бюджет" in query) or ("budget" in query) or ("витрат" in query),
        "currency_uah": ("uah" in query) or ("грив" in query),
        "route": ("маршрут" in query) or ("день" in query) or ("itinerary" in query),
    }


def _coverage(state: PlanExecuteState) -> dict[str, bool]:
    tools = set(state.get("tool_history", []))
    joined_results = "\n".join(state.get("results", [])).lower()
    return {
        "weather": "weather_lookup" in tools,
        "attractions": ("attraction_search" in tools) or ("search_knowledge" in tools),
        "budget": "budget_calculator" in tools,
        "currency_uah": "currency_converter" in tools,
        "route": ("день 1" in joined_results) or ("маршрут" in joined_results),
    }


def _missing_required_parts(state: PlanExecuteState) -> list[str]:
    goal = state.get("goal", "")
    user_goal = _user_goal(state.get("messages", []))
    required = _extract_requirements(f"{goal}\n{user_goal}")
    covered = _coverage(state)
    return [key for key, is_required in required.items() if is_required and not covered.get(key, False)]


def _repair_steps_for_missing(missing_parts: list[str]) -> list[str]:
    repair: list[str] = []
    if "weather" in missing_parts:
        repair.append("Отримай погоду через weather_lookup для релевантного міста і дати.")
    if "attractions" in missing_parts:
        repair.append("Знайди щонайменше 5 визначних місць через attraction_search.")
    if "budget" in missing_parts:
        repair.append("Порахуй бюджет через budget_calculator із явною валютою.")
    if "currency_uah" in missing_parts:
        repair.append("Конвертуй підсумкову суму в UAH через currency_converter.")
    if "route" in missing_parts:
        repair.append("Побудуй маршрут по днях (День 1/2/3) з чіткими кроками.")
    return repair


def planner_node(state: PlanExecuteState, llm: Any) -> dict[str, Any]:
    if state.get("plan"):
        return {}
    goal = _user_goal(state["messages"])
    planner = llm.with_structured_output(Plan, method="function_calling")
    payload = planner.invoke(
        "Ти planner у Travel Planner Plan-and-Execute.\n"
        f"Ціль користувача: {goal}\n"
        "Склади 3-6 кроків для виконання запиту.\n"
        "Обов'язково включи: погоду, 5 місць, бюджет, конвертацію в UAH і маршрут по днях, якщо це релевантно.\n"
        "Використовуй інструменти travel tools та search_knowledge.\n"
    )
    return {
        "goal": payload.goal,
        "plan": [item.description for item in payload.steps],
        "current_step": 0,
        "results": [],
        "completed": False,
        "final_answer": "",
        "replan_count": 0,
        "messages": [AIMessage(content=f"План сформовано: {[item.description for item in payload.steps]}")],
    }


def executor_node(state: PlanExecuteState, react_app: Any) -> dict[str, Any]:
    plan = state.get("plan", [])
    idx = int(state.get("current_step", 0))
    if idx >= len(plan):
        return {"completed": True}

    current_step = plan[idx]
    context = "\n".join(state.get("results", [])[-3:])
    goal = state.get("goal", "")
    react_prompt = (
        "Виконай крок плану подорожі.\n"
        f"Глобальна ціль: {goal}\n"
        f"Крок: {current_step}\n"
        f"Контекст попередніх кроків: {context}\n"
        "Поверни чіткий результат."
    )
    react_state = initial_react_state(react_prompt)
    result = react_app.invoke(react_state)
    answer = str(result["messages"][-1].content)
    step_tools = [
        event.get("tool")
        for event in result.get("trajectory", [])
        if isinstance(event, dict) and event.get("node") == "tool" and event.get("success") is True
    ]
    tool_history = list(state.get("tool_history", []))
    tool_history.extend([name for name in step_tools if isinstance(name, str)])
    new_result = f"Крок {idx + 1}: {answer}"
    return {
        "current_step": idx + 1,
        "results": state.get("results", []) + [new_result],
        "messages": [AIMessage(content=new_result)],
        "tool_history": tool_history,
    }


def replanner_node(state: PlanExecuteState, llm: Any) -> dict[str, Any]:
    plan = state.get("plan", [])
    idx = int(state.get("current_step", 0))
    results = state.get("results", [])
    missing_parts = _missing_required_parts(state)
    if idx >= len(plan):
        if not missing_parts:
            return {"completed": True, "final_answer": "\n".join(results)}
        if int(state.get("replan_count", 0)) >= MAX_REPLANS:
            return {
                "completed": True,
                "final_answer": (
                    "Завершено після ліміту перепланувань, але не покрито всі частини запиту: "
                    f"{missing_parts}. Поточні результати:\n" + "\n".join(results)
                ),
            }
        repair_steps = _repair_steps_for_missing(missing_parts)
        return {
            "plan": [*plan, *repair_steps],
            "replan_count": int(state.get("replan_count", 0)) + 1,
            "messages": [AIMessage(content=f"Додано кроки для покриття: {missing_parts}")],
        }

    replanner = llm.with_structured_output(ReplanDecision, method="function_calling")
    try:
        decision = replanner.invoke(
            "Ти replanner у Travel Planner Plan-and-Execute.\n"
            f"Ціль: {state.get('goal', '')}\n"
            f"Весь план: {plan}\n"
            f"Поточний індекс кроку: {idx}\n"
            f"Проміжні результати: {results}\n"
            "Виріши: continue, replan або finish. Якщо finish, дай повну фінальну відповідь."
        )
    except Exception as error:  # noqa: BLE001
        # LLM інколи повертає structured payload, що не проходить валідацію pydantic.
        # У такому разі не валимо весь граф, а робимо безпечне continue.
        return {
            "messages": [
                AIMessage(
                    content=(
                        "Replanner повернув невалідне structured-рішення. "
                        f"Продовжуємо без перепланування. Деталі: {error}"
                    )
                )
            ]
        }

    if decision.action == "finish":
        if missing_parts:
            if int(state.get("replan_count", 0)) >= MAX_REPLANS:
                return {
                    "completed": True,
                    "final_answer": (
                        "Спроба finish відхилена через неповне покриття запиту "
                        f"({missing_parts}) і досягнутий ліміт перепланувань."
                    ),
                }
            repair_steps = _repair_steps_for_missing(missing_parts)
            return {
                "plan": [*plan[:idx], *repair_steps],
                "replan_count": int(state.get("replan_count", 0)) + 1,
                "messages": [
                    AIMessage(
                        content=(
                            "Finish відхилено: бракує обов'язкових частин відповіді. "
                            f"Потрібно доробити: {missing_parts}."
                        )
                    )
                ],
            }
        return {"completed": True, "final_answer": decision.final_answer, "messages": [AIMessage(content=decision.final_answer)]}

    if decision.action == "replan":
        replan_count = int(state.get("replan_count", 0)) + 1
        if replan_count > MAX_REPLANS:
            forced = "Зупинка: перевищено ліміт перепланувань."
            return {"completed": True, "final_answer": forced, "messages": [AIMessage(content=forced)]}
        prefix = plan[:idx]
        updated = [step for step in (decision.updated_steps or []) if step.strip()]
        return {
            "plan": prefix + updated,
            "replan_count": replan_count,
            "messages": [AIMessage(content=f"Перепланування: {updated}")],
        }

    return {"messages": [AIMessage(content=f"Продовжуємо: {decision.reasoning}")]}


def route_after_replanner(state: PlanExecuteState) -> Literal["executor", "__end__"]:
    if state.get("completed"):
        return "__end__"
    return "executor"


def build_plan_execute_graph(llm: Any | None = None, checkpointer: SqliteSaver | None = None):
    model = llm or build_llm()
    react_app = build_react_graph(llm=model, use_interrupt_before_risky=True)
    graph = StateGraph(PlanExecuteState)
    graph.add_node("planner", lambda state: planner_node(state, model))
    graph.add_node("executor", lambda state: executor_node(state, react_app))
    graph.add_node("replanner", lambda state: replanner_node(state, model))
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "executor")
    graph.add_edge("executor", "replanner")
    graph.add_conditional_edges("replanner", route_after_replanner)
    return graph.compile(checkpointer=checkpointer)


def initial_plan_state(user_query: str) -> PlanExecuteState:
    return {
        "messages": [HumanMessage(content=user_query)],
        "goal": "",
        "plan": [],
        "current_step": 0,
        "results": [],
        "completed": False,
        "final_answer": "",
        "replan_count": 0,
        "tool_history": [],
    }

