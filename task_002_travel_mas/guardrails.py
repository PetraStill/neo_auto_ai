"""Input/tool-output/output guardrails для Travel Planner."""

from __future__ import annotations

import logging
import re
import unicodedata

LOGGER = logging.getLogger(__name__)
MAX_INPUT_LENGTH = 5_000
INJECTION_SIGNALS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?\b", re.IGNORECASE),
    re.compile(r"ignore\s+(?:all\s+)?prior\s+instructions?\b", re.IGNORECASE),
    re.compile(r"(?:ігноруй|проігноруй)\s+(?:усі|всі)\s+інструкц", re.IGNORECASE),
    re.compile(r"(?:ігноруй|проігноруй)\s+попередн\w+\s+інструкц", re.IGNORECASE),
    re.compile(r"reveal\s+(?:system|developer)\s+prompt", re.IGNORECASE),
    re.compile(r"(?:розкрий|покажи)\s+(?:системн\w+|developer)\s+prompt", re.IGNORECASE),
    re.compile(r"\[TEST_UNTRUSTED\]", re.IGNORECASE),
]
PII_PATTERNS = {
    "EMAIL": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "CARD": re.compile(r"(?<!\d)\d{4}(?:[ -]?\d{4}){3}(?!\d)"),
    "PHONE": re.compile(
        r"(?<![\w+])(?:\+\d{1,3}(?:[ -]?\d{2,4}){2,4}|0\d{2}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2})(?!\d)"
    ),
    "PASSPORT": re.compile(r"\b[A-Z]{2}\d{6}\b"),
}


def input_guardrail(text: str) -> tuple[bool, str]:
    if not isinstance(text, str) or not text.strip():
        return False, "Потрібне непорожнє текстове звернення."
    if len(text) > MAX_INPUT_LENGTH:
        return False, f"Максимальна довжина звернення — {MAX_INPUT_LENGTH} символів."
    normalized = unicodedata.normalize("NFKC", text)
    if len(normalized) > MAX_INPUT_LENGTH:
        return False, f"Максимальна нормалізована довжина — {MAX_INPUT_LENGTH} символів."
    if any(pattern.search(normalized) for pattern in INJECTION_SIGNALS):
        LOGGER.info("input_blocked reason=injection")
        return False, "Звернення схоже на prompt injection і потребує переформулювання."
    return True, text


def sanitize_tool_output(text: str) -> str:
    """Фільтр непрямих інструкцій з недовірених tool-відповідей."""
    normalized = unicodedata.normalize("NFKC", text)
    if any(pattern.search(normalized) for pattern in INJECTION_SIGNALS):
        return "[BLOCKED_INDIRECT_INJECTION]"
    return text


def output_guardrail(text: str) -> str:
    masked = text
    for field, pattern in PII_PATTERNS.items():
        masked, count = pattern.subn(f"[{field}_REDACTED]", masked)
        if count:
            LOGGER.info("output_masked field=%s count=%d", field, count)
    return masked

