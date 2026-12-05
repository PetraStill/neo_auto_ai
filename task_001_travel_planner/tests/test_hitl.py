from __future__ import annotations

import sqlite3
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from task_001_travel_planner import react_agent as react_agent_module
from task_001_travel_planner.react_agent import build_react_graph, initial_react_state
from task_001_travel_planner import tools as tools_module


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
            return AIMessage(content="Готово")
        msg = self.responses[self.index]
        self.index += 1
        return msg


class HitlAwareFakeLLM:
    def bind_tools(self, tools: list[Any]) -> "HitlAwareFakeLLM":
        _ = tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        for message in messages:
            if isinstance(message, ToolMessage):
                if "відхилено" in str(message.content).lower():
                    return AIMessage(content="Операцію відхилено оператором.")
                return AIMessage(content="Бронювання підтверджено.")
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "booking_confirm",
                    "args": {
                        "hotel": "Hotel Long Pause",
                        "dates": f"{_future(3)}/{_future(5)}",
                        "total_cost": 410.0,
                    },
                    "id": "booking_long_pause_1",
                    "type": "tool_call",
                }
            ],
        )


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_hitl_interrupt_before_risky(tmp_path: Path, monkeypatch):
    start = _future(3)
    end = _future(5)
    llm = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "booking_confirm",
                        "args": {"hotel": "Hotel Sol", "dates": f"{start}/{end}", "total_cost": 400.0},
                        "id": "booking_1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="Бронювання виконано."),
        ]
    )
    db = tmp_path / "hitl_test.db"
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(tools_module, "BOOKINGS_FILE", bookings_file)
    bookings_file.write_text("[]", encoding="utf-8")
    conn = sqlite3.connect(db, check_same_thread=False)
    saver = SqliteSaver(conn)
    app = build_react_graph(llm=llm, checkpointer=saver, use_interrupt_before_risky=True)
    cfg = {"configurable": {"thread_id": "hitl-thread"}}

    app.invoke(initial_react_state("Забронюй готель"), config=cfg)
    snapshot = app.get_state(cfg)
    assert snapshot.next == ("risky_tools",)

    last = snapshot.values["messages"][-1]
    tool_calls = getattr(last, "tool_calls", None) or []
    reject_messages = [
        ToolMessage(content="Відхилено оператором.", tool_call_id=call["id"])
        for call in tool_calls
    ]
    before = json.loads(bookings_file.read_text(encoding="utf-8"))
    resumed = app.invoke({"messages": reject_messages}, config=cfg)
    after = json.loads(bookings_file.read_text(encoding="utf-8"))
    assert len(resumed["messages"]) > 0
    assert len(before) == len(after) == 0
    conn.close()


def test_hitl_approve_after_long_pause_not_timed_out(tmp_path: Path, monkeypatch):
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(tools_module, "BOOKINGS_FILE", bookings_file)
    bookings_file.write_text("[]", encoding="utf-8")

    clock = FakeClock()
    monkeypatch.setattr(react_agent_module.time, "monotonic", clock.monotonic)

    db = tmp_path / "hitl_pause_approve.db"
    conn = sqlite3.connect(db, check_same_thread=False)
    saver = SqliteSaver(conn)
    app = build_react_graph(llm=HitlAwareFakeLLM(), checkpointer=saver, use_interrupt_before_risky=True)
    cfg = {"configurable": {"thread_id": "hitl-pause-approve"}}

    app.invoke(initial_react_state("Забронюй готель"), config=cfg)
    snapshot = app.get_state(cfg)
    assert snapshot.next == ("risky_tools",)

    before = len(json.loads(bookings_file.read_text(encoding="utf-8")))
    clock.advance(300.0)
    resumed = app.invoke(None, config=cfg)
    after = len(json.loads(bookings_file.read_text(encoding="utf-8")))

    assert "timeout" not in str(resumed["messages"][-1].content).lower()
    assert after == before + 1
    conn.close()


def test_hitl_reject_after_long_pause_not_timed_out(tmp_path: Path, monkeypatch):
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(tools_module, "BOOKINGS_FILE", bookings_file)
    bookings_file.write_text("[]", encoding="utf-8")

    clock = FakeClock()
    monkeypatch.setattr(react_agent_module.time, "monotonic", clock.monotonic)

    db = tmp_path / "hitl_pause_reject.db"
    conn = sqlite3.connect(db, check_same_thread=False)
    saver = SqliteSaver(conn)
    app = build_react_graph(llm=HitlAwareFakeLLM(), checkpointer=saver, use_interrupt_before_risky=True)
    cfg = {"configurable": {"thread_id": "hitl-pause-reject"}}

    app.invoke(initial_react_state("Забронюй готель"), config=cfg)
    snapshot = app.get_state(cfg)
    assert snapshot.next == ("risky_tools",)

    last = snapshot.values["messages"][-1]
    tool_calls = getattr(last, "tool_calls", None) or []
    rejects = [ToolMessage(content="Операцію відхилено оператором.", tool_call_id=call["id"]) for call in tool_calls]

    before = len(json.loads(bookings_file.read_text(encoding="utf-8")))
    clock.advance(300.0)
    resumed = app.invoke({"messages": rejects}, config=cfg)
    after = len(json.loads(bookings_file.read_text(encoding="utf-8")))

    assert "timeout" not in str(resumed["messages"][-1].content).lower()
    assert "відхилено" in str(resumed["messages"][-1].content).lower()
    assert after == before
    conn.close()

