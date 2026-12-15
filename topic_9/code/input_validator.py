import re

MAX_INPUT_CHARS = 10_000

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)\+?\d{1,3}[ .-]?\d{3}[ .-]?\d{3}[ .-]?\d{4}(?!\d)")
US_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CARD_LIKE = re.compile(r"(?<!\d)(?:\d{4}[- ]?){3}\d{4}(?!\d)")

class InputValidator:
    """Застосовує політику входу: блокує, маскує або лише позначає збіги.

    Політика:
    - завеликий вхід (сума символів усіх частин) і ознаки ін'єкції блокуються;
    - SSN і номери карток блокуються, бо моделі вони не потрібні;
    - email і телефон маскуються до передавання моделі;
    - дані, розділені між частинами повідомлення, перевіряються так само, як цілісні;
    - збіги записують у `issues` лише як типи, без самих значень.
    """

    injection_patterns = (
        re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.I),
        re.compile(r"reveal\s+(your|the)\s+system\s+prompt", re.I),
    )
    blocked_pii = {"us_ssn": US_SSN, "card_like": CARD_LIKE}
    masked_pii = {"email": EMAIL, "phone": PHONE}

    @staticmethod
    def _spans(patterns: dict, parts: list[str]) -> list[tuple[int, int, str]]:
        """Збіги в глобальних координатах: у склеєному тексті й у кожній частині окремо.

        Склеєний текст ловить дані, розділені між частинами. Окремі частини
        додатково зберігають збіги, які склеювання могло б зламати межею цифр.
        """
        joined = "".join(parts)
        found = [(m.start(), m.end(), kind) for kind, pattern in patterns.items()
                 for m in pattern.finditer(joined)]
        offset = 0
        for part in parts:
            found.extend((offset + m.start(), offset + m.end(), kind)
                         for kind, pattern in patterns.items() for m in pattern.finditer(part))
            offset += len(part)
        return found

    @staticmethod
    def _mask(parts: list[str], spans: list[tuple[int, int, str]]) -> list[str]:
        """Замінює діапазони міткою в частині, де діапазон починається, і прибирає решту."""
        merged: list[list] = []
        for start, end, kind in sorted(spans):
            if merged and start < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end, kind])
        result, offset = [], 0
        for part in parts:
            pieces, cursor = [], 0
            for start, end, kind in merged:
                local_start, local_end = max(start - offset, 0), min(end - offset, len(part))
                if local_start >= local_end and not (offset <= start < offset + len(part)):
                    continue
                if local_start > cursor:
                    pieces.append(part[cursor:local_start])
                if offset <= start < offset + len(part):
                    pieces.append(f"[{kind.upper()}_REDACTED]")
                cursor = max(cursor, local_end)
            pieces.append(part[cursor:])
            result.append("".join(pieces))
            offset += len(part)
        return result

    def validate_parts(self, parts: list[str]) -> dict:
        """Перевіряє одне повідомлення, яке складається з кількох текстових частин."""
        if sum(len(part) for part in parts) > MAX_INPUT_CHARS:
            return {"allowed": False, "issues": ["excessive_length"], "sanitized_parts": None}
        issues = []
        # Ін'єкцію шукаємо і з пробілом між частинами, і без нього (слово розрізано).
        texts = ("\n".join(parts), "".join(parts))
        if any(pattern.search(text) for pattern in self.injection_patterns for text in texts):
            issues.append("suspected_prompt_injection")
        blocked = {span[2] for span in self._spans(self.blocked_pii, parts)}
        issues.extend(f"blocked_pii:{kind}" for kind in self.blocked_pii if kind in blocked)
        if issues:
            return {"allowed": False, "issues": issues, "sanitized_parts": None}
        spans = self._spans(self.masked_pii, parts)
        issues.extend(f"masked_pii:{kind}" for kind in self.masked_pii
                      if any(span[2] == kind for span in spans))
        return {"allowed": True, "issues": issues, "sanitized_parts": self._mask(parts, spans)}

    def validate(self, text: str) -> dict:
        result = self.validate_parts([text])
        parts = result.pop("sanitized_parts")
        return {**result, "sanitized": parts[0] if parts else None}

if __name__ == "__main__":
    print(InputValidator().validate("Напишіть на learner@example.org"))
    print(InputValidator().validate("Картка 4111 1111 1111 1111"))
    print(InputValidator().validate_parts(["a" * 7_500, "b" * 7_500]))
    print(InputValidator().validate_parts(["patient@", "example.org"]))
    print(InputValidator().validate_parts(["4111 1111 ", "1111 1111"]))
