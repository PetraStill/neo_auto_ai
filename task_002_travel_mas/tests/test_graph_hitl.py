"""Тести LangGraph маршрутизації й HITL approve/reject."""

from __future__ import annotations

import asyncio
import json

import pytest
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from task_002_travel_mas import booking_store
from task_002_travel_mas.demo_case import BOOKING_QUERY
from task_002_travel_mas.mas_langgraph import _guard_route, build_graph
from task_002_travel_mas.travel_plan import _heuristic_plan, expected_calls


def test_hitl_approve_changes_storage(tmp_path: Path, monkeypatch):
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(booking_store, "BOOKINGS_FILE", bookings_file)
    monkeypatch.setenv("TRAVEL_BOOKINGS_FILE", str(bookings_file))
    asyncio.run(_run_hitl_case(approved=True, expected_change=True, expected_status="confirmed"))


def test_hitl_reject_does_not_change_storage(tmp_path: Path, monkeypatch):
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(booking_store, "BOOKINGS_FILE", bookings_file)
    monkeypatch.setenv("TRAVEL_BOOKINGS_FILE", str(bookings_file))
    asyncio.run(_run_hitl_case(approved=False, expected_change=False, expected_status="denied"))


def test_rejection_preserves_existing_booking_bytes(tmp_path, monkeypatch):
    path = tmp_path / "bookings.json"
    original = b'[{"id":"BK-0001","status":"confirmed"}]\n'
    path.write_bytes(original)
    monkeypatch.setattr(booking_store, "BOOKINGS_FILE", path)

    async def verify():
        app = build_graph(llm=None)
        config = {"configurable": {"thread_id": "wrong-id"}}
        paused = await app.ainvoke({"request_id": "current", "user_query": BOOKING_QUERY}, config)
        assert paused["__interrupt__"]
        assert path.read_bytes() == original
        denied = await app.ainvoke(Command(resume={"request_id": "wrong-id", "approved": True}), config)
        assert denied["booking"]["status"] == "denied"
        assert path.read_bytes() == original

    asyncio.run(verify())


async def _run_hitl_case(approved: bool, expected_change: bool, expected_status: str) -> None:
    # Pass llm=None to prevent _build_llm() from loading a real key when tests run
    app = build_graph(llm=None)
    request_id = str(uuid4())
    config = {"configurable": {"thread_id": request_id}}
    before = _read_bookings_count()
    paused = await app.ainvoke(
        {"request_id": request_id, "user_query": BOOKING_QUERY.replace("420 EUR", "420 GBP"), "steps": []},
        config,
    )
    pending = paused.get("__interrupt__", ())
    assert pending
    assert not booking_store.BOOKINGS_FILE.exists()
    assert pending[0].value["currency"] == "GBP"
    assert pending[0].value["dates"] == "2027-03-11/2027-03-13"
    resumed = await app.ainvoke(
        Command(resume={"request_id": request_id, "approved": approved}),
        config,
    )
    after = _read_bookings_count()
    assert (after != before) is expected_change
    assert resumed.get("booking", {}).get("status") == expected_status
    if approved:
        stored, = json.loads(booking_store.BOOKINGS_FILE.read_text())
        assert stored["currency"] == pending[0].value["currency"]
        assert stored["total_cost"] == pending[0].value["total_cost"]
    else:
        assert not booking_store.BOOKINGS_FILE.exists()


def _read_bookings_count() -> int:
    path = booking_store.BOOKINGS_FILE
    if not path.exists():
        return 0
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    return len(raw) if isinstance(raw, list) else 0


def test_graph_uses_query_parameters_without_fixed_lisbon_script():
    asyncio.run(_run_query_parameter_scenario())


async def _run_query_parameter_scenario() -> None:
    calls: list[tuple[str, dict]] = []

    class FakeCaller:
        async def call(self, role: str, tool_name: str, args: dict) -> dict:
            calls.append((tool_name, args))
            if tool_name == "weather_lookup":
                return {"condition": "хмарно", "city": args["city"], "date": args["date"]}
            if tool_name == "attraction_search":
                return {**args, "places": ["Louvre", "Orsay", "Pompidou"]}
            if tool_name == "currency_convert":
                return {**args, "converted_amount": 4100.0}
            if tool_name == "booking_confirm":
                return {"status": "pending_human_approval", **args}
            raise ValueError("Unexpected tool")

    app = build_graph(caller=FakeCaller(), llm=None)
    config = {"configurable": {"thread_id": str(uuid4())}}
    result = await app.ainvoke(
        {
            "request_id": str(uuid4()),
            "user_query": "Сплануй Париж на 2027-07-01 з бюджетом 100 USD без бронювання",
            "steps": [],
        },
        config,
    )
    assert result["final_answer"]
    assert all(name != "booking_confirm" for name, _ in calls)
    weather_call = next(args for name, args in calls if name == "weather_lookup")
    budget_call = next(args for name, args in calls if name == "currency_convert")
    assert weather_call["city"] == "paris"
    assert weather_call["date"] == "2027-07-01"
    assert budget_call["amount"] == 100.0
    assert budget_call["from_currency"] == "USD"


@pytest.mark.parametrize(("stage", "proposal", "expected"), [
    ("none", "finish", "research"),
    ("research", "finish", "budget"),
    ("research", "research", "budget"),
    ("reads", "finish", "booking"),
    ("reads", "budget", "booking"),
    ("booking", "finish", "finish"),
    ("booking", "booking", "finish"),
    ("no_booking", "booking", "finish"),
])
def test_route_uses_results_even_with_forged_flags(stage, proposal, expected):
    plan = _heuristic_plan(BOOKING_QUERY).model_dump()
    state = {"plan": plan, "done_research": True, "done_budget": True, "done_booking": True}
    calls = expected_calls(plan)
    if stage != "none":
        state["weather"] = {**calls["weather_lookup"], "condition": "вітряно"}
        state["attractions"] = {**calls["attraction_search"], "places": ["Alfama"]}
    if stage in {"reads", "booking", "no_booking"}:
        state["budget"] = {**calls["currency_convert"], "converted_amount": 27272.73}
    if stage == "booking":
        state["booking_request"] = {**calls["booking_confirm"], "status": "pending_human_approval"}
        state["booking"] = {"status": "denied"}
    if stage == "no_booking":
        plan["needs_booking"] = False
    assert _guard_route(proposal, state) == expected


@pytest.mark.parametrize("negative", ["не забронюй", "не бронювати", "без броні", "don't book", "without a booking"])
def test_fallback_explicit_checkout_and_booking_negations(negative):
    plan = _heuristic_plan(f"Париж 2027-07-01, виїзд 2027-07-06, {negative}.")
    assert plan.date == "2027-07-01"
    assert plan.hotel_dates == "2027-07-01/2027-07-06"
    assert plan.needs_booking is False


def test_fallback_checkout_before_arrival_in_sentence():
    plan = _heuristic_plan("Лісабон. Виїзд 2027-07-06, заїзд 2027-07-01. Забронюй готель за 250 GBP.")
    assert plan.hotel_dates == "2027-07-01/2027-07-06"
    assert plan.hotel_currency == "GBP"
    assert plan.hotel_cost == 250
