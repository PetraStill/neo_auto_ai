# Swarm-патерн — спеціалісти та правила передавання керування

> 💡 Додатковий матеріал
>
> Нижче розглянуто Swarm — патерн, у якому агенти передають контроль один одному без центрального координатора, і його реалізацію в AutoGen і Google ADK. Блок допоможе порівняти децентралізований підхід із централізованими архітектурами, а для роботи в курсі достатньо основного тексту.

Swarm — патерн координації, у якому поточний агент передає керування іншому спеціалісту за правилами. Початковий маршрутизатор може прийняти перший запит або допомогти з повторною маршрутизацією. У групі діють обмеження переходів, стану та кількості кроків.

![Початковий маршрутизатор і спеціалісти у схемі рою](images/slide_33.png)

| Характеристика | Supervisor-патерн | Swarm-патерн |
|----|----|----|
| Координація | Централізована | Децентралізована |
| Єдина точка відмови | Супервайзер є очевидним вузьким місцем | Залежить від реалізації: окремого координатора немає, але вузол повторної маршрутизації може стати таким самим вузьким місцем |
| Додавання спеціаліста | Оновити правила супервайзера та опис кандидата | Оновити дозволені переходи, опис спеціаліста й перевірки циклів |
| Передбачуваність | Зазвичай вища, бо маршрути зосереджено в одному місці | Залежить від дозволених переходів, лімітів і перевірок: без них нижча |
| Найкращі сценарії | Жорстко контрольовані workflow | Routing, support, distributed specialization |

Відсутність центрального координатора ще не гарантує відсутності єдиної точки відмови, а децентралізація сама по собі не робить рій менш передбачуваним. Обидві властивості визначають дозволені переходи: хто кому може передати керування, чи є шлях повернення та які ліміти зупиняють цикл.

## Handoff rules

Handoff rule визначає, **коли, кому і з яким контекстом** передається контроль. У сучасних реалізаціях handoff спирається на механізм tool calling.

Для правила передавання окремо визначають агента-одержувача, підставу, дозволений контекст, можливість повернення та умову зупинки. Повна історія зберігає деталі, але збільшує витрати й поширює зайві дані. Вибіркова історія потребує фільтра. Стислий підсумок компактніший, але може втрачати нюанси.

## Swarm в AutoGen

Приклад обмежує кількість повідомлень і приймає сигнал `DONE` лише від спеціаліста. З вимкненими паралельними викликами інструментів агент робить один вибір у межах відповіді. Сценарій лише пояснює наступні кроки й не виконує платіжних дій. [Swarm в AutoGen](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/swarm.html)

**Приклад.** самодостатній — AutoGen і OpenAI. [Файл](code/06_01_autogen_swarm.py)

```python
import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.teams import Swarm
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient


async def main() -> None:
    model_client = OpenAIChatCompletionClient(
        model="gpt-4.1-mini",
        parallel_tool_calls=False,
    )


    try:
        triage = AssistantAgent(name="triage", model_client=model_client,
            handoffs=["billing", "technical", "general"],
            description="Маршрутизатор customer support запитів.",
            system_message="Ти — triage-агент. Визнач тип запиту і передай спеціалісту. "
                           "Завжди передавай контроль відповідному агенту.")


        billing = AssistantAgent(name="billing", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — billing-спеціаліст. Допомагай з оплатою та поверненнями. "
                           "Якщо запит не billing — передай triage. Якщо вирішено — DONE.")


        technical = AssistantAgent(name="technical", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — технічний спеціаліст. Допомагай з багами та інтеграціями. "
                           "Якщо не технічний — передай triage. Якщо вирішено — DONE.")


        general = AssistantAgent(name="general", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — спеціаліст загальних питань. "
                           "Якщо потрібна інша спеціалізація — передай triage. Якщо завершено — DONE.")


        support_swarm = Swarm(
            participants=[triage, billing, technical, general],
            termination_condition=TextMentionTermination("DONE", sources=["billing", "technical", "general"]) | MaxMessageTermination(12),
        )

        await Console(support_swarm.run_stream(
            task="У мене подвійне списання з картки за березень. 49,99 долара списано двічі."
        ))
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
```

У цьому прикладі `billing`, `technical` і `general` мають `handoffs=["triage"]`, тобто можуть передати керування лише назад `triage`. Спеціалісти не передають запит один одному напряму, тому `triage` лишається обов’язковим вузлом повторної маршрутизації. Якщо він недоступний або помилково класифікує запит, перемкнутися між спеціалістами в обхід нього неможливо. Це висновок із коду прикладу, а не загальна властивість Swarm. Щоб дозволити прямі переходи, додайте потрібних одержувачів до `handoffs` і перевірте нові маршрути на цикли.

## Swarm-патерн у Google ADK

В ADK батьківський агент задає `sub_agents`. Під час виконання агент може передати керування через `transfer_to_agent`. Можливі адресати залежать від ієрархії та параметрів, зокрема `disallow_transfer_to_parent` і `disallow_transfer_to_peers`. У цьому прикладі спеціаліст завершує відповідь у своєму домені або повертає керування маршрутизатору. Інструкції в `instruction` лише просять про це; програмно повернення лише до `triage` забезпечує `disallow_transfer_to_peers=True` в обох спеціалістів. За замовчуванням цей параметр дорівнює `False`, тож без нього кожен спеціаліст може передати керування сусідньому. `RunConfig(max_llm_calls=8)` дає верхню межу викликів моделі для запуску.

![Делегування від маршрутизатора до доменних агентів у Google ADK](images/slide_36.png)

Схема на слайді 36 показує окремого спеціаліста із загальних питань. У прикладі прості загальні запити обробляє маршрутизатор. [Мультиагентні системи ADK](https://adk.dev/agents/multi-agents/)

**Приклад.** самодостатній — ADK і Gemini. [Файл](code/06_02_adk_handoff.py)

```python
import asyncio
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents import LlmAgent

billing_agent = LlmAgent(name="billing_specialist", model="gemini-3.8-flash",
    description="Обробляє питання щодо оплат та повернень.",
    disallow_transfer_to_peers=True,  # лише повернення до triage
    instruction="Ти — billing-спеціаліст. Якщо запит про оплату, поясни подальші кроки й заверши відповідь. Якщо запит іншого типу, передай triage.")

technical_agent = LlmAgent(name="technical_specialist", model="gemini-3.8-flash",
    description="Обробляє технічні проблеми.",
    disallow_transfer_to_peers=True,  # лише повернення до triage
    instruction="Ти — технічний спеціаліст. Якщо запит технічний, запропонуй наступний крок і заверши відповідь. Інакше передай triage.")

triage_agent = LlmAgent(name="triage", model="gemini-3.8-flash",
    description="Маршрутизатор customer support.",
    instruction="Передай питання про оплату billing_specialist, а технічне — technical_specialist. "
                "Для інших питань відповідай самостійно; якщо класифікація непевна, постав уточнення.",
    sub_agents=[billing_agent, technical_agent],
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(text='З моєї картки двічі списали 49,99 долара. Що робити?')])
    async with Runner(agent=triage_agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=8),
        )) as events:
            async for event in events:
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
```

В AutoGen одержувачів задає список `handoffs`, а в ADK — структура агентів і дозволи переходу. В обох прикладах спеціалісти повертаються лише до `triage`, тому він лишається вузлом повторної маршрутизації. В обох прикладах модель обирає маршрут з доступних їй варіантів. Додавання спеціаліста змінює множину можливих маршрутів, тому перевіряйте нові шляхи, повернення та завершення.
