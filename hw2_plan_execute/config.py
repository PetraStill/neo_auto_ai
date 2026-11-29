"""Конфігурація LLM та змінних середовища для ДЗ2."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI


def load_settings() -> None:
    """Завантажити змінні середовища з .env (якщо файл існує)."""
    module_dir = Path(__file__).resolve().parent
    env_path = module_dir / ".env"
    load_dotenv(env_path)
    # Додатково даємо шанс підхопити .env з поточного робочого каталогу.
    load_dotenv(override=False)


def get_provider_and_model() -> tuple[str, str]:
    """Повернути обраний провайдер та модель з ENV."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider not in {"openai", "gemini"}:
        raise ValueError("LLM_PROVIDER має бути 'openai' або 'gemini'.")

    default_model = "gpt-5.2" if provider == "openai" else "gemini-3.8-flash"
    model = os.getenv("LLM_MODEL", default_model).strip()
    if not model:
        raise ValueError("LLM_MODEL не може бути порожнім.")
    return provider, model


def build_llm(timeout_s: int = 40, max_retries: int = 1) -> Any:
    """Побудувати клієнт LLM відповідно до обраного провайдера."""
    load_settings()
    provider, model = get_provider_and_model()

    if provider == "openai":
        return ChatOpenAI(
            model=model,
            api_key=os.getenv("OPENAI_API_KEY"),
            timeout=timeout_s,
            max_retries=max_retries,
            temperature=0,
        )

    # Для Gemini 3 залишаємо температуру за замовчуванням (1.0).
    return ChatGoogleGenerativeAI(
        model=model,
        timeout=timeout_s,
        max_retries=max_retries,
    )
