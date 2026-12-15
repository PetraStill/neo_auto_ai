"""Travel Planner у CrewAI з перевіркою фактично виконаних MCP-викликів."""


import asyncio
from contextlib import redirect_stdout, redirect_stderr
import json
import os

from crewai import Agent, Crew, Process, Task
from crewai.llms.providers.openai.completion import OpenAICompletion
from crewai.tools import tool
from langsmith import trace
from langsmith.wrappers import wrap_openai
from pydantic import StrictFloat

from .booking_store import confirm_booking
from .demo_case import DEMO_QUERY, ask_human, model_cli, query_from_cli
from .guardrails import input_guardrail, output_guardrail
from .mcp_tools import GuardedMcpCaller
from .settings import load_settings, require_env
from .travel_plan import _heuristic_plan, expected_calls, result_matches, summarize

READ_TOOLS = {"weather_lookup", "attraction_search", "currency_convert"}


class TracedAgent(Agent):
    def execute_task(self, task, context=None, tools=None):
        with trace(self.role, run_type="chain"):
            return super().execute_task(task, context, tools)


class TracedOpenAI(OpenAICompletion):
    def _build_sync_client(self):
        return wrap_openai(super()._build_sync_client())


class CrewRuntime:
    """Результати та ліміти інструментів належать одному запуску."""

    def __init__(self, query: str, approve=ask_human) -> None:
        self.caller = GuardedMcpCaller()
        self.required = expected_calls(_heuristic_plan(query).model_dump())
        self.results = {}
        self.approve = approve
        self.booking = None

    def execute(self, role: str, name: str, args: dict) -> dict:
        if name not in self.required or args != self.required[name]:
            return {"error": "Використай параметри затвердженого плану."}
        if name == "booking_confirm" and not READ_TOOLS <= self.results.keys():
            return {"error": "Потрібні результати дослідження й бюджету перед бронюванням."}
        if name in self.results:
            return self.booking if name == "booking_confirm" else self.results[name]
        try:
            payload = asyncio.run(self.caller.call(role, name, args))
        except (RuntimeError, PermissionError, TimeoutError, ExceptionGroup):
            return {"error": "MCP не виконав запит."}
        if not result_matches(name, args, payload):
            return {"error": "MCP не повернув потрібного результату."}
        if name == "booking_confirm":
            self.booking = (
                confirm_booking(**{key: payload[key] for key in args})
                if self.approve(payload.copy()) is True else {**payload, "status": "denied"}
            )
        self.results[name] = payload
        return self.booking if name == "booking_confirm" else payload


def build_tools(runtime: CrewRuntime):
    @tool("weather_lookup")
    def weather_lookup_tool(city: str, date: str) -> str:
        """Отримати погодні умови для міста і дати."""
        return json.dumps(runtime.execute("research_agent", "weather_lookup", {"city": city, "date": date}),
                          ensure_ascii=False)

    @tool("attraction_search")
    def attraction_search_tool(city: str, category: str) -> str:
        """Отримати атракції для міста."""
        return json.dumps(runtime.execute("research_agent", "attraction_search", {"city": city, "category": category}),
                          ensure_ascii=False)

    @tool("currency_convert")
    def currency_convert_tool(amount: StrictFloat, from_currency: str, to_currency: str) -> str:
        """Конвертувати бюджет в іншу валюту."""
        return json.dumps(runtime.execute("budget_agent", "currency_convert", {
            "amount": amount, "from_currency": from_currency, "to_currency": to_currency,
        }), ensure_ascii=False)

    @tool("booking_confirm")
    def booking_confirm_tool(hotel: str, dates: str, total_cost: StrictFloat, currency: str) -> str:
        """Підготувати заявку MCP та запитати погодження людини."""
        return json.dumps(runtime.execute("booking_agent", "booking_confirm", {
            "hotel": hotel, "dates": dates, "total_cost": total_cost, "currency": currency,
        }), ensure_ascii=False)

    return weather_lookup_tool, attraction_search_tool, currency_convert_tool, booking_confirm_tool


