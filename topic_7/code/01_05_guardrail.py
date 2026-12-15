from crewai import Task
from crewai.tasks.task_output import TaskOutput
from typing import Any

def quality_guardrail(output: TaskOutput) -> tuple[bool, Any]:
    text = output.raw
    if len(text.split()) < 100:
        return (False, 'Результат занадто короткий. Потрібно мінімум 100 слів.')
    if not any(line.startswith('## ') for line in text.splitlines()):
        return (False, 'Результат не структурований. Додай заголовки другого рівня.')
    return (True, text)

research_task = Task(
    description='Дослідити тему: {topic}',
    expected_output='Структурований звіт мінімум 100 слів.',
    agent=researcher,
    guardrail=quality_guardrail,
    guardrail_max_retries=3,
)
