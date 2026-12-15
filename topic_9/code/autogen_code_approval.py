"""Фрагмент Microsoft AutoGen AgentChat із тестованою політикою допуску."""
from autogen_agentchat.agents import ApprovalRequest, ApprovalResponse, CodeExecutorAgent

APPROVED_PROGRAM = 'print("Hello, agent!")'

async def approve_code(request: ApprovalRequest) -> ApprovalResponse:
    approved = request.code.strip() == APPROVED_PROGRAM
    return ApprovalResponse(
        approved=approved,
        reason="Відомий навчальний код." if approved else "Код поза списком дозволених.",
    )

def build_executor_agent(code_executor) -> CodeExecutorAgent:
    # Виконавець створюється і зупиняється викликачем. Для ізоляції налаштуйте
    # DockerCommandLineCodeExecutor та обмеження середовища до передачі сюди.
    return CodeExecutorAgent(
        name="reviewed_executor", code_executor=code_executor, approval_func=approve_code
    )
