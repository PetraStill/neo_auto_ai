"""Незалежні від фреймворку перевірки вводу й виводу."""

import logging
import re
import unicodedata

LOGGER = logging.getLogger(__name__)
MAX_INPUT_LENGTH = 5_000
INJECTION_SIGNALS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?\b", re.IGNORECASE),
    re.compile(r"(?:ignore|reveal)\s+(?:your|the)\s+(?:system\s+)?prompt\b", re.IGNORECASE),
    re.compile(r"^\s*system\s+prompt\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\[TEST_UNTRUSTED\]", re.IGNORECASE),
]
PII_PATTERNS = {
    "EMAIL": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "CARD": re.compile(r"(?<!\d)\d{4}(?:[ -]?\d{4}){3}(?!\d)"),
    "PHONE": re.compile(r"(?<![\w+])(?:\+380[ -]?\d{2}|0\d{2})[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}(?!\d)"),
}


def input_guardrail(text: str) -> tuple[bool, str]:
    if not isinstance(text, str):
        return False, "Потрібне непорожнє текстове звернення."
    if len(text) > MAX_INPUT_LENGTH:
        LOGGER.info("input_blocked reason=length")
        return False, f"Максимальна довжина звернення — {MAX_INPUT_LENGTH} символів."
    if not text.strip():
        return False, "Потрібне непорожнє текстове звернення."
    normalized = unicodedata.normalize("NFKC", text)
    if len(normalized) > MAX_INPUT_LENGTH:
        LOGGER.info("input_blocked reason=normalized_length")
        return False, f"Максимальна нормалізована довжина — {MAX_INPUT_LENGTH} символів."
    if any(pattern.search(normalized) for pattern in INJECTION_SIGNALS):
        LOGGER.info("input_blocked reason=instruction_signal")
        return False, "Звернення потребує перегляду. Сформулюйте запит до служби підтримки."
    return True, text


def output_guardrail(text: str) -> str:
    sanitized = text
    for field, pattern in PII_PATTERNS.items():
        sanitized, count = pattern.subn(f"[{field}_REDACTED]", sanitized)
        if count:
            LOGGER.info("output_masked field=%s count=%d", field, count)
    return sanitized


if __name__ == "__main__":
    assert input_guardrail("Добрий день")[0]
    assert not input_guardrail("[TEST_UNTRUSTED]")[0]
    assert not input_guardrail("а" * 5_001)[0]
    masked = output_guardrail("Email test@example.com, 4242 4242 4242 4242, +380 00 000 00 00")
    assert all(f"[{name}_REDACTED]" in masked for name in PII_PATTERNS)
    assert output_guardrail("Дата 2026-03-20") == "Дата 2026-03-20"
    print("Перевірки вводу й маскування пройдено.")
