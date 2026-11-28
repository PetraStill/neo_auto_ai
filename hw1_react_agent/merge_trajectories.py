"""Збирання фінального trajectory.json з уже збережених логів.

Сценарій:
1) Беремо результати з merged/test_results.json (або напряму з runs/*.json).
2) Якщо є детальний трейс для кейсу, використовуємо його.
3) Якщо детального трейс-файлу немає, створюємо summary-траєкторію з test_results.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TEST_ORDER = ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"]


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_summary_trajectory(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "step_number": 1,
            "node_name": "summary_from_test_results",
            "input": result.get("query", ""),
            "output": result.get("actual", ""),
            "tool_calls": result.get("tool_calls", []),
            "status": result.get("status"),
            "completed": result.get("completed"),
            "task_success": result.get("task_success"),
            "elapsed_ms": result.get("elapsed_ms"),
            "source": "test_results_summary",
        }
    ]


def build_trajectory_bundle(
    test_results_path: Path,
    detailed_trajectory_path: Path | None = None,
) -> dict[str, Any]:
    test_payload = _load_json(test_results_path)
    results = test_payload.get("results", [])
    by_test_id = {item.get("test_id"): item for item in results if item.get("test_id")}

    detailed_by_test: dict[str, Any] = {}
    if detailed_trajectory_path and detailed_trajectory_path.exists():
        detailed_by_test = _load_json(detailed_trajectory_path)

    merged_trajectory: dict[str, Any] = {}
    for test_id in TEST_ORDER:
        if test_id not in by_test_id:
            continue
        if test_id in detailed_by_test and isinstance(detailed_by_test[test_id], list):
            merged_trajectory[test_id] = detailed_by_test[test_id]
        else:
            merged_trajectory[test_id] = _build_summary_trajectory(by_test_id[test_id])

    missing_cases = [test_id for test_id in TEST_ORDER if test_id not in merged_trajectory]
    return {
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "from_test_results": str(test_results_path),
        "from_detailed_trajectory": str(detailed_trajectory_path) if detailed_trajectory_path else None,
        "missing_cases": missing_cases,
        "trajectory": merged_trajectory,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build final trajectory.json from saved logs.")
    parser.add_argument(
        "--test-results",
        required=True,
        help="Шлях до test_results.json (merged або повного).",
    )
    parser.add_argument(
        "--detailed-trajectory",
        default=None,
        help="Опційний шлях до існуючого trajectory.json із детальними кроками.",
    )
    parser.add_argument(
        "--output",
        default="trajectory.json",
        help="Куди зберегти фінальний trajectory.json.",
    )
    args = parser.parse_args()

    test_results_path = Path(args.test_results)
    if not test_results_path.exists():
        raise FileNotFoundError(f"Файл не знайдено: {test_results_path}")

    detailed_path = Path(args.detailed_trajectory) if args.detailed_trajectory else None
    payload = build_trajectory_bundle(test_results_path=test_results_path, detailed_trajectory_path=detailed_path)
    output_path = Path(args.output)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Saved trajectory bundle to {output_path} "
        f"({len(payload['trajectory'])} cases, missing={payload['missing_cases']})"
    )


if __name__ == "__main__":
    main()
