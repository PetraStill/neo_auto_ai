"""Локальні перевірки CrewAI з контрольованими відповідями і справжнім MCP."""

from __future__ import annotations

import json

import pytest

from task_002_travel_mas import booking_store
from task_002_travel_mas.demo_case import BOOKING_QUERY, DEMO_QUERY


@pytest.fixture
def crew_module(monkeypatch, tmp_path):
    monkeypatch.setenv("CREWAI_STORAGE_DIR", str(tmp_path / "crew"))
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    monkeypatch.setenv("CREWAI_TRACING_ENABLED", "false")
    pytest.importorskip("crewai")
    from task_002_travel_mas import mas_crewai
    return mas_crewai


def scripted_model(crew_module, *, skip_tool=None):
    from crewai import BaseLLM

    cases = crew_module.CrewRuntime(BOOKING_QUERY).required

    class ScriptedLLM(BaseLLM):
        def __init__(self):
            super().__init__(model="scripted-local")
            self.called = set()

        def call(self, messages, tools=None, callbacks=None, available_functions=None,
                 from_task=None, from_agent=None, **kwargs):
            if from_task is not None:
                for name, args in cases.items():
                    if f"Виклич {name}" in from_task.description and name != skip_tool and name not in self.called:
                        self.called.add(name)
                        return f"Thought: Викличу MCP.\nAction: {name}\nAction Input: {json.dumps(args)}"
            return "Thought: Готово.\nFinal Answer: Результат зібрано."

    return ScriptedLLM()


def test_crewai_agents_have_scoped_tools_and_backstories(crew_module):
    crew = crew_module.build_crew(model=scripted_model(crew_module))
    roles = {agent.role: [tool.name for tool in agent.tools] for agent in crew.agents}
    assert roles == {
        "Research Agent": ["weather_lookup", "attraction_search"],
        "Budget Agent": ["currency_convert"],
        "Booking Agent": ["booking_confirm"],
        "Travel Supervisor": [],
    }
    assert all(agent.backstory for agent in crew.agents)
    assert all(task.agent.role != "Booking Agent" for task in crew.tasks)


@pytest.mark.parametrize("decision", [True, False])
def test_crewai_human_gate(crew_module, monkeypatch, tmp_path, decision):
    path = tmp_path / "bookings.json"
    monkeypatch.setattr(booking_store, "BOOKINGS_FILE", path)
    prompts = []

    def approve(payload):
        assert not path.exists()
        assert payload["currency"] == "EUR"
        assert payload["total_cost"] == 420
        prompts.append(payload)
        return decision

    result = crew_module.run_crewai(BOOKING_QUERY, approve=approve, model=scripted_model(crew_module))
    assert result["status"] == "ok"
    assert result["booking"] == ("confirmed" if decision else "denied")
    assert len(prompts) == 1
    assert path.exists() is decision
    if decision:
        entry, = json.loads(path.read_text())
        assert entry["currency"] == prompts[0]["currency"]
        assert entry["total_cost"] == prompts[0]["total_cost"]


def test_crewai_cannot_claim_success_after_skipping_required_tool(crew_module):
    result = crew_module.run_crewai(DEMO_QUERY, model=scripted_model(crew_module, skip_tool="attraction_search"))
    assert result["status"] == "incomplete"
    assert "attraction_search" in result["missing_tools"]
    assert result["completed_tools"] == ["weather_lookup"]
