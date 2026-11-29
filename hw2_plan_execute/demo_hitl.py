"""Демо Task 4: HITL approve/edit/reject + pause/resume між процесами."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from langgraph.types import Command
from langgraph.graph import END, START, StateGraph

from .plan_execute import open_checkpointer
from .hitl import human_review_node


RUNS_DIR = Path(__file__).resolve().parent / "runs"
DB_PATH = Path(__file__).resolve().parent / "agent_state.db"


def _build_hitl_only_app(checkpointer):
    graph = StateGraph(dict)
    graph.add_node("human_review", human_review_node)
    graph.add_edge(START, "human_review")
    graph.add_edge("human_review", END)
    return graph.compile(checkpointer=checkpointer)


def _hitl_initial_state() -> dict[str, Any]:
    return {
        "messages": [],
        "goal": "Демо HITL для ризикового tool",
        "plan": ["Забронювати готель за параметрами користувача"],
        "current_step": 0,
        "results": [],
        "completed": False,
        "approval_log": [],
        "replan_count": 0,
        "final_answer": "",
        "tool_history": [],
        "pending_action": {
            "name": "book_hotel",
            "args": {
                "city": "Paris",
                "hotel_name": "Hotel Lumiere",
                "check_in": "2027-03-10",
                "nights": 3,
                "guests": 2,
                "total_cost": 450.0,
            },
            "step_text": "Забронювати готель у Парижі",
        },
    }


def _extract_interrupt_payload(app, config: dict[str, Any]) -> dict[str, Any]:
    snapshot = app.get_state(config)
    if snapshot.tasks:
        for task in snapshot.tasks:
            interrupts = getattr(task, "interrupts", None)
            if interrupts:
                return interrupts[0].value
    return {}


def _save_result(filename: str, payload: dict[str, Any]) -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    target = RUNS_DIR / filename
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return target


def _approve_payload(scenario: str) -> dict[str, Any]:
    if scenario == "approve":
        return {"decision": "approve", "approver_id": "ops_manager_01"}
    if scenario == "reject":
        return {
            "decision": "reject",
            "approver_id": "ops_manager_01",
            "reason": "Занадто дорога пропозиція.",
        }
    if scenario == "edit":
        return {
            "decision": "edit",
            "approver_id": "ops_manager_01",
            "edits": {"nights": 2, "total_cost": 320.0},
        }
    raise ValueError(f"Невідомий сценарій: {scenario}")


def run_scenario(scenario: str) -> None:
    saver, conn = open_checkpointer(str(DB_PATH))
    app = _build_hitl_only_app(checkpointer=saver)
    config = {"configurable": {"thread_id": f"hitl-{scenario}"}, "recursion_limit": 50}

    app.invoke(_hitl_initial_state(), config=config)
    interrupt_payload = _extract_interrupt_payload(app, config)

    if not interrupt_payload:
        print("Interrupt не спрацював. Перевірте стан checkpointer/thread_id.")
        conn.close()
        return

    if scenario == "interactive":
        print("Interrupt payload:")
        print(json.dumps(interrupt_payload, ensure_ascii=False, indent=2))
        decision = input("Decision [approve/edit/reject]: ").strip().lower()
        if decision == "approve":
            resume_payload = {"decision": "approve", "approver_id": "interactive_user"}
        elif decision == "edit":
            nights = int(input("New nights: ").strip())
            resume_payload = {
                "decision": "edit",
                "approver_id": "interactive_user",
                "edits": {"nights": nights},
            }
        else:
            reason = input("Reject reason: ").strip()
            resume_payload = {
                "decision": "reject",
                "approver_id": "interactive_user",
                "reason": reason or "Без причини",
            }
    else:
        resume_payload = _approve_payload(scenario)

    final_state = app.invoke(Command(resume=resume_payload), config=config)
    saved = _save_result(
        f"hitl_{scenario}.json",
        {
            "scenario": scenario,
            "interrupt": interrupt_payload,
            "resume_payload": resume_payload,
            "results": final_state.get("results", []),
            "approval_log": final_state.get("approval_log", []),
            "tool_history": final_state.get("tool_history", []),
            "completed": final_state.get("completed", False),
        },
    )
    conn.close()
    print(f"Saved: {saved}")


def run_pause(thread_id: str) -> None:
    saver, conn = open_checkpointer(str(DB_PATH))
    app = _build_hitl_only_app(checkpointer=saver)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}

    app.invoke(_hitl_initial_state(), config=config)
    interrupt_payload = _extract_interrupt_payload(app, config)
    saved = _save_result(
        "hitl_pause.json",
        {"thread_id": thread_id, "interrupt": interrupt_payload, "status": "paused"},
    )
    conn.close()
    print(f"Paused and saved: {saved}")


def run_resume(thread_id: str, decision: str) -> None:
    saver, conn = open_checkpointer(str(DB_PATH))
    app = _build_hitl_only_app(checkpointer=saver)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}

    payload = _approve_payload(decision)
    final_state = app.invoke(Command(resume=payload), config=config)
    saved = _save_result(
        "hitl_resume.json",
        {
            "thread_id": thread_id,
            "resume_payload": payload,
            "results": final_state.get("results", []),
            "approval_log": final_state.get("approval_log", []),
            "tool_history": final_state.get("tool_history", []),
        },
    )
    conn.close()
    print(f"Resumed and saved: {saved}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo HITL сценаріїв.")
    parser.add_argument(
        "--scenario",
        choices=["approve", "reject", "edit", "interactive"],
        help="Однопроцесний сценарій approve/reject/edit/interactive.",
    )
    parser.add_argument("--phase", choices=["pause", "resume"], help="Крос-процесний сценарій.")
    parser.add_argument("--thread-id", default="hitl-cross-process")
    parser.add_argument("--decision", choices=["approve", "reject", "edit"], default="approve")
    args = parser.parse_args()

    if args.phase:
        if args.phase == "pause":
            run_pause(args.thread_id)
        else:
            run_resume(args.thread_id, args.decision)
        return

    if not args.scenario:
        raise ValueError("Передайте --scenario або --phase.")
    run_scenario(args.scenario)


if __name__ == "__main__":
    main()
