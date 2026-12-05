"""Демо ReAct-агента для варіанта Travel Planner."""

from __future__ import annotations

from .common import dump_json
from ..config import build_llm
from ..react_agent import build_react_graph, initial_react_state, save_trajectory


def main() -> None:
    llm = build_llm()
    app = build_react_graph(llm=llm)
    query = (
        "Сплануй 3-денну поїздку до Барселони для двох осіб: дізнайся погоду, "
        "знайди 5 визначних місць і порахуй орієнтовний бюджет у гривнях."
    )
    state = initial_react_state(query)
    result = app.invoke(state)
    final_message = str(result["messages"][-1].content)
    save_trajectory(result, str((__import__("pathlib").Path(__file__).resolve().parents[1] / "trajectory.json")))
    out = {
        "query": query,
        "final_message": final_message,
        "steps": result.get("step_count"),
        "stop_reason": result.get("stop_reason", ""),
        "trajectory_events": len(result.get("trajectory", [])),
    }
    path = dump_json("react_demo.json", out)
    print(path)


if __name__ == "__main__":
    main()

