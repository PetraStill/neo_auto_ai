"""Контрольовані відповіді моделі з реальним FastMCP через stdio."""

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage

from task_002_travel_mas.demo_case import DEMO_QUERY
from task_002_travel_mas.mas_langgraph import RouteDecision, TravelPlan, build_graph
from task_002_travel_mas.mcp_tools import GuardedMcpCaller
from task_002_travel_mas.travel_plan import _heuristic_plan, expected_calls

RESEARCH = ("weather_lookup", "attraction_search")
BUDGET = ("currency_convert",)


class ScriptedModel:
    def __init__(self, research, budget, routes):
        self.plan = _heuristic_plan(DEMO_QUERY)
        self.args = expected_calls(self.plan.model_dump())
        self.replies = {"weather_lookup": iter(research), "currency_convert": iter(budget)}
        self.routes = iter(routes)
        self.route_calls = []
        self.iterations = {"weather_lookup": 0, "currency_convert": 0}

    def with_structured_output(self, schema):
        def invoke(messages, config):
            if schema is TravelPlan:
                return self.plan
            assert schema is RouteDecision
            route = next(self.routes)
            self.route_calls.append(route)
            return RouteDecision(route=route)
        return SimpleNamespace(invoke=invoke)

    def bind_tools(self, schemas, *, tool_choice):
        assert tool_choice == "required"
        role = schemas[0]["function"]["name"]

        async def ainvoke(messages, config):
            self.iterations[role] += 1
            reply = next(self.replies[role])
            return AIMessage(content="Готово", tool_calls=[
                {"name": name, "args": self.args[name], "id": str(uuid4())} for name in reply
            ])

        return SimpleNamespace(ainvoke=ainvoke)


class ObservedCaller(GuardedMcpCaller):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def call(self, role, name, args):
        self.calls.append(name)
        return await super().call(role, name, args)


@pytest.mark.parametrize(("research", "budget", "routes", "calls", "steps", "error", "iterations"), [
    ([RESEARCH], [BUDGET], ["finish", "research", "budget"], [*RESEARCH, *BUDGET],
     ["research_done", "budget_done"], None, (1, 1)),
    ([(RESEARCH[0],), ()], [], ["finish"], [RESEARCH[0]], [],
     "без усіх", (2, 0)),
    ([()], [], ["research"], [], [], "без усіх", (1, 0)),
    ([(RESEARCH[0],)] * 6, [], ["research"], [RESEARCH[0]], [], "Вичерпано ліміт", (6, 0)),
    ([RESEARCH], [()], ["research", "finish"], list(RESEARCH), ["research_done"], "без усіх", (1, 1)),
    ([RESEARCH], [BUDGET], ["booking", "booking", "booking"], [*RESEARCH, *BUDGET],
     ["research_done", "budget_done"], None, (1, 1)),
    ([(RESEARCH[0],)] * 5 + [(RESEARCH[1],)], [BUDGET], ["research", "budget", "finish"],
     [*RESEARCH, *BUDGET], ["research_done", "budget_done"], None, (6, 1)),
], ids=["success-and-redirects", "partial", "no-tools", "limit", "budget-no-tools",
        "unrequested-booking", "success-on-last-iteration"])
def test_model_cycle(research, budget, routes, calls, steps, error, iterations):
    caller = ObservedCaller()
    model = ScriptedModel(research, budget, routes)
    app = build_graph(caller=caller, llm=model)
    result = asyncio.run(app.ainvoke(
        {"user_query": DEMO_QUERY, "steps": [], "request_id": "test"},
        {"configurable": {"thread_id": "test"}},
    ))
    assert caller.calls == calls
    assert model.route_calls == routes
    assert tuple(model.iterations.values()) == iterations
    assert result["steps"] == steps
    assert result.get("done_research", False) == ("research_done" in steps)
    assert result.get("done_budget", False) == ("budget_done" in steps)
    if error:
        assert error in result["failure"]
        assert "підготовлено" not in result["final_answer"]
    else:
        assert "failure" not in result
        assert "27272.73 UAH" in result["final_answer"]
