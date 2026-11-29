"""Human-in-the-Loop логіка для ризикових дій через interrupt()/resume."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import interrupt
from pydantic import ValidationError

from .tools import BookHotelInput, TOOLS_BY_NAME, safe_invoke


EDITABLE_FIELDS = frozenset({"hotel_name", "check_in", "nights", "guests", "total_cost"})


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalize_decision(response: Any) -> tuple[str, dict[str, Any]]:
    if not isinstance(response, dict):
        return "reject", {"reason": "Невалідна відповідь рев'юера (очікувався JSON-об'єкт)."}

    decision = str(response.get("decision", "reject")).strip().lower()
    if decision not in {"approve", "edit", "reject"}:
        decision = "reject"
    return decision, response


def _apply_edits(base_args: dict[str, Any], edits: dict[str, Any]) -> dict[str, Any]:
    safe_edits = {key: value for key, value in edits.items() if key in EDITABLE_FIELDS}
    merged = {**base_args, **safe_edits}

    # Якщо змінили nights і не дали total_cost, масштабувати суму пропорційно.
    if "nights" in safe_edits and "total_cost" not in safe_edits:
        try:
            old_nights = float(base_args.get("nights", 1))
            new_nights = float(merged.get("nights", 1))
            base_total = float(base_args.get("total_cost", 0))
        except (TypeError, ValueError):
            return merged
        if old_nights > 0 and base_total > 0:
            merged["total_cost"] = round(base_total * (new_nights / old_nights), 2)
    return merged


def human_review_node(state: dict[str, Any]) -> dict[str, Any]:
    """Зупинити граф перед ризиковою дією та дочекатися рішення людини."""
    pending_action = state.get("pending_action")
    if not pending_action:
        return {}

    action_name = pending_action.get("name")
    args = dict(pending_action.get("args", {}))
    step_idx = int(state.get("current_step", 0))
    step_text = str(pending_action.get("step_text", "Ризикова дія"))

    payload = {
        "action": action_name,
        "args": args,
        "risk_level": "high",
        "options": ["approve", "edit", "reject"],
        "editable_fields": sorted(EDITABLE_FIELDS),
        "message": (
            f"Потрібне підтвердження ризикової дії: {action_name}\n"
            f"Крок: {step_text}\nПараметри: {args}"
        ),
    }
    reviewer_response = interrupt(payload)
    decision, response = _normalize_decision(reviewer_response)

    approval_log = {
        "timestamp": _now_iso(),
        "action": action_name,
        "decision": decision,
        "approver_id": response.get("approver_id", "unknown"),
    }

    tool_history: list[dict[str, Any]] = []
    result_text: str
    updated_args = args

    if decision == "approve":
        result_text = safe_invoke(TOOLS_BY_NAME[action_name], args)
    elif decision == "edit":
        edits = response.get("edits", {})
        if not isinstance(edits, dict):
            edits = {}
        updated_args = _apply_edits(args, edits)
        approval_log["edits"] = {k: v for k, v in edits.items() if k in EDITABLE_FIELDS}
        try:
            BookHotelInput.model_validate(updated_args)
        except ValidationError as error:
            result_text = f"Відхилено через невалідні edit-параметри: {error}"
            decision = "reject"
            approval_log["decision"] = "reject"
            approval_log["reason"] = "invalid_edit_payload"
        else:
            result_text = safe_invoke(TOOLS_BY_NAME[action_name], updated_args)
    else:
        reason = response.get("reason", "без причини")
        approval_log["reason"] = reason
        result_text = f"Відхилено оператором: {reason}"

    if decision in {"approve", "edit"}:
        success = not (
            str(result_text).startswith("ValidationError:")
            or str(result_text).startswith("ToolError:")
            or str(result_text).startswith("Відхилено")
        )
        tool_history.append(
            {
                "step": step_idx + 1,
                "tool": action_name,
                "args": updated_args,
                "result": result_text,
                "success": success,
                "risky": True,
                "approved": True,
            }
        )

    return {
        "current_step": step_idx + 1,
        "pending_action": None,
        "results": [f"Крок {step_idx + 1}: {result_text}"],
        "messages": [AIMessage(content=f"HITL рішення ({decision}): {result_text}")],
        "approval_log": [approval_log],
        "tool_history": tool_history,
    }
