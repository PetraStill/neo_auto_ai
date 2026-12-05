from __future__ import annotations

from langchain_core.messages import HumanMessage

from task_001_travel_planner.plan_execute import executor_node, replanner_node


class _FakeReactApp:
    def __init__(self) -> None:
        self.last_query = ""

    def invoke(self, state):
        self.last_query = str(state["messages"][-1].content)
        return {
            "messages": [HumanMessage(content="ok result")],
            "trajectory": [{"node": "tool", "tool": "weather_lookup", "success": True}],
        }


class _FakeDecision:
    def __init__(self):
        self.action = "continue"
        self.updated_steps = None
        self.reasoning = "ok"
        self.final_answer = None


class _FakeLLM:
    def with_structured_output(self, schema, method="function_calling"):
        _ = schema
        _ = method
        return self

    def invoke(self, prompt: str):
        _ = prompt
        return _FakeDecision()


class _FakeFinishDecision:
    def __init__(self):
        self.action = "finish"
        self.updated_steps = None
        self.reasoning = "done"
        self.final_answer = "Готово."


class _FakeFinishLLM:
    def with_structured_output(self, schema, method="function_calling"):
        _ = schema
        _ = method
        return self

    def invoke(self, prompt: str):
        _ = prompt
        return _FakeFinishDecision()


def test_executor_receives_global_goal_in_prompt():
    react = _FakeReactApp()
    state = {
        "messages": [HumanMessage(content="start")],
        "goal": "Бюджет до 500 EUR і місто Barcelona",
        "plan": ["Перевір погоду"],
        "current_step": 0,
        "results": [],
        "completed": False,
        "final_answer": "",
        "replan_count": 0,
        "tool_history": [],
    }
    executor_node(state, react)
    assert "Глобальна ціль:" in react.last_query
    assert "Бюджет до 500 EUR" in react.last_query


def test_replanner_aggregates_all_results_when_plan_done():
    state = {
        "messages": [HumanMessage(content="start")],
        "goal": "goal",
        "plan": ["s1", "s2", "s3", "s4", "s5", "s6"],
        "current_step": 6,
        "results": [f"Крок {idx}" for idx in range(1, 7)],
        "completed": False,
        "final_answer": "",
        "replan_count": 0,
        "tool_history": ["weather_lookup", "attraction_search", "budget_calculator", "currency_converter"],
    }
    out = replanner_node(state, _FakeLLM())
    final = out["final_answer"]
    assert "Крок 1" in final
    assert "Крок 6" in final


def test_replanner_blocks_premature_finish_when_required_parts_missing():
    state = {
        "messages": [HumanMessage(content="Погода, 5 місць, бюджет у гривнях і маршрут по днях")],
        "goal": "Зроби погоду, 5 місць, бюджет у UAH і маршрут",
        "plan": ["Перевір погоду", "Знайди місця", "Порахуй бюджет", "Зроби маршрут"],
        "current_step": 1,
        "results": ["Крок 1: Погода отримана."],
        "completed": False,
        "final_answer": "",
        "replan_count": 0,
        "tool_history": ["weather_lookup"],
    }
    out = replanner_node(state, _FakeFinishLLM())
    assert out.get("completed") is not True
    assert out.get("replan_count") == 1
    combined_plan = "\n".join(out.get("plan", []))
    assert "5 визначних місць" in combined_plan
    assert "бюджет" in combined_plan.lower()
    assert "uah" in combined_plan.lower()

