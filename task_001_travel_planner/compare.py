"""Порівняння ReAct vs Plan-and-Execute на одній задачі."""

from __future__ import annotations

import time

from .demos.common import dump_json
from .plan_execute import build_plan_execute_graph, initial_plan_state
from .react_agent import build_react_graph, initial_react_state


def _quality_score(answer: str) -> dict[str, bool]:
    text = answer.lower()
    checks = {
        "has_weather": ("погод" in text) or ("°c" in text),
        "has_attractions": ("місц" in text) or ("саграда" in text) or ("музей" in text),
        "has_budget_uah": ("бюджет" in text) and ("uah" in text or "грн" in text or "грив" in text),
        "has_route": ("день 1" in text) or ("маршрут" in text),
    }
    return checks


def main() -> None:
    query = (
        "Сплануй триденну подорож до Барселони для двох осіб: з'ясуй погоду, знайди 5 визначних місць, "
        "порахуй приблизний бюджет у гривнях, запропонуй маршрут по днях."
    )

    react = build_react_graph()
    t0 = time.monotonic()
    react_result = react.invoke(initial_react_state(query))
    react_sec = round(time.monotonic() - t0, 3)
    react_answer = str(react_result["messages"][-1].content)
    react_checks = _quality_score(react_answer)

    pe = build_plan_execute_graph()
    t1 = time.monotonic()
    pe_result = pe.invoke(initial_plan_state(query))
    pe_sec = round(time.monotonic() - t1, 3)
    pe_answer = str(pe_result.get("final_answer") or pe_result["messages"][-1].content)
    pe_checks = _quality_score(pe_answer)

    payload = {
        "query": query,
        "react": {
            "seconds": react_sec,
            "steps": react_result.get("step_count", 0),
            "answer": react_answer,
            "quality_checks": react_checks,
            "quality_score": sum(1 for ok in react_checks.values() if ok),
        },
        "plan_execute": {
            "seconds": pe_sec,
            "steps": pe_result.get("current_step", 0),
            "answer": pe_answer,
            "quality_checks": pe_checks,
            "quality_score": sum(1 for ok in pe_checks.values() if ok),
        },
    }
    print(dump_json("react_vs_plan_execute.json", payload))


if __name__ == "__main__":
    main()

