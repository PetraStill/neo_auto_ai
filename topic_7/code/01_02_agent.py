from crewai import Agent, LLM


llm_openai = LLM(model='openai/gpt-4.1-mini', temperature=0.2)


researcher = Agent(
    role='Senior Research Analyst',
    goal='Проаналізувати інформацію з наданих матеріалів '
         'і позначити твердження, що потребують перевірки',
    backstory=(
        'Ти — досвідчений аналітик з 10-річним досвідом у '
        'дослідженнях технологічних трендів. Ти завжди перевіряєш '
        'факти за наданими джерелами й надаєш структуровані звіти.'
    ),
    llm=llm_openai,
    tools=[],
    max_iter=15,
    max_rpm=10,
    verbose=True,
    allow_delegation=False,
    max_execution_time=300,
)
