import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import SelectorGroupChat
from autogen_agentchat.conditions import TextMentionTermination, MaxMessageTermination
from autogen_ext.models.openai import OpenAIChatCompletionClient


model_client = OpenAIChatCompletionClient(
    model='gpt-4.1-mini',
)


analyst = AssistantAgent(name='analyst', model_client=model_client,
    system_message='Ти — аналітик даних. Аналізуй інформацію, виділяй тренди.',
    description='Аналітик для аналізу даних та трендів')


developer = AssistantAgent(name='developer', model_client=model_client,
    system_message='Ти — розробник. Пропонуй технічні рішення та пиши код.',
    description='Розробник для технічних рішень та коду')


pm = AssistantAgent(name='project_manager', model_client=model_client,
    system_message='Ти — проєктний менеджер. Координуй роботу команди. '
                   'Коли задача виконана, напиши TERMINATE.',
    description='PM для координації та контролю прогресу')


team = SelectorGroupChat(
    participants=[analyst, developer, pm],
    model_client=model_client,
    termination_condition=(TextMentionTermination('TERMINATE', sources=['project_manager']) | MaxMessageTermination(20)),
    allow_repeated_speaker=False,
)



async def main() -> None:
    try:
        result = await team.run(
            task="Проаналізуйте синтетичні продажі за січень, лютий і березень: 120, 135, 128 одиниць."
        )
        for msg in result.messages:
            print(f"[{msg.source}]: {str(msg.content)[:200]}")
        print(result.stop_reason)
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
