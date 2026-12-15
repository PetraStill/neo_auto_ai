"""Запускає один реальний кейс та експортує вкладені runs з API LangSmith."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import time
from uuid import uuid4

from langsmith import Client, trace, tracing_context
from langsmith.utils import LangSmithNotFoundError

from .demo_case import DEMO_QUERY, model_cli
from .settings import load_settings, require_env

RUNS_DIR = Path(__file__).resolve().parent / "runs"
EXPECTED_TOOLS = {"weather_lookup", "attraction_search", "currency_convert"}
AGENTS = {
    "langgraph": {"research", "budget"},
    "crewai": {"Research Agent", "Budget Agent"},
}


def _flatten(run):
    yield run
    for child in run.child_runs or []:
        yield from _flatten(child)


def _service_export(client: Client, run_id, framework: str) -> dict:
    client.flush()
    for attempt in range(12):
        try:
            root = client.read_run(run_id, load_child_runs=True)
        except LangSmithNotFoundError:
            root = None
        if root:
            by_id = {run.id: run for run in _flatten(root)}

            def under_agent(run):
                while run.parent_run_id in by_id:
                    run = by_id[run.parent_run_id]
                    if run.name in AGENTS[framework]:
                        return True
                return False

            tools = {run.name for run in by_id.values() if run.run_type == "tool" and under_agent(run)}
            model_nested = any(run.run_type == "llm" and under_agent(run) for run in by_id.values())
            if EXPECTED_TOOLS <= tools and model_nested and root.end_time:
                return {
                    "source": "LangSmith API",
                    "trace_url": client.get_run_url(run=root),
                    "trace_id": str(root.id),
                    "runs": [{
                        "id": str(run.id),
                        "parent_run_id": str(run.parent_run_id) if run.parent_run_id else None,
                        "name": run.name,
                        "run_type": run.run_type,
                        "start": run.start_time.isoformat() if run.start_time else None,
                        "end": run.end_time.isoformat() if run.end_time else None,
                        "total_tokens": run.total_tokens,
                    } for run in by_id.values()],
                }
        if attempt < 11:
            time.sleep(2)
    raise RuntimeError("LangSmith не повернув повну вкладену трасу.")


def run_traced(framework: str) -> dict:
    load_settings()
    require_env("OPENAI_API_KEY")
    api_key = require_env("LANGSMITH_API_KEY")
    project = os.getenv("LANGSMITH_PROJECT", "task_002_travel")
    client = Client(api_key=api_key, hide_inputs=True, hide_outputs=True)
    run_id = uuid4()
    with tracing_context(enabled=True, client=client, project_name=project):
        with trace(f"travel_{framework}", run_type="chain", run_id=run_id) as root:
            if framework == "langgraph":
                from .mas_langgraph import run_demo
                result = asyncio.run(run_demo(DEMO_QUERY))
            else:
                from .mas_crewai import run_crewai
                result = run_crewai(DEMO_QUERY)
            root.end(outputs={"status": result["status"]})
    if result["status"] != "ok":
        return result
    exported = _service_export(client, run_id, framework)
    RUNS_DIR.mkdir(exist_ok=True)
    path = RUNS_DIR / f"trace_{framework}.json"
    path.write_text(json.dumps(exported, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {**result, "trace_file": str(path.relative_to(RUNS_DIR.parent)), "trace_id": exported["trace_id"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("framework", choices=tuple(AGENTS))
    args = parser.parse_args()
    model_cli(lambda: run_traced(args.framework))


if __name__ == "__main__":
    main()
