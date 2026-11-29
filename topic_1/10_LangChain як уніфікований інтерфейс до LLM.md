# LangChain як уніфікований інтерфейс до LLM

Джерело — <https://www.edu.goit.global/uk/learn/38442047/52000678/52002473/training?blockId=52500474>  
Дата збереження — 2026-11-28  
Дата технічної перевірки — 2026-11-28

## **Проблема неоднорідності LLM API**

При побудові AI-агентів та інтелектуальних систем розробники працюють із різними форматами запитів, відповідей і викликів інструментів. Наприклад, у OpenAI Chat Completions виклики функцій містяться в `choices[].message.tool_calls`, а в OpenAI Responses API — в елементах `output[]` типу `function_call`. Anthropic Messages API використовує блоки `tool_use` у масиві `content`. Формат декларації інструмента й спосіб передавання його результату назад моделі також залежать від API.

Ця неоднорідність створює **низку практичних проблем**:

- **переносимість коду** — при зміні провайдера потрібно перевірити формати й доступність потрібних можливостей;
- **тестування** — для порівняння моделей на однакових завданнях потрібна спільна обробка повідомлень і результатів;
- **стійкість системи** — адаптери спрощують підключення резервної моделі, а умови перемикання та сумісність резервної моделі потрібно визначити окремо.

## **Єдиний інтерфейс для всіх провайдерів**

> 💡 **LangChain** — це open-source фреймворк, який надає спільний інтерфейс чат-моделей для підтримуваних інтеграцій.

Для OpenAI, Google Gemini, Anthropic, Mistral і Ollama можна застосувати ті самі методи `Runnable`: `invoke`, `batch`, `stream` та `ainvoke`. Інтеграція перетворює повідомлення LangChain на формат відповідного API. Підтримка ролей, типів вмісту, параметрів генерації, викликів інструментів і структурованого виводу залежить від провайдера, моделі й версії пакета.

У LangChain 1.0 з’явився високорівневий API `langchain.agents.create_agent`. У міграції на v1 він замінює застарілий `langgraph.prebuilt.create_react_agent` і підтримує middleware. Політика стабільності поширюється на публічні API в межах описаних у ній гарантій. Пакети інтеграцій мають окремі версії.

Архітектурно LangChain складається з кількох рівнів. Ядро `langchain-core` містить базові абстракції повідомлень, моделей, інструментів і `Runnable`. Основний пакет `langchain` надає високорівневий API агентів і middleware. **LangGraph** забезпечує виконання агентів і дає змогу будувати власні графи. Пакети інтеграцій забезпечують роботу з конкретними провайдерами.

> ☝ **Важливо!**  
> *На момент виходу LangChain 1.0 мінімальною версією був Python 3.10. Станом на 2026-11-28 перевірений тут пакет `langchain 1.5.2` вимагає Python `>=3.11,<4`. Для інших версій перевіряйте метадані пакета та інтеграцій.*

### Додаткове пояснення — ліцензія MIT

**Питання.** Що означає MIT у контексті LangChain?

