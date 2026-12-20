"""MAS у LangGraph: supervisor + planner/booking/researcher/general + MCP + HITL."""

from __future__ import annotations

import argparse
import time
from .mcp_tools import local
import asyncio
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Annotated, Any, Literal, TypedDict
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import BaseModel, Field

from .config import build_llm, load_settings
from .guardrails import RateLimiter, input_guardrail, output_guardrail, sanitize_tool_output
from .mcp_tools import GuardedMcpCaller, read_resource
from .tools_legacy import (
    StopController,
    convert_currency,
    estimate_trip_budget,
    get_weather,
    search_attractions,
    search_knowledge,
)
from .trajectory_logger import TrajectoryLogger

from datetime import datetime as _dt

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"
TRAJECTORY_FILE = ROOT / "trajectory.json"
DB_PATH = ROOT / "agent_state.db"
RISKY_TOOLS = {"book_hotel", "cancel_booking"}

rate_limiter = RateLimiter(max_calls=30, window_sec=60)
_UNSET = object()

# ─────────────────────────────────────────────────────────────────────────────
# Типи стану
# ─────────────────────────────────────────────────────────────────────────────


class MASState(TypedDict, total=False):
    messages: Annotated[list, list.__add__]
    current_agent: str
    plan: list[str]
    current_step: int
    results: list[str]
    step_count: int
    active_seconds: float
    trajectory: Annotated[list, list.__add__]
    completed: bool
    pending_approval: bool
    user_query: str
    final_answer: str
    failure: str
    session_id: str
    pending_tool_call: dict[str, Any]
    mcp_calls: list[str]
    pending_agents: list[str]  # Черга агентів для міжагентного передавання завдання


class RouteDecision(BaseModel):
    """Рішення супервізора про маршрутизацію."""

    action: Literal["planner", "booking", "researcher", "general"] = Field(
        description="Цільовий агент для наступного кроку."
    )
    reasoning: str = Field(description="Коротке пояснення вибору.")


# ─────────────────────────────────────────────────────────────────────────────
# Утилітарні функції
# ─────────────────────────────────────────────────────────────────────────────

_CITY_MAP: dict[str, str] = {
    "paris": "paris", "париж": "paris",
    "rome": "rome", "рим": "rome",
    "barcelona": "barcelona", "барселон": "barcelona",
    "lisbon": "lisbon", "лісабон": "lisbon",
    "kyiv": "kyiv", "київ": "kyiv",
    "lviv": "lviv", "львів": "lviv",
    "odesa": "odesa", "одеса": "odesa",
    "amsterdam": "amsterdam", "амстерд": "amsterdam",
    "berlin": "berlin", "берлін": "berlin",
    "vienna": "vienna", "відень": "vienna",
    "prague": "prague", "прага": "prague",
}


def _parse_travel_params(query: str) -> dict[str, Any]:
    """Витягти параметри подорожі (місто, дати, бюджет, валюта, booking_id) із запиту."""
    q_lower = query.lower()

    # Місто
    city = "lisbon"
    for key, val in _CITY_MAP.items():
        if key in q_lower:
            city = val
            break

    # Діапазон дат: YYYY-MM-DD/YYYY-MM-DD або через тире/em-dash
    date_range = re.search(
        r"(\d{4}-\d{2}-\d{2})\s*[/–—]\s*(\d{4}-\d{2}-\d{2})", query
    )
    dates = (
        f"{date_range.group(1)}/{date_range.group(2)}" if date_range else None
    )
    arrival = date_range.group(1) if date_range else None

    # Кількість днів
    days_m = re.search(r"(\d+)\s*дн|(\d+)\s*day", q_lower)
    days = int((days_m.group(1) or days_m.group(2))) if days_m else 3
    days = max(1, min(days, 30))

    # Сума + валюта (перший збіг)
    amt_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(EUR|USD|GBP|UAH)", query, re.IGNORECASE)
    amount = float(amt_m.group(1).replace(",", ".")) if amt_m else 600.0
    currency = amt_m.group(2).upper() if amt_m else "EUR"

    # Цільова валюта (другий збіг або дефолт)
    rest = query[amt_m.end() :] if amt_m else query
    to_m = re.search(r"\b(EUR|USD|GBP|UAH)\b", rest, re.IGNORECASE)
    to_currency = to_m.group(1).upper() if to_m else ("UAH" if currency != "UAH" else "EUR")

    # Booking ID
    bk_m = re.search(r"\bBK-\d{4,}\b", query, re.IGNORECASE)
    booking_id = bk_m.group(0).upper() if bk_m else None

    # Назва готелю з лапок
    hotel_m = re.search(r'"([^"]+)"', query)
    hotel: str | None = hotel_m.group(1).strip() if hotel_m else None

    return {
        "city": city,
        "dates": dates,
        "arrival": arrival,
        "days": days,
        "amount": amount,
        "currency": currency,
        "to_currency": to_currency,
        "booking_id": booking_id,
        "hotel": hotel,
    }


def _generate_plan(params: dict[str, Any], query: str) -> list[str]:
    """Сформувати послідовний план кроків за запитом."""
    q = query.lower()
    city = params["city"]
    steps: list[str] = []

    # Погода — майже завжди корисна для планування
    if any(w in q for w in ("погод", "weather", "прогноз", "температур", "сплануй", "план", "подорож")):
        steps.append(f"Отримати прогноз погоди для {city}.")

    # Атракції
    if any(w in q for w in ("атракц", "визначн", "місц", "sight", "attraction", "туристич", "дивитись", "що подивит", "сплануй")):
        steps.append(f"Знайти атракції для {city}.")

    # Бюджет
    if any(w in q for w in ("бюджет", "budget", "вартість", "cost", "порахуй", "оціни")):
        steps.append(f"Розрахувати бюджет для {city}.")

    # Конвертація валюти
    if any(w in q for w in ("конверт", "uah", "грив", "usd", "gbp", "в uah", "у uah", "convert")) or (
        params["currency"] != params["to_currency"]
    ):
        steps.append(
            f"Конвертувати {params['amount']} {params['currency']} у {params['to_currency']}."
        )

    # Дефолт (якщо нічого не підходить)
    if not steps:
        steps = [
            f"Отримати прогноз погоди для {city}.",
            f"Конвертувати {params['amount']} {params['currency']} у {params['to_currency']}.",
        ]

    return steps


