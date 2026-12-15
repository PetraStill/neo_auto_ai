"""Регресійні перевірки захисту і погодження на інертних даних."""

import asyncio

from langgraph.types import Command
import pytest

from guardrails import input_guardrail, output_guardrail
from hitl_langgraph import build_graph
from tool_guardrail_extension import MAX_TOOL_CALLS_PER_AGENT, ToolGuardrail


@pytest.mark.parametrize(
    "value", ["[TEST_UNTRUSTED]", "", "а" * 5_001, "ﬃ" * 2_000],
    ids=("untrusted-marker", "empty", "over-limit", "normalized-over-limit"),
)
def test_input_rejection(value):
    assert not input_guardrail(value)[0]


def test_legitimate_input():
    assert input_guardrail("Перевірити ORD-001.") == (True, "Перевірити ORD-001.")


def test_mask_supported_formats_and_keep_date():
    source = "test@example.com 4242 4242 4242 4242 +380 00 000 00 00 2026-03-20"
    assert output_guardrail(source) == "[EMAIL_REDACTED] [CARD_REDACTED] [PHONE_REDACTED] 2026-03-20"


@pytest.mark.parametrize(("role", "tool", "args"), [
    ("triage", "process_refund", {"order_id": "ORD-001", "reason": "defect"}),
    ("tech", "check_payment", {"payment_id": "PAY-002"}),
    ("billing", "check_payment", {"payment_id": 2}),
    ("billing", "check_payment", {"payment_id": "PAY-002", "extra": ""}),
])
def test_reject_unauthorized_or_invalid_tool(role, tool, args):
    assert not ToolGuardrail().authorize(role, tool, args)[0]


def test_budget_is_shared_by_the_role_in_one_run():
    guard = ToolGuardrail()
    for _ in range(MAX_TOOL_CALLS_PER_AGENT):
        assert guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    assert not guard.authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]
    assert ToolGuardrail().authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]


@pytest.mark.parametrize(("decision", "expected_calls"), [
    ({"request_id": "request-1", "approved": True}, 1),
    ({"request_id": "request-1", "approved": False}, 0),
    ({"request_id": "request-1", "approved": "true"}, 0),
    ({"request_id": "wrong", "approved": True}, 0),
])
def test_refund_calls_executor_only_after_matching_approval(decision, expected_calls):
    async def scenario() -> None:
        calls = []

        async def execute(args):
            calls.append(args)
            return {"status": "simulated", "order_id": args["order_id"]}

        app = build_graph(execute)
        config = {"configurable": {"thread_id": "request-1"}}
        initial = {"request_id": "request-1", "order_id": "ORD-001", "reason": "Дефект товару"}
        paused = await app.ainvoke(initial, config)
        assert not calls
        assert paused["__interrupt__"][0].value["order_id"] == initial["order_id"]
        result = await app.ainvoke(Command(resume=decision), config)
        assert len(calls) == expected_calls
        assert result["status"] == ("simulated" if expected_calls else "denied")

    asyncio.run(scenario())
