# Google Agent Development Kit (ADK)

Google Agent Development Kit (ADK) — фреймворк із відкритим кодом для агентних систем, опублікований Google 9 квітня 2025 року за ліцензією Apache 2.0. Агенти описуються в коді й можуть працювати з Gemini або з іншими моделями через адаптери. Приклади підготовлено для **google-adk 2.14.0** та Python 3.11 або новішого, який задовольняє вимоги пакета. Робочі агенти з лекції залишено для сумісності з її навчальним задумом. [Випуск ADK 2.14.0](https://github.com/google/adk-python/releases/tag/v2.14.0)

![Мем із презентації про вибір інструмента під завдання](images/slide_21.png)

Філософію ADK можна описати як середовище для побудови агентів, керування сесіями й станом, спостереження за подіями, локального тестування та розгортання.

## Ключові сильні сторони:

- Apache 2.0 ліцензія
- Workflow agents (SequentialAgent, ParallelAgent, LoopAgent) — детермінована оркестрація без LLM-менеджера
- Нативна робота з Gemini
- Browser-based Dev UI через `adk web`
- Мульти-модельність через LiteLLM

## Інсталяція

**Приклад.** команди оболонки. [Файл](code/03_01_install_adk.sh)

```bash
python -m pip install "google-adk==2.14.0"
# Додатково для прикладу з кількома провайдерами
python -m pip install "litellm==1.113.3"
# У каталозі, що містить пакет агента з файлом agent.py і root_agent
adk web
```

## Архітектура: Agent, Tool, Session, Runner

| Компонент | Призначення | Ключові класи |
|----|----|----|
| Agent | LLM-агент для reasoning, tool use, делегування | Agent, LlmAgent, SequentialAgent, ParallelAgent, LoopAgent |
| Tool | Виконання зовнішніх дій та інтеграцій | FunctionTool, AgentTool, McpToolset |
| Session | Стан та історія окремої розмови | Session, InMemorySessionService, DatabaseSessionService |
| Runner | Запуск і оркестрація invocation | Runner, InMemoryRunner |

Коли Python-функцію передано в `tools=[...]`, ADK обгортає її у `FunctionTool` і використовує сигнатуру, анотації типів і рядок документації для схеми виклику.

![Ролі Runner і SessionService та передавання подій у Google ADK](images/slide_23.png)

`InMemorySessionService` тримає сесію в пам’яті процесу. Для тривалішого зберігання оберіть відповідний сервіс, наприклад `DatabaseSessionService`, і налаштуйте окремий доступ до сховища. [Сесії ADK](https://adk.dev/sessions/session/)

## Мінімальний запуск агента

Спершу створіть сесію через `await`, а потім зчитайте події через `async for`. У прикладі друкуються текстові частини фінальної відповіді, а клієнт і потік закриваються під час виходу з контексту.

**Приклад.** самодостатній — ADK і Gemini. [Файл](code/03_02_agent_runner.py)

```python
import asyncio
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from google.adk.agents import Agent

agent = Agent(
    name="assistant",
    model="gemini-3.8-flash",
    instruction="Ти — корисний помічник. Відповідай коротко й чітко.",
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(text='Що таке мультиагентна система?')])
    async with Runner(agent=agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=4),
        )) as events:
            async for event in events:
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
```

## Workflow Agents: SequentialAgent, ParallelAgent, LoopAgent

Workflow agents відповідають не за LLM-reasoning, а за **патерн виконання**: послідовний, паралельний або циклічний. Порядок етапів контролює код. Відповіді моделей, тривалість паралельних гілок і виклик інструмента завершення залежать від виконання. У ADK 2.x ці класи позначено як застарілі на користь нового графового Workflow: вони продовжують працювати, але під час створення виводять попередження DeprecationWarning і можуть бути прибрані в майбутніх версіях. Коротку сучасну альтернативу показано в розділі «Workflow: рекомендована альтернатива» нижче.

## SequentialAgent: послідовне виконання

Виконує `sub_agents` у порядку перерахування. Дані передаються через `output_key` — фінальна текстова відповідь агента зберігається у state під цим ключем. Усередині `instruction` доступ через шаблон `{key}`.

**Приклад.** фрагмент — передайте content_pipeline до Runner. [Файл](code/03_03_sequential.py)

```python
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
```

## ParallelAgent: паралельне виконання

Запускає кілька `sub_agents` **одночасно**. Доречно, коли гілки аналізу незалежні. Кожна гілка записує окремий ключ стану. Агрегатор запускається після завершення групи й читає `market`, `tech` і `competitors`. Надішліть матеріал з усіма трьома типами даних. Пропущену відповідь гілки слід обробляти окремо, якщо її ключ обов’язковий для шаблону.

**Приклад.** фрагмент — передайте research_pipeline до Runner. [Файл](code/03_04_parallel.py)

```python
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
```

## LoopAgent: ітеративне виконання

Повторює виконання `sub_agents` у циклі. Цикл завершується через виклик інструмента `exit_loop` або після досягнення `max_iterations`. Інструмент встановлює ознаку завершення циклу. Останню чернетку зберігає стан `draft`; після ліміту ітерацій вона може ще потребувати редагування. [Цикли ADK](https://adk.dev/agents/workflow-agents/loop-agents/)

**Приклад.** фрагмент — передайте improvement_loop до Runner. [Файл](code/03_05_loop.py)

```python
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.tools import exit_loop

MODEL = "gemini-3.8-flash"

generator = LlmAgent(
    name="generator", model=MODEL,
    instruction="Ти — автор. Створи або покращ текст. "
                "Якщо є зворотний зв'язок, врахуй його: {feedback?}.",
    output_key="draft",
)

reviewer = LlmAgent(
    name="reviewer", model=MODEL,
    instruction="Ти — рецензент. Оціни текст {draft}. "
                "Якщо текст якісний, виклич tool `exit_loop`. "
                "Якщо потрібні покращення, поверни конкретний зворотний зв'язок.",
    tools=[exit_loop],
    output_key="feedback",
)

improvement_loop = LoopAgent(
    name="improvement_loop",
    sub_agents=[generator, reviewer],
    max_iterations=5,
)
```

Шаблон `{feedback?}` з `?` дозволяє ігнорувати відсутнє значення на першій ітерації.

## Workflow: рекомендована альтернатива

У ADK 2.x послідовність, розгалуження та цикли рекомендовано описувати графом `Workflow`. Вузлом може бути звичайна Python-функція без виклику моделі або агент. Ребра задають порядок, а результат кожного вузла стає `node_input` наступного, тому окремі `output_key` для передавання даних не потрібні. Приклад повторює ланцюжок «підготовка запиту → дослідник → автор» з детермінованим першим вузлом.

**Приклад.** самодостатній — ADK і Gemini. [Файл](code/03_08_workflow.py)

```python
import asyncio
from contextlib import aclosing

from google.adk import Agent, Workflow
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

MODEL = "gemini-3.8-flash"


def prepare_request(node_input: str) -> str:
    """Детермінований вузол без виклику моделі: готує запит для дослідника."""
    return f"Виділи ключові тези з матеріалу:\n{node_input.strip()}"


researcher = Agent(
    name="researcher", model=MODEL,
    instruction="Ти — дослідник. Виділи ключові тези й познач відомості, "
                "які слід перевірити.",
)

writer = Agent(
    name="writer", model=MODEL,
    instruction="Ти — технічний автор. На основі отриманих тез напиши "
                "коротку чернетку статті.",
)

# Кожен вузол отримує результат попереднього як node_input.
root_agent = Workflow(
    name="content_workflow",
    edges=[("START", prepare_request, researcher, writer)],
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(
        text="CrewAI описує ролі, Microsoft AutoGen AgentChat обмінюється "
             "повідомленнями, Google ADK будує агентів і графи.")])
    async with Runner(agent=root_agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=6),
        )) as events:
            async for event in events:
                # Відповідь дослідника теж є фінальною для його вузла,
                # тому результат конвеєра беремо від останнього вузла.
                # Шлях вузла має вигляд "content_workflow@1/writer@1".
                node_name = event.node_info.path.rsplit("/", 1)[-1].split("@", 1)[0]
                if (event.is_final_response() and event.content
                        and node_name == "writer"):
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
```

Відповідь дослідника також є фінальною для його вузла, тому приклад друкує лише відповідь автора. Вузол визначається за `event.node_info.path`, а не за `event.author`: автор події залежить від того, як вузол запущено, і не гарантує назви вузла. `Workflow` підтримує розгалуження за маршрутами, обробку вхідних даних людини, повтори й тайм-аути. Їх описано в [графових робочих процесах ADK](https://adk.dev/graphs/). За документацією патернів, `Workflow` поки не можна використати як `sub_agent` для `LlmAgent`. Навчальні приклади з `SequentialAgent`, `ParallelAgent` і `LoopAgent` вище залишено: вони працюють у версії 2.14.0 і показують ті самі патерни. [Патерни робочих процесів ADK](https://adk.dev/workflows/patterns/)

## Callback-система: контроль життєвого циклу агента

Callback-система охоплює точки перехоплення на рівнях агента, моделі та інструмента: `before_agent_callback`, `after_agent_callback`, `before_model_callback`, `after_model_callback`, `before_tool_callback`, `after_tool_callback`. Ці функції дають точки підключення перевірок, авторизації, кешу та політик. Перевірка підрядків нижче демонструє перехоплення запиту перед моделлю. Політика доступу до справжніх секретів має діяти і на рівні інструментів та сховищ.

**Приклад.** фрагмент — передайте monitored_agent до Runner. [Файл](code/03_06_callback.py)

```python
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

SENSITIVE_MARKERS = ("api_key", "secret", "password")

def block_sensitive_questions(callback_context: CallbackContext,
                               llm_request: LlmRequest) -> LlmResponse | None:
    """Блокує запити, схожі на спробу отримати секрети."""
    last_user_text = ""
    if llm_request.contents and llm_request.contents[-1].role == "user":
        parts = llm_request.contents[-1].parts or []
        last_user_text = " ".join(part.text for part in parts if part.text)
    if any(marker in last_user_text.lower() for marker in SENSITIVE_MARKERS):
        return LlmResponse(
            content=types.Content(role="model",
                parts=[types.Part(text="Запит зупинено policy-guardrail.")])
        )
    return None

monitored_agent = LlmAgent(
    name="monitored_agent", model="gemini-3.8-flash",
    instruction="Ти — помічник з аудитом і базовими guardrails.",
    before_model_callback=block_sensitive_questions,
)
```

## ADK з іншими LLM-провайдерами через LiteLLM

Різні агенти в одному ADK workflow можуть працювати на **різних моделях** — оптимізація вартості, якості та часу відповіді (затримки).

**Приклад.** фрагмент — передайте multi_model_pipeline до Runner, додайте ключі провайдерів. [Файл](code/03_07_litellm.py)

```python
from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm

researcher = LlmAgent(name="researcher", model="gemini-3.8-flash",
    instruction="Досліди тему й підготуй набір тез.", output_key="research")

writer = LlmAgent(name="writer", model=LiteLlm(model="openai/gpt-4.1-mini"),
    instruction="На основі матеріалу {research} напиши чернетку.", output_key="article_en")

reviewer = LlmAgent(name="reviewer",
    model=LiteLlm(model="anthropic/claude-sonnet-4-6"),
    instruction="Перевір текст {article_en}. Поверни редакторський відгук.", output_key="review")

multi_model_pipeline = SequentialAgent(
    name="multi_model_pipeline",
    sub_agents=[researcher, writer, reviewer],
)
```

[Довідник Python ADK](https://adk.dev/api-reference/python/google-adk.html) · [Моделі Gemini](https://ai.google.dev/gemini-api/docs/models) · [Параметри запуску](https://adk.dev/runtime/runconfig/)