**Пояснення.** MIT — дозвільна ліцензія. Вона дозволяє використовувати, змінювати й поширювати код, зокрема в комерційних проєктах. У копіях або суттєвих частинах коду потрібно зберігати повідомлення про авторське право й текст дозволу. Код надається без гарантій. Умови доступу до API моделей визначаються окремо. [LangChain — MIT License](https://github.com/langchain-ai/langchain/blob/master/LICENSE).

## **Встановлення необхідних пакетів**

Встановіть основний пакет і інтеграції для провайдерів, з якими плануєте працювати. Для запуску всіх наведених прикладів потрібні такі пакети:

```bash
# Основний пакет, який встановлює langchain-core і langgraph як залежності
python -m pip install langchain

# Інтеграції з хмарними провайдерами
python -m pip install langchain-openai langchain-google-genai
python -m pip install langchain-anthropic langchain-mistralai

# Інтеграція з локальним Ollama
python -m pip install langchain-ollama
```

Для хмарних прикладів нижче передайте ключі через змінні середовища процесу. Як шаблон можна використати такий файл `.env` і завантажити його засобами свого середовища запуску. Приклади самі цей файл не завантажують. Для Gemini Developer API інтеграція спочатку шукає `GOOGLE_API_KEY`, а за його відсутності — `GEMINI_API_KEY`.

```dotenv
OPENAI_API_KEY=...
GOOGLE_API_KEY=...
ANTHROPIC_API_KEY=...
MISTRAL_API_KEY=...
```

Для локального Ollama запустіть сервер за адресою `http://localhost:11434` та завантажте модель із прикладу командою `ollama pull llama3.1:8b`. Для цього локального підключення ключ не потрібен.

## **Єдиний інтерфейс для різних провайдерів**

П’ять адаптерів нижче приймають той самий список системного повідомлення й запиту користувача. Моделі наведено як приклади. Псевдонім `mistral-large-latest` може вказувати на різні версії з часом. Запуск із реальними відповідями залежить від доступності ідентифікатора для конкретного облікового запису або локального сервера. Параметри генерації залишено за замовчуванням, оскільки їх підтримка може відрізнятися навіть між моделями одного провайдера.

```python
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_anthropic import ChatAnthropic
from langchain_mistralai import ChatMistralAI
from langchain_ollama import ChatOllama

models = {
    "openai": ChatOpenAI(model="gpt-5.2"),
    "gemini": ChatGoogleGenerativeAI(model="gemini-3.8-flash", vertexai=False),
    "claude": ChatAnthropic(model="claude-sonnet-5-5"),
    "mistral": ChatMistralAI(model="mistral-large-latest"),
    "ollama": ChatOllama(model="llama3.1:8b", base_url="http://localhost:11434"),
}

messages = [
    SystemMessage(content="Ти експерт з AI-агентів. Відповідай стисло."),
    HumanMessage(content="Що таке agentic loop?"),
]

for name, model in models.items():
    response = model.invoke(messages)
    print(f"{name}: {response.text[:200]}")
```

Для цих чат-моделей `invoke()` повертає `AIMessage`. Поле `content` може містити рядок або список блоків, `content_blocks` надає стандартизоване подання блоків, а `text` витягує текстову частину. `tool_calls` містить нормалізовані запити на виконання інструментів, якщо модель їх повернула. `usage_metadata` стандартизує відомості про витрати токенів, коли вони доступні, а вміст `response_metadata` залежить від інтеграції.

Через `init_chat_model` модель можна задати у форматі `провайдер:модель`. Явний префікс визначає інтеграцію, а її пакет має бути встановлений.

```python
from langchain.chat_models import init_chat_model

model = init_chat_model("openai:gpt-5.2")
print(model.invoke("Що таке agentic loop?").text)
```

### Додаткове пояснення — ідентифікатор моделі й адаптер

**Питання.** Що таке string-ідентифікатор моделі й навіщо потрібен адаптер?

**Пояснення.** У `openai:gpt-5.2` префікс `openai` обирає інтеграцію, а `gpt-5.2` — назва моделі в API провайдера. Рядок можна читати з конфігурації замість явного імпорту `ChatOpenAI`. Пакет `langchain-openai` реалізує адаптер. Він перетворює спільні повідомлення й описи інструментів у формат OpenAI та представляє відповідь як `AIMessage`. Потрібні встановлений пакет і відповідні облікові дані. Під час заміни провайдера перевіряють можливості вибраної моделі. [LangChain — Models](https://docs.langchain.com/oss/python/langchain/models), [OpenAI — GPT-5.2](https://developers.openai.com/api/docs/models/gpt-5.2).

## **Порівняння адаптерів LangChain**

**Порівняння LangChain-адаптерів для LLM-провайдерів станом на 2026-11-28**

| Адаптер | Провайдер | Пакет | Середовище в прикладі |
|---|---|---|---|
| `ChatOpenAI` | OpenAI | `langchain-openai` | Хмара |
| `ChatGoogleGenerativeAI` | Google | `langchain-google-genai` | Хмара |
| `ChatAnthropic` | Anthropic | `langchain-anthropic` | Хмара |
| `ChatMistralAI` | Mistral AI | `langchain-mistralai` | Хмара |
| `ChatOllama` | Ollama | `langchain-ollama` | Локальний сервер |

1. Для **Azure OpenAI v1** застосовуйте `ChatOpenAI` з `base_url`, який закінчується на `/openai/v1/`, і назвою розгортання в `model`. Для попереднього версійного API використовуйте `AzureChatOpenAI` з `azure_endpoint`, `azure_deployment` і `api_version`. Обидва класи належать до `langchain-openai`.
2. Починаючи з `langchain-google-genai 4.0`, `ChatGoogleGenerativeAI` працює через Gemini Developer API або Gemini Enterprise Agent Platform (Vertex AI). Для Gemini цей клас замінює `ChatVertexAI` з пакета `langchain-google-vertexai`.
3. Усі п’ять адаптерів мають `bind_tools()` для клієнтських інструментів. Перевіряйте підтримку викликів та потрібного режиму вибору інструмента для конкретної моделі й API. Для Ollama документація LangChain демонструє tool calling на `gpt-oss:20b`. Підтримку інших моделей або тегів потрібно перевіряти окремо.

## **Уніфікований Tool Calling**

> **Tool calling (виклик інструментів)** — це механізм, за допомогою якого модель може структуровано запитати виконання функції.

Для клієнтських інструментів декоратор `@tool` будує схему вхідних аргументів із типів і використовує docstring як опис інструмента. Метод `bind_tools()` передає декларації моделі у форматі провайдера. Після виклику застосунок читає `AIMessage.tool_calls`, виконує дозволені функції та додає результати до історії як `ToolMessage` з відповідними `tool_call_id`. Інструменти, які виконує сам провайдер, мають окремий контракт.

```python
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

@tool
def add(a: int, b: int) -> int:
    """Додати два цілі числа."""
    return a + b

llm = ChatOpenAI(model="gpt-5.2")
llm_with_tools = llm.bind_tools([add])
messages = [HumanMessage(content="Використай інструмент, щоб додати 8 і 9.")]
response = llm_with_tools.invoke(messages)

if response.tool_calls:
    messages.append(response)
    for call in response.tool_calls:
        if call["name"] != add.name:
            raise ValueError(f"Невідомий інструмент: {call['name']}")
        value = add.invoke(call["args"])
        messages.append(ToolMessage(content=str(value), tool_call_id=call["id"]))
    response = llm_with_tools.invoke(messages)
    if response.tool_calls:
        raise RuntimeError("Цей приклад обробляє лише один раунд викликів.")

print(response.text)
```

Приклад обробляє один раунд викликів. Якщо модель повертає текст одразу, застосунок виводить його. Якщо модель повертає один або кілька запитів, застосунок виконує їх і передає всі результати моделі для текстової відповіді. Якщо модель запитує ще один раунд, приклад завершується з повідомленням про ліміт.

Для сумісної моделі Anthropic схему інструмента можна прив’язати тим самим методом. Нижче наведено заміну рядків, які створюють модель і прив’язують інструмент у попередньому прикладі. Доступні значення `tool_choice` та підтримка паралельних викликів залежать від інтеграції й моделі. Наприклад, Claude Sonnet 5.5 відхиляє режими примусового виклику `any` і `tool` Claude API, тому приклад залишає вибір інструмента моделі.

```python
from langchain_anthropic import ChatAnthropic

llm = ChatAnthropic(model="claude-sonnet-5-5")
llm_with_tools = llm.bind_tools([add])
```

### Додаткове пояснення — native Tool Calling, bind_tools і runtime

**Питання.** Що означає «модель не підтримує Tool Calling»? Як тоді працюватиме агент?

**Пояснення.** Нативний протокол залежить від можливостей конкретної моделі та API чи сервера, через який її викликають. За його відсутності застосунок може попросити модель вивести текстову команду у визначеному форматі, наприклад `Action: get_weather` і `Action Input: Warsaw`, розібрати її, перевірити назву й аргументи та виконати дозволену дію. Парсер має обробляти відхилення від формату. Для наперед відомих переходів код може сам викликати інструмент за правилом.

**Питання.** Що робить `bind_tools()`?

**Пояснення.** Метод повертає модель із прив’язаними деклараціями інструментів для наступних запитів через сумісний API. Виклик клієнтського інструмента виконує агентний цикл або код застосунку. [LangChain — Models](https://docs.langchain.com/oss/python/langchain/models).

**Питання.** Що таке runtime у визначенні Tool Calling?

**Пояснення.** Runtime агента організовує виконання. Наприклад, він отримує запит `calculate(a=15, b=27)`, перевіряє назву й аргументи, виконує дозволену функцію та передає 42 моделі з ідентифікатором виклику. LangGraph керує вузлами, переходами й станом графа, а Python виконує код функції. [LangGraph — Overview](https://docs.langchain.com/oss/python/langgraph/overview), [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling).

## **Протокол Runnable та додаткові можливості**

Чат-моделі LangChain реалізують інтерфейс `Runnable`:

- **`invoke(input)`** — синхронна обробка одного входу.
- **`ainvoke(input)`** — асинхронний інтерфейс. Залежно від інтеграції він використовує асинхронний клієнт або запускає синхронний виклик у пулі потоків.
- **`stream(input)`** — ітерація за фрагментами. Для чат-моделі з потоковою підтримкою це фрагменти повідомлення, які можуть містити текст або дані виклику інструмента. Базова реалізація `Runnable.stream` повертає один результат `invoke`.
- **`batch([input1, input2, ...])`** — обробка кількох входів. Типова реалізація паралельно викликає `invoke` на боці клієнта. Окремі пакетні API провайдерів мають власні контракти.

Ці методи доступні й для інших компонентів, які реалізують `Runnable`. Оператор `|` поєднує такі компоненти в послідовність. Наприклад, у `prompt | model | parser` шаблон формує повідомлення для моделі, а парсер отримує її результат.

### Додаткове пояснення — RunnableLambda та RunnableSequence

**Питання.** Що таке Runnable і як він виглядає?

**Пояснення.** Runnable — компонент зі спільним інтерфейсом виконання. `RunnableLambda` обгортає звичайну Python-функцію. Оператор `|` створює `RunnableSequence` і передає вихід лівого компонента на вхід правого.

~~~python
from langchain_core.runnables import RunnableLambda

double = RunnableLambda(lambda value: value * 2)
add_ten = RunnableLambda(lambda value: value + 10)
chain = double | add_ten

assert chain.invoke(5) == 20
assert chain.batch([1, 2, 3]) == [12, 14, 16]
~~~

У корутині той самий ланцюжок можна викликати через `await chain.ainvoke(5)`. У цьому прикладі обидва кроки повертають значення за раз, тому `stream(5)` видає один результат. [LangChain — Runnables](https://reference.langchain.com/python/langchain-core/runnables).

### Додаткове пояснення — aiohttp та конкурентні HTTP-запити

**Питання.** Що таке aiohttp?

**Пояснення.** Це Python-бібліотека з асинхронним HTTP-клієнтом і сервером. `await` дає поточній корутині призупинитися на час очікування, щоб цикл подій міг виконувати інші задачі. Кілька послідовних `await` у циклі очікують запити по одному. Для незалежних корутин можна використати `asyncio.gather()` або `asyncio.TaskGroup`. Група задач скасовує решту запитів, якщо один завершується з помилкою. HTTP-запити можуть спільно використовувати пул з’єднань однієї `ClientSession`.

~~~python
import asyncio

import aiohttp


async def fetch(session, url):
    async with session.get(url) as response:
        response.raise_for_status()
        return await response.text()


async def fetch_all(urls):
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=10)
    ) as session:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(fetch(session, url)) for url in urls]
        return [task.result() for task in tasks]
~~~

В асинхронному коді викликають `await fetch_all(urls)`. Зі звичайного скрипту можна запустити `asyncio.run(fetch_all(urls))`. Виграш у часі залежить від затримок і обмежень мережі. [aiohttp — Client quickstart](https://docs.aiohttp.org/en/stable/client_quickstart.html), [Python — asyncio.gather](https://docs.python.org/3/library/asyncio-task.html#asyncio.gather).

## **Побудова агента через create_agent**

Функція `create_agent` створює граф LangGraph із циклом «модель → інструменти → модель». Граф передає історію моделі. Якщо вона повертає виклики клієнтських інструментів, граф виконує їх, додає результати як `ToolMessage` і знову викликає модель. За звичайного виконання цикл завершується, коли модель повертає повідомлення без викликів інструментів. Достатність відповіді визначається умовами прикладного завдання.

## **Ключові параметри create_agent**

- **`model`** — екземпляр чат-моделі або ідентифікатор, наприклад `"openai:gpt-5.2"`.
- **`tools`** — список інструментів. Можна передавати звичайні функції або об’єкти `BaseTool`, зокрема створені за допомогою `@tool`.
- **`system_prompt`** — інструкції для моделі. Тут можна описати мету, правила й критерій достатності відповіді. Виконувані ліміти задаються окремо.
- **`response_format`** — опціональна схема або стратегія структурованого виводу. При успішному виконанні результат доступний у `result["structured_response"]`. `ProviderStrategy` використовує можливість провайдера, а `ToolStrategy` — виклик інструмента. Автоматичний вибір за профілем моделі доступний з `langchain>=1.1`. Якщо агент використовує інші інструменти разом зі структурованим виводом, потрібна підтримка такої комбінації.

Нижче агент працює з умовними даними. У системному промпті описано завдання, а `ModelCallLimitMiddleware` дозволяє до п’яти викликів моделі за один запуск. Якщо агенту потрібен шостий виклик, запуск завершується помилкою. Ліміт рахує виклики моделі, а один виклик моделі може породити кілька викликів інструментів.

```python
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

@tool
def get_demo_population(place: Literal["Київ", "Україна"]) -> int:
    """Повернути умовну чисельність населення Києва або України."""
    return {"Київ": 3_000_000, "Україна": 40_000_000}[place]

@tool
def calculate_percentage(part: int, total: int) -> float:
    """Обчислити відсоток для частини та додатного цілого."""
    if total <= 0:
        raise ValueError("Ціле має бути додатним.")
    return 100 * part / total

system_prompt = """
МЕТА: Визначити частку за умовними даними.
ПРАВИЛА: Отримай обидва числа через get_demo_population.
Для обчислення частки використай calculate_percentage.
КРИТЕРІЙ ЗАВЕРШЕННЯ: Наведи частку у відсотках і зазнач, що дані умовні.
Відповідай українською.
"""

agent = create_agent(
    model=ChatOpenAI(model="gpt-5.2"),
    tools=[get_demo_population, calculate_percentage],
    system_prompt=system_prompt,
    middleware=[ModelCallLimitMiddleware(run_limit=5, exit_behavior="error")],
)

result = agent.invoke({
    "messages": [HumanMessage(content="Яка умовна частка населення Києва в населенні України?")]
})

for message in result["messages"]:
    print(f"[{message.type}] {message.text[:200]}")
```

Граф агента можна запускати з потоковим виводом або включати до більшого графа. Для збереження стану й повернення до контрольної точки налаштуйте checkpointer та ідентифікатор потоку `thread_id`. Для підтвердження дії людиною потрібна також налаштована точка зупинки, наприклад через `HumanInTheLoopMiddleware`.

### Додаткове пояснення — фіксовані дані й зовнішній API

**Питання.** Чи захардкожені дані в `get_population()`?

**Пояснення.** У демонстраційному словнику, як у `get_demo_population` вище, значення записані в коді й не оновлюються автоматично. Це дає передбачуваний результат для практики з Tool Calling. У реальній інтеграції функція може читати значення з API за однозначним кодом країни, валідувати відповідь і повертати число разом із датою та джерелом. Сценарій окремо обробляє таймаут, відсутність даних і помилку провайдера. Джерело визначає реалізація функції.

### Додаткове пояснення — checkpointing, rewind і human-in-the-loop

**Питання.** Що таке rewind у LangGraph і як відновити виконання після паузи?

**Пояснення.** Checkpointer записує знімки стану на межах кроків графа для певного `thread_id`. У документації LangGraph *time travel* охоплює *replay* і *fork*. Rewind описує повернення до попередньої контрольної точки. Для replay граф продовжують від неї зі збереженим станом. Для fork із попередньої точки створюють нову гілку зі зміненим станом. Наприклад, після очищення даних можна повторити обчислення метрик або створити гілку з іншими параметрами. Вузли після контрольної точки виконуються знову, тому відповіді моделі й API можуть відрізнятися.

Для human-in-the-loop задають точку паузи, наприклад `interrupt()`. Після рішення людини граф відновлюють через `Command(resume=...)` з тим самим `thread_id`. У `HumanInTheLoopMiddleware` значення `resume` містить рішення щодо запропонованих викликів. Під час відновлення вузол з `interrupt()` запускається з початку, тому операції перед паузою можуть повторитися. Повернення до знімка стану не скасовує зовнішні дії. Для відновлення після перезапуску потрібен checkpointer зі стійким сховищем. [LangGraph — Time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel), [LangGraph — Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [LangChain — Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop).

## **Перевірка прикладів**

Команди, імпорти й виклики звірено з офіційною документацією. Локальний запуск перевіряв інтерфейс LangChain з підставними відповідями моделей. Запити до хмарних API й реальні відповіді локальної моделі не перевірялися.

## Додаткові запитання та пояснення

### Додаткове пояснення — eval(), __builtins__ та математичний парсинг

**Питання.** Що таке `eval()` та `__builtins__`? Як обчислювати математичні вирази від користувача?

**Пояснення.** `eval()` обчислює Python-вираз із тексту або об’єкта коду. Вирази Python можуть викликати функції й звертатися до об’єктів, тому недовірений текст передавати в `eval()` небезпечно. `__builtins__` пов’язує глобальний простір імен із вбудованими іменами на кшталт `len` та `sum`. Якщо в переданому словнику `globals` цього ключа немає, `eval()` додає стандартний набір вбудованих імен. Передавання `{"__builtins__": {}}` прибирає їхній прямий пошук, але не ізолює виконання і не обмежує обчислювальні витрати.

**Приклад.** Для калькулятора можна розібрати вираз через `ast.parse(expression, mode="eval")` і власним обходом обчислити лише дозволені вузли. Для `2 + 3 * 4` достатньо цілих літералів, додавання й множення. Перевіряйте розмір рядка до розбору, а також глибину дерева, кількість вузлів і величину чисел, включно з проміжними результатами. Імена, виклики та доступ до атрибутів відхиляйте. Для операції з наперед визначеними аргументами можна використати функцію `add(a, b)` з типізованими параметрами, як у прикладі Tool Calling. `ast.literal_eval()` призначений для літералів і контейнерів. [Python — eval](https://docs.python.org/3/library/functions.html#eval), [Python — ast](https://docs.python.org/3/library/ast.html).
