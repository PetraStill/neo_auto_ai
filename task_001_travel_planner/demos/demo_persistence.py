"""Демо checkpointer: start/resume/threads/get_state."""

from __future__ import annotations

import argparse
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from .common import dump_json
from ..config import build_llm
from ..react_agent import build_react_graph, initial_react_state


class _FakeBookingLLM:
    def bind_tools(self, tools: list[Any]) -> "_FakeBookingLLM":
        _ = tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        # Після виконання risky tool повертаємо фінальне повідомлення, не створюючи новий tool_call.
        if any(isinstance(message, ToolMessage) and getattr(message, "name", "") == "booking_confirm" for message in messages):
            return AIMessage(content="Бронювання виконано.")
        if any(isinstance(message, AIMessage) and "Бронювання виконано." in str(message.content) for message in messages):
            return AIMessage(content="Готово.")
        all_text = " ".join(str(getattr(message, "content", "")) for message in messages)
        match = re.search(r"persist-[\\w-]+", all_text)
        suffix = match.group(0) if match else "persist-default"
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "booking_confirm",
                    "args": {
                        "hotel": f"Hotel Sol {suffix}",
                        "dates": "2027-03-10/2027-03-13",
                        "total_cost": 480.0,
                    },
                    "id": "bk_demo_call",
                    "type": "tool_call",
                }
            ],
        )


def _build_app(db_path: Path, use_fake_llm: bool = False, interrupt_before_risky: bool = True):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    llm = _FakeBookingLLM() if use_fake_llm else build_llm()
    app = build_react_graph(
        llm=llm,
        checkpointer=saver,
        use_interrupt_before_risky=interrupt_before_risky,
    )
    return app, conn


def run_start(thread_id: str, db_path: Path) -> None:
    app, conn = _build_app(db_path, use_fake_llm=True, interrupt_before_risky=True)
    config = {"configurable": {"thread_id": thread_id}}
    query = f"Підтвердь бронювання готелю для {thread_id}."
    result = app.invoke(initial_react_state(query), config=config)
    snapshot = app.get_state(config)
    history = list(app.get_state_history(config))
    out = {
        "phase": "start",
        "thread_id": thread_id,
        "last_message": str(result["messages"][-1].content),
        "next_nodes": list(snapshot.next),
        "has_interrupt": bool(snapshot.next),
        "history_len": len(history),
    }
    conn.close()
    print(dump_json("persistence_start.json", out))


def run_resume(thread_id: str, db_path: Path) -> None:
    app, conn = _build_app(db_path, use_fake_llm=True, interrupt_before_risky=True)
    config = {"configurable": {"thread_id": thread_id}}
    before = _bookings_count()
    resumed = app.invoke(None, config=config)
    snapshot = app.get_state(config)
    after = _bookings_count()
    out = {
        "phase": "resume",
        "thread_id": thread_id,
        "last_message": str(resumed["messages"][-1].content),
        "next_nodes": list(snapshot.next),
        "bookings_before": before,
        "bookings_after": after,
        "created_bookings": after - before,
    }
    conn.close()
    print(dump_json("persistence_resume.json", out))


def run_threads(thread_a: str, thread_b: str, db_path: Path) -> None:
    app, conn = _build_app(db_path, interrupt_before_risky=True)
    target_date = (date.today() + timedelta(days=3)).isoformat()
    app.invoke(
        initial_react_state(f"Яка погода у Лісабоні на {target_date}?"),
        config={"configurable": {"thread_id": thread_a}},
    )
    app.invoke(
        initial_react_state(f"Яка погода у Барселоні на {target_date}?"),
        config={"configurable": {"thread_id": thread_b}},
    )
    state_a = app.get_state({"configurable": {"thread_id": thread_a}})
    state_b = app.get_state({"configurable": {"thread_id": thread_b}})
    out = {
        "phase": "threads",
        "thread_a_last": str(state_a.values["messages"][-1].content),
        "thread_b_last": str(state_b.values["messages"][-1].content),
        "isolated": str(state_a.values["messages"][-1].content) != str(state_b.values["messages"][-1].content),
    }
    conn.close()
    print(dump_json("persistence_threads.json", out))


def _bookings_count() -> int:
    bookings_path = Path(__file__).resolve().parents[1] / "bookings.json"
    if not bookings_path.exists():
        return 0
    try:
        import json

        payload = json.loads(bookings_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return 0
    return len(payload) if isinstance(payload, list) else 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["start", "resume", "threads"], required=True)
    parser.add_argument("--thread-id", default="persist-demo-001")
    parser.add_argument("--thread-id-2", default="persist-demo-002")
    parser.add_argument("--db-path", default=str(Path(__file__).resolve().parents[1] / "agent_state.db"))
    args = parser.parse_args()

    db_path = Path(args.db_path)
    if args.phase == "start":
        run_start(args.thread_id, db_path)
    elif args.phase == "resume":
        run_resume(args.thread_id, db_path)
    else:
        run_threads(args.thread_id, args.thread_id_2, db_path)


if __name__ == "__main__":
    main()

