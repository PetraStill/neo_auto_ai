"""Фрагмент. Передайте налаштованого Agent у build_task перед складанням Crew."""
from crewai import Agent, Task, TaskOutput

from input_validator import EMAIL

def quality_guardrail(output: TaskOutput) -> tuple[bool, str]:
    if len(output.raw.split()) < 50:
        return False, "Потрібно щонайменше 50 слів."
    if EMAIL.search(output.raw):
        return False, "Вилучіть електронні адреси."
    return True, output.raw

def build_task(researcher: Agent) -> Task:
    return Task(
        description="Написати звіт про безпеку агентів.",
        expected_output="Структурований звіт щонайменше на 50 слів.",
        agent=researcher,
        guardrail=quality_guardrail,
        guardrail_max_retries=3,
    )
