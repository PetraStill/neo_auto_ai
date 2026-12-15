"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'triage': ('search_faq',),
    'orders': ('check_order_status',),
    'billing': ('check_order_status', 'check_payment', 'process_refund'),
    'tech': ('check_order_status', 'search_faq'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('triage', 'search_faq') is True
    assert tool_guardrail('triage', 'process_refund') is False
    assert tool_guardrail('billing', 'process_refund') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
