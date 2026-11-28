"""Демонстрація захисних механізмів: max_steps, timeout, loop detection."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from agent import build_agent


class ScriptedLLM:
    """Проста scripted-модель для детермінованої демонстрації."""

    def __init__(self, scenario: str):
        self.scenario = scenario
        self.step = 0

    def bind_tools(self, _tools: list[Any]) -> "ScriptedLLM":
        return self

    def invoke(self, messages: list[tuple[str, str]] | list[BaseMessage]) -> AIMessage:
        self.step += 1
        if self.scenario == "timeout":
            time.sleep(0.2)

        if self.scenario == "loop_detection":
            return AIMessage(
                content="Повторюю запит до погоди.",
                tool_calls=[
                    {
                        "name": "get_weather",
                        "args": {"city": "Kyiv", "days": 1},
                        "id": f"call_{self.step}",
                        "type": "tool_call",
                    }
                ],
            )

        if self._last_message_is_tool(messages):
            return AIMessage(content="Зібрав дані з інструментів. Формую відповідь.")

        return AIMessage(
            content="Викликаю інструмент погоди.",
            tool_calls=[
                {
                    "name": "get_weather",
                    "args": {"city": "Kyiv", "days": 1},
                    "id": f"call_{self.step}",
                    "type": "tool_call",
                }
            ],
        )

    @staticmethod
    def _last_message_is_tool(messages: list[tuple[str, str]] | list[BaseMessage]) -> bool:
        if not messages:
            return False
        last = messages[-1]
        if isinstance(last, tuple):
            return False
        return isinstance(last, ToolMessage)


def run_safety_demos() -> dict[str, Any]:
    scenarios = [
        {"id": "max_steps", "max_steps": 1, "timeout_s": 30, "max_repeats": 10},
        {"id": "timeout", "max_steps": 10, "timeout_s": 0.1, "max_repeats": 10},
        {"id": "loop_detection", "max_steps": 10, "timeout_s": 30, "max_repeats": 3},
    ]

    results: list[dict[str, Any]] = []
    trajectories: dict[str, Any] = {}

    for scenario in scenarios:
        scripted_llm = ScriptedLLM(scenario=scenario["id"])
        _app, run_agent = build_agent(
            llm=scripted_llm,
            max_steps=scenario["max_steps"],
            timeout_s=scenario["timeout_s"],
            max_repeats=scenario["max_repeats"],
        )
        payload = run_agent(
            query="Перевір демонстрацію захисних механізмів.",
            save_trajectory_path=None,
        )
        results.append(
            {
                "scenario": scenario["id"],
                "stop_reason": payload["stop_reason"],
                "steps": payload["step_count"],
                "tool_calls": payload["tool_calls"],
                "final": payload["final"],
            }
        )
        trajectories[scenario["id"]] = payload["trajectory"]

    output = {"results": results, "trajectories": trajectories}
    return output


if __name__ == "__main__":
    data = run_safety_demos()
    Path("demo_safety_results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    Path("trajectory.json").write_text(
        json.dumps(data["trajectories"], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Safety demo completed: demo_safety_results.json, trajectory.json")
