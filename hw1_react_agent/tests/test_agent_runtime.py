"""Тести runtime-поведінки agent.py без реального API."""

from __future__ import annotations

import copy
import time
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from agent import build_agent


class SlowLLM:
    def bind_tools(self, _tools: list[Any]) -> "SlowLLM":
        return self

    def invoke(self, _messages: list[tuple[str, str]] | list[BaseMessage]) -> AIMessage:
        time.sleep(0.2)
        return AIMessage(content="Пізня відповідь.")


class TwoStepLLM:
    def __init__(self) -> None:
        self.calls = 0

    def bind_tools(self, _tools: list[Any]) -> "TwoStepLLM":
        return self

    def invoke(self, messages: list[tuple[str, str]] | list[BaseMessage]) -> AIMessage:
        self.calls += 1
        if self.calls == 1:
            return AIMessage(
                content="Викликаю погоду.",
                tool_calls=[
                    {
                        "name": "get_weather",
                        "args": {"city": "Rome", "days": 1},
                        "id": "t1",
                        "type": "tool_call",
                    }
                ],
            )
        if messages and isinstance(messages[-1], ToolMessage):
            return AIMessage(content="У Римі тепло, можна планувати прогулянки.")
        return AIMessage(content="Фінальна відповідь.")


class InstantLLM:
    def bind_tools(self, _tools: list[Any]) -> "InstantLLM":
        return self

    def invoke(self, _messages: list[tuple[str, str]] | list[BaseMessage]) -> AIMessage:
        return AIMessage(content="Коротка стабільна відповідь.")


class BrokenFormatterLLM(InstantLLM):
    class _Formatter:
        def invoke(self, _prompt: str) -> Any:
            raise RuntimeError("Formatter crashed")

    def with_structured_output(self, _schema: Any) -> "_Formatter":
        return self._Formatter()


def test_timeout_stops_long_call_without_crash():
    _app, run_agent = build_agent(llm=SlowLLM(), max_steps=10, timeout_s=0.03, max_repeats=3)
    started = time.monotonic()
    payload = run_agent("Тест таймауту", save_trajectory_path=None)
    elapsed = time.monotonic() - started
    assert payload["stop_reason"] is not None
    assert "Таймаут" in payload["stop_reason"]
    assert elapsed < 0.18


def test_final_answer_preserved_on_max_steps_boundary():
    _app, run_agent = build_agent(llm=TwoStepLLM(), max_steps=2, timeout_s=30, max_repeats=3)
    payload = run_agent("Яка погода в Римі?", save_trajectory_path=None)
    assert payload["stop_reason"] is None
    assert "Римі" in payload["final"]["answer"]


def test_trajectory_is_not_mutated_by_next_run():
    llm = InstantLLM()
    _app, run_agent = build_agent(llm=llm, max_steps=5, timeout_s=30, max_repeats=3)
    first = run_agent("Перший запуск", save_trajectory_path=None)
    first_snapshot = copy.deepcopy(first["trajectory"])
    _second = run_agent("Другий запуск", save_trajectory_path=None)
    assert first["trajectory"] == first_snapshot


def test_formatter_failure_falls_back_safely():
    _app, run_agent = build_agent(llm=BrokenFormatterLLM(), max_steps=5, timeout_s=30, max_repeats=3)
    payload = run_agent("Тест форматера", save_trajectory_path=None)
    assert payload["final"]["answer"]
    assert isinstance(payload["final"]["confidence"], float)
