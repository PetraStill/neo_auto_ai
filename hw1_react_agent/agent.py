"""ReAct-агент у LangGraph для домену подорожей."""

from __future__ import annotations

import copy
import json
import os
import signal
import time
from contextlib import contextmanager
from typing import Annotated, Any, Literal, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from logger import TrajectoryLogger
from safety import StopController
from tools import TOOLS


load_dotenv()


class TravelAnswer(BaseModel):
    """Структурована фінальна відповідь агента."""

    answer: str = Field(description="Фінальна відповідь українською мовою.")
    confidence: float = Field(description="Оцінка впевненості від 0.0 до 1.0.", ge=0.0, le=1.0)
    sources: list[str] = Field(description="Список інструментів, використаних під час розв'язання.")
    stop_reason: str | None = Field(default=None, description="Причина дострокової зупинки, якщо була.")


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    step_count: int
    stop_reason: str | None
    tool_history: list[dict[str, Any]]
    final: dict[str, Any] | None


SYSTEM_PROMPT = """
Ти ReAct-агент для планування подорожей.

Мета:
- давати корисні відповіді про погоду, бюджет, конвертацію валют і місця для відвідування;
- використовувати дані тільки з доступних tools.

Політики:
- якщо запит містить факти, які можна отримати з tools, спочатку викликай відповідні tools;
- не вигадуй чисел, курсів валют чи погоди поза інструментами;
- якщо tool повернув помилку, поясни проблему і запропонуй безпечний next step.
- чітко вказуй, що це демонстраційні mock-дані, а не актуальний прогноз/курс у реальному часі;
- не використовуй формулювання, що обіцяють автоматичне майбутнє оновлення прогнозу.
"""


def _msg_text(message: BaseMessage) -> str:
    if isinstance(message.content, str):
        return message.content
    return str(message.content)


def _extract_tool_calls(message: BaseMessage) -> list[dict[str, Any]]:
    if isinstance(message, AIMessage) and message.tool_calls:
        return [{"name": c.get("name"), "args": c.get("args", {}), "id": c.get("id")} for c in message.tool_calls]
    return []


def get_provider_and_model() -> tuple[str, str]:
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider == "openai":
        model = os.getenv("LLM_MODEL", "gpt-5.2")
    else:
        provider = "gemini"
        model = os.getenv("LLM_MODEL", "gemini-3.8-flash")
    return provider, model


