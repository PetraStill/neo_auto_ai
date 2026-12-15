"""Фрагмент. Передайте генератор і рецензента з власними параметрами та Runner."""
from collections.abc import AsyncGenerator

from google.adk.agents import BaseAgent, LoopAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions

APPROVED_KEY = "review_approved"

class ResetApproval(BaseAgent):
    """Скидає погодження перед кожною новою чернеткою."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(state_delta={APPROVED_KEY: False}))

class ApprovalGate(BaseAgent):
    """Завершує цикл, лише якщо валідований крок перевірки виставив погодження."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        approved = ctx.session.state.get(APPROVED_KEY) is True
        # escalate=True зупиняє LoopAgent. Без нього цикл піде на наступну ітерацію.
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(escalate=approved))

def build_loop(generator: BaseAgent, reviewer: BaseAgent) -> LoopAgent:
    # Рецензент або перевірений крок після нього записує True у `review_approved`
    # (наприклад, через state_delta). Жодного LLM-виклику для виходу не потрібно.
    return LoopAgent(
        name="draft_review_loop",
        max_iterations=3,
        sub_agents=[
            SequentialAgent(
                name="draft_then_review",
                sub_agents=[
                    ResetApproval(name="reset_approval"),
                    generator,
                    reviewer,
                    ApprovalGate(name="approval_gate"),
                ],
            ),
        ],
    )
