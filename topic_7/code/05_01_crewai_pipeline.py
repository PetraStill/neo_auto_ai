from crewai import Agent, Task, Crew, Process, LLM

llm = LLM(model="gpt-4.1-mini")

researcher = Agent(role="Researcher", goal="Дослідити тему та зібрати факти",
    backstory="Досвідчений аналітик.", llm=llm)
writer = Agent(role="Writer", goal="Написати статтю на основі дослідження",
    backstory="Технічний автор.", llm=llm)

research_task = Task(description="Виділи й структуруй факти із завдання: {topic}",
    expected_output="Стислий звіт з фактами.", agent=researcher)
article_task = Task(description="Написати статтю на основі результатів.",
    expected_output="Готова стаття.", agent=writer, context=[research_task])

crew = Crew(agents=[researcher, writer], tasks=[research_task, article_task],
    process=Process.sequential, verbose=True)

if __name__ == "__main__":
    result = crew.kickoff(inputs={"topic": 'Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.'})
    print(result.raw)
