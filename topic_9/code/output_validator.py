import re

from input_validator import EMAIL, PHONE, US_SSN, CARD_LIKE

class OutputValidator:
    """Блокує виявлені секрети й маскує вибрані формати особистих даних."""

    secret_like = re.compile(
        r"(?:\b(?:password|api[_ ]?key|secret)\s*[:=]|"
        r"\bBEGIN (?:[A-Z]+ )?PRIVATE KEY\b)", re.I
    )

    def validate(self, text: str) -> dict:
        if self.secret_like.search(text):
            return {"allowed": False, "issues": ["suspected_secret"], "sanitized": None}
        issues = []
        for pattern, kind in ((EMAIL, "email"), (US_SSN, "us_ssn"),
                              (CARD_LIKE, "card_like"), (PHONE, "phone")):
            text, count = pattern.subn(f"[{kind.upper()}_REDACTED]", text)
            if count:
                issues.append(f"redacted:{kind}")
        return {"allowed": True, "issues": issues, "sanitized": text}

if __name__ == "__main__":
    print(OutputValidator().validate("Звертайтеся на learner@example.org."))
