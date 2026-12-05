"""Генерація mermaid-діаграм для ReAct та Plan-and-Execute графів."""

from __future__ import annotations

from pathlib import Path

from ..plan_execute import build_plan_execute_graph
from ..react_agent import build_react_graph


def main() -> None:
    react = build_react_graph()
    pe = build_plan_execute_graph()
    react_mermaid = react.get_graph().draw_mermaid()
    pe_mermaid = pe.get_graph().draw_mermaid()

    content = (
        "# Graphs\n\n"
        "## ReAct\n\n"
        "```mermaid\n"
        f"{react_mermaid}\n"
        "```\n\n"
        "## Plan-and-Execute\n\n"
        "```mermaid\n"
        f"{pe_mermaid}\n"
        "```\n"
    )
    target = Path(__file__).resolve().parents[1] / "graphs.md"
    target.write_text(content, encoding="utf-8")
    print(target.relative_to(Path(__file__).resolve().parents[1]))


if __name__ == "__main__":
    main()

