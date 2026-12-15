"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('parse_resume', 'match_candidate'),
    'resume_analyzer': ('parse_resume',),
    'candidate_matcher': ('match_candidate',),
    'interview_planner': ('prepare_interview_plan',),
    'hiring_reviewer': ('parse_resume', 'match_candidate', 'prepare_interview_plan', 'send_offer'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('supervisor', 'send_offer') is False
    assert tool_guardrail('hiring_reviewer', 'send_offer') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
