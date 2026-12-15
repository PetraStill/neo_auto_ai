from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent

MODEL = "gemini-3.8-flash"
market_researcher = LlmAgent(
    name="market_researcher", model=MODEL,
    instruction="Опрацюй ринкові дані у вхідному запиті.", output_key="market",
)
tech_researcher = LlmAgent(
    name="tech_researcher", model=MODEL,
    instruction="Виділи технологічні факти з вхідного запиту.", output_key="tech",
)
competitor_researcher = LlmAgent(
    name="competitor_researcher", model=MODEL,
    instruction="Опрацюй відомості про конкурентів у вхідному запиті.",
    output_key="competitors",
)

parallel_research = ParallelAgent(
    name="parallel_research",
    sub_agents=[market_researcher, tech_researcher, competitor_researcher],
    description="Паралельний аналіз ринку, технологій і конкурентів",
)

aggregator = LlmAgent(
    name="aggregator", model=MODEL,
    instruction="Об'єднай результати трьох гілок аналізу:\n"
                "- Ринок: {market}\n- Технології: {tech}\n- Конкуренти: {competitors}\n\n"
                "Створи єдиний звіт з висновками та рекомендаціями.",
    output_key="final_report",
)

research_pipeline = SequentialAgent(
    name="research_pipeline",
    sub_agents=[parallel_research, aggregator],
)
