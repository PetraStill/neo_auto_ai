import asyncio
from tempfile import TemporaryDirectory

from autogen_agentchat.agents import (
    ApprovalRequest, ApprovalResponse, AssistantAgent, CodeExecutorAgent,
)
from autogen_agentchat.conditions import MaxMessageTermination, TextMessageTermination
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.code_executors.docker import DockerCommandLineCodeExecutor
from autogen_ext.models.openai import OpenAIChatCompletionClient

APPROVED_CODE = "print(sum([2, 3, 5]))"


def approve_code(request: ApprovalRequest) -> ApprovalResponse:
    """Дозволяє лише заздалегідь заданий навчальний фрагмент."""
    approved = request.code.strip() == APPROVED_CODE
    return ApprovalResponse(
        approved=approved,
        reason="Відомий навчальний приклад." if approved else "Код поза списком дозволених.",
    )


async def main() -> None:
    model = OpenAIChatCompletionClient(model="gpt-4.1-mini")
    try:
        with TemporaryDirectory() as work_dir:
            async with DockerCommandLineCodeExecutor(
                image="python:3.12-slim", work_dir=work_dir, timeout=30
            ) as executor:
                coder = AssistantAgent(
                    name="coder", model_client=model,
                    system_message=(
                        "Поверни лише огороджений блок Python з одним рядком: " + APPROVED_CODE
                    ),
                )
                runner = CodeExecutorAgent(
                    name="code_executor", code_executor=executor, sources=["coder"],
                    supported_languages=["python"], approval_func=approve_code,
                )
                team = RoundRobinGroupChat(
                    [coder, runner],
                    termination_condition=(
                        TextMessageTermination("code_executor") | MaxMessageTermination(6)
                    ),
                )
                result = await team.run(task="Обчисли суму 2, 3 і 5 зразком коду.")
                for message in result.messages:
                    print(f"[{message.source}] {getattr(message, 'content', '')}")
    finally:
        await model.close()


if __name__ == "__main__":
    asyncio.run(main())