def _execute_plan_step(step_text: str, params: dict[str, Any]) -> tuple[str, list[dict]]:
    """Виконати один крок плану та повернути результат + список tool_calls."""
    s = step_text.lower()
    tool_calls: list[dict] = []
    result = step_text  # дефолт

    if any(w in s for w in ("погод", "weather", "прогноз")):
        # WeatherInput.days max = 7; cap to avoid ValidationError
        weather_days = min(params["days"], 7)
        args = {"city": params["city"], "days": weather_days}
        result = local("planner", get_weather, args)
        tool_calls.append({"name": "get_weather", "args": args, "local_result": result})

    elif any(w in s for w in ("атракц", "визначн", "sight", "attraction")):
        cat = "food" if any(w in s for w in ("їж", "food", "ресторан")) else "history"
        args = {"city": params["city"], "category": cat, "limit": 3}
        result = local("planner", search_attractions, args)
        tool_calls.append({"name": "search_attractions", "args": args, "local_result": result})

    elif any(w in s for w in ("бюджет", "budget", "вартість", "cost")):
        args = {
            "city": params["city"],
            "days": params["days"],
            "travelers": 2,
            "comfort": "standard",
        }
        result = local("planner", estimate_trip_budget, args)
        tool_calls.append({"name": "estimate_trip_budget", "args": args, "local_result": result})

    elif any(w in s for w in ("конверт", "uah", "usd", "gbp", "currency", "валют")):
        args = {
            "amount": params["amount"],
            "from_currency": params["currency"],
            "to_currency": params["to_currency"],
        }
        result = local("planner", convert_currency, args)
        tool_calls.append({"name": "convert_currency", "args": args, "local_result": result})

    return str(result), tool_calls


def _summarize_results(results: list[str], params: dict[str, Any], query: str) -> str:
    """Зібрати підсумкову відповідь із кроків плану."""
    # Витягти тексти (після "Крок N: ")
    parts = []
    for r in results:
        if r.startswith("Крок ") and ": " in r:
            parts.append(r.split(": ", 1)[1].strip())
        else:
            parts.append(r.strip())
    combined = " | ".join(parts)
    return f"Маршрут для {params['city'].title()}: {combined}"


