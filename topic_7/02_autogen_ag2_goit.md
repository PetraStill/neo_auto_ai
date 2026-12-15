# Microsoft AutoGen та AG2 — груповий чат і виконання коду

Microsoft AutoGen започаткувала команда Microsoft Research. Класична гілка **0.2** існувала до перебудови архітектури. З неї походить **AG2** — окремий проєкт спільноти. У AG2 стандартний пакет має назву `ag2`, а імпорти використовують простір імен `autogen`. Назва `pyautogen` зустрічається в історичних інструкціях, тому для нових середовищ AG2 використовуйте `ag2` і документацію AG2. [FAQ AG2](https://docs.ag2.ai/latest/docs/user-guide/FAQ/)

Microsoft перепроєктувала AutoGen у версії 0.4. Цей розділ використовує **Microsoft AutoGen AgentChat 0.7.5**. Пакети `autogen-agentchat`, `autogen-core` та `autogen-ext` постачають сучасний прикладний інтерфейс, рушій повідомлень і розширення відповідно. `GroupChat` та `GroupChatManager` зі старих прикладів належать до іншого інтерфейсу. Для нових проєктів Microsoft рекомендує Microsoft Agent Framework. [Міграція AutoGen 0.2 → 0.4](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/migration-guide.html) · [Випуск 0.7.5](https://github.com/microsoft/autogen/releases/tag/python-v0.7.5) · [Міграція на Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/migration-guide/from-autogen/)

Приклади використовують `gpt-4.1-mini` з реєстру моделей у 0.7.5. Для невідомого цьому випуску ідентифікатора клієнтові OpenAI потрібно передати `model_info`, звіривши можливості конкретної моделі та сімейство. [Реєстр моделей AutoGen 0.7.5](https://github.com/microsoft/autogen/blob/python-v0.7.5/python/packages/autogen-ext/src/autogen_ext/models/openai/_model_info.py)

**Ключова відмінність від CrewAI** — парадигма group chat. Замість послідовного виконання завдань агенти спілкуються у спільному потоці повідомлень. Для виконання коду є окремий `CodeExecutorAgent`.

![Порівняння групового чату AutoGen і командного процесу CrewAI](images/slide_14.png)

## Інсталяція та структура пакетів

**Приклад.** команди оболонки. [Файл](code/02_01_install_autogen.sh)

```bash
python -m pip install "autogen-agentchat==0.7.5" "autogen-ext[openai,docker]==0.7.5"
python -c 'from importlib.metadata import version; print(version("autogen-agentchat"))'
```

Структура імпортів: `autogen_agentchat` (з підкресленням) для основних компонентів, `autogen_ext` для розширень.

## Архітектура: agents, teams, termination

AutoGen 0.7 побудований навколо трьох рівнів абстракції. Запуск команди (`run`, `run_stream`) асинхронний. Конфігурація агентів і команд використовує звичайні конструктори.

![Агенти, команда й умови завершення в AgentChat](images/slide_16.png)

У `GraphFlow` доступні переходи, задані через `DiGraphBuilder`; режим має експериментальний статус у цій гілці.

| Компонент | Призначення | Приклади | Аналог у CrewAI |
|----|----|----|----|
| Agents | Виконавці з різними можливостями | AssistantAgent, UserProxyAgent, CodeExecutorAgent | Agent |
| Teams | Групи агентів з логікою координації | RoundRobinGroupChat, SelectorGroupChat, Swarm, GraphFlow | Crew + Process |
| Termination | Умови зупинки виконання | MaxMessageTermination, TextMentionTermination, HandoffTermination,TimeoutTermination | (вбудовано в Process) |

## AssistantAgent

Поведінку `AssistantAgent` задають `system_message`, модель, доступні інструменти, контекст і правила передавання. Поле `description` описує роль для інших компонентів, зокрема селектора. Нижче інструмент повертає фіксований навчальний приклад погоди.

**Приклад.** фрагмент конфігурації. [Файл](code/02_02_assistant_weather.py)

```python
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
```

## Termination Conditions

Умови зупинки комбінуються через `|` (логічне АБО) і `&` (логічне І). Команда перевіряє нові повідомлення та події у визначені моменти. `MaxMessageTermination` рахує повідомлення згідно з конфігурацією. `TimeoutTermination` перевіряє час у точці виклику умови. Для обмеження завислого запиту потрібен окремий дедлайн клієнта чи скасування. `TextMentionTermination` перевіряє підрядок, тому джерело повідомлення варто обмежити.

![Ілюстрація умов завершення командного діалогу](images/slide_18.png)

[Умови завершення AutoGen](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html)

| Condition              | Коли спрацьовує        | Типовий use case       |
|------------------------|------------------------|------------------------|
| MaxMessageTermination  | Після N повідомлень    | Аварійний ліміт        |
| TextMentionTermination | Коли з'являється текст | Агент пише "TERMINATE" |
| HandoffTermination     | При handoff до target  | Передача людині        |
| TimeoutTermination     | Після timeout секунд   | Тайм-аут виконання     |
| TokenUsageTermination  | Після N токенів        | Budget control         |

**Приклад.** фрагмент конфігурації. [Файл](code/02_03_termination.py)

```python
from autogen_agentchat.conditions import (
    TextMentionTermination, MaxMessageTermination, TimeoutTermination,
)

combined = (
    TextMentionTermination('TERMINATE', sources=['project_manager'])
    | MaxMessageTermination(20)
    | TimeoutTermination(timeout_seconds=120.0)
)
```

## Teams: RoundRobinGroupChat та SelectorGroupChat

**RoundRobinGroupChat** — агенти говорять по черзі у фіксованому порядку. Черга може повторюватися до зупинки. `Process.sequential` у CrewAI виконує список завдань, тому аналогія стосується фіксованого порядку.

**SelectorGroupChat** — LLM-модель динамічно обирає наступного спікера на основі контексту розмови. Аналогічно supervisor-патерну з Теми 6.

**Приклад.** самодостатній — AutoGen, OpenAI. [Файл](code/02_04_selector_team.py)

```python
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
```

## Code Execution: CodeExecutorAgent

`CodeExecutorAgent` розпізнає блоки коду в повідомленнях і передає їх налаштованому виконавцеві. У прикладі код пропонує окремий `AssistantAgent`. Конфігурація `CodeExecutorAgent` із власним `model_client` також може генерувати код. Це корисно, наприклад, для обчислень і аналізу даних. [Довідник CodeExecutorAgent](https://microsoft.github.io/autogen/stable/reference/python/autogen_agentchat.agents.html#autogen_agentchat.agents.CodeExecutorAgent)

| Executor | Середовище | Ізоляція | Коли використовувати |
|----|----|----|----|
| LocalCommandLineCodeExecutor | Локальний shell | Немає | Розробка, тестування |
| DockerCommandLineCodeExecutor | Контейнер Docker | Залежить від мережі, змонтованих каталогів і прав | Контрольоване локальне або серверне середовище |
| ACADynamicSessionsCodeExecutor | Azure Container Apps Dynamic Sessions | Керовані ізольовані сесії; права й мережу налаштовує оператор | Хмарне виконання |

**Приклад.** самодостатній — AutoGen, OpenAI і Docker. [Файл](code/02_05_code_executor.py)

```python
import asyncio
from tempfile import TemporaryDirectory

from autogen_agentchat.agents import (
    ApprovalRequest, ApprovalResponse, AssistantAgent, CodeExecutorAgent,
)
from autogen_agentchat.conditions import MaxMessageTermination, TextMessageTermination
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.code_executors.docker import DockerCommandLineCodeExecutor
from autogen_ext.models.openai import OpenAIChatCompletionClient

APPROVED_CODE = "print(sum([2, 3, 5]))"


def approve_code(request: ApprovalRequest) -> ApprovalResponse:
    """Дозволяє лише заздалегідь заданий навчальний фрагмент."""
    approved = request.code.strip() == APPROVED_CODE
    return ApprovalResponse(
        approved=approved,
        reason="Відомий навчальний приклад." if approved else "Код поза списком дозволених.",
    )


async def main() -> None:
    model = OpenAIChatCompletionClient(model="gpt-4.1-mini")
    try:
        with TemporaryDirectory() as work_dir:
            async with DockerCommandLineCodeExecutor(
                image="python:3.12-slim", work_dir=work_dir, timeout=30
            ) as executor:
                coder = AssistantAgent(
                    name="coder", model_client=model,
                    system_message=(
                        "Поверни лише огороджений блок Python з одним рядком: " + APPROVED_CODE
                    ),
                )
                runner = CodeExecutorAgent(
                    name="code_executor", code_executor=executor, sources=["coder"],
                    supported_languages=["python"], approval_func=approve_code,
                )
                team = RoundRobinGroupChat(
                    [coder, runner],
                    termination_condition=(
                        TextMessageTermination("code_executor") | MaxMessageTermination(6)
                    ),
                )
                result = await team.run(task="Обчисли суму 2, 3 і 5 зразком коду.")
                for message in result.messages:
                    print(f"[{message.source}] {getattr(message, 'content', '')}")
    finally:
        await model.close()


if __name__ == "__main__":
    asyncio.run(main())
```

> Локальний виконавець запускає код із правами поточного процесу. У прикладі Docker ізолює робочий каталог, а сам код пропускається лише за точного збігу з відомим навчальним рядком. Для реальних завдань контролюйте мережу, права процесу, ресурси, монтування і секрети незалежно від оркестратора. На слайді 19 ізоляцію названо «повною». Сам контейнер такої гарантії не дає. [Виконавці командного рядка](https://microsoft.github.io/autogen/stable/user-guide/core-user-guide/framework/command-line-code-executors.html)

> Human-in-the-Loop AutoGen підтримує HITL через: UserProxyAgent для прямої взаємодії з людиною, approval_func у CodeExecutorAgent для підтвердження виконання коду, та HandoffTermination для передавання керування людині.

![Ілюстрація з презентації до обговорення ризиків виконання коду](images/slide_19.png)
