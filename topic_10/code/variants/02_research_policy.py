"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('check_facts',),
    'researcher': ('search_web', 'read_document'),
    'analyst': ('check_facts', 'read_document'),
    'writer': ('save_report', 'read_document', 'check_facts'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('researcher', 'search_web') is True
    assert tool_guardrail('researcher', 'save_report') is False
    assert tool_guardrail('writer', 'save_report') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
