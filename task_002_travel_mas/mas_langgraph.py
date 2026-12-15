"""MAS у LangGraph: LLM-маршрутизація + MCP tools + HITL."""

from __future__ import annotations

import asyncio
import logging
import json
import os
from typing import Literal, TypedDict
from uuid import uuid4

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.runnables import RunnableConfig
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel

from .booking_store import confirm_booking
from .guardrails import input_guardrail, output_guardrail
from .mcp_tools import GuardedMcpCaller
from .settings import load_settings, require_env
from .travel_plan import CITY_ALIASES, TravelPlan, _heuristic_plan, booking_is_negated, expected_calls, result_matches, summarize

Route = Literal["research", "budget", "booking", "finish"]

# Sentinel distinguishing explicit llm=None from "not provided"
_UNSET = object()
LOGGER = logging.getLogger(__name__)


class RouteDecision(BaseModel):
    route: Route


class TravelState(TypedDict, total=False):
    request_id: str
    user_query: str
    plan: dict
    steps: list[str]
    weather: dict
    attractions: dict
    budget: dict
    booking_request: dict
    booking: dict
    done_research: bool
    done_budget: bool
    done_booking: bool
    final_answer: str
    blocked: bool
    failure: str


def _allowed_routes(state: TravelState) -> list[Route]:
    plan = state.get("plan")
    if not plan:
        return ["research"]
    calls = expected_calls(plan)
    routed_results = {
        "weather_lookup": state.get("weather"), "attraction_search": state.get("attractions"),
        "currency_convert": state.get("budget"),
    }
    valid = {
        name: result_matches(name, calls[name], payload)
        for name, payload in routed_results.items()
    }
    routes: list[Route] = []
    if not (valid["weather_lookup"] and valid["attraction_search"]):
        routes.append("research")
    if not valid["currency_convert"]:
        routes.append("budget")
    if routes:
        return routes
    if plan["needs_booking"] and not (
        result_matches("booking_confirm", calls["booking_confirm"], state.get("booking_request"))
        and state.get("booking", {}).get("status") in {"confirmed", "denied"}
    ):
        return ["booking"]
    return ["finish"]


def fixture_route(query: str, state: TravelState) -> Route:
    return _allowed_routes({"plan": _heuristic_plan(query).model_dump(), **state})[0]


def _build_llm() -> BaseChatModel | None:
    load_settings()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    return ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-5.2"), api_key=api_key, timeout=30, max_retries=0)


def _extract_plan(query: str, llm: BaseChatModel | None, config: RunnableConfig) -> TravelPlan:
    if llm is None:
        return _heuristic_plan(query)
    structured = llm.with_structured_output(TravelPlan)
    plan = structured.invoke(
        [
            SystemMessage(
                content=(
                    "Витягни з запиту параметри планування подорожі. "
                    "Місто подай малою латиницею, наприклад lisbon. "
                    "Поле date — дата прибуття, hotel_dates — дати прибуття й виїзду через /. "
                    "Ціна та валюта готелю відокремлені від бюджету та конвертації. "
                    "Бронювання потрібне лише за явного запиту."
                )
            ),
            HumanMessage(content=query),
        ], config=config,
    )

    city = plan.city.strip().casefold()
    plan.city = CITY_ALIASES.get(city, city)
    if booking_is_negated(query):
        plan.needs_booking = False
    return plan


def _guard_route(route: Route, state: TravelState) -> Route:
    allowed = _allowed_routes(state)
    return route if route in allowed else allowed[0]


def _route_with_llm(state: TravelState, llm: BaseChatModel | None, config: RunnableConfig) -> Route:
    if llm is None:
        return _allowed_routes(state)[0]
    structured = llm.with_structured_output(RouteDecision)
    status = {
        "done_research": state.get("done_research", False),
        "done_budget": state.get("done_budget", False),
        "done_booking": state.get("done_booking", False),
        "needs_booking": state.get("plan", {}).get("needs_booking", False),
    }
    decision = structured.invoke(
        [
            SystemMessage(
                content=(
                    "Ти supervisor MAS. Обери наступний крок: research, budget, booking або finish. "
                    "finish дозволено лише коли обов'язкові кроки вже виконані."
                )
            ),
            HumanMessage(content=json.dumps(status, ensure_ascii=False)),
        ], config=config,
    )
    # Code-side guard: LLM suggestion must pass state constraints
    return _guard_route(decision.route, state)


