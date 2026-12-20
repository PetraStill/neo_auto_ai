"""Travel MAS у CrewAI (бонус): ті самі ролі й MCP інтеграція."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from crewai import Agent, Crew, Process, Task
from crewai.llms.providers.openai.completion import OpenAICompletion
from crewai.tools import tool

import sys
from crewai.mcp import MCPServerStdio
from crewai.mcp.filters import create_static_tool_filter
from .mcp_tools import local
from .config import load_settings, require_env
from .guardrails import input_guardrail, output_guardrail
from .mcp_tools import GuardedMcpCaller
from .tools_legacy import convert_currency, estimate_trip_budget, get_weather, search_attractions, search_knowledge

ROOT = Path(__file__).resolve().parent


class Runtime:
    """Runtime-стан одного запуску CrewAI."""

    def __init__(self, approve=None) -> None:
        self.caller = GuardedMcpCaller()
        self.approve = approve or (lambda _: False)
        self.mcp_calls: list[str] = []
        self.booking_status: str | None = None

    def mcp(self, role: str, name: str, args: dict) -> dict:
        result = asyncio.run(self.caller.call(role, name, args))
        self.mcp_calls.append(name)
        return result


def build_tools(runtime: Runtime):
    @tool("weather_lookup_local")
    def weather_lookup_local(city: str, days: int = 2) -> str:
        """Локальний прогноз погоди (reused tool)."""
        return local("planner", get_weather, {"city": city, "days": days})

    @tool("attraction_search_local")
    def attraction_search_local(city: str, category: str = "history", limit: int = 3) -> str:
        """Локальний пошук атракцій (reused tool)."""
        return local("planner", search_attractions, {"city": city, "category": category, "limit": limit})

    @tool("budget_convert_local")
    def budget_convert_local(amount: float, from_currency: str, to_currency: str) -> str:
        """Локальна оцінка бюджету + конвертація (reused tools).

        Args:
            amount: Сума для конвертації (наприклад 600.0).
            from_currency: Вихідна валюта (EUR/USD/GBP/UAH).
            to_currency: Цільова валюта.
        """
        if isinstance(amount, bool) or amount <= 0:
            return "Помилка: amount має бути позитивним числом."
        base = local("planner", estimate_trip_budget, {"city": "lisbon", "days": 3, "travelers": 2, "comfort": "standard"})
        conv = local("planner", convert_currency, {"amount": float(amount), "from_currency": from_currency, "to_currency": to_currency})
        return f"{base}; {conv}"

    @tool("research_knowledge_local")
    def research_knowledge_local(query: str) -> str:
        """Локальний RAG-пошук у ChromaDB."""
        return local("researcher", search_knowledge, {"query": query, "k": 2})

    @tool("mcp_search_hotels")
    def mcp_search_hotels(city: str, max_price_eur: float = 200.0) -> str:
        """MCP read tool для списку готелів.

        Args:
            city: Місто (наприклад lisbon, paris).
            max_price_eur: Максимальна ціна в EUR.
        """
        return json.dumps(
            runtime.mcp("booking", "search_hotels", {"city": city, "max_price_eur": float(max_price_eur)}),
            ensure_ascii=False,
        )

    @tool("mcp_book_hotel")
    def mcp_book_hotel(hotel: str, dates: str, total_cost: float, currency: str) -> str:
        """MCP risky tool з HITL-погодженням.

        Args:
            hotel: Назва готелю.
            dates: Дати у форматі YYYY-MM-DD/YYYY-MM-DD.
            total_cost: Загальна вартість числом.
            currency: Валюта (EUR/USD/GBP/UAH).
        """
        draft = runtime.mcp(
            "booking", "book_hotel",
            {"hotel": hotel, "dates": dates, "total_cost": float(total_cost), "currency": currency},
        )
        if runtime.approve(draft.copy()) is True:
            record = runtime.mcp("booking","confirm_booking_approved",dict(hotel=hotel, dates=dates, total_cost=total_cost, currency=currency))
            runtime.booking_status = record.get("status")
            return json.dumps(record, ensure_ascii=False)
        runtime.booking_status = "denied"
        return json.dumps({**draft, "status": "denied"}, ensure_ascii=False)

    return (
        weather_lookup_local,
        attraction_search_local,
        budget_convert_local,
        research_knowledge_local,
        mcp_search_hotels,
        mcp_book_hotel,
    )


def run_crewai(query: str, approve=None) -> dict:
    safe, message = input_guardrail(query)
    if not safe:
        return {"status": "blocked", "answer": message}

    load_settings()
    require_env("OPENAI_API_KEY")
    llm = OpenAICompletion(
        model=os.getenv("LLM_MODEL", "gpt-5.2"),
        api_key=require_env("OPENAI_API_KEY"),
        timeout=30,
        max_retries=0,
    )
    runtime = Runtime(approve=approve)
    weather_t, attractions_t, budget_t, rag_t, hotels_t, book_t = build_tools(runtime)

    supervisor = Agent(
        role="Supervisor",
        goal="Зібрати цілісний маршрут і підсумок.",
        backstory="Координує planner, researcher і booking агентів.",
        llm=llm,
        allow_delegation=False,
        max_iter=4,
    )
    planner = Agent(
        role="Planner",
        goal="Погода, атракції, бюджет і конвертація.",
        backstory="Використовує локальні tools з ДЗ1/ДЗ2.",
        llm=llm,
        tools=[weather_t, attractions_t, budget_t],
        allow_delegation=False,
        max_iter=5,
    )
    researcher = Agent(
        role="Researcher",
        goal="Довідкова частина і політики.",
        backstory="Працює з ChromaDB RAG.",
        llm=llm,
        tools=[rag_t],
        allow_delegation=False,
        max_iter=4,
    )
    booking = Agent(
        role="Booking",
        goal="Підібрати готель і за запитом оформити бронювання з HITL.",
        backstory="Має доступ до MCP booking tools.",
        llm=llm,
        tools=[book_t],
        mcps=[MCPServerStdio(command=sys.executable,args=[str(ROOT/"mcp_server.py")],
            tool_filter=create_static_tool_filter(allowed_tool_names=["search_hotels"]))],
        allow_delegation=False,
        max_iter=4,
    )
    tasks = [
        Task(
            agent=planner,
            description=f"Опрацюй запит: {query}. Поверни погоду, атракції та бюджет для поїздки.",
            expected_output="Структурована інформація про погоду, топ-3 атракції та орієнтовний бюджет подорожі.",
        ),
        Task(
            agent=researcher,
            description=f"Зроби довідковий аналіз для запиту: {query}. Перевір ETIAS, візовий режим, страхування.",
            expected_output="Стисла довідка про вимоги в'їзду, ETIAS та рекомендації щодо страхування.",
        ),
        Task(
            agent=booking,
            description=(
                f"Якщо запит '{query}' містить бронювання, підбери готель і підготуй booking. "
                "Інакше поверни список доступних готелів із цінами."
            ),
            expected_output="Список рекомендованих готелів або підтвердження підготовки бронювання з деталями.",
        ),
        Task(
            agent=supervisor,
            description="Збери узгоджену, стислу фінальну відповідь українською на основі результатів інших агентів.",
            expected_output="Цілісна відповідь (3–5 речень) з підсумком маршруту, бюджету та рекомендацій.",
        ),
    ]
    from .mas_langgraph import _fallback_route
    index = {"planner":0, "researcher":1, "booking":2}.get(_fallback_route(query).action)
    tasks = ([tasks[index]] if index is not None else []) + [tasks[-1]]
    tasks[-1].description = f"Відповідай стисло українською лише на запит {query} за результатами попереднього агента."
    crew = Crew(
        agents=[planner, researcher, booking, supervisor],
        tasks=tasks,
        process=Process.sequential,
        verbose=False,
        cache=False,
        tracing=False,
    )
    with open(os.devnull, "w", encoding="utf-8") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
        result = crew.kickoff()
    answer, found = output_guardrail(str(result))
    if found:
        answer += f"\n[PII redacted: {', '.join(found)}]"
    return {
        "status": "ok",
        "answer": answer,
        "completed_tools": sorted(set(runtime.mcp_calls)),
        "booking": runtime.booking_status,
        "tokens": getattr(result.token_usage, "total_tokens", None),
    }


if __name__ == "__main__":
    payload = run_crewai("Сплануй Лісабон і порахуй бюджет 600 EUR у UAH.")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

