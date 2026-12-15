"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('explain_topic',),
    'tutor_agent': ('explain_topic',),
    'code_reviewer': ('review_code',),
    'quizmaster': ('generate_quiz',),
    'progress_reviewer': ('review_code', 'generate_quiz', 'publish_grade'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('supervisor', 'publish_grade') is False
    assert tool_guardrail('progress_reviewer', 'publish_grade') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