def build_graph(caller: GuardedMcpCaller | None = None, llm=_UNSET):
    caller = caller or GuardedMcpCaller()
    # _UNSET → load from env; None → no LLM (heuristic mode, e.g. in tests)
    llm = _build_llm() if llm is _UNSET else llm

    def precheck(state: TravelState, config: RunnableConfig) -> dict:
        allowed, message = input_guardrail(state["user_query"])
        if not allowed:
            return {"blocked": True, "final_answer": message}
        try:
            plan = _extract_plan(state["user_query"], llm, config)
        except ValueError:
            return {"failure": "Некоректні параметри подорожі."}
        return {"blocked": False, "plan": plan.model_dump()}

    async def supervisor(state: TravelState, config: RunnableConfig) -> Command[Literal["research", "budget", "booking", "finish", "stop"]]:
        if state.get("blocked") or state.get("failure"):
            return Command(goto="stop")
        route = _route_with_llm(state, llm, config)
        return Command(goto=route)

    # ── Tool schemas used by LLM-driven agent loops ──────────────────────────
    _RESEARCH_TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "weather_lookup",
                "description": "Дізнатись погоду в місті на певну дату.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "Назва міста англійською"},
                        "date": {"type": "string", "description": "Дата YYYY-MM-DD"},
                    },
                    "required": ["city", "date"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "attraction_search",
                "description": "Знайти визначні місця або їжу в місті.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                        "category": {"type": "string", "enum": ["history", "food"]},
                    },
                    "required": ["city", "category"],
                },
            },
        },
    ]

    _BUDGET_TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "currency_convert",
                "description": "Конвертувати суму між валютами.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "amount": {"type": "number"},
                        "from_currency": {"type": "string", "enum": ["EUR", "USD", "GBP", "UAH"]},
                        "to_currency": {"type": "string", "enum": ["EUR", "USD", "GBP", "UAH"]},
                    },
                    "required": ["amount", "from_currency", "to_currency"],
                },
            },
        }
    ]

    async def collect(state, role, schemas, max_iterations, config):
        """Облік ведемо за результатами MCP, отриманими для параметрів цього запиту."""
        calls = expected_calls(state["plan"])
        required = {schema["function"]["name"]: calls[schema["function"]["name"]] for schema in schemas}
        results = {}

        async def execute(name, args):
            if name in results or name not in required or args != required[name]:
                LOGGER.debug("MCP call skipped: name=%s needed=%s matches=%s",
                             name if name in required else "unknown", name not in results, args == required.get(name))
                return {"error": "Використай потрібний інструмент з параметрами плану."}
            try:
                payload = await caller.call(role, name, args)
            except (PermissionError, RuntimeError, TimeoutError, ExceptionGroup):
                return {"error": "MCP не виконав запит."}
            if result_matches(name, required[name], payload):
                results[name] = payload
                return payload
            return {"error": "MCP не повернув потрібного результату."}

        if llm is None:
            for name, args in required.items():
                await execute(name, args)
            return results, "MCP не повернув усі потрібні результати."

        agent_llm = llm.bind_tools(schemas, tool_choice="required")
        messages = [
            SystemMessage(content="Виклич кожний потрібний MCP-інструмент з наведеними параметрами."),
            HumanMessage(content=json.dumps(required, ensure_ascii=False)),
        ]
        for _ in range(max_iterations):
            response = await agent_llm.ainvoke(messages, config=config)
            messages.append(response)
            LOGGER.debug("model tool calls=%s", [c["name"] for c in response.tool_calls])
            if not response.tool_calls:
                return results, "Модель завершила крок без усіх потрібних результатів MCP."
            for call in response.tool_calls:
                payload = await execute(call["name"], call["args"])
                messages.append(ToolMessage(
                    content=json.dumps(payload, ensure_ascii=False), tool_call_id=call["id"],
                ))
            if results.keys() == required.keys():
                return results, ""
        return results, "Вичерпано ліміт модельного циклу без усіх потрібних результатів MCP."

    async def research_agent(state: TravelState, config: RunnableConfig) -> dict:
        results, reason = await collect(state, "research_agent", _RESEARCH_TOOLS, 6, config)
        done = {"weather_lookup", "attraction_search"} <= results.keys()
        return {
            "weather": results.get("weather_lookup", {}),
            "attractions": results.get("attraction_search", {}),
            "done_research": done,
            **({"steps": [*state.get("steps", []), "research_done"]} if done else {"failure": reason}),
        }

    async def budget_agent(state: TravelState, config: RunnableConfig) -> dict:
        results, reason = await collect(state, "budget_agent", _BUDGET_TOOLS, 4, config)
        done = "currency_convert" in results
        return {
            "budget": results.get("currency_convert", {}),
            "done_budget": done,
            **({"steps": [*state.get("steps", []), "budget_done"]} if done else {"failure": reason}),
        }

    async def booking_agent(state: TravelState) -> dict:
        args = expected_calls(state["plan"])["booking_confirm"]
        if "booking_request" not in state:
            try:
                request = await caller.call("booking_agent", "booking_confirm", args)
            except (PermissionError, RuntimeError, TimeoutError, ExceptionGroup):
                return {"failure": "MCP не підготував заявку на бронювання."}
            if not result_matches("booking_confirm", args, request):
                return {"failure": "MCP повернув некоректну заявку на бронювання."}
            return {"booking_request": request}
        return {}

    def approve_booking(state: TravelState) -> dict:
        request = state["booking_request"]
        decision = interrupt({
            "request_id": state["request_id"], "action": "booking_confirm", **request,
        })
        if (
            not isinstance(decision, dict)
            or decision.get("request_id") != state["request_id"]
            or decision.get("approved") is not True
        ):
            steps = list(state.get("steps", []))
            steps.append("booking_rejected")
            return {"booking": {"status": "denied"}, "done_booking": True, "steps": steps}
        booking = confirm_booking(**{key: request[key] for key in ("hotel", "dates", "total_cost", "currency")})
        steps = list(state.get("steps", []))
        steps.append("booking_confirmed")
        return {"booking": booking, "done_booking": True, "steps": steps}

    def stop(state: TravelState) -> dict:
        return {"final_answer": output_guardrail(state.get("failure") or state["final_answer"])}

    def finish(state: TravelState) -> dict:
        if _allowed_routes(state) != ["finish"]:
            return {"failure": "Обов'язкові кроки не виконані.", "final_answer": "План не завершено."}
        results = {
            "weather_lookup": state["weather"], "attraction_search": state["attractions"],
            "currency_convert": state["budget"],
        }
        return {"final_answer": output_guardrail(summarize(results, state.get("booking")))}

    graph = StateGraph(TravelState)
    graph.add_node("precheck", precheck)
    graph.add_node("supervisor", supervisor)
    graph.add_node("research", research_agent)
    graph.add_node("budget", budget_agent)
    graph.add_node("booking", booking_agent)
    graph.add_node("finish", finish)
    graph.add_node("approve_booking", approve_booking)
    graph.add_node("stop", stop)
    graph.add_edge(START, "precheck")
    graph.add_edge("precheck", "supervisor")
    graph.add_edge("research", "supervisor")
    graph.add_edge("budget", "supervisor")
    graph.add_conditional_edges("booking", lambda s: "stop" if s.get("failure") else "approve_booking",
                                {"stop": "stop", "approve_booking": "approve_booking"})
    graph.add_edge("approve_booking", "supervisor")
    graph.add_edge("stop", END)
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=InMemorySaver())


