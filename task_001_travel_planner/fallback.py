"""Fallback-стратегії для інструментів подорожей."""

from __future__ import annotations

CLIMATE_NORMALS = {
    "kyiv": {"temp_c": 10, "condition": "мінлива хмарність"},
    "lviv": {"temp_c": 9, "condition": "дощ"},
    "odesa": {"temp_c": 14, "condition": "сонячно"},
    "paris": {"temp_c": 13, "condition": "хмарно"},
    "rome": {"temp_c": 18, "condition": "ясно"},
    "barcelona": {"temp_c": 20, "condition": "сонячно"},
    "lisbon": {"temp_c": 21, "condition": "сонячно"},
}

BACKUP_EUR_RATE = {
    "EUR": 1.0,
    "USD": 0.93,
    "GBP": 1.18,
    "UAH": 0.0225,
}

