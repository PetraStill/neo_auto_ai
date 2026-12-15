from crewai import Task

# Дані передаються під час запуску:
# crew.kickoff(inputs={'topic': '...', 'source_material': '...'})
research_task = Task(
    description=(
        'Проаналізуй надані матеріали про ринок AI-агентів. '
        'Використовуй лише їх: не додавай фактів, яких у матеріалах немає. '
        'Тема аналізу: {topic}\n\n'
        'Матеріали:\n{source_material}'
    ),
    expected_output=(
        'Структурований звіт у форматі markdown з трьома розділами: '
        'Фреймворки (таблиця), Тренди (список), Виклики (список). '
        'Якщо матеріалів для розділу бракує, напиши: '
        '«У наданих матеріалах даних немає».'
    ),
    agent=researcher,
)

# Задача зі structured output
from pydantic import BaseModel, Field

class ArticleMetadata(BaseModel):
    title: str = Field(description='Заголовок статті')
    summary: str = Field(description='Короткий опис (1-2 речення)')
    tags: list[str] = Field(description='Теги статті')
    word_count: int = Field(description='Кількість слів')

metadata_task = Task(
    description='Створити метадані для написаної статті.',
    expected_output='Метадані статті у структурованому форматі.',
    agent=editor,
    context=[write_task],
    output_pydantic=ArticleMetadata,
)
