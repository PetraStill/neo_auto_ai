"""Демо HITL для ризикового booking_confirm: approve/reject."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from .common import dump_json
from ..react_agent import build_react_graph, initial_react_state
from ..tools import BOOKINGS_FILE


def _read_bookings_count() -> int:
    if not BOOKINGS_FILE.exists():
        return 0
    try:
        payload = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    return len(payload) if isinstance(payload, list) else 0


class _FakeHitlLLM:
    def bind_tools(self, tools: list[Any]) -> "_FakeHitlLLM":
        _ = tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        if any(isinstance(message, ToolMessage) and getattr(message, "name", "") == "booking_confirm" for message in messages):
            return AIMessage(content="Бронювання підтверджено.")
        if any(isinstance(message, ToolMessage) and "відхилено" in str(message.content).lower() for message in messages):
            return AIMessage(content="Операцію відхилено оператором.")
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "booking_confirm",
                    "args": {
                        "hotel": "Hotel Demo HITL",
                        "dates": "2027-04-10/2027-04-13",
                        "total_cost": 530.0,
                    },
                    "id": "hitl_booking_call",
                    "type": "tool_call",
                }
            ],
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=["approve", "reject"], required=True)
    parser.add_argument("--thread-id", default="hitl-demo-001")
    args = parser.parse_args()

    db_path = Path(__file__).resolve().parents[1] / "hitl_state.db"
    conn = sqlite3.connect(db_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    app = build_react_graph(llm=_FakeHitlLLM(), checkpointer=saver, use_interrupt_before_risky=True)
    config = {"configurable": {"thread_id": args.thread_id}}

    before_count = _read_bookings_count()
    query = f"Підтвердь бронювання для {args.thread_id}."
    app.invoke(initial_react_state(query), config=config)
    snapshot = app.get_state(config)
    pending = snapshot.values["messages"][-1]
    calls = getattr(pending, "tool_calls", None) or []

    if args.scenario == "approve":
        resumed = app.invoke(None, config=config)
        final = str(resumed["messages"][-1].content)
    else:
        rejects = [
            ToolMessage(content="Операцію відхилено оператором.", tool_call_id=call["id"])
            for call in calls
        ]
        resumed = app.invoke({"messages": rejects}, config=config)
        final = str(resumed["messages"][-1].content)

    after_count = _read_bookings_count()
    out = {
        "scenario": args.scenario,
        "thread_id": args.thread_id,
        "pending_calls": [call["name"] for call in calls],
        "bookings_before": before_count,
        "bookings_after": after_count,
        "changed_storage": after_count != before_count,
        "final_message": final,
    }
    conn.close()
    print(dump_json(f"hitl_{args.scenario}.json", out))


if __name__ == "__main__":
    main()

