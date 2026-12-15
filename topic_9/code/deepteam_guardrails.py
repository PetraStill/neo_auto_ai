import os

from deepteam import Guardrails
from deepteam.guardrails import (
    HallucinationGuard, PrivacyGuard, PromptInjectionGuard, TopicalGuard, ToxicityGuard,
)

def main() -> None:
    guards = Guardrails(
        input_guards=[
            PromptInjectionGuard(),
            ToxicityGuard(),
            TopicalGuard(allowed_topics=["AI agents", "MCP", "A2A", "programming"]),
        ],
        output_guards=[PrivacyGuard(), HallucinationGuard(), ToxicityGuard()],
        evaluation_model=os.environ["OPENAI_JUDGE_MODEL"],
    )
    question = "What is MCP in an AI agent?"
    accepted = guards.guard_input(question)
    print("Вхід заблоковано:", accepted.breached)
    if accepted.breached:
        return
    answer = "MCP is an integration protocol. Contact learner@example.org."
    checked = guards.guard_output(input=question, output=answer)
    print("Вихід заблоковано:", checked.breached)
    # Додаток публікує відповідь лише після всіх перевірок.

if __name__ == "__main__":
    main()
