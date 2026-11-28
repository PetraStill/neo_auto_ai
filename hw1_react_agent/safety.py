"""Захисні механізми для ReAct-циклу."""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LoopDetector:
    """Виявляє повторення одного й того самого виклику tool."""

    max_repeats: int = 3
    _recent: deque[str] = field(default_factory=deque, init=False)

    def reset(self) -> None:
        self._recent.clear()

    def _hash_call(self, tool_name: str, args: dict[str, Any]) -> str:
        normalized_args = json.dumps(args, ensure_ascii=False, sort_keys=True)
        payload = f"{tool_name}:{normalized_args}"
        return hashlib.md5(payload.encode("utf-8")).hexdigest()

    def check(self, tool_name: str, args: dict[str, Any]) -> bool:
        signature = self._hash_call(tool_name, args)
        self._recent.append(signature)
        if len(self._recent) > self.max_repeats:
            self._recent.popleft()
        if len(self._recent) < self.max_repeats:
            return False
        return len(set(self._recent)) == 1


@dataclass
class StopController:
    """Єдина точка рішень про зупинку ReAct-циклу."""

    max_steps: int = 10
    timeout_seconds: float = 90.0
    max_repeats: int = 3
    loop_detector: LoopDetector = field(init=False)
    _start_time: float = field(init=False)

    def __post_init__(self) -> None:
        self.loop_detector = LoopDetector(max_repeats=self.max_repeats)
        self.reset()

    def reset(self) -> None:
        self._start_time = time.monotonic()
        self.loop_detector.reset()

    def elapsed_seconds(self, now: float | None = None) -> float:
        current = now if now is not None else time.monotonic()
        return current - self._start_time

    def remaining_seconds(self, now: float | None = None) -> float:
        return self.timeout_seconds - self.elapsed_seconds(now=now)

    def is_timed_out(self, now: float | None = None) -> bool:
        return self.remaining_seconds(now=now) <= 0

    def should_stop(
        self,
        step_count: int,
        tool_calls: list[dict[str, Any]] | None = None,
        now: float | None = None,
    ) -> tuple[bool, str | None]:
        if step_count >= self.max_steps:
            return True, f"Досягнуто ліміт кроків ({self.max_steps})."

        if self.is_timed_out(now=now):
            return True, f"Таймаут виконання ({self.timeout_seconds:.1f} s)."

        if tool_calls:
            for call in tool_calls:
                name = call.get("name", "")
                args = call.get("args", {}) or {}
                if self.loop_detector.check(name, args):
                    return (
                        True,
                        f"Виявлено зациклення: '{name}' з однаковими аргументами "
                        f"{self.max_repeats} рази поспіль.",
                    )

        return False, None
