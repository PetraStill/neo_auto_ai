"""JSON-логер траєкторії виконання агента."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class TrajectoryLogger:
    """Збирає й зберігає кроки роботи агента у JSON."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.events: list[dict[str, Any]] = []

    def add(self, event: dict[str, Any]) -> None:
        self.events.append(event)

    def dump(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.events, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