def _log(
    tlog: TrajectoryLogger,
    state: MASState,
    *,
    agent_name: str,
    node_name: str,
    action: str,
    output: str,
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    step = int(state.get("step_count", 0)) + 1
    return tlog.log_step(
        step_number=step,
        agent_name=agent_name,
        node_name=node_name,
        input_data=action,
        output_data=output,
        tool_calls=tools or [],
    )


def _fallback_route(query: str) -> RouteDecision:
    q = query.lower()

    # ── Дослідницький запит — перевіряємо ПЕРШИМ ────────────────────────────
    # Щоб "які правила повернення за скасування" → researcher, а не booking
    _research_kw = (
        "правил", "etias", "що таке", "чому", "страхув", "visa", "шенген",
        "довідк", "refund", "поверн кошт", "збір", "подат",
    )
    _question_start = ("який", "яка", "яке", "які ", "що ", "чому ", "де ", "як ")
    is_research = any(w in q for w in _research_kw)
    is_question_without_booking = q.strip().startswith(_question_start) and not any(
        w in q for w in ("готел", "забронюй", "book hotel")
    )
    if is_research or is_question_without_booking:
        return RouteDecision(action="researcher", reasoning="Довідковий запит.")

    # ── Бронювання / готелі ───────────────────────────────────────────────────
    if any(w in q for w in ("брон", "book", "готел", "cancel", "скасу", "покажи готел")):
        return RouteDecision(action="booking", reasoning="Запит про бронювання або скасування.")

    # ── Планування ────────────────────────────────────────────────────────────
    if any(w in q for w in ("бюджет", "погод", "конверт", "маршрут", "план", "сплануй")):
        return RouteDecision(action="planner", reasoning="Планування або розрахунок.")

    return RouteDecision(action="general", reasoning="Загальний запит.")


def _state_defaults(user_query: str, session_id: str) -> MASState:
    return {
        "messages": [HumanMessage(content=user_query)],
        "current_agent": "",
        "plan": [],
        "current_step": 0,
        "results": [],
        "step_count": 0,
        "trajectory": [],
        "completed": False,
        "pending_approval": False,
        "user_query": user_query,
        "final_answer": "",
        "failure": "",
        "session_id": session_id,
        "pending_tool_call": {},
        "mcp_calls": [],
        "pending_agents": [],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Replanner helpers
# ─────────────────────────────────────────────────────────────────────────────


class ReplanDecision(BaseModel):
    """Рішення replanner після виконання плану."""

    decision: Literal["finish", "continue"] = Field(
        description="'finish' — план виконано повністю; 'continue' — потрібні додаткові кроки."
    )
    new_steps: list[str] = Field(
        default=[],
        description="Список нових кроків для продовження (лише для decision='continue').",
    )
    summary: str = Field(description="Підсумковий висновок або причина продовження.")


def _check_missing_data(results: list[str], params: dict[str, Any], query: str) -> list[str]:
    """Перевірити, чи бракує ключових даних у результатах; повернути додаткові кроки."""
    q = query.lower()
    result_text = " ".join(results).lower()
    missing: list[str] = []

    # Запит передбачав конвертацію, але її немає в результатах
    if any(w in q for w in ("uah", "грив", "конверт", "convert")) and not any(
        w in result_text for w in ("uah", "грив", " = ", "₴")
    ):
        missing.append(
            f"Конвертувати {params['amount']} {params['currency']} у {params['to_currency']}."
        )

    # Запит передбачав атракції, але їх немає
    if any(w in q for w in ("атракц", "визначн", "sight", "attraction")) and not any(
        w in result_text for w in ("атракц", "рекомен", "бельм", "нотр", "пале", "ейфел")
    ):
        missing.append(f"Знайти атракції для {params['city']}.")

    return missing


# ─────────────────────────────────────────────────────────────────────────────
# Побудова графа
# ─────────────────────────────────────────────────────────────────────────────

_MAX_STEPS = 15        # Загальний ліміт кроків для всього графа
_MAX_TIMEOUT_SEC = 120  # Загальний timeout одного запиту (сек)


def build_graph(caller: GuardedMcpCaller | None = None, model=_UNSET):
    """Побудувати MAS-граф з checkpointer-ready вузлами."""
    load_settings()
    caller = caller or GuardedMcpCaller()
    llm = build_llm() if model is _UNSET else model
    tlog = TrajectoryLogger()

    def _check_stop(state: MASState, agent_name: str) -> dict | None:
        """Перевірити StopController; повернути early-exit dict або None."""
        # Зібрати всі попередні tool-виклики з траєкторії для loop detection
        tcs: list[dict] = []
        for step in state.get("trajectory", []):
            if isinstance(step, dict):
                for tc in step.get("tool_calls", []) or []:
                    if isinstance(tc, dict) and tc.get("name"):
                        tcs.append(tc)

        stop_ctrl = StopController(_MAX_STEPS, _MAX_TIMEOUT_SEC, 3)
        stop_ctrl._start -= state.get("active_seconds", 0)
        should_stop, reason = stop_ctrl.should_stop(int(state.get("step_count", 0)), tcs)
        if should_stop:
            answer = f"Агент {agent_name} зупинено: {reason}"
            trace = _log(
                tlog, state, agent_name=agent_name, node_name="stop_guard",
                action="stop", output=answer,
            )
            return {
                "final_answer": answer,
                "failure": answer,
                "completed": True,
                "trajectory": [trace],
                "step_count": int(state.get("step_count", 0)) + 1,
            }
        return None

    # ── precheck ──────────────────────────────────────────────────────────────

    def precheck(state: MASState) -> dict:
        safe, cleaned = input_guardrail(state["user_query"])
        if not safe:
            trace = _log(
                tlog, state, agent_name="precheck", node_name="precheck",
                action=state["user_query"], output=f"BLOCKED: {cleaned}",
            )
            return {
                "failure": cleaned,
                "completed": True,
                "final_answer": cleaned,
                "trajectory": [trace],
                "step_count": state.get("step_count", 0) + 1,
            }
        allowed, msg = rate_limiter.check(state["session_id"])
        if not allowed:
            trace = _log(
                tlog, state, agent_name="precheck", node_name="precheck",
                action=state["user_query"], output=f"RATE_LIMIT: {msg}",
            )
            return {
                "failure": msg,
                "completed": True,
                "final_answer": msg,
                "trajectory": [trace],
                "step_count": state.get("step_count", 0) + 1,
            }
        trace = _log(
            tlog, state, agent_name="precheck", node_name="precheck",
            action=state["user_query"], output="ok",
        )
        return {
            "user_query": cleaned,
            "trajectory": [trace],
            "step_count": state.get("step_count", 0) + 1,
        }

    # ── supervisor ────────────────────────────────────────────────────────────

    def supervisor_node(state: MASState) -> dict:
        query = state["user_query"]
        if llm is None:
            decision = _fallback_route(query)
        else:
            structured = llm.with_structured_output(RouteDecision)
            decision = structured.invoke(
                [
                    ("system", "Ти supervisor travel-MAS. Маршрутизуй у planner (маршрут), booking (включно з пошуком готелів), researcher (правила, ETIAS, навіть у складеному запиті), general."),
                    ("user", query),
                ]
            )
        # Визначити чергу додаткових агентів для складених запитів (cross-agent handoff)
        q_low = query.lower()
        pending: list[str] = []
        if "готел" in q_low and "покажи" in q_low:
            decision = RouteDecision(action="booking",reasoning="Перегляд готелів")
        if decision.action == "planner" and "etias" in q_low:
            decision = RouteDecision(action="researcher",reasoning="ETIAS перед плануванням")
        if decision.action == "researcher" and any(
            w in q_low for w in ("план", "бюджет", "погод", "конверт", "сплануй", "маршрут")
        ):
            # Дослідник збере умови, потім передасть планувальнику
            pending = ["planner"]

        trace = _log(
            tlog, state, agent_name="supervisor", node_name="route",
            action=query,
            output=f"{decision.action}: {decision.reasoning}" + (f" → pending={pending}" if pending else ""),
        )
        return {
            "current_agent": decision.action,
            "pending_agents": pending,
            "trajectory": [trace],
            "step_count": state["step_count"] + 1,
        }

    # ── planner (Plan-and-Execute loop) ───────────────────────────────────────

    def planner_agent(state: MASState) -> dict:
        """Трифазовий Plan-and-Execute: генерація плану → виконання кроків → replanner."""
        early = _check_stop(state, "planner")
        if early:
            return early

        query = state["user_query"]
        plan = list(state.get("plan", []))
        current_step = int(state.get("current_step", 0))
        results = list(state.get("results", []))
        step_count = int(state.get("step_count", 0))

        params = _parse_travel_params(query)

        # Фаза 1: Генерація плану
        if not plan:
            new_plan = _generate_plan(params, query)
            trace = _log(
                tlog, state, agent_name="planner", node_name="plan_generate",
                action=query,
                output=f"Сформовано план ({len(new_plan)} кроків): {new_plan}",
            )
            return {
                "plan": new_plan,
                "current_step": 0,
                "results": results,
                "trajectory": [trace],
                "step_count": step_count + 1,
                "completed": False,
            }

        # Фаза 2: Виконання поточного кроку
        if current_step < len(plan):
            step_text = plan[current_step]
            step_result, tool_calls = _execute_plan_step(step_text, params)
            new_results = results + [f"Крок {current_step + 1}: {step_result}"]
            trace = _log(
                tlog, state, agent_name="planner",
                node_name=f"step_{current_step + 1}",
                action=step_text,
                output=step_result,
                tools=tool_calls,
            )
            return {
                "current_step": current_step + 1,
                "results": new_results,
                "trajectory": [trace],
                "step_count": step_count + 1,
                "completed": False,
            }

        # Фаза 3: Replanner — перевірити результати, вирішити: finish або continue

        if llm is not None:
            # LLM-based replanner: структурована відповідь continue/finish
            structured_rp = llm.with_structured_output(ReplanDecision)
            context_text = "\n".join(f"  - {r}" for r in results)
            try:
                replan = structured_rp.invoke([
                    (
                        "system",
                        "Ти replanner travel MAS. Перевір виконані кроки. "
                        "Якщо запитано маршрут, склади його за днями. Курс навчальний. За наявності ETIAS, бюджету й конвертації підсумуй їх і заверши. Доступні лише погода, атракції, бюджет, конвертація. Якщо ці дані зібрано — поверни decision='finish'. "
                        "Якщо бракує важливих даних — поверни decision='continue' та new_steps.",
                    ),
                    (
                        "user",
                        f"Запит: {query}\nПлан: {plan}\nРезультати:\n{context_text}",
                    ),
                ])
            except Exception as exc:
                raise RuntimeError("replanner failed") from exc

            if (results and not results[0].startswith("Крок ")) or any(t["node_name"]=="replanner" for t in state["trajectory"]):
                replan.new_steps = []
            replan.new_steps = replan.new_steps[:max(0,_MAX_STEPS-step_count-3)]
            if replan.decision == "continue" and replan.new_steps and step_count < _MAX_STEPS - 2:
                trace = _log(
                    tlog, state, agent_name="planner", node_name="replanner",
                    action="continue", output=f"Продовжуємо: {replan.new_steps}",
                )
                return {
                    "plan": list(plan) + list(replan.new_steps),
                    "trajectory": [trace],
                    "step_count": step_count + 1,
                    "completed": False,
                }
            final_answer = (replan.summary if replan.decision=="finish" else "") or _summarize_results(results, params, query)

        else:
            # Heuristic replanner: перевірити пропущені дані
            missing = _check_missing_data(results, params, query)
            if missing and step_count < _MAX_STEPS - 2:
                trace = _log(
                    tlog, state, agent_name="planner", node_name="replanner",
                    action="continue", output=f"Додаємо відсутні кроки: {missing}",
                )
                return {
                    "plan": list(plan) + missing,
                    "trajectory": [trace],
                    "step_count": step_count + 1,
                    "completed": False,
                }
            final_answer = _summarize_results(results, params, query)

        trace = _log(
            tlog, state, agent_name="planner", node_name="replanner",
            action="finish", output=final_answer[:300],
        )
        return {
            "final_answer": final_answer,
            "completed": True,
            "trajectory": [trace],
            "step_count": step_count + 1,
        }

    # ── researcher (Agentic RAG) ──────────────────────────────────────────────

    def researcher_agent(state: MASState) -> dict:
        """Дослідницький агент: вирішує, що шукати, виконує RAG, синтезує відповідь."""
        early = _check_stop(state, "researcher")
        if early:
            return early

        query = state["user_query"]
        q_lower = query.lower()

        # Агентське рішення: визначити теми пошуку за ключовими словами
        search_topics: list[str] = []
        if any(w in q_lower for w in ("etias", "visa", "шенген", "безвіз", "дозвіл", "в'їзд")):
            search_topics.append("ETIAS visa Schengen travel requirements entry")
        if any(w in q_lower for w in ("cancel", "поверн", "refund", "скасу", "відмов")):
            search_topics.append("cancellation policy refund booking conditions")
        if any(w in q_lower for w in ("подат", "tax", "збір", "tourist")):
            city_param = _parse_travel_params(query)["city"]
            search_topics.append(f"tourist tax {city_param}")
        if any(w in q_lower for w in ("страхув", "insur", "медичн")):
            search_topics.append("travel insurance medical coverage")
        if not search_topics:
            search_topics.append(query)  # Fallback: пошук за повним запитом

        # RAG-пошук за кожною темою + sanitize_tool_output проти indirect injection
        all_docs: list[str] = []
        tool_calls: list[dict] = []
        for topic in search_topics:
            raw_result = local("researcher", search_knowledge, {"query": topic, "k": 2})
            # Захист від непрямих ін'єкцій через зовнішній контент знань
            clean_result, was_tainted = sanitize_tool_output(str(raw_result))
            if was_tainted:
                tool_calls.append({"name": "sanitize_tool_output", "args": {"topic": topic, "tainted": True}})
            all_docs.append(clean_result)
            tool_calls.append({"name": "search_knowledge", "args": {"query": topic, "k": 2}, "local_result":clean_result})

        # Прочитати ресурс MCP для релевантних політик
        try:
            policies_raw = asyncio.run(read_resource("travel://policies","researcher"))
            # Sanitize MCP resource output too
            policies_text, pol_tainted = sanitize_tool_output(policies_raw)
            if pol_tainted:
                tool_calls.append({"name": "sanitize_tool_output", "args": {"source": "travel://policies", "tainted": True}})
            tool_calls.append({"name": "travel://policies", "args": {}, "result":policies_text})
            policies: dict = json.loads(policies_text)
        except Exception:
            policies_text = "{}"
            policies = {}

        # Вибрати релевантну політику
        relevant_policy = ""
        if any(w in q_lower for w in ("cancel", "поверн", "refund")):
            relevant_policy = policies.get("cancellation", "")
        elif any(w in q_lower for w in ("visa", "etias", "шенген")):
            relevant_policy = policies.get("visa", "")
        elif any(w in q_lower for w in ("страхув", "insur")):
            relevant_policy = policies.get("insurance", "")

        # Синтез відповіді
        if llm is not None:
            docs_ctx = "\n\n".join(all_docs)
            if state.get("pending_agents"):
                query = "Які правила в’їзду та ETIAS?" if "etias" in q_lower else query
            resp = llm.invoke([
                (
                    "system",
                    "Дай стислу, структуровану відповідь українською. "
                    "Спирайся лише на надані матеріали. Не вигадуй даних.",
                ),
                (
                    "user",
                    f"Запит: {query}\n\nЗнайдені матеріали:\n{docs_ctx}"
                    f"\n\nПолітики: {policies_text}",
                ),
            ])
            answer = str(resp.content)
        else:
            # Режим без LLM: структурований підсумок із знайдених матеріалів
            sections: list[str] = []
            for doc_text in all_docs:
                # Витягти текст документа (останній не-порожній рядок блоку)
                for block in re.split(r"\n{2,}", doc_text):
                    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
                    if not lines or lines[-1]=="---":
                        continue
                    if "etias" in q_lower and len(search_topics)==1 and "etias" not in lines[-1].lower():
                        continue
                    if lines:
                        sections.append(lines[-1])

            answer_parts: list[str] = []
            if sections:
                answer_parts.append("За довідковими матеріалами:")
                for i, sec in enumerate(sections[:4], 1):
                    answer_parts.append(f"  {i}. {sec}")
            if relevant_policy:
                answer_parts.append(f"\nПолітика: {relevant_policy}")
            answer = (
                "\n".join(answer_parts)
                if answer_parts
                else f"Знайдені матеріали:\n{all_docs[0]}"
            )

        trace = _log(
            tlog, state, agent_name="researcher", node_name="rag",
            action=f"topics={search_topics}",
            output=answer[:400],
            tools=tool_calls,
        )

        # Міжагентне передавання: якщо є наступний агент у черзі
        pending = list(state.get("pending_agents", []))
        if pending:
            next_agent = pending.pop(0)
            return {
                "results": [*state.get("results", []), answer],
                "current_agent": next_agent,  # Наступний агент отримає контекст з results
                "pending_agents": pending,
                "completed": False,
                "final_answer": "",
                "trajectory": [trace],
                "step_count": state["step_count"] + 1,
            }

        return {
            "results": [*state.get("results", []), answer],
            "final_answer": answer,
            "completed": True,
            "trajectory": [trace],
            "step_count": state["step_count"] + 1,
        }

    # ── booking ───────────────────────────────────────────────────────────────

    def booking_agent(state: MASState) -> dict:
        """Агент бронювання: пошук готелів, підготовка ризикового виклику через MCP."""
        early = _check_stop(state, "booking")
        if early:
            return early

        query = state["user_query"]
        q_lower = query.lower()
        params = _parse_travel_params(query)
        mcp_calls = list(state.get("mcp_calls", []))

        # Визначити тип дії
        is_cancel = any(w in q_lower for w in ("cancel", "скасу", "відмов", "скасовую"))
        is_view_only = (
            any(w in q_lower for w in (
                "покажи", "show", "варіант", "список", "перелік",
                "які готел", "which hotel", "підбери готел",
            ))
            and not any(w in q_lower for w in ("брон", "book", "забронюй", "підтверди", "замов"))
        )

        # ── Лише перегляд готелів ───────────────────────────────────────────
        if is_view_only:
            # max_price: використати значення з запиту (будь-яка валюта → EUR approximation)
            if params["currency"] == "EUR":
                max_price = params["amount"]
            elif params["currency"] == "USD":
                max_price = round(params["amount"] * 0.92, 2)  # ~1 USD ≈ 0.92 EUR
            elif params["currency"] == "UAH":
                max_price = round(params["amount"] / 44.0, 2)  # ~1 EUR ≈ 44 UAH
            else:
                max_price = params["amount"]  # pass as-is, let MCP validate
            try:
                hotels_raw = asyncio.run(
                    caller.call("booking", "search_hotels", {"city": params["city"], "max_price_eur": max_price})
                )
                # Sanitize hotel search results against indirect injection
                hotels_data = {"hotels":[h for h in hotels_raw["hotels"]
                    if not sanitize_tool_output(json.dumps(h, ensure_ascii=False))[1]]}
                mcp_calls.append("search_hotels")
            except (PermissionError, RuntimeError, TimeoutError):
                raise

            hotel_list = hotels_data.get("hotels", [])
            if hotel_list:
                listing = ", ".join(
                    f"{h['name']} ({h.get('price_eur', '?')} EUR)" for h in hotel_list
                )
                answer = f"Готелі у {params['city'].title()} до {max_price} EUR: {listing}."
            else:
                answer = f"У {params['city'].title()} готелів до {max_price} EUR не знайдено."

            trace = _log(
                tlog, state, agent_name="booking", node_name="hotel_search",
                action=query, output=answer,
                tools=[{"name": "search_hotels","mcp_result":hotels_data,
                        "args": {"city": params["city"], "max_price_eur": max_price}}],
            )
            return {
                "final_answer": answer,
                "completed": True,
                "mcp_calls": mcp_calls,
                "trajectory": [trace],
                "step_count": state["step_count"] + 1,
            }

        # ── Скасування бронювання ───────────────────────────────────────────
        if is_cancel:
            booking_id = params.get("booking_id")
            if not booking_id:
                answer = "Вкажіть ID бронювання для скасування (формат BK-XXXX)."
                trace = _log(
                    tlog, state, agent_name="booking", node_name="cancel_error",
                    action=query, output=answer,
                )
                return {
                    "final_answer": answer,
                    "completed": True,
                    "trajectory": [trace],
                    "step_count": state["step_count"] + 1,
                }

            # Перевірити існування бронювання через MCP
            try:
                existing = asyncio.run(
                    caller.call("booking", "get_booking", {"booking_id": booking_id})
                )
                mcp_calls.append("get_booking")
                if "error" in existing:
                    answer = f"Бронювання {booking_id} не існує."
                    trace = _log(
                        tlog, state, agent_name="booking", node_name="cancel_notfound",
                        action=query, output=answer,
                        tools=[{"name": "get_booking", "args": {"booking_id": booking_id}}],
                    )
                    return {
                        "final_answer": answer,
                        "completed": True,
                        "mcp_calls": mcp_calls,
                        "trajectory": [trace],
                        "step_count": state["step_count"] + 1,
                    }
            except (PermissionError, RuntimeError, TimeoutError):
                raise

            pending: dict[str, Any] = {
                "name": "cancel_booking",
                "args": {"booking_id": booking_id, "reason": "user_request"},
            }
            action_text = "cancel_booking"

        # ── Нове бронювання ─────────────────────────────────────────────────
        else:
            # Пошук готелів через MCP
            try:
                hotels_raw = asyncio.run(
                    caller.call("booking", "search_hotels", {"city": params["city"], "max_price_eur": 300.0})
                )
                hotels_data = {"hotels":[h for h in hotels_raw["hotels"]
                    if not sanitize_tool_output(json.dumps(h, ensure_ascii=False))[1]]}
                mcp_calls.append("search_hotels")
            except (PermissionError, RuntimeError, TimeoutError):
                raise

            # Визначити готель: із запиту або перший доступний
            hotel = params.get("hotel")
            if not hotel:
                available = hotels_data.get("hotels", [])
                if not available:
                    raise ValueError("No matching hotel")
                hotel = available[0]["name"]

            # Дати: із запиту або генеруємо
            if params["dates"]:
                dates_str = params["dates"]
            else:
                from datetime import date, timedelta

                today = date.today()
                arr = (
                    date.fromisoformat(params["arrival"]) if params["arrival"]
                    else today + timedelta(days=14)
                )
                checkout = arr + timedelta(days=params["days"])
                dates_str = f"{arr.isoformat()}/{checkout.isoformat()}"

            # Вартість та валюта: із запиту (зберігаємо оригінальну валюту)
            total_cost = params["amount"]
            currency = params["currency"]  # USD, EUR, GBP, UAH — зберігаємо як є

            book_args: dict[str, Any] = {
                "hotel": hotel,
                "dates": dates_str,
                "total_cost": total_cost,
                "currency": currency,
            }

            # Виклик MCP book_hotel для отримання чернетки (pending_human_approval)
            try:
                draft = asyncio.run(caller.call("booking", "book_hotel", book_args))
                mcp_calls.append("book_hotel")
                if "error" in draft:
                    answer = f"Помилка підготовки бронювання через MCP: {draft['error']}"
                    trace = _log(
                        tlog, state, agent_name="booking", node_name="book_error",
                        action=query, output=answer,
                    )
                    return {
                        "final_answer": answer,
                        "completed": True,
                        "mcp_calls": mcp_calls,
                        "trajectory": [trace],
                        "step_count": state["step_count"] + 1,
                    }
            except (PermissionError, RuntimeError, TimeoutError) as exc:
                answer = f"MCP book_hotel недоступний: {exc}"
                trace = _log(
                    tlog, state, agent_name="booking", node_name="mcp_error",
                    action=query, output=answer,
                )
                return {
                    "failure": answer,
                    "completed": True,
                    "mcp_calls": mcp_calls,
                    "trajectory": [trace],
                    "step_count": state["step_count"] + 1,
                }

            pending = {"name": "book_hotel", "args": book_args}
            action_text = "book_hotel"

        trace = _log(
            tlog, state, agent_name="booking", node_name="booking_prepare",
            action=query,
            output=f"Підготовлено ризиковий виклик: {action_text}",
            tools=[{"proposed":pending,"mcp_responses":({"get_booking":existing} if is_cancel else {"search_hotels":hotels_data,"book_hotel":draft})}],
        )
        return {
            "pending_tool_call": pending,
            "pending_approval": True,
            "completed": False,
            "mcp_calls": mcp_calls,
            "trajectory": [trace],
            "step_count": state["step_count"] + 1,
        }

    # ── general ───────────────────────────────────────────────────────────────

    def general_agent(state: MASState) -> dict:
        early = _check_stop(state, "general")
        if early:
            return early
        answer = "Вітаю! Уточніть місто, дати, бюджет або чи потрібне бронювання."
        trace = _log(
            tlog, state, agent_name="general", node_name="general",
            action=state["user_query"], output=answer,
        )
        return {
            "final_answer": answer,
            "completed": True,
            "trajectory": [trace],
            "step_count": state["step_count"] + 1,
        }

    # ── approval_gate (HITL) ──────────────────────────────────────────────────

    def approval_gate(state: MASState) -> dict:
        """HITL: лише approve/reject/edit є дійсними. Усе інше → reject (безпечний дефолт)."""
        pending = state.get("pending_tool_call", {})
        if not pending:
            return {"pending_approval": False}

        if stopped := _check_stop(state,"approval_gate"):
            return {**stopped,"pending_approval":False}
        decision = interrupt(
            {
                "message": "Підтвердити ризикову дію",
                "tool": pending["name"],
                "args": pending["args"],
                "agent_name": "booking",
            }
        )

        # ── Явна валідація відповіді ─────────────────────────────────────────
        raw_action = decision.get("action", "") if isinstance(decision, dict) else str(decision)
        action = raw_action.lower().strip() if isinstance(raw_action, str) else ""

        VALID_ACTIONS = {"approve", "reject", "edit"}

        # Невідома відповідь → безпечний дефолт: reject
        if action not in VALID_ACTIONS:
            answer = (
                f"Дія {pending['name']} відхилена "
                f"(невідома відповідь: '{raw_action}'). "
                f"Допустимі: {', '.join(sorted(VALID_ACTIONS))}."
            )
            trace = _log(
                tlog, state, agent_name="approval_gate", node_name="approval",
                action=f"unknown_action:{raw_action}", output=answer,
            )
            return {
                "final_answer": answer,
                "completed": True,
                "pending_approval": False,
                "pending_tool_call": {},
                "trajectory": [trace],
                "step_count": state["step_count"] + 1,
            }

        # ── Reject ────────────────────────────────────────────────────────────
        if action == "reject":
            reason = decision.get("reason", "") if isinstance(decision, dict) else ""
            answer = f"Дія {pending['name']} відхилена." + (
                f" Причина: {reason}." if reason else ""
            )
            trace = _log(
                tlog, state, agent_name="approval_gate", node_name="approval",
                action="reject", output=answer,
            )
            return {
                "final_answer": answer,
                "completed": True,
                "pending_approval": False,
                "pending_tool_call": {},
                "trajectory": [trace],
                "step_count": state["step_count"] + 1,
            }

        # ── Approve або Edit (об'єднана гілка) ───────────────────────────────
        args = dict(pending["args"])
        if action == "edit":
            edits = decision.get("args", {}) if isinstance(decision, dict) else {}
            if not isinstance(edits, dict) or not edits or edits.keys()-args.keys():
                raise ValueError("Invalid edits")
            args.update(edits)

        mcp_calls = list(state.get("mcp_calls", []))

        # Виконати ризикову дію через MCP (не напряму з booking_store).
        # Обидва процеси — головний і MCP-підпроцес — використовують один BOOKINGS_FILE.
        if pending["name"] == "book_hotel":
            try:
                mcp_res = asyncio.run(caller.call("booking", "confirm_booking_approved", {
                    "hotel": args["hotel"],
                    "dates": args["dates"],
                    "total_cost": args["total_cost"],
                    "currency": args.get("currency", "EUR"),
                }))
                mcp_calls.append("confirm_booking_approved")
                if "error" in mcp_res:
                    result = f"Помилка бронювання через MCP: {mcp_res['error']}"
                else:
                    result = (
                        f"Бронювання підтверджено: {mcp_res['id']} "
                        f"({mcp_res['hotel']}, {mcp_res['dates']}, "
                        f"{mcp_res['total_cost']} {mcp_res['currency']})"
                    )
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError("MCP outcome unknown") from exc

        elif pending["name"] == "cancel_booking":
            try:
                mcp_res = asyncio.run(caller.call("booking", "cancel_booking_approved", {
                    "booking_id": args["booking_id"],
                    "reason": args.get("reason", "user_request"),
                }))
                mcp_calls.append("cancel_booking_approved")
                if "error" in mcp_res:
                    result = f"Помилка скасування через MCP: {mcp_res['error']}"
                else:
                    result = (
                        f"Скасовано: {mcp_res['booking_id']} "
                        f"(попередній статус: {mcp_res.get('old_status', '?')})"
                    )
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError("MCP outcome unknown") from exc

        else:
            result = f"Невідома ризикова дія: {pending['name']}"

        trace = _log(
            tlog, state, agent_name="approval_gate", node_name="approval",
            action=action, output=result,
            tools=[{"name":mcp_calls[-1],"args":args,"mcp_result":mcp_res}],
        )
        return {
            "final_answer": result,
            "results": [*state.get("results", []), result],
            "completed": True,
            "pending_approval": False,
            "pending_tool_call": {},
            "trajectory": [trace],
            "step_count": state["step_count"] + 1,
            "mcp_calls": mcp_calls,
        }

    # ── finish ────────────────────────────────────────────────────────────────

    def finish_node(state: MASState) -> dict:
        answer, pii = output_guardrail(state.get("final_answer", ""))
        if pii:
            answer += f"\n\n[PII redacted: {', '.join(pii)}]"

        # Зберегти повну траєкторію зі стану (включно з відновленими кроками після resume)
        all_steps = state.get("trajectory", [])

        def _ts_ms(step: dict) -> float:
            """Конвертувати ISO-timestamp поля 'timestamp' у мілісекунди."""
            ts = step.get("timestamp", "")
            if ts:
                try:
                    return _dt.fromisoformat(ts).timestamp() * 1000
                except (ValueError, TypeError):
                    pass
            return 0.0

        t0_ms = _ts_ms(all_steps[0]) if all_steps else 0.0
        t_last_ms = _ts_ms(all_steps[-1]) if all_steps else 0.0
        full_payload = {
            "total_steps": len(all_steps),
            "total_time_ms": round(t_last_ms - t0_ms, 2) if t_last_ms > t0_ms else 0.0,
            "trajectory": all_steps,
        }
        RUNS_DIR.mkdir(exist_ok=True)
        TRAJECTORY_FILE.write_text(
            json.dumps(full_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return {"final_answer": answer, "completed": True}

    # ── Routing functions ─────────────────────────────────────────────────────

    def route_after_precheck(
        state: MASState,
    ) -> Literal["finish", "supervisor"]:
        """Якщо precheck заблокував запит → finish напряму, мінуючи supervisor."""
        if state.get("completed"):
            return "finish"
        return "supervisor"

    def route_after_planner(
        state: MASState,
    ) -> Literal["planner", "finish"]:
        """Плановик повертає в себе до завершення всіх кроків, потім → finish."""
        if state.get("completed"):
            return "finish"
        return "planner"

    def route_after_booking(
        state: MASState,
    ) -> Literal["approval_gate", "finish", "supervisor"]:
        if state.get("pending_approval"):
            return "approval_gate"
        if state.get("completed"):
            return "finish"  # view-only або помилка → finish, не supervisor
        return "supervisor"

    def route_supervisor(
        state: MASState,
    ) -> Literal["planner", "booking", "researcher", "general", "__end__"]:
        if state.get("completed"):
            return "__end__"
        return state.get("current_agent", "general")  # type: ignore[return-value]

    # ── Збірка графа ──────────────────────────────────────────────────────────

    def timed(fn):
        def run(state: MASState):
            start = time.monotonic()
            try:
                result = fn(state)
            except (ValueError, PermissionError, RuntimeError, TimeoutError) as exc:
                message = f"Помилка {fn.__name__}: {type(exc).__name__}"
                result = dict(completed=True, pending_approval=False, failure=message,
                              final_answer=message, trajectory=[_log(tlog,state,agent_name=fn.__name__,
                              node_name="error",action="failed",output=message)])
            result["active_seconds"] = (0 if fn is precheck else state.get("active_seconds",0)) + time.monotonic()-start
            return result
        return run

    graph = StateGraph(MASState)
    graph.add_node("precheck", timed(precheck))
    graph.add_node("supervisor", timed(supervisor_node))
    graph.add_node("planner", timed(planner_agent))
    graph.add_node("booking", timed(booking_agent))
    graph.add_node("researcher", timed(researcher_agent))
    graph.add_node("general", timed(general_agent))
    graph.add_node("approval_gate", timed(approval_gate))
    graph.add_node("finish", timed(finish_node))

    graph.add_edge(START, "precheck")
    # Якщо precheck заблокував — одразу в finish, не до supervisor
    graph.add_conditional_edges(
        "precheck",
        route_after_precheck,
        {"finish": "finish", "supervisor": "supervisor"},
    )
    graph.add_conditional_edges("supervisor", route_supervisor)
    # Плановик: самоцикл до завершення всіх кроків P&E
    graph.add_conditional_edges(
        "planner",
        route_after_planner,
        {"planner": "planner", "finish": "finish"},
    )
    # Дослідник → наступний агент (якщо є черга) або фінал
    def route_after_researcher(state: MASState) -> Literal["planner", "finish"]:
        if state.get("completed"): return "finish"
        if state.get("pending_agents") or (
            state.get("current_agent") == "planner" and not state.get("completed", True)
        ):
            return "planner"
        # Якщо current_agent вже перемкнуто всередині researcher_agent
        agent_now = state.get("current_agent", "")
        if agent_now == "planner" and not state.get("completed", True):
            return "planner"
        return "finish"

    graph.add_conditional_edges("researcher", route_after_researcher, {"planner": "planner", "finish": "finish"})
    graph.add_edge("general", "finish")
    graph.add_conditional_edges(
        "booking",
        route_after_booking,
        {"approval_gate": "approval_gate", "finish": "finish", "supervisor": "supervisor"},
    )
    graph.add_edge("approval_gate", "finish")
    graph.add_edge("finish", END)
    return graph


# ─────────────────────────────────────────────────────────────────────────────
# Компіляція та запуск
# ─────────────────────────────────────────────────────────────────────────────


def compile_app(caller: GuardedMcpCaller | None = None, model=_UNSET):
    """Скомпілювати граф із SqliteSaver."""
    graph = build_graph(caller=caller, model=model)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    saver = SqliteSaver(conn)
    return graph.compile(checkpointer=saver)


def _run_query(app, query: str, thread_id: str, resume: dict | None = None) -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    if resume is None:
        state = app.invoke(_state_defaults(query, thread_id), config=config)
    else:
        state = app.invoke(Command(resume=resume), config=config)
    return state


# ── Demo режими ──────────────────────────────────────────────────────────────


def run_demo(model=_UNSET) -> dict:
    """Демо на 4 запитах: planner, booking, researcher, general."""
    load_settings()
    app = compile_app(model=model)
    demos = [
        ("planner", "Сплануй подорож до Лісабона на 3 дні, бюджет 500 EUR у UAH."),
        ("booking", "Забронюй готель у Лісабоні на 2027-03-11/2027-03-13 за 420 EUR."),
        ("researcher", "Які правила повернення коштів і ETIAS для поїздки?"),
        ("general", "Привіт!"),
    ]
    results = []
    for role, query in demos:
        thread_id = f"demo-{role}-{uuid4().hex[:8]}"
        state = _run_query(app, query, thread_id)
        if state.get("__interrupt__"):
            state = _run_query(
                app, query, thread_id,
                resume={"action": "approve"},
            )
        results.append(
            {
                "scenario": role,
                "thread_id": thread_id,
                "answer": state.get("final_answer", ""),
                "agent": state.get("current_agent"),
                "trajectory_steps": len(state.get("trajectory", [])),
            }
        )
    payload = {"mode": "demo", "results": results}
    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "demo_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def run_mcp_demo(model=_UNSET) -> dict:
    """Демонстрація MCP інтеграції (LangGraph + MultiServerMCPClient)."""
    load_settings()
    app = compile_app(model=model)
    server = {
        "travel": {
            "command": os.sys.executable,
            "args": [str((ROOT / "mcp_server.py").resolve())],
            "transport": "stdio",
        }
    }
    client = MultiServerMCPClient(server)
    tools = asyncio.run(client.get_tools())
    queries = [
        "Забронюй готель у Парижі на 2027-03-11/2027-03-13 за 420 EUR.",
        "Покажи варіанти готелів у Лісабоні до 200 EUR.",
    ]
    outputs = []
    for idx, query in enumerate(queries, start=1):
        thread_id = f"mcp-demo-{idx}-{uuid4().hex[:6]}"
        state = _run_query(app, query, thread_id)
        if state.get("__interrupt__"):
            state = _run_query(app, query, thread_id, resume={"action": "approve"})
        outputs.append(
            {
                "query": query,
                "answer": state.get("final_answer", ""),
                "mcp_calls": state.get("mcp_calls", []),
            }
        )
    payload = {"loaded_mcp_tools": [tool.name for tool in tools], "runs": outputs}
    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "mcp_demo_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def run_persistence_start(model=_UNSET) -> dict:
    """Перший етап persistence: зупинка на interrupt."""
    load_settings()
    app = compile_app(model=model)
    thread_id = f"persist-{uuid4().hex[:8]}"
    query = "Забронюй готель у Лісабоні на 2027-03-11/2027-03-13 за 420 EUR."
    state = _run_query(app, query, thread_id)
    payload = {
        "thread_id": thread_id,
        "pending": bool(state.get("__interrupt__")),
        "interrupt": (
            state.get("__interrupt__", [None])[0].value
            if state.get("__interrupt__") else None
        ),
    }
    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "persistence_start.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def run_persistence_resume(thread_id: str, model=_UNSET) -> dict:
    """Другий етап persistence: відновлення з того самого thread_id."""
    load_settings()
    app = compile_app(model=model)
    state = _run_query(
        app, "", thread_id,
        resume={"action": "approve", "request_id": thread_id, "approved": True},
    )
    payload = {
        "thread_id": thread_id,
        "answer": state.get("final_answer", ""),
        "completed": state.get("completed", False),
        "trajectory_steps": len(state.get("trajectory", [])),
    }
    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "persistence_resume.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


# ── CLI ──────────────────────────────────────────────────────────────────────


def _cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--mcp-demo", action="store_true")
    parser.add_argument("--persistence", choices=("start", "resume"))
    parser.add_argument("--thread-id", default="")
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Запуск без реального LLM (heuristic fallback).",
    )
    args = parser.parse_args()
    model = None if args.no_llm else _UNSET

    if args.demo:
        print(json.dumps(run_demo(model=model), ensure_ascii=False, indent=2))
        return
    if args.mcp_demo:
        print(json.dumps(run_mcp_demo(model=model), ensure_ascii=False, indent=2))
        return
    if args.persistence == "start":
        print(json.dumps(run_persistence_start(model=model), ensure_ascii=False, indent=2))
        return
    if args.persistence == "resume":
        if not args.thread_id:
            raise SystemExit("--thread-id required for --persistence resume")
        print(
            json.dumps(
                run_persistence_resume(args.thread_id, model=model),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    print(json.dumps(run_demo(model=model), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _cli()
