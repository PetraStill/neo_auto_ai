from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.openai import OpenAIChatCompletionClient


model_client = OpenAIChatCompletionClient(
    model='gpt-4.1-mini',
)


def get_weather(city: str) -> str:
    """Повернути фіксовану демонстраційну відповідь для міста."""
    return f'Демонстраційна погода для {city}: +15°C, хмарно'


assistant = AssistantAgent(
    name='weather_assistant',
    model_client=model_client,
    tools=[get_weather],
    system_message=(
        'Ти — помічник з погоди. Використовуй інструмент get_weather '
        'для отримання інформації про погоду. Відповідай українською. '
        'Коли задача виконана, напиши TERMINATE.'
    ),
    description='Помічник із демонстраційною погодою',
)
