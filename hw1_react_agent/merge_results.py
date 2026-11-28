"""Об'єднання кількох test_results JSON у один фінальний файл.

Приклад:
python merge_results.py \
  --inputs results/tc001.json results/tc002.json results/tc003.json \
           results/tc004.json results/tc005.json \
  --output test_results.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TEST_ORDER = ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"]


def _safe_read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "results" not in data or not isinstance(data["results"], list):
        raise ValueError(f"Файл {path} не містить коректного масиву results.")
    return data


def merge_results(input_paths: list[Path]) -> dict[str, Any]:
    merged_by_test_id: dict[str, dict[str, Any]] = {}
    run_sources: list[dict[str, Any]] = []
    duplicate_test_ids: list[str] = []

    for path in input_paths:
        payload = _safe_read_json(path)
        run_sources.append(
            {
                "file": str(path),
                "provider_mode": payload.get("provider_mode"),
                "provider": payload.get("provider"),
                "model": payload.get("model"),
                "provider_error": payload.get("provider_error"),
                "results_count": len(payload.get("results", [])),
            }
        )

        for result in payload.get("results", []):
            test_id = result.get("test_id")
            if not test_id:
                continue
            if test_id in merged_by_test_id:
                duplicate_test_ids.append(test_id)
            # Останній файл у списку має пріоритет, якщо дублікати дозволені.
            merged_by_test_id[test_id] = result

    merged_results = list(merged_by_test_id.values())
    merged_results.sort(
        key=lambda item: TEST_ORDER.index(item["test_id"])
        if item.get("test_id") in TEST_ORDER
        else 999
    )

    providers = sorted({(r.get("provider"), r.get("model")) for r in merged_results if r.get("provider") or r.get("model")})
    missing_cases = [case_id for case_id in TEST_ORDER if case_id not in merged_by_test_id]
    has_inconsistent_provider_model = len(providers) > 1
    validation = {
        "missing_cases": missing_cases,
        "duplicate_test_ids": sorted(set(duplicate_test_ids)),
        "provider_model_variants": [{"provider": provider, "model": model} for provider, model in providers],
        "provider_model_inconsistent": has_inconsistent_provider_model,
    }

    return {
        "merged_at": datetime.now(tz=timezone.utc).isoformat(),
        "merged_from_files": [str(p) for p in input_paths],
        "provider_mode": "merged",
        "providers_seen": [
            {"provider": provider, "model": model} for provider, model in providers
        ],
        "source_runs": run_sources,
        "validation": validation,
        "results": merged_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge multiple test_results JSON files.")
    parser.add_argument(
        "--inputs",
        nargs="+",
        required=True,
        help="Список JSON-файлів для об'єднання.",
    )
    parser.add_argument(
        "--output",
        default="test_results_merged.json",
        help="Куди зберегти об'єднаний файл (за замовчуванням test_results_merged.json).",
    )
    parser.add_argument(
        "--allow-issues",
        action="store_true",
        help="Не падати при пропущених кейсах/дублікатах/змішаних provider-model.",
    )
    args = parser.parse_args()

    input_paths = [Path(item) for item in args.inputs]
    for path in input_paths:
        if not path.exists():
            raise FileNotFoundError(f"Файл не знайдено: {path}")

    merged = merge_results(input_paths)
    validation = merged.get("validation", {})
    issues = []
    if validation.get("missing_cases"):
        issues.append(f"missing_cases={validation['missing_cases']}")
    if validation.get("duplicate_test_ids"):
        issues.append(f"duplicate_test_ids={validation['duplicate_test_ids']}")
    if validation.get("provider_model_inconsistent"):
        issues.append("provider_model_inconsistent=true")

    if issues and not args.allow_issues:
        issues_text = "; ".join(issues)
        raise ValueError(
            "Виявлено проблеми у злитті результатів: "
            f"{issues_text}. Повторіть із --allow-issues, якщо це очікувано."
        )

    output_path = Path(args.output)
    output_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Merged {len(input_paths)} files into {output_path} ({len(merged['results'])} test cases)")


if __name__ == "__main__":
    main()
