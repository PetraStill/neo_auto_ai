"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'coordinator': ('check_service',),
    'monitor_agent': ('check_service',),
    'log_analyzer': ('search_logs',),
    'action_agent': ('restart_service', 'scale_service', 'check_service'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


def validate_scale_args(args: dict) -> bool:
    if not isinstance(args, dict) or set(args) != {"name", "replicas"}:
        return False
    replicas = args["replicas"]
    return args["name"] == "api-gateway" and type(replicas) is int and 1 <= replicas <= 10


if __name__ == "__main__":
    assert tool_guardrail('monitor_agent', 'check_service') is True
    assert tool_guardrail('log_analyzer', 'restart_service') is False
    assert tool_guardrail('action_agent', 'scale_service') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")

    assert validate_scale_args({"name": "api-gateway", "replicas": 3})
    assert not validate_scale_args({"name": "api-gateway", "replicas": 100})
    assert not validate_scale_args({"name": "api-gateway", "replicas": True})
    assert not validate_scale_args({"name": "api-gateway", "replicas": "3"})
