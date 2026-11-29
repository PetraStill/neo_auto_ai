from __future__ import annotations

from datetime import date, timedelta

from hw2_plan_execute import hitl, tools


def _base_state() -> dict:
    return {
        "current_step": 0,
        "results": [],
        "messages": [],
        "approval_log": [],
        "tool_history": [],
        "pending_action": {
            "name": "book_hotel",
            "args": {
                "city": "Paris",
                "hotel_name": "Hotel Lumiere",
                "check_in": (date.today() + timedelta(days=10)).isoformat(),
                "nights": 3,
                "guests": 2,
                "total_cost": 450.0,
            },
            "step_text": "Забронювати готель",
        },
    }


def test_human_review_approve(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(tools, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(
        hitl,
        "interrupt",
        lambda _: {"decision": "approve", "approver_id": "qa"},
    )
    result = hitl.human_review_node(_base_state())
    assert result["current_step"] == 1
    assert "Заброньовано" in result["results"][0]
    assert result["approval_log"][0]["decision"] == "approve"


def test_human_review_reject(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(tools, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(
        hitl,
        "interrupt",
        lambda _: {"decision": "reject", "approver_id": "qa", "reason": "дорого"},
    )
    result = hitl.human_review_node(_base_state())
    assert result["current_step"] == 1
    assert "Відхилено оператором" in result["results"][0]
    assert result["tool_history"] == []


def test_human_review_edit(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(tools, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(
        hitl,
        "interrupt",
        lambda _: {
            "decision": "edit",
            "approver_id": "qa",
            "edits": {"nights": 2, "total_cost": 320.0},
        },
    )
    result = hitl.human_review_node(_base_state())
    assert result["approval_log"][0]["decision"] == "edit"
    assert "320.00 EUR" in result["results"][0]


def test_human_review_edit_invalid_payload_does_not_crash(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(tools, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(
        hitl,
        "interrupt",
        lambda _: {
            "decision": "edit",
            "approver_id": "qa",
            "edits": {"nights": "abc"},
        },
    )
    result = hitl.human_review_node(_base_state())
    assert result["approval_log"][0]["decision"] == "reject"
    assert result["approval_log"][0]["reason"] == "invalid_edit_payload"
    assert "невалідні edit-параметри" in result["results"][0]