async def run_demo(query: str, *, approve=None, llm=_UNSET) -> dict:
    if llm is _UNSET:
        require_env("OPENAI_API_KEY")
    app = build_graph(llm=llm)
    request_id = str(uuid4())
    usage = UsageMetadataCallbackHandler()
    config = {"configurable": {"thread_id": request_id}, "callbacks": [usage]}
    state = await app.ainvoke({"request_id": request_id, "user_query": query, "steps": []}, config)
    pending = state.get("__interrupt__", ())
    if pending:
        if approve is None:
            return {"status": "pending_human_approval", "request": pending[0].value, "steps": state["steps"]}
        approved = approve(pending[0].value)
        state = await app.ainvoke(
            Command(resume={"request_id": request_id, "approved": approved}), config,
        )
    status = "blocked" if state.get("blocked") else "incomplete" if state.get("failure") else "ok"
    return {
        "status": status, "answer": state["final_answer"], "steps": state.get("steps", []),
        "booking": state.get("booking", {}).get("status"),
        "completed_tools": sorted(name for name, field in (
            ("weather_lookup", "weather"), ("attraction_search", "attractions"),
            ("currency_convert", "budget"), ("booking_confirm", "booking"),
        ) if state.get(field)),
        "tokens": sum(item["total_tokens"] for item in usage.usage_metadata.values()) or None,
    }


if __name__ == "__main__":
    from .demo_case import ask_human, model_cli, query_from_cli
    model_cli(lambda: asyncio.run(run_demo(query_from_cli(), approve=ask_human)))
