"""Демо agentic RAG: коли агент викликає search_knowledge."""

from __future__ import annotations

from .common import dump_json
from ..config import build_llm
from ..react_agent import build_react_graph, initial_react_state


def _used_search_knowledge(state: dict) -> bool:
    for event in state.get("trajectory", []):
        calls = event.get("tool_calls", [])
        if "search_knowledge" in calls:
            return True
    return False


def main() -> None:
    llm = build_llm()
    app = build_react_graph(llm=llm)

    cases = [
        {
            "name": "reference",
            "query": "Які правила ETIAS і туристичний податок у Барселоні?",
            "expected_search_knowledge": True,
        },
        {
            "name": "calculation",
            "query": "Порахуй бюджет: готель 300, їжа 120, транспорт 50.",
            "expected_search_knowledge": False,
        },
        {
            "name": "operational",
            "query": "Яка погода у Лісабоні на 2027-03-11?",
            "expected_search_knowledge": False,
        },
    ]

    results = []
    for case in cases:
        state = app.invoke(initial_react_state(case["query"]))
        actual = _used_search_knowledge(state)
        results.append(
            {
                "name": case["name"],
                "query": case["query"],
                "expected_search_knowledge": case["expected_search_knowledge"],
                "actual_search_knowledge": actual,
                "pass": actual == case["expected_search_knowledge"],
                "final_message": str(state["messages"][-1].content),
            }
        )

    path = dump_json("rag_decisions.json", {"cases": results})
    print(path)


if __name__ == "__main__":
    main()

