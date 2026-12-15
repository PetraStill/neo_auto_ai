"""Ієрархічна команда підтримки у CrewAI."""

import os

from crewai import Agent, Crew, Process, Task

from guardrails import input_guardrail, output_guardrail


def build_crew(model: str | None = None) -> Crew:
    if model is None:
        model = f'gemini/{os.environ["GEMINI_MODEL"]}'
    manager = Agent(
        role="Координатор підтримки",
        goal="Класифікувати звернення, спрямувати його фахівцеві й перевірити відповідь",
        backstory="Координує звернення щодо оплати і технічних проблем.",
        llm=model,
        allow_delegation=True,
        max_iter=5,
    )
    billing = Agent(
        role="Фахівець з оплати",
        goal="Допомагати з платежами, рахунками й умовами повернення",
        backstory="Пояснює практичні кроки й не обіцяє непідтверджених операцій.",
        llm=model,
        allow_delegation=False,
        max_iter=3,
    )
    tech = Agent(
        role="Фахівець технічної підтримки",
        goal="Допомагати з технічними проблемами",
        backstory="Пропонує короткі кроки діагностики українською.",
        llm=model,
        allow_delegation=False,
        max_iter=3,
    )
    task = Task(
        description=(
            "Звернення користувача: {query}\n"
            "Визнач категорію. Делегуй питання з оплати або технічне питання відповідному "
            "фахівцеві. На загальне питання відповідай сам. Поверни відповідь українською."
        ),
        expected_output="Коротка відповідь із рішенням або конкретним наступним кроком.",
    )
    return Crew(
        agents=[billing, tech], tasks=[task], process=Process.hierarchical,
        manager_agent=manager, verbose=False,
    )


if __name__ == "__main__":
    allowed, query = input_guardrail("У мене подвійне списання з картки за березень")
    if allowed:
        result = build_crew().kickoff(inputs={"query": query})
        print(output_guardrail(result.raw))
    else:
        print(query)
