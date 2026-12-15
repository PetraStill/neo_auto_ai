"""Спільний сценарій і консольне погодження."""

import argparse
import json
import os
from pathlib import Path
import sys
import time

from .guardrails import output_guardrail

DEMO_QUERY = (
    "Планую подорож у Лісабон з 2027-03-11 до 2027-03-13. "
    "Покажи погоду на дату приїзду й історичні пам'ятки. "
    "Конвертуй бюджет 600 EUR у UAH. "
    "Без бронювання."
)


BOOKING_QUERY = DEMO_QUERY.replace("Без бронювання.", "Забронюй Lisbon Riverside Hotel за 420 EUR.")


def query_from_cli() -> str:
    parser = argparse.ArgumentParser(description="Travel Planner MAS з OpenAI і FastMCP.")
    parser.add_argument("--booking", action="store_true", help="Додати до демонстрації заявку на бронювання.")
    return BOOKING_QUERY if parser.parse_args().booking else DEMO_QUERY


def ask_human(request: dict) -> bool:
    prompt = output_guardrail(
        f"Схвалити {request['hotel']} ({request['dates']}) за "
        f"{request['total_cost']} {request['currency']}? [так/ні] "
    )
    print(prompt, file=sys.__stderr__, end="", flush=True)
    return sys.stdin.readline().strip().casefold() == "так"


def model_cli(run) -> None:
    start = time.perf_counter()
    try:
        result = run()
    except Exception as error:
        # Звіти зберігають лише клас помилки й HTTP-статус провайдера.
        result = {"status": "failed", "error_type": type(error).__name__}
        if isinstance(getattr(error, "status_code", None), int):
            result["http_status"] = error.status_code
        if type(error) is RuntimeError and str(error).startswith("Задайте змінну середовища "):
            result["reason"] = str(error)
    result["time_sec"] = round(time.perf_counter() - start, 3)
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    report_file = os.getenv("TRAVEL_RESULT_FILE")
    if report_file:
        Path(report_file).write_text(payload, encoding="utf-8")
    print(payload, end="")
    if result["status"] != "ok":
        raise SystemExit(1)
