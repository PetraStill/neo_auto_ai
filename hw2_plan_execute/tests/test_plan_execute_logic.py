from __future__ import annotations

from langchain_core.messages import HumanMessage

from hw2_plan_execute.plan_execute import _goal_coverage, _extract_goal_requirements


def test_extract_requirements_handles_inflected_forms() -> None:
    # "Барселоні" (дав. відм.), "оцін" (оціни), "збір" (туристичний збір)
    req = _extract_goal_requirements(
        "Знайди туристичні збори у Барселоні і оціни бюджет на 3 дні для 2 осіб"
    )
    assert req["needs_budget"] is True
    assert req["needs_reference"] is True


def test_goal_coverage_ignores_failed_conversion() -> None:
    state = {
        "messages": [HumanMessage(content="Оціни бюджет і переведи в UAH")],
        "goal": "Оціни бюджет і переведи в UAH",
        "plan": [],
        "current_step": 1,
        "results": [],
        "completed": False,
        "pending_action": None,
        "approval_log": [],
        "replan_count": 0,
        "final_answer": "",
        "tool_history": [
            {
                "tool": "estimate_trip_budget",
                "args": {"city": "Barcelona", "days": 3, "travelers": 2, "comfort": "standard"},
                "result": "ok",
                "success": True,
            },
            {
                "tool": "convert_currency",
                "args": {"amount": 720, "from_currency": "EUR", "to_currency": "EUR"},
                "result": "ValidationError: from_currency і to_currency не можуть бути однаковими.",
                "success": False,
            },
        ],
    }

    _, covered, missing, _ = _goal_coverage(state)  # type: ignore[arg-type]
    assert covered["needs_budget"] is True
    assert covered["needs_conversion"] is False
    assert "needs_conversion" in missing
