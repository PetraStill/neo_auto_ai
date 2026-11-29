"""Демо Task 1: Plan-and-Execute на трьох задачах різної складності."""

from __future__ import annotations

import json
from pathlib import Path

from .knowledge import seed_knowledge_base
from .plan_execute import build_graph, initial_state


RUNS_DIR = Path(__file__).resolve().parent / "runs"


def run_demo() -> list[dict]:
    seed_knowledge_base()
    app = build_graph()

    scenarios = [
        {
            "id": "simple",
            "query": "Використай тільки get_weather: яка погода в Римі на 2 дні?",
        },
        {
            "id": "medium",
            "query": "Оціни бюджет на 3 дні в Барселоні для 2 людей і переведи в UAH.",
        },
        {
            "id": "complex_replan",
            "query": (
                "Склади поїздку до Мадрида на 3 дні з орієнтовним бюджетом. "
                "Якщо Мадрид не підтримується інструментами, використай Барселону як альтернативу "
                "без додаткових уточнень. Параметри фіксовані: 2 особи, comfort=standard, без бронювання."
            ),
        },
    ]

    outputs: list[dict] = []
    for scenario in scenarios:
        state = app.invoke(
            initial_state(scenario["query"]),
            config={"recursion_limit": 40},
        )
        tool_events = [event for event in state.get("tool_history", []) if isinstance(event, dict)]
        actual_tools = sorted({event["tool"] for event in tool_events if "tool" in event})

        def _has_success(tool_name: str, predicate=None) -> bool:
            for event in tool_events:
                if event.get("tool") != tool_name:
                    continue
                if event.get("success") is not True:
                    continue
                if predicate is None or predicate(event.get("args", {})):
                    return True
            return False

        if scenario["id"] == "simple":
            passed = _has_success("get_weather", lambda args: str(args.get("city", "")).lower() == "rome")
        elif scenario["id"] == "medium":
            passed = _has_success(
                "estimate_trip_budget",
                lambda args: str(args.get("city", "")).lower() == "barcelona"
                and int(args.get("days", 0)) == 3
                and int(args.get("travelers", 0)) == 2,
            ) and _has_success(
                "convert_currency",
                lambda args: str(args.get("to_currency", "")).upper() == "UAH",
            )
        else:
            passed = _has_success("estimate_trip_budget") and (
                _has_success("search_knowledge") or _has_success("search_attractions")
            )
        outputs.append(
            {
                "id": scenario["id"],
                "query": scenario["query"],
                "goal": state.get("goal", ""),
                "plan": state.get("plan", []),
                "results": state.get("results", []),
                "replan_count": state.get("replan_count", 0),
                "completed": state.get("completed", False),
                "final_answer": state.get("final_answer", ""),
                "actual_tools": actual_tools,
                "status": "PASS" if passed else "FAIL",
            }
        )
    return outputs


def main() -> None:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    outputs = run_demo()
    output_path = RUNS_DIR / "plan_execute_demo.json"
    output_path.write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Plan-and-Execute Demo ===")
    for item in outputs:
        print(f"\n[{item['id']}] completed={item['completed']}, replans={item['replan_count']}")
        print(f"Goal: {item['goal']}")
        print(f"Plan steps: {len(item['plan'])}")
        print(f"Tools: {item['actual_tools']}")
        print(f"Status: {item['status']}")
        if item["results"]:
            print(f"Last result: {item['results'][-1]}")
    print(f"\nSaved: {output_path}")


if __name__ == "__main__":
    main()
