"""Пауза на схвалення і демонстраційний виклик повернення через MCP."""

import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys
from typing import Any, Awaitable, Callable, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from guardrails import input_guardrail, output_guardrail
from mcp_server import get_order_status_payload
from tool_guardrail_extension import ToolGuardrail

LOGGER = logging.getLogger(__name__)

RefundExecutor = Callable[[dict[str, str]], Awaitable[dict[str, Any]]]


class HitlState(TypedDict, total=False):
    request_id: str
    order_id: str
    reason: str
    status: str
    answer: str


async def call_refund_mcp(args: dict[str, str]) -> dict[str, Any]:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
    )
    async with asyncio.timeout(15):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("process_refund", args)
    if result.isError:
        raise RuntimeError("Інструмент MCP повернув помилку виконання (isError=True).")
    if len(result.content) != 1 or not isinstance(result.content[0], TextContent):
        raise RuntimeError("Відповідь MCP не відповідає контракту прикладу.")
    payload = json.loads(result.content[0].text)
    if not isinstance(payload, dict):
        raise ValueError("Очікувався JSON-об'єкт.")
    return payload


def build_graph(execute: RefundExecutor = call_refund_mcp):
    async def billing(state: HitlState) -> dict[str, str]:
        allowed, reason = input_guardrail(state["reason"])
        if not allowed:
            return {"status": "blocked", "answer": reason}

        args = {"order_id": state["order_id"], "reason": reason.strip()}
        order = get_order_status_payload(args["order_id"])
        if order.get("status") != "delivered":
            return {"status": "blocked", "answer": "Потрібне наявне доставлене замовлення."}
        if not 5 <= len(args["reason"]) <= 300 or not args["reason"].isprintable():
            return {"status": "blocked", "answer": "Потрібна коректна причина повернення."}

        decision = interrupt({
            "request_id": state["request_id"],
            "action": "process_refund",
            "order_id": args["order_id"],
            "reason": output_guardrail(args["reason"]),
            "amount": order["total"],
            "currency": order["currency"],
        })
        if (
            not isinstance(decision, dict)
            or decision.get("request_id") != state["request_id"]
            or decision.get("approved") is not True
        ):
            return {"status": "denied", "answer": "Повернення не схвалено."}

        permitted, message = ToolGuardrail().authorize("billing", "process_refund", args)
        if not permitted:
            return {"status": "blocked", "answer": message}
        try:
            result = await execute(args)
        except Exception as error:
            LOGGER.warning("refund_mcp_failed type=%s", type(error).__name__)
            return {"status": "failed", "answer": "Не вдалося отримати результат від MCP."}
        if result.get("status") != "simulated" or result.get("order_id") != args["order_id"]:
            return {"status": "failed", "answer": "Сервер не підтвердив демонстраційний розрахунок."}
        return {
            "status": "simulated",
            "answer": output_guardrail(f"Схвалено імітацію повернення для {args['order_id']}."),
        }

    graph = StateGraph(HitlState)
    graph.add_node("billing", billing)
    graph.add_edge(START, "billing")
    graph.add_edge("billing", END)
    return graph.compile(checkpointer=InMemorySaver())


async def main(order_id: str, reason: str) -> None:
    app = build_graph()
    request_id = str(uuid4())
    config = {"configurable": {"thread_id": request_id}}
    first = await app.ainvoke({"request_id": request_id, "order_id": order_id, "reason": reason}, config)
    pending = first.get("__interrupt__", ())
    if not pending:
        print(first["answer"])
        return

    print(json.dumps(pending[0].value, ensure_ascii=False))
    try:
        decision = await asyncio.to_thread(input, "Схвалити демонстраційний розрахунок? [так/ні] ")
    except EOFError:
        decision = "ні"
    result = await app.ainvoke(
        Command(resume={"request_id": request_id, "approved": decision.strip().casefold() == "так"}),
        config,
    )
    print(result["answer"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--order-id", default="ORD-001")
    parser.add_argument("--reason", default="Дефект товару")
    options = parser.parse_args()
    asyncio.run(main(options.order_id, options.reason))
