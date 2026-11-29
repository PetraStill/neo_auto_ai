"""Демо Task 2: persistence через SqliteSaver (start/resume/threads)."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from .knowledge import seed_knowledge_base
from .plan_execute import build_graph, initial_state, open_checkpointer


RUNS_DIR = Path(__file__).resolve().parent / "runs"
DB_PATH = Path(__file__).resolve().parent / "agent_state.db"


def _to_jsonable(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


def _save_log(name: str, payload: dict[str, Any]) -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    target = RUNS_DIR / name
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return target


def run_phase_start(thread_id: str) -> None:
    seed_knowledge_base()
    saver, conn = open_checkpointer(str(DB_PATH))
    app = build_graph(checkpointer=saver)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 40}
    existing = app.get_state(config)
    if existing.values:
        conn.close()
        raise ValueError(
            f"Thread '{thread_id}' вже має стан. Використайте новий --thread-id для чистого запуску start."
        )

    event_count = 0
    for event in app.stream(
        initial_state("Склади маршрут до Парижа з бюджетом, конвертацією і порадою про музеї."),
        config=config,
        stream_mode="updates",
    ):
        event_count += 1
        print(f"event[{event_count}] -> {list(event.keys())}")
        if event_count >= 2:
            print("Імітація аварійної зупинки після двох оновлень.")
            break

    snapshot = app.get_state(config)
    log_path = _save_log(
        "persistence_start.json",
        {
            "phase": "start",
            "thread_id": thread_id,
            "event_count": event_count,
            "restored_current_step": snapshot.values.get("current_step"),
            "restored_plan": snapshot.values.get("plan"),
            "next_nodes": list(snapshot.next),
        },
    )
    conn.close()
    print(f"Saved: {log_path}")


def run_phase_resume(thread_id: str) -> None:
    seed_knowledge_base()
    saver, conn = open_checkpointer(str(DB_PATH))
    app = build_graph(checkpointer=saver)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 40}

    before = app.get_state(config)
    resumed_state = app.invoke(None, config=config)
    history = list(app.get_state_history(config))

    log_path = _save_log(
        "persistence_resume.json",
        {
            "phase": "resume",
            "thread_id": thread_id,
            "before_resume": {
                "current_step": before.values.get("current_step"),
                "plan": before.values.get("plan"),
                "results": before.values.get("results"),
                "next_nodes": list(before.next),
            },
            "after_resume": {
                "current_step": resumed_state.get("current_step"),
                "completed": resumed_state.get("completed"),
                "results_count": len(resumed_state.get("results", [])),
                "final_answer": resumed_state.get("final_answer", ""),
            },
            "history_size": len(history),
            "history_head": [_to_jsonable(h.metadata) for h in history[:3]],
        },
    )
    conn.close()
    print(f"Saved: {log_path}")


def run_phase_threads(thread_id_1: str, thread_id_2: str) -> None:
    seed_knowledge_base()
    saver, conn = open_checkpointer(str(DB_PATH))
    app = build_graph(checkpointer=saver)

    cfg1 = {"configurable": {"thread_id": thread_id_1}, "recursion_limit": 40}
    cfg2 = {"configurable": {"thread_id": thread_id_2}, "recursion_limit": 40}

    app.invoke(initial_state("Яка погода в Римі?"), config=cfg2)
    st1 = app.get_state(cfg1)
    st2 = app.get_state(cfg2)

    try:
        all_threads = [str(item.config) for item in saver.list(None)]  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001
        all_threads = ["list(None) is not supported by this saver version"]

    log_path = _save_log(
        "persistence_threads.json",
        {
            "phase": "threads",
            "thread_1": {
                "id": thread_id_1,
                "current_step": st1.values.get("current_step"),
                "goal": st1.values.get("goal"),
            },
            "thread_2": {
                "id": thread_id_2,
                "current_step": st2.values.get("current_step"),
                "goal": st2.values.get("goal"),
            },
            "saver_threads_listing": all_threads,
        },
    )
    conn.close()
    print(f"Saved: {log_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo persistence сценаріїв.")
    parser.add_argument("--phase", choices=["start", "resume", "threads"], required=True)
    parser.add_argument(
        "--thread-id",
        default="",
        help="Thread ID для start/resume або першої сесії у threads (рекомендується задати явно).",
    )
    parser.add_argument(
        "--thread-id-2",
        default="persist-demo-002",
        help="Другий thread ID для перевірки незалежності у phase=threads.",
    )
    args = parser.parse_args()
    thread_id = args.thread_id.strip() or f"persist-demo-{int(time.time())}"
    thread_id_2 = args.thread_id_2.strip() or f"{thread_id}-2"

    if args.phase == "start":
        print(f"Using thread_id={thread_id}")
        run_phase_start(thread_id)
    elif args.phase == "resume":
        print(f"Using thread_id={thread_id}")
        run_phase_resume(thread_id)
    else:
        print(f"Using thread_id_1={thread_id}, thread_id_2={thread_id_2}")
        run_phase_threads(thread_id, thread_id_2)


if __name__ == "__main__":
    main()
