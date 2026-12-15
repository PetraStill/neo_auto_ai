import re
from threading import Lock

class ToolGuardrail:
    """Один екземпляр на сесію. Дозволяє лише читання статусу за номером."""

    def __init__(self, allowed_tools: set[str], max_calls_per_session: int = 50):
        if max_calls_per_session < 1:
            raise ValueError("Ліміт має бути додатним")
        self.allowed_tools = frozenset(allowed_tools)
        self.max_calls = max_calls_per_session
        self.call_count = 0
        self.lock = Lock()

    def check(self, tool_name: str, args: dict) -> dict:
        with self.lock:
            self.call_count += 1
            if self.call_count > self.max_calls:
                return {"allowed": False, "issues": ["session_call_limit"]}
        if tool_name not in self.allowed_tools or tool_name != "order_status":
            return {"allowed": False, "issues": ["tool_not_allowed"]}
        order_id = args.get("order_id")
        if (set(args) != {"order_id"} or not isinstance(order_id, str)
                or re.fullmatch(r"ORD-[0-9]{6}", order_id) is None):
            return {"allowed": False, "issues": ["invalid_arguments"]}
        return {"allowed": True, "issues": []}

if __name__ == "__main__":
    guard = ToolGuardrail({"order_status"}, max_calls_per_session=2)
    print(guard.check("order_status", {"order_id": "ORD-000001"}))
    print(guard.check("order_status", {"order_id": "invalid"}))
    print(guard.check("order_status", {"order_id": "ORD-000001"}))
