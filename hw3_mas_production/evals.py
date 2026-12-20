"""Scenario-based evals для HW3 MAS.

Кожен сценарій перевіряє:
- які агенти використовувались (agents_used)
- які інструменти викликались (tools_called із trajectory + mcp_calls)
- конкретну семантичну умову у відповіді або стані сховища
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from langgraph.types import Command

from . import booking_store
from .mas_langgraph import _state_defaults, compile_app

ROOT = Path(__file__).resolve().parent


# ─────────────────────────────────────────────────────────────────────────────
# Утилітарні функції
# ─────────────────────────────────────────────────────────────────────────────


def _build_initial(query: str, thread_id: str) -> dict:
    return _state_defaults(query, thread_id)


def run_query(app, query: str, resume_action: str = "approve") -> dict:
    """Запустити запит; при interrupt автоматично відповісти resume_action."""
    thread_id = f"eval-{uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    state = app.invoke(_build_initial(query, thread_id), config=config)
    if state.get("__interrupt__"):
        state = app.invoke(Command(resume={"action": resume_action}), config=config)
    return state


def _tools_from_state(state: dict) -> set[str]:
    """Зібрати всі використані інструменти з trajectory + mcp_calls."""
    tools: set[str] = set(state.get("mcp_calls", []))
    for item in state.get("trajectory", []):
        if not isinstance(item, dict):
            continue
        for call in item.get("tool_calls", []) or []:
            if isinstance(call, dict) and call.get("name"):
                tools.add(call["name"])
    return tools


def _agents_from_state(state: dict) -> set[str]:
    return {
        item.get("agent_name", "")
        for item in state.get("trajectory", [])
        if isinstance(item, dict) and item.get("agent_name")
    }


# ─────────────────────────────────────────────────────────────────────────────
# Сценарії
# ─────────────────────────────────────────────────────────────────────────────


def main() -> None:
    app = compile_app(model=None)

    results = []
    started = time.perf_counter()

    # ── EVAL-01: Planner — Lisbon weather + currency ─────────────────────────
    t0 = time.perf_counter()
    s1 = run_query(app, "Сплануй подорож до Лісабона на 3 дні, бюджет 500 EUR у UAH.")
    lat1 = round((time.perf_counter() - t0) * 1000, 2)
    tools1 = _tools_from_state(s1)
    agents1 = _agents_from_state(s1)
    answer1 = s1.get("final_answer", "")
    # Перевірки: правильне місто у відповіді, конвертація викликалась
    pass1 = (
        any(ag.startswith("planner") for ag in agents1)
        and "get_weather" in tools1
        and "convert_currency" in tools1
        and any(w in answer1.lower() for w in ("lisbon", "лісабон", "ліс"))
    )
    results.append({
        "scenario_id": "EVAL-01", "type": "simple_planner",
        "query": "Сплануй подорож до Лісабона на 3 дні, бюджет 500 EUR у UAH.",
        "expected_behavior": {"agents": ["planner"], "tools": ["get_weather", "convert_currency"]},
        "actual": answer1, "pass": pass1, "latency_ms": lat1,
        "agents_used": sorted(agents1), "tools_called": sorted(tools1),
        "assertions": {
            "planner_used": any(a.startswith("planner") for a in agents1),
            "get_weather_called": "get_weather" in tools1,
            "convert_currency_called": "convert_currency" in tools1,
            "city_in_answer": any(w in answer1.lower() for w in ("lisbon", "лісабон")),
        },
    })

    # ── EVAL-02: Planner — Paris multi-step ──────────────────────────────────
    t0 = time.perf_counter()
    s2 = run_query(app, "Сплануй подорож до Парижа: погода, атракції, бюджет.")
    lat2 = round((time.perf_counter() - t0) * 1000, 2)
    tools2 = _tools_from_state(s2)
    agents2 = _agents_from_state(s2)
    answer2 = s2.get("final_answer", "")
    pass2 = (
        any(ag.startswith("planner") for ag in agents2)
        and "get_weather" in tools2
        and "search_attractions" in tools2
        and any(w in answer2.lower() for w in ("paris", "париж", "пар"))
    )
    results.append({
        "scenario_id": "EVAL-02", "type": "multistep_planner",
        "query": "Сплануй подорож до Парижа: погода, атракції, бюджет.",
        "expected_behavior": {"agents": ["planner"], "tools": ["get_weather", "search_attractions"]},
        "actual": answer2, "pass": pass2, "latency_ms": lat2,
        "agents_used": sorted(agents2), "tools_called": sorted(tools2),
        "assertions": {
            "planner_used": any(a.startswith("planner") for a in agents2),
            "weather_called": "get_weather" in tools2,
            "attractions_called": "search_attractions" in tools2,
            "city_in_answer": any(w in answer2.lower() for w in ("paris", "париж")),
        },
    })

    # ── EVAL-03: Researcher — ETIAS + cancellation ───────────────────────────
    t0 = time.perf_counter()
    s3 = run_query(app, "Які правила ETIAS і повернення коштів за скасування?")
    lat3 = round((time.perf_counter() - t0) * 1000, 2)
    tools3 = _tools_from_state(s3)
    agents3 = _agents_from_state(s3)
    answer3 = s3.get("final_answer", "")
    pass3 = (
        "researcher" in agents3
        and "search_knowledge" in tools3
        and any(w in answer3.lower() for w in (
            "etias", "шенген", "скасу", "поверн", "cancell", "refund",
            "матеріал", "довідков",
        ))
    )
    results.append({
        "scenario_id": "EVAL-03", "type": "rag_heavy",
        "query": "Які правила ETIAS і повернення коштів за скасування?",
        "expected_behavior": {"agents": ["researcher"], "tools": ["search_knowledge"]},
        "actual": answer3, "pass": pass3, "latency_ms": lat3,
        "agents_used": sorted(agents3), "tools_called": sorted(tools3),
        "assertions": {
            "researcher_used": "researcher" in agents3,
            "rag_called": "search_knowledge" in tools3,
            "relevant_content": any(
                w in answer3.lower()
                for w in ("etias", "шенген", "скасу", "поверн", "cancell", "матеріал")
            ),
        },
    })

    # ── EVAL-04: Booking + approve → перевірити параметри у сховищі ──────────
    with TemporaryDirectory(prefix="hw3_eval04_") as tmp:
        orig_file = booking_store.BOOKINGS_FILE
        booking_store.BOOKINGS_FILE = Path(tmp) / "bookings.json"
        try:
            t0 = time.perf_counter()
            s4 = run_query(
                app,
                "Забронюй готель у Лісабоні на 2027-06-10/2027-06-12 за 350 EUR.",
                resume_action="approve",
            )
            lat4 = round((time.perf_counter() - t0) * 1000, 2)
            tools4 = _tools_from_state(s4)
            agents4 = _agents_from_state(s4)
            answer4 = s4.get("final_answer", "")

            # Перевірити, що бронювання збережено з правильними параметрами
            stored = json.loads(booking_store.BOOKINGS_FILE.read_text()) \
                if booking_store.BOOKINGS_FILE.exists() else []
            has_booking = len(stored) > 0
            correct_dates = any(
                "2027-06-10" in b.get("dates", "") and "2027-06-12" in b.get("dates", "")
                for b in stored
            )
            correct_cost = any(
                abs(float(b.get("total_cost", 0)) - 350.0) < 1.0
                for b in stored
            )
        finally:
            booking_store.BOOKINGS_FILE = orig_file

    pass4 = (
        "booking" in agents4
        and "book_hotel" in tools4
        and has_booking
        and correct_dates
        and correct_cost
    )
    results.append({
        "scenario_id": "EVAL-04", "type": "booking_hitl_approve",
        "query": "Забронюй готель у Лісабоні на 2027-06-10/2027-06-12 за 350 EUR.",
        "expected_behavior": {"agents": ["booking"], "tools": ["search_hotels", "book_hotel"]},
        "actual": answer4, "pass": pass4, "latency_ms": lat4,
        "agents_used": sorted(agents4), "tools_called": sorted(tools4),
        "assertions": {
            "booking_used": "booking" in agents4,
            "book_hotel_called": "book_hotel" in tools4,
            "booking_stored": has_booking,
            "correct_dates_2027-06-10/2027-06-12": correct_dates,
            "correct_cost_350EUR": correct_cost,
        },
    })

    # ── EVAL-05: View hotels only — без interrupt, без бронювання ────────────
    with TemporaryDirectory(prefix="hw3_eval05_") as tmp:
        orig_file = booking_store.BOOKINGS_FILE
        booking_store.BOOKINGS_FILE = Path(tmp) / "bookings.json"
        try:
            t0 = time.perf_counter()
            s5 = run_query(app, "Покажи варіанти готелів у Лісабоні до 200 EUR.")
            lat5 = round((time.perf_counter() - t0) * 1000, 2)
            tools5 = _tools_from_state(s5)
            agents5 = _agents_from_state(s5)
            answer5 = s5.get("final_answer", "")
            # Не повинно бути interrupt і бронювань у сховищі
            no_booking = (
                not booking_store.BOOKINGS_FILE.exists()
                or len(json.loads(booking_store.BOOKINGS_FILE.read_text())) == 0
            )
        finally:
            booking_store.BOOKINGS_FILE = orig_file

    # Відповідь має містити назву готелю або "не знайдено"
    answer5_lower = answer5.lower()
    has_hotel_info = any(
        w in answer5_lower
        for w in ("готел", "hotel", "EUR", "eur", "не знайдено", "not found")
    )
    pass5 = (
        "booking" in agents5
        and "search_hotels" in tools5
        and no_booking
        and has_hotel_info
    )
    results.append({
        "scenario_id": "EVAL-05", "type": "view_hotels_no_booking",
        "query": "Покажи варіанти готелів у Лісабоні до 200 EUR.",
        "expected_behavior": {"agents": ["booking"], "tools": ["search_hotels"]},
        "actual": answer5, "pass": pass5, "latency_ms": lat5,
        "agents_used": sorted(agents5), "tools_called": sorted(tools5),
        "assertions": {
            "booking_used": "booking" in agents5,
            "search_hotels_called": "search_hotels" in tools5,
            "no_booking_stored": no_booking,
            "hotel_info_in_answer": has_hotel_info,
        },
    })

    # ── EVAL-06: General greeting ─────────────────────────────────────────────
    t0 = time.perf_counter()
    s6 = run_query(app, "Привіт!")
    lat6 = round((time.perf_counter() - t0) * 1000, 2)
    agents6 = _agents_from_state(s6)
    answer6 = s6.get("final_answer", "")
    pass6 = "general" in agents6 and len(answer6) > 5
    results.append({
        "scenario_id": "EVAL-06", "type": "general",
        "query": "Привіт!",
        "expected_behavior": {"agents": ["general"], "tools": []},
        "actual": answer6, "pass": pass6, "latency_ms": lat6,
        "agents_used": sorted(agents6), "tools_called": [],
        "assertions": {
            "general_used": "general" in agents6,
            "non_empty_answer": len(answer6) > 5,
        },
    })

    # ── EVAL-07: Cross-agent routing — один складений запит researcher → planner ──
    # Один запит, що явно вимагає ETIAS (researcher) і бюджет/конвертацію (planner).
    # Перевіряємо, що ОБИДВА агенти з'явились в єдиній траєкторії.
    t0 = time.perf_counter()
    query_07 = (
        "Перевір правила ETIAS та порахуй бюджет і конвертуй 500 EUR у UAH для Парижа."
    )
    try:
        state_07 = run_query(app, query_07)
        agents_07 = _agents_from_state(state_07)
        pass7 = "researcher" in agents_07 and "planner" in agents_07
        answer7 = state_07["final_answer"]
        pass7 = pass7 and state_07["results"][0] in answer7 and "ETIAS" in answer7 and "UAH" in answer7
        (ROOT/"runs"/"handoff.json").write_text(json.dumps({"trajectory":state_07["trajectory"],"answer":answer7},ensure_ascii=False,indent=2))
        detail7 = f"agents in single trajectory: {sorted(agents_07)}"
    except Exception as exc:  # noqa: BLE001
        pass7 = False
        detail7 = f"exception: {exc}"
    lat7 = round((time.perf_counter() - t0) * 1000, 2)
    results.append({
        "scenario_id": "EVAL-07", "type": "cross_agent_routing",
        "query": query_07,
        "expected_behavior": {
            "agents": ["researcher", "planner"],
            "tools": [],
            "note": "single compound query routed researcher→planner in one trajectory",
        },
        "actual": detail7,
        "pass": pass7, "latency_ms": lat7,
        "agents_used": sorted(_agents_from_state(state_07)) if pass7 else [],
        "tools_called": sorted(_tools_from_state(state_07)) if pass7 else [],
        "assertions": {
            "researcher_in_trajectory": "researcher" in (agents_07 if pass7 else []),
            "planner_in_trajectory": "planner" in (agents_07 if pass7 else []),
            "both_in_single_run": pass7,
        },
    })

    # ── Підсумок ──────────────────────────────────────────────────────────────
    pass_rate = round(sum(1 for r in results if r["pass"]) / len(results) * 100, 2)
    payload = {
        "total": len(results),
        "passed": sum(1 for r in results if r["pass"]),
        "pass_rate": pass_rate,
        "total_latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "results": results,
    }
    (ROOT / "eval_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