def build_crew(runtime: CrewRuntime | None = None, *, model=None) -> Crew:
    load_settings()
    runtime = runtime or CrewRuntime(DEMO_QUERY)
    if model is None:
        model = TracedOpenAI(
            model=os.getenv("LLM_MODEL", "gpt-5.2"), api_key=require_env("OPENAI_API_KEY"),
            timeout=30, max_retries=0,
        )
    weather, attractions, currency, booking = build_tools(runtime)
    supervisor = TracedAgent(
        role="Travel Supervisor", goal="Координувати фахівців та підсумувати план подорожі.",
        backstory="Керує процесом і дотримується принципу найменших повноважень.",
        llm=model, allow_delegation=False, max_iter=4,
    )
    researcher = TracedAgent(
        role="Research Agent", goal="Виконати погодний пошук і пошук атракцій.",
        backstory="Працює з довідковими інструментами для подорожей.",
        llm=model, tools=[weather, attractions], max_iter=6,
    )
    budgeter = TracedAgent(
        role="Budget Agent", goal="Виконати конвертацію бюджету через MCP.",
        backstory="Фінансовий помічник з доступом до валютного інструмента.",
        llm=model, tools=[currency], max_iter=4,
    )
    booker = TracedAgent(
        role="Booking Agent", goal="Передати заявку MCP на погодження людиною.",
        backstory="Оформлює бронювання після явного підтвердження людини.",
        llm=model, tools=[booking], max_iter=4,
    )
    def verify(tool_name):
        def guard(output):
            if tool_name in runtime.results:
                return True, output.raw
            return False, f"Спочатку виклич {tool_name} з точними аргументами завдання."
        return guard

    tasks = []
    for agent, action in (
        (researcher, weather), (researcher, attractions), (budgeter, currency), (booker, booking),
    ):
        if action.name not in runtime.required:
            continue
        tasks.append(Task(
            agent=agent, tools=[action],
            description=f"Виклич {action.name} і наведи результат MCP. Точні аргументи: {{{action.name}}}",
            expected_output="Фактичний результат MCP.",
            guardrail=verify(action.name), guardrail_max_retries=2,
        ))
    tasks.append(Task(
        agent=supervisor, context=tasks.copy(),
        description="Підсумуй маршрут українською, спираючись на фактичні результати фахівців.",
        expected_output="Короткий підсумок подорожі.",
    ))
    return Crew(
        agents=[researcher, budgeter, booker, supervisor], tasks=tasks,
        process=Process.sequential, verbose=False, cache=False, tracing=False,
    )


def run_crewai(query: str, *, approve=ask_human, model=None) -> dict:
    allowed, msg = input_guardrail(query)
    if not allowed:
        return {"status": "blocked", "answer": msg}
    runtime = CrewRuntime(query, approve)
    crew = build_crew(runtime, model=model)
    inputs = {name: json.dumps(args, ensure_ascii=False) for name, args in runtime.required.items()}
    with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
        try:
            crew.kickoff(inputs=inputs)
        except Exception as error:
            if not str(error).startswith("Task failed guardrail"):
                raise
    missing = sorted(runtime.required.keys() - runtime.results.keys())
    usage = crew.agents[0].llm.get_token_usage_summary()
    return {
        "status": "incomplete" if missing else "ok",
        "answer": "Бракує результатів MCP." if missing else output_guardrail(summarize(runtime.results, runtime.booking)),
        "missing_tools": missing,
        "completed_tools": sorted(runtime.results),
        "booking": runtime.booking.get("status") if runtime.booking else None,
        "tokens": getattr(usage, "total_tokens", None) or None,
    }


if __name__ == "__main__":
    model_cli(lambda: run_crewai(query_from_cli()))
