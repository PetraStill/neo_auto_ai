"""Завантаження конфігурації для запусків і тестів."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_LOADED = False


def load_settings() -> None:
    global _LOADED
    if _LOADED:
        return
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env", override=False)
    extra = os.getenv("TRAVEL_ENV_FILE")
    if extra:
        load_dotenv(extra, override=False)
    _LOADED = True


def require_env(name: str) -> str:
    load_settings()
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Задайте змінну середовища {name}.")
    return value

