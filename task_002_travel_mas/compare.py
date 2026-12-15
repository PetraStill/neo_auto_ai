"""Запускає той самий сценарій у двох середовищах і записує фактичні метрики."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .demo_case import DEMO_QUERY

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"
EXPECTED_TOOLS = {"weather_lookup", "attraction_search", "currency_convert"}


def benchmark(crew_python: str) -> dict:
    RUNS_DIR.mkdir(exist_ok=True)
    records = {}
    for framework, executable in (("langgraph", sys.executable), ("crewai", crew_python)):
        module = f"task_002_travel_mas.mas_{framework}"
        with TemporaryDirectory(prefix="travel_compare_") as folder:
            report = Path(folder) / "report.json"
            process = subprocess.run(
                [executable, "-m", module], cwd=ROOT.parent, env={**os.environ, "TRAVEL_RESULT_FILE": str(report)},
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=300, check=False,
            )
            try:
                result = json.loads(report.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                result = {"status": "failed", "error_type": "InvalidDemoReport"}
        (RUNS_DIR / f"{framework}_run_output.txt").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
        )
        records[framework] = {
            "exit_code": process.returncode,
            "loc": len((ROOT / f"mas_{framework}.py").read_text(encoding="utf-8").splitlines()),
            **result,
        }

    comparable = all(
        item["exit_code"] == 0 and item["status"] == "ok" and (item.get("tokens") or 0) > 0
        and set(item.get("completed_tools", [])) == EXPECTED_TOOLS
        and item.get("booking") is None
        for item in records.values()
    ) and records["langgraph"]["answer"] == records["crewai"]["answer"]
    return {"query": DEMO_QUERY, "comparable_successful_runs": comparable, **records}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crew-python", required=True, type=lambda s: str(Path(s).absolute()))
    args = parser.parse_args()
    data = benchmark(args.crew_python)
    report = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    (RUNS_DIR / "comparison.json").write_text(report, encoding="utf-8")
    print(report, end="")
    if not data["comparable_successful_runs"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
