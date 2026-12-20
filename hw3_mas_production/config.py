"""Конфігурація LLM і середовища для HW3."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

_LOADED = False


def load_settings() -> None:
    """Завантажити змінні середовища з локального .env."""
    global _LOADED
    if _LOADED:
        return
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env", override=False)
    extra = os.getenv("TRAVEL_ENV_FILE", "").strip()
    if extra:
        load_dotenv(extra, override=False)
    _LOADED = True


def require_env(name: str) -> str:
    """Отримати обов'язкову змінну середовища або кинути помилку."""
    load_settings()
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Задайте змінну середовища {name}.")
    return value


def build_llm() -> ChatOpenAI:
    """Побудувати OpenAI LLM для сценаріїв HW3."""
    model = os.getenv("LLM_MODEL", "gpt-5.2")
    return ChatOpenAI(
        model=model,
        api_key=require_env("OPENAI_API_KEY"),
        timeout=45,
        max_retries=1,
    )

