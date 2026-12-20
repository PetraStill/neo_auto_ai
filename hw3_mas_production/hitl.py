"""HITL demo: approve / reject / edit через interrupt + Command(resume=...)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from langgraph.types import Command

from . import booking_store
from .mas_langgraph import compile_app

RUNS_DIR = Path(__file__).resolve().parent / "runs"
BOOKING_QUERY = "Забронюй готель у Лісабоні на 2027-03-11/2027-03-13 за 420 EUR."


def run_scenario(action: str) -> dict:
    app = compile_app(model=None)
    thread_id = f"hitl-{action}-{uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": thread_id}}
    initial = {
        "messages": [],
        "current_agent": "",
        "plan": [],
        "current_step": 0,
        "results": [],
        "step_count": 0,
        "trajectory": [],
        "completed": False,
        "pending_approval": False,
        "user_query": BOOKING_QUERY,
        "final_answer": "",
        "failure": "",
        "session_id": thread_id,
        "pending_tool_call": {},
        "mcp_calls": [],
    }
    before = booking_store.BOOKINGS_FILE.read_bytes() if booking_store.BOOKINGS_FILE.exists() else None
    paused = app.invoke(initial, config=config)
    pending = paused.get("__interrupt__", ())
    if not pending:
        raise RuntimeError("Очікувався interrupt на approval_gate.")

    if action == "approve":
        resume = {"action": "approve"}
    elif action == "reject":
        resume = {"action": "reject", "reason": "manual reject"}
    elif action == "edit":
        resume = {"action": "edit", "args": {"total_cost": 390.0}}
    elif action == "unknown_action":
        # Демонстрація: невідома відповідь → безпечний дефолт (reject)
        resume = {"action": "typo_or_unknown_value"}
    else:
        raise ValueError(f"Unknown action {action}")

    resumed = app.invoke(Command(resume=resume), config=config)
    after = booking_store.BOOKINGS_FILE.read_bytes() if booking_store.BOOKINGS_FILE.exists() else None
    return {
        "thread_id": thread_id,
        "scenario": action,
        "interrupt_payload": pending[0].value,
        "answer": resumed.get("final_answer", ""),
        "completed": resumed.get("completed", False),
        "bookings_before": 0 if before is None else len(json.loads(before)),
        "bookings_after": 0 if after is None else len(json.loads(after)),
        "changed_storage": before != after,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario",
        choices=("approve", "reject", "edit", "unknown_action"),
        required=True,
    )
    args = parser.parse_args()
    with TemporaryDirectory(prefix="hw3_hitl_") as tmp:
        booking_store.BOOKINGS_FILE = Path(tmp) / "bookings.json"
        payload = run_scenario(args.scenario)
    RUNS_DIR.mkdir(exist_ok=True)
    output = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    (RUNS_DIR / f"hitl_{args.scenario}.json").write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()

