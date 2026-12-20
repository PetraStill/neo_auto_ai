"""Observability helper: запуск демо та експорт trace-метаданих LangSmith."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from uuid import uuid4

from langsmith import Client

from .config import load_settings
from .mas_langgraph import compile_app

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"


def main() -> None:
    load_settings()
    os.environ["LANGSMITH_TRACING"] = os.getenv("LANGSMITH_TRACING", "true")
    api_key = os.getenv("LANGSMITH_API_KEY", "").strip()
    if not api_key:
        payload = {
            "project": os.getenv("LANGSMITH_PROJECT", "hw3-mas-travel"),
            "status": "skipped",
            "reason": "LANGSMITH_API_KEY is not set",
            "traces": [],
        }
        RUNS_DIR.mkdir(exist_ok=True)
        (RUNS_DIR / "langsmith_traces.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    os.environ["LANGSMITH_API_KEY"] = api_key
    os.environ["LANGSMITH_PROJECT"] = os.getenv("LANGSMITH_PROJECT", "hw3-mas-travel")

    from .mas_langgraph import _state_defaults
    from langchain_core.tracers.langchain import wait_for_all_tracers
    run_id = uuid4()
    query = "Перевір правила ETIAS та порахуй бюджет і конвертуй 500 EUR у UAH для Парижа."
    state = compile_app().invoke(_state_defaults(query,str(run_id)),
        config={"run_id":run_id,"configurable":{"thread_id":str(run_id)}})
    wait_for_all_tracers()
    client = Client()
    for attempt in range(10):
        time.sleep(2)
        root = client.read_run(run_id,load_child_runs=True)
        if root.total_tokens and root.end_time:
            break
    nodes = sorted([r for r in root.child_runs if r.parent_run_id==root.id],key=lambda r:r.start_time)
    payload = dict(id=str(run_id),url=client.get_run_url(run=root),
        seconds=(root.end_time-root.start_time).total_seconds(),tokens=root.total_tokens,
        nodes=[dict(name=r.name,seconds=(r.end_time-r.start_time).total_seconds(),tokens=r.total_tokens) for r in nodes],
        answer=state["final_answer"],trajectory=state["trajectory"])
    (RUNS_DIR/"langsmith_traces.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
