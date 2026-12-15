from google.adk.agents import LlmAgent, SequentialAgent

MODEL = "gemini-3.8-flash"

researcher = LlmAgent(
    name="researcher", model=MODEL,
    instruction="Ти — дослідник. Проаналізуй тему із запиту користувача, "
                "виділи ключові тези. Познач відомості, які слід перевірити.",
    output_key="research",
)

writer = LlmAgent(
    name="writer", model=MODEL,
    instruction="Ти — технічний автор. На основі матеріалу {research} "
                "напиши чернетку статті з вступом, 3–4 розділами та підсумком.",
    output_key="article",
)

editor = LlmAgent(
    name="editor", model=MODEL,
    instruction="Ти — редактор. Візьми чернетку {article} і покращ її: "
                "усунь повтори, виправ неясні формулювання.",
    output_key="final_article",
)

content_pipeline = SequentialAgent(
    name="content_pipeline",
    sub_agents=[researcher, writer, editor],
    description="Дослідження → написання → редагування",
)
