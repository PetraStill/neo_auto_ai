"""Логування траєкторії виконання агента."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TrajectoryLogger:
    """Зберігає покрокову траєкторію виконання в пам'яті та у JSON."""

    def __init__(self) -> None:
        self.started_at = time.monotonic()
        self.steps: list[dict[str, Any]] = []

    def log_step(
        self,
        step_number: int,
        node_name: str,
        input_data: str,
        output_data: str,
        tool_calls: list[dict[str, Any]] | None = None,
        duration_ms: int = 0,
    ) -> None:
        self.steps.append(
            {
                "step_number": step_number,
                "node_name": node_name,
                "input": input_data[:500],
                "output": output_data[:500],
                "tool_calls": tool_calls or [],
                "timestamp": datetime.now(tz=timezone.utc).isoformat(),
                "duration_ms": duration_ms,
                "elapsed_ms": int((time.monotonic() - self.started_at) * 1000),
            }
        )

    def build_payload(self) -> dict[str, Any]:
        total = int((time.monotonic() - self.started_at) * 1000)
        return {
            "total_steps": len(self.steps),
            "total_time_ms": total,
            "trajectory": self.steps,
        }

    def save(self, filepath: str) -> None:
        path = Path(filepath)
        payload = self.build_payload()
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
