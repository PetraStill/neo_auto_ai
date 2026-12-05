"""Демо Plan-and-Execute агента."""

from __future__ import annotations

from .common import dump_json
from ..config import build_llm
from ..plan_execute import build_plan_execute_graph, initial_plan_state


def main() -> None:
    llm = build_llm()
    app = build_plan_execute_graph(llm=llm)
    query = (
        "Сплануй триденну подорож до Барселони для двох осіб: "
        "з'ясуй погоду, знайди 5 визначних місць, порахуй приблизний бюджет у гривнях "
        "та запропонуй маршрут по днях."
    )
    result = app.invoke(initial_plan_state(query))
    out = {
        "query": query,
        "goal": result.get("goal"),
        "plan": result.get("plan"),
        "current_step": result.get("current_step"),
        "results": result.get("results"),
        "completed": result.get("completed"),
        "final_answer": result.get("final_answer"),
    }
    path = dump_json("plan_execute_demo.json", out)
    print(path)


if __name__ == "__main__":
    main()