@contextmanager
def hard_timeout(seconds: float, message: str):
    """Жорсткий timeout для поточного потоку через SIGALRM (macOS/Linux)."""

    if seconds <= 0:
        raise TimeoutError(message)
    if not hasattr(signal, "SIGALRM"):
        # На платформах без SIGALRM відпрацьовуємо без примусового переривання.
        yield
        return

    def _handler(_signum, _frame):
        raise TimeoutError(message)

    previous_handler = signal.signal(signal.SIGALRM, _handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


def build_llm(timeout_s: int = 30, max_retries: int = 1) -> Any:
    provider, model = get_provider_and_model()
    if provider == "openai":
        return ChatOpenAI(
            model=model,
            api_key=os.getenv("OPENAI_API_KEY"),
            timeout=timeout_s,
            max_retries=max_retries,
            temperature=0,
        )
    return ChatGoogleGenerativeAI(
        model=model,
        timeout=timeout_s,
        max_retries=max_retries,
        temperature=1.0,
    )


def build_agent(
    llm: Any,
    max_steps: int = 10,
    timeout_s: int = 90,
    max_repeats: int = 3,
    logger: TrajectoryLogger | None = None,
):
    """Побудувати граф агента й повернути compiled app."""

    stop_controller = StopController(
        max_steps=max_steps,
        timeout_seconds=timeout_s,
        max_repeats=max_repeats,
    )
    trajectory = logger or TrajectoryLogger()
    tools_by_name = {tool.name: tool for tool in TOOLS}
    llm_with_tools = llm.bind_tools(TOOLS)
    formatter_llm = llm
    step_counter = {"value": 0}

    def log(node: str, input_data: str, output_data: str, tool_calls: list[dict[str, Any]] | None = None, start: float | None = None) -> None:
        step_counter["value"] += 1
        duration_ms = int((time.monotonic() - start) * 1000) if start is not None else 0
        trajectory.log_step(
            step_number=step_counter["value"],
            node_name=node,
            input_data=input_data,
            output_data=output_data,
            tool_calls=tool_calls or [],
            duration_ms=duration_ms,
        )

    def agent_node(state: AgentState) -> dict[str, Any]:
        start = time.monotonic()
        step_count = state.get("step_count", 0)
        pre_stop, pre_reason = stop_controller.should_stop(step_count=step_count)
        if pre_stop:
            msg = AIMessage(content=pre_reason)
            log("agent", "pre-check", pre_reason or "", start=start)
            return {"messages": [msg], "stop_reason": pre_reason}

        remaining_before_call = stop_controller.remaining_seconds()
        timeout_reason = f"Таймаут виконання ({stop_controller.timeout_seconds:.2f} s)."
        try:
            with hard_timeout(remaining_before_call, timeout_reason):
                response = llm_with_tools.invoke([("system", SYSTEM_PROMPT), *state["messages"]])
        except TimeoutError:
            log("agent", _msg_text(state["messages"][-1]), timeout_reason, start=start)
            return {
                "step_count": step_count,
                "stop_reason": timeout_reason,
            }

        new_step_count = step_count + 1
        tool_calls = _extract_tool_calls(response)
        should_stop, reason = stop_controller.should_stop(
            step_count=new_step_count, tool_calls=tool_calls
        )
        # Якщо модель вже дала фінальну відповідь (без tool_calls),
        # не підмінюємо її stop-повідомленням через max_steps.
        if should_stop and reason and "ліміт кроків" in reason.lower() and not tool_calls:
            should_stop = False
            reason = state.get("stop_reason")

        log(
            "agent",
            _msg_text(state["messages"][-1]),
            _msg_text(response),
            tool_calls=tool_calls,
            start=start,
        )
        return {
            "messages": [response],
            "step_count": new_step_count,
            "stop_reason": reason if should_stop else state.get("stop_reason"),
        }

    def safe_tool_node(state: AgentState) -> dict[str, Any]:
        start = time.monotonic()
        last = state["messages"][-1]
        calls = _extract_tool_calls(last)
        if not calls:
            log("tools", "no_tool_calls", "Пропущено: викликів немає.", start=start)
            return {}

        results: list[ToolMessage] = []
        history: list[dict[str, Any]] = []
        outputs: list[str] = []
        stop_reason: str | None = None
        for call in calls:
            name = call.get("name") or ""
            args = call.get("args") or {}
            history.append({"name": name, "args": args})
            remaining = stop_controller.remaining_seconds()

            if name not in tools_by_name:
                content = (
                    f"Помилка: інструмент '{name}' не знайдено. "
                    f"Доступні: {sorted(tools_by_name)}."
                )
            else:
                try:
                    reason = f"Таймаут виконання ({stop_controller.timeout_seconds:.2f} s)."
                    with hard_timeout(remaining, reason):
                        content = str(tools_by_name[name].invoke(args))
                except TimeoutError:
                    stop_reason = f"Таймаут виконання ({stop_controller.timeout_seconds:.2f} s)."
                    content = f"Помилка виконання {name}: TimeoutError: {stop_reason}"
                except Exception as error:  # noqa: BLE001
                    content = f"Помилка виконання {name}: {type(error).__name__}: {error}"

            outputs.append(content)
            results.append(ToolMessage(content=content, tool_call_id=call.get("id", name)))
            if stop_reason:
                break

        log(
            "tools",
            json.dumps(calls, ensure_ascii=False),
            " | ".join(outputs),
            tool_calls=calls,
            start=start,
        )
        return {
            "messages": results,
            "tool_history": state.get("tool_history", []) + history,
            "stop_reason": stop_reason or state.get("stop_reason"),
        }

    def guard_node(state: AgentState) -> dict[str, Any]:
        start = time.monotonic()
        reason = state.get("stop_reason") or "Виконання зупинено захисним механізмом."
        message = AIMessage(content=f"Часткова відповідь: {reason}")
        log("guard", "stop", reason, start=start)
        return {"messages": [message]}

    def formatter_node(state: AgentState) -> dict[str, Any]:
        start = time.monotonic()
        stop_reason = state.get("stop_reason")
        used_tools = sorted({item["name"] for item in state.get("tool_history", []) if item.get("name")})

        base_text = _msg_text(state["messages"][-1]) if state.get("messages") else ""
        structured: TravelAnswer | None = None

        # Після аварійної зупинки не робимо додатковий LLM-виклик форматера,
        # щоб не витрачати квоту та не ризикувати новим timeout.
        if stop_reason:
            structured = TravelAnswer(
                answer=base_text,
                confidence=0.6,
                sources=used_tools,
                stop_reason=stop_reason,
            )
        elif hasattr(formatter_llm, "with_structured_output"):
            try:
                remaining_before_formatter = stop_controller.remaining_seconds()
                formatter = formatter_llm.with_structured_output(TravelAnswer)
                timeout_reason = f"Таймаут виконання ({stop_controller.timeout_seconds:.2f} s)."
                with hard_timeout(remaining_before_formatter, timeout_reason):
                    structured = formatter.invoke(
                        "Сформуй підсумкову відповідь про подорож.\n"
                        f"Текст агента: {base_text}\n"
                        f"Використані інструменти: {used_tools}\n"
                        f"Причина дострокової зупинки: {stop_reason}"
                    )
            except TimeoutError:
                timeout_reason = f"Таймаут виконання ({stop_controller.timeout_seconds:.2f} s)."
                structured = TravelAnswer(
                    answer=base_text,
                    confidence=0.5,
                    sources=used_tools,
                    stop_reason=timeout_reason,
                )
                stop_reason = timeout_reason
            except Exception:
                structured = TravelAnswer(
                    answer=base_text,
                    confidence=0.55,
                    sources=used_tools,
                    stop_reason=stop_reason,
                )
        else:
            structured = TravelAnswer(
                answer=base_text,
                confidence=0.55,
                sources=used_tools,
                stop_reason=stop_reason,
            )

        if stop_reason and not structured.stop_reason:
            structured.stop_reason = stop_reason

        payload = structured.model_dump()
        log("formatter", base_text, json.dumps(payload, ensure_ascii=False), start=start)
        return {"final": payload, "stop_reason": stop_reason}

    def router(state: AgentState) -> Literal["tools", "guard", "formatter"]:
        if state.get("stop_reason"):
            return "guard"
        last = state["messages"][-1]
        if _extract_tool_calls(last):
            return "tools"
        return "formatter"

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", safe_tool_node)
    graph.add_node("guard", guard_node)
    graph.add_node("formatter", formatter_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", router, {"tools": "tools", "guard": "guard", "formatter": "formatter"})
    graph.add_edge("tools", "agent")
    graph.add_edge("guard", "formatter")
    graph.add_edge("formatter", END)

    app = graph.compile()

    def run_agent(query: str, save_trajectory_path: str | None = "trajectory.json") -> dict[str, Any]:
        stop_controller.reset()
        step_counter["value"] = 0
        trajectory.steps.clear()
        trajectory.started_at = time.monotonic()

        result = app.invoke(
            {
                "messages": [HumanMessage(content=query)],
                "step_count": 0,
                "stop_reason": None,
                "tool_history": [],
                "final": None,
            }
        )

        final = result.get("final") or {
            "answer": _msg_text(result["messages"][-1]),
            "confidence": 0.5,
            "sources": sorted({item.get("name") for item in result.get("tool_history", []) if item.get("name")}),
            "stop_reason": result.get("stop_reason"),
        }
        payload = {
            "query": query,
            "final": final,
            "step_count": result.get("step_count", 0),
            "tool_calls": result.get("tool_history", []),
            "stop_reason": result.get("stop_reason"),
            "elapsed_ms": trajectory.build_payload()["total_time_ms"],
            "trajectory": copy.deepcopy(trajectory.steps),
        }
        if save_trajectory_path:
            trajectory.save(save_trajectory_path)
        return payload

    return app, run_agent


def run_examples() -> None:
    """Демонстрація 2-3 прикладів запуску."""

    llm = build_llm(timeout_s=30)
    app, run = build_agent(llm=llm, max_steps=10, timeout_s=90, max_repeats=3)

    print("=== MERMAID GRAPH ===")
    print(app.get_graph().draw_mermaid())

    examples = [
        "Яка погода в Римі на 2 дні?",
        "Покажи 2 музеї у Парижі й конвертуй 300 EUR в UAH.",
        "Сплануй 3-денну поїздку до Барселони для двох зі standard бюджетом.",
    ]
    for query in examples:
        print("\n---")
        result = run(query=query, save_trajectory_path="trajectory.json")
        print(f"Запит: {query}")
        print(f"Відповідь: {result['final']['answer']}")
        print(f"Кроків: {result['step_count']}, tool calls: {len(result['tool_calls'])}")


if __name__ == "__main__":
    provider, _model = get_provider_and_model()
    if provider == "gemini" and not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("Встановіть GOOGLE_API_KEY у середовищі або в .env.")
    if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Встановіть OPENAI_API_KEY у середовищі або в .env.")
    run_examples()
