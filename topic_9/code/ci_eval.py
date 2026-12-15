import argparse
import json
import os
from pathlib import Path

from deepeval import evaluate
from deepeval.metrics import AnswerRelevancyMetric, GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

ITEM_THRESHOLD = 0.85
CORRECTNESS_THRESHOLD = 0.7
PASS_RATE_THRESHOLD = 0.90
METRIC_COUNT = 2

def load_test_cases(path: Path) -> list[LLMTestCase]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Очікувався непорожній JSON-масив тестових випадків.")
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) for key in ("input", "actual_output", "expected_output")
        ):
            raise ValueError("Кожен тестовий випадок має містити три текстові поля.")
    return [LLMTestCase(input=row["input"], actual_output=row["actual_output"],
                        expected_output=row["expected_output"]) for row in rows]

def build_metrics(model: str) -> list:
    # Релевантність відповідає на запитання "чи по темі?". Правильність звіряє факти
    # з expected_output. Релевантна відповідь може бути хибною, тому потрібні обидві.
    relevancy = AnswerRelevancyMetric(threshold=ITEM_THRESHOLD, model=model)
    correctness = GEval(
        name="Correctness",
        evaluation_steps=[
            "Зіставити факти у фактичній відповіді з еталонною.",
            "Суттєво знизити оцінку за факти, що суперечать еталону або змінюють його зміст.",
            "Не карати за інше формулювання, якщо зміст збігається з еталоном.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=CORRECTNESS_THRESHOLD, model=model,
    )
    return [relevancy, correctness]

def assess_results(expected_count: int, test_results: list) -> tuple[bool, float]:
    if expected_count <= 0 or len(test_results) != expected_count:
        return False, 0.0
    # Кожен випадок мусить мати результат обох метрик без помилок оцінювача.
    if any(len(result.metrics_data or []) != METRIC_COUNT
           or any(m.error for m in result.metrics_data)
           for result in test_results):
        return False, 0.0
    # Випадок успішний, лише коли пройшли обидві метрики: релевантність і правильність.
    rate = sum(all(m.success is True for m in result.metrics_data)
               for result in test_results) / expected_count
    return rate >= PASS_RATE_THRESHOLD, rate

def main() -> int:
    parser = argparse.ArgumentParser(description="Перевірка релевантності й правильності перед розгортанням.")
    parser.add_argument("dataset", type=Path)
    cases = load_test_cases(parser.parse_args().dataset)
    metrics = build_metrics(os.environ["OPENAI_JUDGE_MODEL"])
    results = evaluate(test_cases=cases, metrics=metrics)
    passed, rate = assess_results(len(cases), results.test_results)
    print(f"{'PASS' if passed else 'FAIL'}: частка випадків, що пройшли обидві метрики, {rate:.0%}")
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
