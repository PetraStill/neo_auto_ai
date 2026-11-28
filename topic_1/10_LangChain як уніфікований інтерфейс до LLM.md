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

## **Протокол Runnable та додаткові можливості**

Чат-моделі LangChain реалізують інтерфейс `Runnable`:

- **`invoke(input)`** — синхронна обробка одного входу.
- **`ainvoke(input)`** — асинхронний інтерфейс. Залежно від інтеграції він використовує асинхронний клієнт або запускає синхронний виклик у пулі потоків.
- **`stream(input)`** — ітерація за фрагментами. Для чат-моделі з потоковою підтримкою це фрагменти повідомлення, які можуть містити текст або дані виклику інструмента. Базова реалізація `Runnable.stream` повертає один результат `invoke`.
- **`batch([input1, input2, ...])`** — обробка кількох входів. Типова реалізація паралельно викликає `invoke` на боці клієнта. Окремі пакетні API провайдерів мають власні контракти.

Ці методи доступні й для інших компонентів, які реалізують `Runnable`. Оператор `|` поєднує такі компоненти в послідовність. Наприклад, у `prompt | model | parser` шаблон формує повідомлення для моделі, а парсер отримує її результат.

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

## **Перевірка прикладів**

Команди, імпорти й виклики звірено з офіційною документацією. Локальний запуск перевіряв інтерфейс LangChain з підставними відповідями моделей. Запити до хмарних API й реальні відповіді локальної моделі не перевірялися. Статус кожного прикладу, версії пакетів і першоджерела наведено в [журналі змін](<10_LangChain як уніфікований інтерфейс до LLM_changes.md>).
