"""Демо Task 3: agentic RAG - коли агент обирає search_knowledge самостійно."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .knowledge import seed_knowledge_base
from .plan_execute import build_graph, initial_state


RUNS_DIR = Path(__file__).resolve().parent / "runs"


def run_demo() -> list[dict]:
    seed_knowledge_base()
    app = build_graph()

    scenarios = [
        {
            "id": "reference_only",
            "query": "Чи потрібна віза до Італії і який туристичний збір у Римі?",
            "expected_tools": ["search_knowledge"],
            "expected_doc_ids": ["visa_eu_etias"],
        },
        {
            "id": "calculation_only",
            "query": "Конвертуй 500 EUR у UAH.",
            "expected_tools": ["convert_currency"],
            "expected_doc_ids": [],
        },
        {
            "id": "weather_only",
            "query": "Яка погода в Парижі на 2 дні?",
            "expected_tools": ["get_weather"],
            "expected_doc_ids": [],
        },
        {
            "id": "mixed",
            "query": (
                "Спочатку знайди у базі знань туристичні податки на проживання в Барселоні, "
                "потім через інструмент розрахунку бюджету оціни бюджет на 3 дні для 2 осіб."
            ),
            "expected_tools": ["search_knowledge", "estimate_trip_budget"],
            "expected_doc_ids": ["barcelona_city_tax"],
        },
    ]

    # Унікальний суфікс для кожного запуску — уникаємо кешованого стану.
    run_ts = int(time.time())
    outputs: list[dict] = []
    for scenario in scenarios:
        thread_id = f"rag-{scenario['id']}-{run_ts}"
        config = {"recursion_limit": 40, "configurable": {"thread_id": thread_id}}
        result = app.invoke(initial_state(scenario["query"]), config=config)
        actual_tools_set = {event["tool"] for event in result.get("tool_history", []) if "tool" in event}
        expected = sorted(scenario["expected_tools"])
        actual_tools = sorted(actual_tools_set)
        results_text = "\n".join(result.get("results", [])).lower()
        docs_ok = all(doc_id in results_text for doc_id in scenario["expected_doc_ids"])
        tools_ok = all(tool_name in actual_tools_set for tool_name in expected)
        passed = tools_ok and docs_ok
        outputs.append(
            {
                "id": scenario["id"],
                "query": scenario["query"],
                "expected_tools": scenario["expected_tools"],
                "actual_tools": actual_tools,
                "expected_doc_ids": scenario["expected_doc_ids"],
                "docs_check": docs_ok,
                "tools_check": tools_ok,
                "status": "PASS" if passed else "FAIL",
                "retries": 0,
                "results_tail": result.get("results", [])[-2:],
            }
        )
    return outputs


def main() -> None:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    outputs = run_demo()
    target = RUNS_DIR / "rag_decisions.json"
    target.write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Agentic RAG Demo ===")
    for item in outputs:
        print(f"\n[{item['id']}]")
        print(f"Expected: {item['expected_tools']}")
        print(f"Actual:   {item['actual_tools']}")
        if item["expected_doc_ids"]:
            print(f"Expected docs: {item['expected_doc_ids']}")
            print(f"Docs check:    {item['docs_check']}")
        print(f"Status:   {item['status']}")
        print(f"Retries:  {item['retries']}")
    print(f"\nSaved: {target}")


if __name__ == "__main__":
    main()
