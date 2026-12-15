"""Матриця доступу, перевірка аргументів і бюджет одного запуску."""

import logging
import re
from threading import Lock
from typing import Any

LOGGER = logging.getLogger(__name__)
TOOL_PERMISSIONS = {
    "triage": frozenset(),
    "billing": frozenset({"check_order_status", "check_payment", "process_refund"}),
    "tech": frozenset({"check_order_status", "search_faq"}),
}
TOOL_FIELDS = {
    "check_order_status": {"order_id"},
    "check_payment": {"payment_id"},
    "process_refund": {"order_id", "reason"},
    "search_faq": {"query"},
}
ID_PATTERNS = {"order_id": r"ORD-[0-9]{3}", "payment_id": r"PAY-[0-9]{3}"}
TEXT_LENGTHS = {"reason": (5, 300), "query": (1, 200)}
MAX_TOOL_CALLS_PER_AGENT = 15


class ToolGuardrail:
    """Застосунок створює окремий об'єкт для кожного запуску."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._lock = Lock()

    def authorize(
        self, agent_name: str, tool_name: str, args: dict[str, Any],
    ) -> tuple[bool, str]:
        if tool_name not in TOOL_PERMISSIONS.get(agent_name, ()):
            LOGGER.info("tool_denied reason=permission")
            return False, "Операція недоступна цій ролі."
        if not isinstance(args, dict) or set(args) != TOOL_FIELDS[tool_name]:
            return False, "Аргументи не відповідають схемі."
        for field, value in args.items():
            if not isinstance(value, str) or not value.isprintable():
                return False, "Очікуються текстові аргументи без керівних символів."
            if field in ID_PATTERNS:
                if not re.fullmatch(ID_PATTERNS[field], value):
                    return False, "Ідентифікатор має неправильний формат."
            else:
                minimum, maximum = TEXT_LENGTHS[field]
                if not minimum <= len(value.strip()) <= maximum or len(value) > maximum:
                    return False, "Довжина аргумента поза допустимими межами."

        with self._lock:
            count = self._counts.get(agent_name, 0)
            if count >= MAX_TOOL_CALLS_PER_AGENT:
                return False, "Вичерпано бюджет викликів цієї ролі."
            self._counts[agent_name] = count + 1
        LOGGER.info("tool_allowed role=%s name=%s", agent_name, tool_name)
        return True, "Дозволено."


if __name__ == "__main__":
    guard = ToolGuardrail()
    assert guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    assert not guard.authorize("triage", "process_refund", {"order_id": "ORD-001"})[0]
    assert guard.authorize("billing", "process_refund", {"order_id": "ORD-001", "reason": "defect"})[0]
    assert not guard.authorize("billing", "check_payment", {"payment_id": "bad-format"})[0]
    for _ in range(MAX_TOOL_CALLS_PER_AGENT - 1):
        assert guard.authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]
    assert not guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    print("Політику інструментів і бюджет перевірено.")
