"""ReAct-агент з захистами, RAG і HITL-routing."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from .config import MAX_STEPS, TIMEOUT_SEC, build_llm
from .knowledge import search_knowledge
from .logger import TrajectoryLogger
from .tools import RISKY_TOOLS, TOOLS

SYSTEM_PROMPT = (
    "Ти Travel Planner агент. Давай короткі, практичні відповіді українською.\n"
    "Використовуй tools для фактів, обчислень і пошуку.\n"
    "Сам вирішуй, коли треба звернутись до бази знань (search_knowledge).\n"
    "Для budget_calculator завжди передавай явний currency, що відповідає сумам у items.\n"
    "Пам'ятай: booking_confirm є ризиковою дією і виконується лише після підтвердження людини."
)


class GuardedState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    step_count: int
    start_time: float
    last_signature: str
    repeat_count: int
    stop_reason: str
    trajectory: list[dict[str, Any]]
    total_tools_called: int
    paused_duration_sec: float
    hitl_wait_started_at: float


SAFE_TOOLS = [tool_obj for tool_obj in TOOLS if tool_obj.name not in RISKY_TOOLS] + [search_knowledge]
ALL_TOOLS = SAFE_TOOLS + [tool_obj for tool_obj in TOOLS if tool_obj.name in RISKY_TOOLS]
ALL_TOOLS_BY_NAME = {tool_obj.name: tool_obj for tool_obj in ALL_TOOLS}


def _tool_signature(tool_calls: list[dict[str, Any]]) -> str:
    normalized = []
    for call in tool_calls:
        normalized.append({"name": call.get("name"), "args": call.get("args", {})})
    return json.dumps(normalized, sort_keys=True, ensure_ascii=False)


def _with_system(messages: list[AnyMessage]) -> list[AnyMessage]:
    if messages and isinstance(messages[0], SystemMessage):
        return messages
    return [SystemMessage(content=SYSTEM_PROMPT)] + messages


def agent_node(state: GuardedState, llm: Any) -> dict[str, Any]:
    step = int(state.get("step_count", 0)) + 1
    start_time = float(state.get("start_time") or time.monotonic())
    paused_duration_sec = float(state.get("paused_duration_sec", 0.0))
    hitl_wait_started_at = float(state.get("hitl_wait_started_at", 0.0))
    # Важливо: якщо було очікування людського рішення (approve/reject),
    # треба закрити паузу ще до перевірок timeout у вузлі agent.
    if hitl_wait_started_at > 0:
        paused_duration_sec += max(0.0, time.monotonic() - hitl_wait_started_at)
        hitl_wait_started_at = 0.0
    elapsed = (time.monotonic() - start_time) - paused_duration_sec
    trajectory = list(state.get("trajectory", []))

    if step > MAX_STEPS:
        reason = f"Досягнуто max_steps={MAX_STEPS}."
        trajectory.append({"step": step, "node": "agent_guard", "stop_reason": reason})
        return {"messages": [AIMessage(content=reason)], "step_count": step, "stop_reason": reason, "trajectory": trajectory}

    if elapsed > TIMEOUT_SEC:
        reason = f"Перевищено timeout={TIMEOUT_SEC}s."
        trajectory.append({"step": step, "node": "agent_guard", "stop_reason": reason})
        return {"messages": [AIMessage(content=reason)], "step_count": step, "stop_reason": reason, "trajectory": trajectory}

    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    prepared_messages = _with_system(state["messages"])
    remaining_before_llm = TIMEOUT_SEC - elapsed
    if remaining_before_llm <= 0:
        reason = f"Перевищено timeout={TIMEOUT_SEC}s."
        trajectory.append({"step": step, "node": "agent_guard", "stop_reason": reason})
        return {
            "messages": [AIMessage(content=reason)],
            "step_count": step,
            "stop_reason": reason,
            "trajectory": trajectory,
            "total_tools_called": int(state.get("total_tools_called", 0)),
        }
    t0 = time.monotonic()
    response = llm_with_tools.invoke(prepared_messages)
    duration = round(time.monotonic() - t0, 3)
    elapsed_after_llm = (time.monotonic() - start_time) - paused_duration_sec
    if elapsed_after_llm > TIMEOUT_SEC:
        reason = f"Перевищено timeout={TIMEOUT_SEC}s після виклику LLM."
        trajectory.append(
            {
                "step": step,
                "node": "agent_guard",
                "stop_reason": reason,
                "duration_sec": duration,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        return {
            "messages": [AIMessage(content=reason)],
            "step_count": step,
            "last_signature": "",
            "repeat_count": 0,
            "stop_reason": reason,
            "trajectory": trajectory,
            "start_time": start_time,
            "total_tools_called": int(state.get("total_tools_called", 0)),
        }

    tool_calls = getattr(response, "tool_calls", None) or []
    if any(str(call.get("name")) in RISKY_TOOLS for call in tool_calls):
        hitl_wait_started_at = time.monotonic()

    signature = _tool_signature(tool_calls) if tool_calls else ""
    repeat_count = int(state.get("repeat_count", 0))
    last_signature = str(state.get("last_signature", ""))
    if signature and signature == last_signature:
        repeat_count += 1
    else:
        repeat_count = 1 if signature else 0

    if repeat_count >= 3 and signature:
        reason = "Виявлено повторні виклики tools 3 рази поспіль."
        trajectory.append(
            {
                "step": step,
                "node": "agent_guard",
                "stop_reason": reason,
                "tool_calls": [call.get("name") for call in tool_calls],
            }
        )
        return {
            "messages": [AIMessage(content=reason)],
            "step_count": step,
            "last_signature": signature,
            "repeat_count": repeat_count,
            "stop_reason": reason,
            "trajectory": trajectory,
            "start_time": start_time,
            "paused_duration_sec": paused_duration_sec,
            "hitl_wait_started_at": hitl_wait_started_at,
        }

    trajectory.append(
        {
            "step": step,
            "node": "agent",
            "duration_sec": duration,
            "tool_calls": [call.get("name") for call in tool_calls],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    return {
        "messages": [response],
        "step_count": step,
        "start_time": start_time,
        "last_signature": signature,
        "repeat_count": repeat_count,
        "stop_reason": "",
        "trajectory": trajectory,
        "total_tools_called": int(state.get("total_tools_called", 0)),
        "paused_duration_sec": paused_duration_sec,
        "hitl_wait_started_at": hitl_wait_started_at,
    }


def route_after_agent(state: GuardedState) -> Literal["safe_tools", "risky_tools", "__end__"]:
    if state.get("stop_reason"):
        return "__end__"
    last = state["messages"][-1]
    tool_calls = getattr(last, "tool_calls", None) or []
    if not tool_calls:
        return "__end__"
    if any(str(call.get("name")) in RISKY_TOOLS for call in tool_calls):
        return "risky_tools"
    return "safe_tools"


def route_after_tools(_: GuardedState) -> Literal["agent"]:
    return "agent"


def _tool_event_payload(
    *,
    step: int,
    tool_name: str,
    tool_args: dict[str, Any],
    tool_result: str,
    success: bool,
    timeout_left_sec: float,
) -> dict[str, Any]:
    return {
        "step": step,
        "node": "tool",
        "tool": tool_name,
        "args": tool_args,
        "result": tool_result,
        "success": success,
        "timeout_left_sec": round(timeout_left_sec, 3),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _tool_exec_node(state: GuardedState) -> dict[str, Any]:
    last = state["messages"][-1]
    tool_calls = getattr(last, "tool_calls", None) or []
    trajectory = list(state.get("trajectory", []))
    step = int(state.get("step_count", 0))
    start_time = float(state.get("start_time") or time.monotonic())
    paused_duration_sec = float(state.get("paused_duration_sec", 0.0))
    hitl_wait_started_at = float(state.get("hitl_wait_started_at", 0.0))
    if hitl_wait_started_at > 0:
        paused_duration_sec += max(0.0, time.monotonic() - hitl_wait_started_at)
        hitl_wait_started_at = 0.0

    elapsed = (time.monotonic() - start_time) - paused_duration_sec
    if elapsed > TIMEOUT_SEC:
        reason = f"Перевищено timeout={TIMEOUT_SEC}s перед виконанням tools."
        trajectory.append({"step": step, "node": "tool_guard", "stop_reason": reason})
        return {
            "messages": [AIMessage(content=reason)],
            "stop_reason": reason,
            "trajectory": trajectory,
            "total_tools_called": int(state.get("total_tools_called", 0)),
            "paused_duration_sec": paused_duration_sec,
            "hitl_wait_started_at": hitl_wait_started_at,
        }

    out_messages: list[ToolMessage] = []
    total_tools = int(state.get("total_tools_called", 0))
    for call in tool_calls:
        timeout_left = TIMEOUT_SEC - ((time.monotonic() - start_time) - paused_duration_sec)
        tool_name = str(call.get("name", ""))
        tool_args = dict(call.get("args", {}) or {})
        tool_id = str(call.get("id"))

        if timeout_left <= 0:
            reason = f"Пропущено {tool_name}: вичерпано timeout={TIMEOUT_SEC}s."
            tool_result = json.dumps({"status": "error", "error": reason}, ensure_ascii=False)
            trajectory.append(
                _tool_event_payload(
                    step=step,
                    tool_name=tool_name,
                    tool_args=tool_args,
                    tool_result=tool_result,
                    success=False,
                    timeout_left_sec=0.0,
                )
            )
            out_messages.append(ToolMessage(content=tool_result, name=tool_name, tool_call_id=tool_id))
            continue

        tool_obj = ALL_TOOLS_BY_NAME.get(tool_name)
        if tool_obj is None:
            tool_result = json.dumps(
                {"status": "error", "error": f"ToolError: Невідомий інструмент '{tool_name}'"},
                ensure_ascii=False,
            )
            success = False
        else:
            tool_result = str(tool_obj.invoke(tool_args))
            success = '"status": "ok"' in tool_result
            total_tools += 1

        trajectory.append(
            _tool_event_payload(
                step=step,
                tool_name=tool_name,
                tool_args=tool_args,
                tool_result=tool_result,
                success=success,
                timeout_left_sec=timeout_left,
            )
        )
        out_messages.append(ToolMessage(content=tool_result, name=tool_name, tool_call_id=tool_id))

    return {
        "messages": out_messages,
        "trajectory": trajectory,
        "total_tools_called": total_tools,
        "paused_duration_sec": paused_duration_sec,
        "hitl_wait_started_at": hitl_wait_started_at,
    }


def build_react_graph(
    llm: Any | None = None,
    checkpointer: SqliteSaver | None = None,
    use_interrupt_before_risky: bool = True,
):
    model = llm or build_llm()
    graph = StateGraph(GuardedState)
    graph.add_node("agent", lambda state: agent_node(state, model))
    graph.add_node("safe_tools", _tool_exec_node)
    # Ризиковий вузол тримаємо окремо для interrupt_before.
    graph.add_node("risky_tools", _tool_exec_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_after_agent)
    graph.add_edge("safe_tools", "agent")
    graph.add_edge("risky_tools", "agent")

    if use_interrupt_before_risky:
        return graph.compile(checkpointer=checkpointer, interrupt_before=["risky_tools"])
    return graph.compile(checkpointer=checkpointer)


def initial_react_state(user_query: str) -> GuardedState:
    return {
        "messages": [HumanMessage(content=user_query)],
        "step_count": 0,
        "start_time": time.monotonic(),
        "last_signature": "",
        "repeat_count": 0,
        "stop_reason": "",
        "trajectory": [],
        "total_tools_called": 0,
        "paused_duration_sec": 0.0,
        "hitl_wait_started_at": 0.0,
    }


def save_trajectory(state: GuardedState, path: str) -> None:
    logger = TrajectoryLogger(path)
    for event in state.get("trajectory", []):
        logger.add(event)
    logger.dump()

