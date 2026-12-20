"""Порівняння LangGraph і CrewAI за однаковими запитами."""

from __future__ import annotations

import json
import time
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from .mas_crewai import run_crewai
from .mas_langgraph import _state_defaults, compile_app

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"

# Три однакових запити для обох фреймворків
_QUERIES = [
    "Сплануй подорож до Лісабона на 3 дні, бюджет 600 EUR у UAH.",
    "Які правила ETIAS і повернення коштів за скасування бронювання?",
    "Покажи варіанти готелів у Лісабоні до 200 EUR.",
]


def _run_langgraph_query(app, query: str) -> dict:
    thread_id = f"cmp-lg-{uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    from langchain_core.callbacks import get_usage_metadata_callback
    with get_usage_metadata_callback() as usage:
        state = app.invoke(_state_defaults(query, thread_id), config=config)
    if state.get("__interrupt__"):
        state = app.invoke(Command(resume={"action": "reject"}), config=config)
    return {
        "failure": state.get("failure"), "answer": state.get("final_answer", ""),
        "mcp_calls": state.get("mcp_calls", []),
        "trajectory_steps": len(state.get("trajectory", [])),
        "tokens": sum(v["total_tokens"] for v in usage.usage_metadata.values()) or None,
        "agent": state.get("current_agent", ""),
    }


def benchmark() -> dict:
    from .config import load_settings, require_env
    load_settings()
    require_env("OPENAI_API_KEY")
    app = compile_app()

    lg_runs = []
    lg_total_ms = 0.0
    for query in _QUERIES:
        t0 = time.perf_counter()
        try:
            result = _run_langgraph_query(app, query)
            status = "error" if result.get("failure") else "ok"
        except Exception as exc:  # noqa: BLE001
            result = {"answer": type(exc).__name__, "mcp_calls": [], "trajectory_steps": 0, "agent": ""}
            status = "error"
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        lg_total_ms += elapsed
        lg_runs.append({"query": query, "status": status, "latency_ms": elapsed, **result})

    crew_runs = []
    crew_total_ms = 0.0
    for query in _QUERIES:
        t0 = time.perf_counter()
        try:
            result = run_crewai(query, approve=lambda _: False)
            status = result.get("status", "ok")
        except Exception as exc:  # noqa: BLE001
            result = {"answer": type(exc).__name__, "completed_tools": [], "booking": None, "tokens": None}
            status = "error"
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        crew_total_ms += elapsed
        crew_runs.append({"query": query, "status": status, "latency_ms": elapsed, **result})

    lg_loc = len((ROOT / "mas_langgraph.py").read_text(encoding="utf-8").splitlines())
    crew_loc = len((ROOT / "mas_crewai.py").read_text(encoding="utf-8").splitlines())

    payload = {
        "queries_count": len(_QUERIES),
        "langgraph": {
            "loc": lg_loc,
            "total_latency_ms": round(lg_total_ms, 2),
            "avg_latency_ms": round(lg_total_ms / len(_QUERIES), 2),
            "tokens": sum(r["tokens"] for r in lg_runs) if all(r.get("tokens") for r in lg_runs) else None,
            "runs": lg_runs,
        },
        "crewai": {
            "loc": crew_loc,
            "total_latency_ms": round(crew_total_ms, 2),
            "avg_latency_ms": round(crew_total_ms / len(_QUERIES), 2),
            "tokens": sum(r["tokens"] for r in crew_runs) if all(r.get("tokens") for r in crew_runs) else None,
            "runs": crew_runs,
        },
        "comparison": {
            "loc_ratio_lg_vs_crew": round(lg_loc / crew_loc, 2) if crew_loc else None,
            "latency_ratio_lg_vs_crew": round(lg_total_ms / crew_total_ms, 2) if crew_total_ms else None,
            "note": (
                "Реальна модель. "
                "З ключем: LangGraph використовує SqliteSaver + interrupt/Command, "
                "CrewAI — Process.sequential з verbosity=False."
            ),
        },
    }
    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "comparison.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def main() -> None:
    payload = benchmark()
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
