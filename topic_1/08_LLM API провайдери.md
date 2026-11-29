# LLM API провайдери

Джерело — <https://www.edu.goit.global/uk/learn/38442047/52000678/52002473/training?blockId=52500153>  
Дата збереження — 2026-11-28  
Дата технічної перевірки моделей, API, SDK і статусів — **2026-11-28**.

> 💡**Додатковий матеріал**
>
> Нижче розглянуто нативні Python SDK чотирьох провайдерів: OpenAI, Google (Gemini API), Anthropic (Claude API) і Mistral AI. Приклади показують виклик моделі, стан діалогу, інструменти та структурований вихід. Порівняльна таблиця розташована після прикладів.
>
> LangChain надає спільний інтерфейс для моделей. Підтримка конкретного інструмента, режиму стримінгу або схеми виходу залежить від інтеграції, моделі й API провайдера. [LangChain — Models](https://docs.langchain.com/oss/python/langchain/models).

У прикладах використано конкретні API-ідентифікатори. Для запуску задайте ключ відповідного провайдера в середовищі. Функції погоди повертають фіксовані демонстраційні дані.

**OpenAI API**

На дату перевірки каталог виділяє GPT-6.2 Astra (`gpt-6.2-astra`), GPT-6.2 Sol (`gpt-6.2-sol`) і GPT-6 Luna (`gpt-6-luna`). Нижче використано GPT-5.2 (`gpt-5.2`), попередню флагманську модель, картка якої документує Chat Completions, Responses, виклики функцій, Structured Outputs і стримінг. Для неї вказано контекст 400 000 токенів і `reasoning.effort` зі значеннями `none`, `low`, `medium`, `high`, `xhigh`. Варіанти ChatGPT й API-ідентифікатори звіряють окремо. [OpenAI — Models](https://developers.openai.com/api/docs/models), [OpenAI — GPT-5.2](https://developers.openai.com/api/docs/models/gpt-5.2).

![Логотип OpenAI](images/08_image-1.png)

Для `gpt-5-mini` і `gpt-5-nano` оголошено вимкнення 2026-12-11. Для GPT-4.1 і GPT-4.1 mini таблиця вказує 2027-01-14 та рекомендує `gpt-6-luna` як заміну. `gpt-4.1-nano` внесено до вимкнених моделей із датою 2026-10-23. Ваги `gpt-oss-20b` і `gpt-oss-120b` доступні для самостійного розгортання за Apache 2.0 і політикою використання gpt-oss. [OpenAI — Deprecations](https://developers.openai.com/api/docs/deprecations), [OpenAI — gpt-oss](https://openai.com/index/introducing-gpt-oss/).

- **Виклик функцій.** Модель повертає запит із назвою й аргументами. Код застосунку виконує функцію та повертає результат із відповідним ідентифікатором виклику.
- **Structured Outputs.** Для сумісних моделей завершена відповідь без відмови відповідає підтримуваній підмножині JSON Schema. Застосунок обробляє відмови, неповні відповіді й окремо перевіряє бізнес-правила.
- **Streaming.** API надсилає частини відповіді та службові події. Формат потоку залежить від endpoint. [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [OpenAI — Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI — Streaming](https://developers.openai.com/api/docs/guides/streaming-responses).

> 💡 OpenAI рекомендує **Responses API** (`/v1/responses`) для нових проєктів. Він підтримує зв’язування відповідей і, залежно від моделі, вбудовані інструменти та MCP. **Chat Completions API** (`/v1/chat/completions`) підтримується. Формати викликів інструментів у цих API різняться. [OpenAI — Migration to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses).

**Встановлення** — `python -m pip install -U openai`. Для прикладу з розбором відповіді потрібен також Pydantic 2. Клієнт зчитує `OPENAI_API_KEY`.

### Додаткове пояснення — підписка ChatGPT і доступ до OpenAI API

**Питання.** Чи дає підписка ChatGPT ключ та оплачені виклики OpenAI API?

**Пояснення.** ChatGPT і OpenAI API мають окремі налаштування оплати. Ключ створюють на API-платформі для відповідного проєкту. Для викликів також потрібні доступ до вибраної моделі й налаштований білінг або доступні API-кредити. [OpenAI — ChatGPT та API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform).

## **Приклад.** **Chat Completions API з function calling**

У цьому прикладі один раунд викликів завершується відповіддю з `tool_choice="none"`. Якщо потрібен багатоетапний агент, повторний виклик інструмента обробляють у циклі з лімітом. [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling?api-mode=chat).

```python
import json

from openai import OpenAI

client = OpenAI()
model = "gpt-5.2"


def get_weather(city: str) -> dict:
    return {"city": city, "temp_c": 2, "status": "cloudy", "demo": True}


tools = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Повернути демонстраційні дані погоди для міста",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
            "additionalProperties": False,
        },
        "strict": True,
    },
}]
messages = [
    {"role": "developer", "content": "Позначай отримані дані як демонстраційні."},
    {"role": "user", "content": "Використай get_weather для міста Київ."},
]

choice = client.chat.completions.create(
    model=model, messages=messages, tools=tools, tool_choice="auto"
).choices[0]
assistant = choice.message

if choice.finish_reason == "tool_calls" and assistant.tool_calls:
    messages.append(assistant)
    for call in assistant.tool_calls:
        if call.type != "function" or call.function.name != "get_weather":
            raise ValueError("Непідтримуваний інструмент")

        args = json.loads(call.function.arguments)
        result = get_weather(**args)
        messages.append({
            "role": "tool",
            "tool_call_id": call.id,
            "content": json.dumps(result, ensure_ascii=False),
        })

    choice = client.chat.completions.create(
        model=model, messages=messages, tools=tools, tool_choice="none"
    ).choices[0]

if choice.finish_reason == "stop" and choice.message.content:
    print(choice.message.content)
else:
    print(f"Повну текстову відповідь не отримано: {choice.finish_reason}")
```

## **Приклад.** **Responses API (рекомендований для нових проєктів)**

`previous_response_id` зв’язує запити, тому повну історію в цьому прикладі не передаємо вручну. Попередні вхідні токени в ланцюжку враховуються в білінгу. Інструкції з верхньорівневого параметра `instructions` за потреби передають знову. [OpenAI — Conversation state](https://developers.openai.com/api/docs/guides/conversation-state).

```python
from openai import OpenAI

client = OpenAI()
model = "gpt-5.2"

response = client.responses.create(
    model=model, input="Поясни, що таке автономний агент у ШІ."
)
if response.status != "completed" or not response.output_text:
    raise RuntimeError(f"Перший запит не дав повної відповіді: {response.status}")
print(response.output_text)

follow_up = client.responses.create(
    model=model,
    input="А які в таких агентів типові проблеми?",
    previous_response_id=response.id,
)
if follow_up.status == "completed" and follow_up.output_text:
    print(follow_up.output_text)
else:
    print(f"Повну текстову відповідь не отримано: {follow_up.status}")
```

### Додаткове пояснення — choices, tool_calls і Responses API

**Питання.** Що означають `choices` і `tool_calls` та де шукати виклики функцій у кожному API?

**Пояснення.** У Chat Completions `choices` — масив варіантів відповіді. Один варіант може містити кілька запитів інструментів у `message.tool_calls`. Застосунок читає `function.name` і декодує JSON-рядок `function.arguments`. Після виконання він додає повідомлення з `role="tool"` і `tool_call_id`.

У Responses API відповідь складається з різнотипних елементів `response.output`. Клієнтська функція має `type="function_call"` з полями `name`, `arguments` і `call_id`. Застосунок повертає елемент `type="function_call_output"` з відповідним `call_id` та `output`. При ручному складанні історії для reasoning-моделі разом із результатами інструментів передають елементи міркування з попередньої відповіді, якщо модель їх повернула. [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [OpenAI — Migration to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses).

## **Приклад.** **Structured Outputs із Pydantic**

Сучасний Python SDK має різні параметри для двох endpoint. Для Chat Completions це `response_format` і `message.parsed`, для Responses — `text_format` і `output_parsed`. [OpenAI — Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI Python SDK — Parsing helpers](https://github.com/openai/openai-python/blob/main/helpers.md).

```python
from openai import ContentFilterFinishReasonError, LengthFinishReasonError, OpenAI
from pydantic import BaseModel, ValidationError


class MovieReview(BaseModel):
    title: str
    rating: float
    summary: str
    pros: list[str]
    cons: list[str]


client = OpenAI()
model = "gpt-5.2"
messages = [{"role": "user", "content": "Дай коротку рецензію на Інтерстеллар."}]

try:
    completion = client.chat.completions.parse(
        model=model, messages=messages, response_format=MovieReview,
    )
except (LengthFinishReasonError, ContentFilterFinishReasonError) as error:
    print(f"Chat Completions не повернув повний об’єкт: {error}")
else:
    message = completion.choices[0].message
    if message.parsed is not None:
        print(message.parsed.model_dump_json(indent=2))
    else:
        print(message.refusal or "Немає структурованого результату.")

try:
    response = client.responses.parse(
        model=model, input=messages, text_format=MovieReview,
    )
except ValidationError as error:
    print(f"Responses не повернув валідного об’єкта: {error}")
else:
    if response.status == "completed" and response.output_parsed is not None:
        print(response.output_parsed.model_dump_json(indent=2))
    else:
        print(f"Responses не повернув структурованого результату: {response.status}")
```

**Google Gemini API**

У каталозі Google на дату перевірки є Gemini 4 Carbon, Neon, Hydrogen і Argon. У прикладах використано стабільний `gemini-3.8-flash`. Його картка вказує текст, зображення, відео, аудіо й PDF на вході, текст на виході, 1 048 576 вхідних і 65 536 вихідних токенів. Підтримку функцій і поєднання режимів перевіряють для конкретної моделі й API. `gemini-2.0-flash` вимкнено 2026-06-01. Графіки для Gemini 2.5 відрізняються за моделями. [Google — Models](https://aistudio.google.com/docs/models), [Google — Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash), [Google — Deprecations](https://aistudio.google.com/docs/deprecations).

![Логотип Google Gemini](images/08_image-2.png)

> 💡 Для прикладів потрібен актуальний **Google Gen AI SDK** (`google-genai`, імпорт `from google import genai`). Тут використано GenerateContent API. У Interactions API інші методи й правила роботи зі станом. Старий пакет `google-generativeai` має інший інтерфейс. [Google — Python SDK](https://googleapis.github.io/python-genai/), [Google — Migration](https://aistudio.google.com/docs/migrate), [Google — Text generation](https://aistudio.google.com/docs/text-generation).

**Встановлення** — `python -m pip install -U google-genai`. Для Gemini Developer API задайте `GEMINI_API_KEY`. SDK також приймає `GOOGLE_API_KEY`, тому достатньо однієї з цих змінних. Документація поточної версії SDK вказує `v1` як стандартний API-рівень для Gemini Developer API. Для інших версій або налаштувань звіряйте доступність методів.

## **Приклад.** **Google Gen AI SDK**

```python
from google import genai

client = genai.Client()
response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents="Поясни, що таке автономний агент у ШІ.",
)
print(response.text or "Текстової відповіді немає.")
```

## **Приклад.** **Чат-режим та стримінг**

У GenerateContent клієнт може передавати історію явним списком повідомлень. Python SDK також має клієнтську обгортку `client.chats`. Потік може містити частини без тексту. [Google — Python SDK](https://googleapis.github.io/python-genai/).

```python
from google import genai
from google.genai import types

client = genai.Client()
model = "gemini-3.8-flash"

for chunk in client.models.generate_content_stream(
    model=model, contents="Розкажи про ReAct-агентів.",
):
    if chunk.text:
        print(chunk.text, end="")
print()

history = [
    types.Content(role="user", parts=[types.Part.from_text(text="Привіт!")]),
    types.Content(role="model", parts=[types.Part.from_text(text="Вітаю!")]),
    types.Content(role="user", parts=[types.Part.from_text(text="Розкажи про ReAct.")]),
]
response = client.models.generate_content(model=model, contents=history)
print(response.text or "Текстової відповіді немає.")
```

## **Приклад.** **Function Calling**

У Python SDK передавання звичайної функції в `tools` вмикає автоматичне виконання, якщо модель запросила її виклик і клієнт не вимкнув цей режим. `maximum_remote_calls` обмежує віддалені запити механізму SDK. Кількість локальних викликів функції обліковують окремо. Для структурованого результату в GenerateContent налаштовують JSON MIME-тип і підтримувану схему. У Interactions API відповідний формат задають через `response_format`. [Google — Python SDK](https://googleapis.github.io/python-genai/), [Google — Structured output](https://aistudio.google.com/docs/structured-output).

```python
from google import genai
from google.genai import types


def get_current_weather(location: str) -> str:
    """Повернути демонстраційні дані погоди для міста."""
    return f"Демонстраційні дані для {location}: 15 °C, хмарно."


client = genai.Client()
response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents="Використай get_current_weather для Києва. Познач дані як демонстраційні.",
    config=types.GenerateContentConfig(
        tools=[get_current_weather],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=3,
        ),
    ),
)
print(response.text or "Завершеної текстової відповіді немає.")
```

**Anthropic Claude API**

У каталозі Claude API на дату перевірки наведено Fable 5.2, Opus 5.5, Sonnet 5.5 і Haiku 5.5. Для цих моделей каталог вказує 1M токенів контексту й 128K максимальної довжини виходу. У прикладах використано `claude-sonnet-5-5` на прямому Claude API. Ідентифікатори в інших середовищах, підтримка thinking, PDF і виходу за схемою залежать від моделі та платформи. У Messages API JSON-вихід задають через `output_config.format`, а сувора перевірка аргументів інструмента має власне налаштування `strict`. [Anthropic — Models](https://platform.claude.com/docs/en/models/overview), [Anthropic — Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [Anthropic — PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support).

**Встановлення** — `python -m pip install -U anthropic`. Клієнт зчитує `ANTHROPIC_API_KEY` із середовища.

![Логотип Claude](images/08_image-3.png)

## **Приклад.** **Простий виклик**

Messages API повертає список блоків, серед яких можуть бути й блоки без тексту. `max_tokens` тут задає ліміт відповіді запиту. [Anthropic — Create a Message](https://platform.claude.com/docs/en/api/messages/create).

```python
from anthropic import Anthropic

client = Anthropic()
message = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=4096,
    system="Відповідай українською.",
    messages=[{"role": "user", "content": "Що таке Agent Spec?"}],
)
text = "\n".join(block.text for block in message.content if block.type == "text")
print(text or f"Текстової відповіді немає: {message.stop_reason}")
```

## **Приклад.** **Tool Use (виклик інструментів)**

Для клієнтського інструмента застосунок виконує функцію й повертає всі `tool_result` у повідомленні `user` після відповідного повідомлення `assistant`. Результат посилається на `tool_use_id`, а помилку можна позначити `is_error`. [Anthropic — Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls).

```python
from anthropic import Anthropic

client = Anthropic()
tools = [{
    "name": "add",
    "description": "Додати два цілі числа",
    "input_schema": {
        "type": "object",
        "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
        "required": ["a", "b"],
        "additionalProperties": False,
    },
}]
messages = [{"role": "user", "content": "Використай add, щоб додати 1024 і 42."}]

for _ in range(3):
    message = client.messages.create(
        model="claude-sonnet-5-5", max_tokens=4096,
        tools=tools, messages=messages,
    )
    if message.stop_reason != "tool_use":
        text = "\n".join(block.text for block in message.content if block.type == "text")
        if message.stop_reason == "end_turn" and text:
            print(text)
        else:
            print(f"Повну відповідь не отримано: {message.stop_reason}")
        break

    results = []
    for block in message.content:
        if block.type != "tool_use":
            continue
        args = block.input
        valid = (
            block.name == "add"
            and isinstance(args, dict)
            and set(args) == {"a", "b"}
            and type(args["a"]) is int
            and type(args["b"]) is int
        )
        results.append({
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": str(args["a"] + args["b"]) if valid else "Невалідний виклик add.",
            "is_error": not valid,
        })

    messages.append({"role": "assistant", "content": message.content})
    messages.append({"role": "user", "content": results})
else:
    print("Досягнуто ліміту запитів до моделі.")
```

## **Приклад.** **Tool Runner (автоматичний цикл інструментів)**

Цей приклад використовує **бета-інтерфейс SDK**. Runner виконує запитані функції, повертає результати Claude й продовжує до відповіді без запиту інструмента або до `max_iterations`. [Anthropic — Tool runner](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner).

```python
from anthropic import Anthropic, beta_tool

client = Anthropic()


@beta_tool
def get_weather(location: str) -> str:
    """Повернути демонстраційні дані погоди для міста."""
    return f"Демонстраційні дані для {location}: 15 °C, хмарно."


runner = client.beta.messages.tool_runner(
    model="claude-sonnet-5-5",
    max_tokens=4096,
    max_iterations=3,
    tools=[get_weather],
    messages=[{"role": "user", "content": "Використай get_weather для Києва."}],
)
last_message = None
for message in runner:
    last_message = message

if last_message is not None and last_message.stop_reason == "end_turn":
    text = "\n".join(block.text for block in last_message.content if block.type == "text")
    print(text or "Текстової відповіді немає.")
else:
    reason = last_message.stop_reason if last_message is not None else "no_messages"
    print(f"Повну відповідь не отримано: {reason}")
```

**Mistral API**

На дату перевірки картка Mistral Large 4 (`mistral-large-4-0`) позначає модель як GA і вказує контекст 1M. Mistral Large 3 і Medium 3.5 позначено як застарілі з 2026-10-31, із запланованим вимкненням API-версій 2027-04-30. Mistral Small 4 (`mistral-small-2603`) і моделі Ministral 3 залишаються прикладами компактніших варіантів. Ліцензії залежать від ваг конкретної моделі: Small 4 — Apache 2.0, Medium 3.5 — Modified MIT, Large 4 — Mistral Ecosystem Open Weight License. [Mistral — Models](https://docs.mistral.ai/models), [Mistral — Large 4](https://docs.mistral.ai/models/mistral-large-4-0), [Mistral — Small 4](https://docs.mistral.ai/models/mistral-small-4-0-26-03), [Mistral — Medium 3.5](https://mistral.ai/news/vibe-remote-agents-mistral-medium-3-5/).

![Логотип Mistral AI](images/08_image-4.png)

## **Встановлення**

`python -m pip install "mistralai>=2,<3"`. У Python SDK v2 клієнт імпортують із `mistralai.client`, а у v1 — з `mistralai`. Задайте `MISTRAL_API_KEY` у середовищі. [Mistral — Migration guides](https://docs.mistral.ai/resources/migration-guides).

## **Приклад.** **Chat Completion**

Для цього прикладу Small 4 використовує `reasoning_effort="none"`. Режими reasoning і тип вмісту відповіді залежать від моделі. У цьому SDK стримінг має окремий метод `client.chat.stream`. [Mistral — Chat completions](https://docs.mistral.ai/inference/conversations/chat-completion), [Mistral — Reasoning](https://docs.mistral.ai/inference/conversations/reasoning).

```python
import os

from mistralai.client import Mistral

with Mistral(api_key=os.environ["MISTRAL_API_KEY"]) as client:
    response = client.chat.complete(
        model="mistral-small-2603",
        reasoning_effort="none",
        messages=[
            {"role": "system", "content": "Відповідай українською."},
            {"role": "user", "content": "Порівняй reactive та goal-based агентів."},
        ],
    )

content = response.choices[0].message.content
print(content if isinstance(content, str) and content else "Текстової відповіді немає.")
```

## **Порівняльна таблиця LLM API провайдерів**

> ☝ **Перевірено 2026-11-28.** Моделі наведено для орієнтації. Категорії в першій частині таблиці не є зіставленням якості. Ліміти, доступ і тарифи перевіряйте для конкретного API та проєкту.

| Характеристика | OpenAI | Google Gemini | Anthropic Claude | Mistral AI |
|----|----|----|----|----|
| Модель для складних задач | GPT-6.2 Astra | Gemini 4 Carbon | Claude Opus 5.5, Claude Fable 5.2 | Mistral Large 4 |
| Приклад моделі для повсякденних задач | GPT-6.2 Sol | Gemini 3.8 Flash | Claude Sonnet 5.5 | Mistral Small 4 |
| Приклад моделі для масових задач | GPT-6 Luna | Gemini 3.5 Flash-Lite | Claude Haiku 5.5 | Ministral 3 (8B) |
| Контекст і ліміти | GPT-5.2: 400 000 токенів контексту, до 128 000 виходу | Gemini 3.8 Flash: до 1 048 576 входу і 65 536 виходу | Claude Sonnet 5.5: 1M контексту, до 128K виходу | Large 4: 1M контексту, Small 4: 256K |
| Виклик власних функцій | Chat Completions: `tool_calls` і `tool_call_id`. Responses: `function_call` і `function_call_output`, пов’язані через `call_id` | GenerateContent: запит функції та результат. Python SDK може виконувати передані функції автоматично | Messages: блоки `tool_use` і `tool_result` для клієнтських інструментів | Chat Completions: `tool_calls` і повідомлення `tool` з `tool_call_id` |
| Відповідь за схемою | Structured Outputs, підтримувана підмножина JSON Schema | Structured output, підтримувана підмножина JSON Schema | Messages: `output_config.format` | Custom Structured Outputs. JSON mode дає JSON, схему задають окремо |
| Стримінг у Python | `stream=True`, формат подій залежить від endpoint | `client.models.generate_content_stream` для GenerateContent | `client.messages.stream` для Messages | `client.chat.stream` для Chat Completions |
| Приклади моделей із доступними вагами | gpt-oss-20b і gpt-oss-120b | Gemma, окреме сімейство зі своїми умовами | Для перелічених Claude офіційний каталог не наводить ваг для завантаження | Large 4, Small 4, Ministral 3. Ліцензії залежать від моделі |
| Python-пакет | `openai` | `google-genai` | `anthropic` | `mistralai`, приклад для v2 |

Документація можливостей. [OpenAI — Models](https://developers.openai.com/api/docs/models), [Google — Models](https://aistudio.google.com/docs/models), [Anthropic — Models](https://platform.claude.com/docs/en/models/overview), [Mistral — Models](https://docs.mistral.ai/models), [Mistral — Function calling](https://docs.mistral.ai/inference/quickstarts/call-your-own-functions), [Mistral — Structured outputs](https://docs.mistral.ai/inference/quickstarts/get-structured-output), [Mistral — JSON mode](https://docs.mistral.ai/inference/conversations/structured-output/json-mode), [Anthropic — Streaming Messages](https://platform.claude.com/docs/en/build-with-claude/streaming), [Google — Gemma Terms of Use](https://ai.google.dev/gemma/terms).

**При виборі LLM API для агента варто враховувати кілька факторів.**

- **Якість викликів інструментів.** Вимірюйте коректність вибору, аргументів і фактичного результату на задачах агента. Опубліковані показники GPT-5.2 Thinking на τ²-bench Telecom і Claude Opus 4.6 на Terminal-Bench 2.0 стосуються різних завдань і налаштувань. [OpenAI — GPT-5.2](https://openai.com/index/introducing-gpt-5-2/), [Anthropic — Claude Opus 4.6 System Card](https://www-cdn.anthropic.com/c788cbc0a3da9135112f97cdf6dcd06f2ccee2.pdf).
- **Контекст.** Звіряйте, чи в картці йдеться про загальне контекстне вікно або окремий вхідний ліміт. OpenAI `/responses/compact` стискає попередній контекст, щоб продовжити роботу в межах вікна моделі. [OpenAI — Compaction](https://developers.openai.com/api/docs/guides/compaction), [Google — Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash).
- **Вартість.** Порівнюйте фактичні витрати на завершену задачу, включно з токенами, повторами й платними інструментами. Сторінки тарифів звірено **2026-11-28**. [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [Gemini pricing](https://aistudio.google.com/docs/pricing), [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing), [Mistral pricing](https://docs.mistral.ai/inference/pricing).
- **Безпека й відкритість.** Перевіряйте поведінку у своєму сценарії та застосовуйте обмеження на рівні інструментів. Для локального розгортання враховуйте умови ліцензії, сумісність рушія та обчислювальні ресурси. [OpenAI — Safety in building agents](https://developers.openai.com/api/docs/guides/agent-builder-safety), [Mistral — Large 4](https://docs.mistral.ai/models/mistral-large-4-0).
- **Мультимодальність.** Звіряйте окремо вхід і вихід. Наприклад, Gemini 3.8 Flash приймає аудіо, відео й PDF та повертає текст. Claude Messages підтримує PDF на сумісних моделях. Для аудіо Mistral документує окремі моделі Voxtral. [Google — Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash), [Anthropic — PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support), [Mistral — Models](https://docs.mistral.ai/models).
- **Міркування (reasoning).** Рівні OpenAI `reasoning.effort`, Gemini thinking, Claude adaptive thinking і Mistral `reasoning_effort` мають різну семантику. Звіряйте підтримувані значення й форму виходу для моделі, яку викликаєте. [OpenAI — GPT-5.2](https://developers.openai.com/api/docs/models/gpt-5.2), [Google — Thinking](https://aistudio.google.com/docs/thinking), [Anthropic — Steering thinking](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost), [Mistral — Reasoning](https://docs.mistral.ai/inference/conversations/reasoning).

Можна маршрутизувати рутинні запити до дешевшої моделі, а складні — до потужнішої в одного або кількох провайдерів. Оцініть, чи така маршрутизація знижує витрати за прийнятного рівня якості на ваших задачах. [Ong та ін. — RouteLLM](https://arxiv.org/abs/2406.18665).
