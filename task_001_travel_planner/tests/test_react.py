from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any

from langchain_core.messages import AIMessage

from task_001_travel_planner.react_agent import agent_node, build_react_graph, initial_react_state


def _future(days: int = 1) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


class FakeLLM:
    def __init__(self, responses: list[AIMessage]) -> None:
        self.responses = responses
        self.index = 0

    def bind_tools(self, tools: list[Any]) -> "FakeLLM":
        _ = tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        _ = messages
        if self.index >= len(self.responses):
            return AIMessage(content="Готово.")
        msg = self.responses[self.index]
        self.index += 1
        return AIMessage(content=msg.content, tool_calls=getattr(msg, "tool_calls", None) or [])


def test_react_basic_cycle():
    day = _future(1)
    llm = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "weather_lookup", "args": {"city": "barcelona", "date": day}, "id": "call_1", "type": "tool_call"}
                ],
            ),
            AIMessage(content="Погода знайдена."),
        ]
    )
    app = build_react_graph(llm=llm)
    result = app.invoke(initial_react_state("Яка погода у Барселоні?"))
    assert "Погода знайдена" in str(result["messages"][-1].content)
    assert result["step_count"] >= 2


def test_react_loop_detection():
    day = _future(1)
    repeated = AIMessage(
        content="",
        tool_calls=[
            {"name": "weather_lookup", "args": {"city": "barcelona", "date": day}, "id": "call_2", "type": "tool_call"}
        ],
    )
    llm = FakeLLM([repeated] * 10)
    app = build_react_graph(llm=llm)
    result = app.invoke(initial_react_state("Повторюй дію."))
    assert "повторні виклики" in str(result.get("stop_reason", "")).lower()


def test_validation_error_is_json_inside_graph():
    day = _future(1)
    llm = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "weather_lookup", "args": {"city": "berlin", "date": day}, "id": "call_invalid", "type": "tool_call"}
                ],
            ),
            AIMessage(content="Отримано помилку інструмента."),
        ]
    )
    app = build_react_graph(llm=llm)
    result = app.invoke(initial_react_state("Перевір місто Berlin"))
    tool_messages = [msg for msg in result["messages"] if msg.__class__.__name__ == "ToolMessage"]
    assert tool_messages
    assert '"status": "error"' in str(tool_messages[-1].content)


def test_timeout_stop_reason_when_time_exceeded_before_tools():
    day = _future(1)
    llm = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "weather_lookup", "args": {"city": "barcelona", "date": day}, "id": "call_timeout", "type": "tool_call"}
                ],
            )
        ]
    )
    app = build_react_graph(llm=llm)
    state = initial_react_state("Тест timeout")
    state["start_time"] = time.monotonic() - 121
    result = app.invoke(state)
    assert "timeout" in str(result.get("stop_reason", "")).lower()


def test_hitl_pause_time_not_counted_in_timeout():
    llm = FakeLLM([AIMessage(content="Фінальна відповідь без tools.")])
    state = initial_react_state("test")
    state["start_time"] = time.monotonic() - 200
    state["paused_duration_sec"] = 150
    result = agent_node(state, llm)
    assert "timeout" not in str(result.get("stop_reason", "")).lower()

