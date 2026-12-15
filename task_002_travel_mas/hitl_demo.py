"""Локально демонструє погодження або відмову з тимчасовим сховищем."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from langgraph.types import Command

from . import booking_store
from .demo_case import BOOKING_QUERY
from .mas_langgraph import build_graph

RUNS_DIR = Path(__file__).resolve().parent / "runs"


async def run_scenario(scenario: str) -> dict:
    app = build_graph(llm=None)
    request_id = str(uuid4())
    config = {"configurable": {"thread_id": request_id}}
    initial = {"request_id": request_id, "user_query": BOOKING_QUERY, "steps": []}
    store = booking_store.BOOKINGS_FILE
    before = store.read_bytes() if store.exists() else None
    paused = await app.ainvoke(initial, config)
    pending = paused.get("__interrupt__", ())
    at_pause = store.read_bytes() if store.exists() else None
    if not pending or at_pause != before:
        raise RuntimeError("Після паузи сховище має залишитись без змін.")
    approved = scenario == "approve"
    resumed = await app.ainvoke(Command(resume={"request_id": request_id, "approved": approved}), config)
    after = store.read_bytes() if store.exists() else None
    booking = resumed["booking"]
    expected_status = "confirmed" if approved else "denied"
    if booking["status"] != expected_status or (after != before) != approved:
        raise RuntimeError("Рішення і стан сховища не узгоджено.")
    return {
        "scenario": scenario,
        "mode": "local_no_model_real_mcp_controlled_decision",
        "approved": approved,
        "interrupt_payload": pending[0].value,
        "booking": booking,
        "stored_record": json.loads(after)[0] if after else None,
        "steps": resumed.get("steps", []),
        "bookings_before": len(json.loads(before)) if before else 0,
        "bookings_at_pause": len(json.loads(at_pause)) if at_pause else 0,
        "bookings_after": len(json.loads(after)) if after else 0,
        "changed_storage": before != after,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("approve", "reject"), required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="travel_hitl_") as folder:
        booking_store.BOOKINGS_FILE = Path(folder) / "bookings.json"
        result = asyncio.run(run_scenario(args.scenario))
    RUNS_DIR.mkdir(exist_ok=True)
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    (RUNS_DIR / f"hitl_{args.scenario}.json").write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
