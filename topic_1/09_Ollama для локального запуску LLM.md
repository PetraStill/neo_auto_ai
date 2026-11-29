# Ollama для локального запуску LLM

Джерело — <https://www.edu.goit.global/uk/learn/38442047/52000678/52002473/training?blockId=52500380>  
Дата збереження — 2026-11-28  
Дата перевірки документації, тегів і розмірів — **2026-11-28**.

**Ollama** надає CLI та HTTP API для запуску моделей на власній машині й доступу до хмарних моделей. Для локального запуску потрібні встановлений Ollama, доступна копія моделі та достатньо ресурсів. Доступні моделі, квантизації й можливості залежать від тега, версії Ollama та платформи. [Ollama — Quickstart](https://docs.ollama.com/quickstart), [Ollama — API introduction](https://docs.ollama.com/api/introduction).

> 💡 **Як перевірено приклади.** На macOS arm64 виконано запит до локального `/api/version`. Сервер не відповів, а CLI не знайдено. Shell-команди перевірено на синтаксис без інсталяції та завантаження ваг. Усі шість Python-прикладів виконано з локальними імітаціями відповідей. Вони перевіряють код застосунку, а підтримку з боку Ollama звірено з документацією.

## **Навіщо запускати моделі локально?**

- **Приватність.** Запити до локальної моделі обробляються локально. Хмарні моделі й вебпошук використовують мережу. Для локального режиму Ollama документує `OLLAMA_NO_CLOUD=1`, який застосовують під час запуску сервера. Окремі інтеграції можуть мати власні зовнішні виклики.
- **Вартість.** За локальний інференс Ollama не виставляє рахунок за токени. Залишаються витрати на обладнання, енергію й адміністрування.
- **Офлайн-доступ.** Після завантаження локальної моделі можна працювати офлайн, якщо весь сценарій використовує локальні інструменти.
- **Налаштування.** Можна вибрати квантизований тег і налаштувати контекст, системний промпт та інші параметри через Modelfile.
- **Пропускна здатність.** Локальні запити залежать від ресурсів, паралельності та черги сервера. Переповнена черга може дати HTTP 503.
- **Інтеграції.** Документація `ollama launch` перелічує Claude Code, Codex і OpenCode серед підтримуваних клієнтів. Локальний або хмарний режим залежить від вибраної моделі й налаштувань клієнта.

[Ollama — Local FAQ](https://docs.ollama.com/faq), [Ollama — Cloud](https://docs.ollama.com/cloud), [Ollama — Pricing](https://ollama.com/pricing), [Ollama — Modelfile](https://docs.ollama.com/modelfile), [Ollama — CLI Reference](https://docs.ollama.com/cli).

### Додаткове пояснення — локальна модель чи хмарний API

**Питання.** Чи потрібен Ollama для практики з агентами, чи можна працювати через хмарний API в Colab або Kaggle?

**Пояснення.** Для вправи з хмарною LLM код агента можна виконувати локально або у віддаленому ноутбуці з доступом до API. Модель обчислює відповідь на серверах провайдера, тому для такого виклику локальний GPU не потрібен. Ollama доречний, якщо вправа вимагає цього локального сервера або ви хочете запускати модель на власному обладнанні. Для офлайн-роботи модель завантажують заздалегідь і перевіряють, що інструменти агента також працюють без мережі. [Ollama — Local FAQ](https://docs.ollama.com/faq).

## **Інсталяція Ollama та основні CLI-команди**

> 📎 **Linux.** Офіційна команда інсталяції:
>
> ```bash
> curl -fsSL https://ollama.com/install.sh | sh
> ```
>
> *Перевірка.* Підтверджено в документації та перевірено синтаксис shell. Інсталятор не запускався. [Ollama — Linux](https://docs.ollama.com/linux).

> 📎 **macOS.** Офіційний спосіб — застосунок із [Ollama Downloads](https://ollama.com/download). Документація застосунку вказує macOS 14 або новішу, підтримку GPU на Apple Silicon і режим CPU на x86. Якщо користуєтеся Homebrew, окремо перевірте, чи доступна формула для вашої платформи.
>
> ```bash
> brew install ollama
> ```
>
> *Перевірка.* Команду звірено з Homebrew і перевірено синтаксис shell. Застосунок і формулу не встановлювали. [Ollama — macOS](https://docs.ollama.com/macos), [Homebrew — ollama](https://formulae.brew.sh/formula/ollama).

> 📎 **Windows.** Встановіть застосунок із [Ollama Downloads](https://ollama.com/download). Документація вказує Windows 10 22H2 або новішу та підтримку сумісних NVIDIA й AMD Radeon. Для AMD потрібен сумісний стек драйверів ROCm/HIP або Vulkan. Після встановлення застосунок працює у фоні.
>
> *Перевірка.* Вимоги звірено з документацією. Інсталятор Windows не запускався. [Ollama — Windows](https://docs.ollama.com/windows), [Ollama — Hardware support](https://docs.ollama.com/gpu).

Для перевірки встановлення скористайтеся `ollama -v`. Якщо застосунок чи служба ще не запущені, `ollama serve` запускає сервер у поточному терміналі. `ollama ls` показує локальні моделі, а `ollama ps` — завантажені в пам’ять. Після запуску сервера перевірити відповідь можна так:

```bash
curl --noproxy '*' -fsS --max-time 2 http://localhost:11434/api/version
```

*Перевірка.* Призначення команд звірено з документацією. Фактично виконано наведений GET-запит до `localhost`, але з’єднання не встановилося. Команди Ollama не виконано через відсутність CLI. [Ollama — CLI Reference](https://docs.ollama.com/cli), [Ollama — Linux](https://docs.ollama.com/linux), [Ollama — Get version](https://docs.ollama.com/api-reference/get-version).

## **Популярні моделі для агентних задач**

Для прикладів нижче потрібні лише `qwen3:8b` і `deepseek-r1:1.5b`. Решта команд показує, як завантажити окремий варіант. Оберіть тег відповідно до доступного диска й пам’яті.

```bash
ollama pull qwen3:8b
ollama pull deepseek-r1:1.5b

# Додаткові варіанти. Запускайте лише потрібну команду.
# ollama pull llama3.3:70b
# ollama pull mistral-small3.2:24b
# ollama pull gemma4:31b-it-q4_K_M
# ollama pull gpt-oss:20b
# ollama pull gpt-oss:120b
# ollama pull magistral:24b
```

*Перевірка.* Синтаксис `ollama pull` і всі вісім тегів звірено з каталогом. Shell-блок пройшов перевірку синтаксису. Завантаження ваг та інференс не запускалися. [Ollama — CLI Reference](https://docs.ollama.com/cli).

| Модель і тег | Номінальний розмір моделі | Завантаження за каталогом | Можливості, на які варто звернути увагу |
|----|----|----|----|
| [`qwen3:8b`](https://ollama.com/library/qwen3/tags) | 8B | 5,2 GB | Текст. Сімейство позначено як Tools і Thinking |
| [`llama3.3:70b`](https://ollama.com/library/llama3.3/tags) | 70B | 43 GB | Текст, виклик інструментів |
| [`mistral-small3.2:24b`](https://ollama.com/library/mistral-small3.2/tags) | 24B | 15 GB | Текст і зображення на вході, виклик інструментів |
| [`gemma4:31b-it-q4_K_M`](https://ollama.com/library/gemma4/tags) | 31B | 20 GB | Для цього тега вказано текст і зображення на вході. Модальності інших тегів звіряють окремо |
| [`gpt-oss:20b`](https://ollama.com/library/gpt-oss/tags) | 20B | 14 GB | Текст, інструменти й налаштування рівня Thinking |
| [`gpt-oss:120b`](https://ollama.com/library/gpt-oss/tags) | 120B | 65 GB | Текст, інструменти й налаштування рівня Thinking |
| [`deepseek-r1:1.5b`](https://ollama.com/library/deepseek-r1/tags) | 1,5B у назві тега | 1,1 GB | Текст. DeepSeek-R1 — сімейство reasoning-моделей, можливості інструментів звіряють за тегом |
| [`magistral:24b`](https://ollama.com/library/magistral/tags) | 24B | 14 GB | Текст. Сімейство позначено як Tools і Thinking |

Розмір завантаження — орієнтир для диска. Витрати RAM/VRAM залежать також від контексту, паралельних запитів та розміщення моделі на CPU/GPU. Після завантаження тега перевірте `capabilities` і доступні параметри `thinking` через `POST /api/show`. [Ollama — Context length](https://docs.ollama.com/context-length), [Ollama — Local FAQ](https://docs.ollama.com/faq), [Ollama — Show model details](https://docs.ollama.com/api-reference/show-model-details).

**Переваги та обмеження локальних моделей**

| Аспект | Перевага | Обмеження |
|----|----|----|
| **Приватність** | Інференс локальної моделі може залишатися на машині | Хмарні моделі, вебпошук і зовнішні інструменти мають окремі мережеві виклики |
| **Вартість** | Локальний сервер не тарифікує токени | Потрібні обчислювальні ресурси, пам’ять і диск |
| **Латентність** | Локальний виклик не має мережевого переходу до хмарного сервісу | Час завантаження моделі й генерації залежить від обладнання, моделі та контексту |
| **Якість** | Можна обрати модель для конкретної задачі | Якість виклику інструментів і виходу за схемою слід оцінити на власних даних |
| **Кастомізація** | Теги з різною квантизацією та конфігурація через Modelfile | Навчання ваг є окремим процесом |
| **Масштабованість** | Паралельність і чергу можна налаштовувати | Сервер має обмежені ресурси й може відмовити при перевантаженні |
| **Доступність** | Локальна модель може працювати офлайн | Потрібні попереднє завантаження ваг і локальні залежності |

> 💡 **Додатковий матеріал**
>
> Нижче наведено прямі виклики Ollama. Залежно від прикладу потрібен актуальний SDK `openai` або `ollama`, а для HTTP-виклику вебпошуку — бібліотека `requests`. Приклад із JSON Schema також потребує Pydantic 2. Для локальних викликів потрібні запущений сервер і вже завантажені теги.

## **Використання через OpenAI-сумісний API**

Ollama підтримує підмножину OpenAI API. Базова URL локального OpenAI-сумісного API — `http://localhost:11434/v1/`. На локальному сервері умовний `api_key="ollama"` задовольняє вимогу SDK. Модель, endpoint і підтримувані можливості потрібно узгодити окремо. Для прямого хмарного API діють інші адреса та автентифікація. [Ollama — OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility), [Ollama — Authentication](https://docs.ollama.com/api/authentication).

**Приклад. Базовий виклик локальної моделі**

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1/", api_key="ollama")
response = client.chat.completions.create(
    model="qwen3:8b",
    messages=[
        {"role": "system", "content": "Відповідай українською."},
        {"role": "user", "content": "Що таке ReAct-агент?"},
    ],
)
print(response.choices[0].message.content or "Текстової відповіді немає.")
```

*Перевірка.* За документацією підтверджено базову URL, параметри клієнта й `chat.completions.create`. Локально виконано Python-блок із заміною SDK, перевірено адресу, тег і читання тексту. До реального сервера приклад не підключався. [Ollama — OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility).

## **Виклик інструментів**

У нативному Python SDK можна передати функцію, з якої SDK формує схему інструмента. Після запиту моделі застосунок виконує дозволену операцію й додає результат до історії. У прикладах один раунд викликів завершують запитом без інструментів. Для багатоетапної роботи це можна оформити як цикл із лімітом. [Ollama — Tool calling](https://docs.ollama.com/capabilities/tool-calling).

**Приклад. Tool Calling через нативну бібліотеку**

```python
from ollama import Client


def get_weather(city: str) -> str:
    """Повернути демонстраційні дані про погоду для міста."""
    sample = {"Київ": "15 °C, хмарно", "Львів": "12 °C, дощ"}
    return "Демо: " + sample.get(city, "Даних для міста немає.")


client = Client(host="http://localhost:11434")
model = "qwen3:8b"
messages = [{"role": "user", "content": "Використай get_weather для Києва. Познач дані як демонстраційні."}]
message = client.chat(model=model, messages=messages, tools=[get_weather]).message

if message.tool_calls:
    messages.append(message)
    for call in message.tool_calls:
        args = call.function.arguments
        if call.function.name == "get_weather" and set(args) == {"city"} and isinstance(args["city"], str):
            result = get_weather(args["city"])
        else:
            result = "Непідтримуваний інструмент або невалідні аргументи."
        messages.append({"role": "tool", "tool_name": call.function.name, "content": result})

    message = client.chat(model=model, messages=messages).message

if message.tool_calls:
    print("Модель запросила ще один раунд інструментів.")
else:
    print(message.content or "Завершеної текстової відповіді немає.")
```

*Перевірка.* Документація підтверджує схему з Python-функції, обробку кількох викликів і поле `tool_name`. Локально виконано код із заміною SDK, перевірено кілька викликів, відхилення невідомої функції та відповідь без інструмента. Реальної генерації не було. [Ollama — Tool calling](https://docs.ollama.com/capabilities/tool-calling), [Ollama Python SDK](https://github.com/ollama/ollama-python).

**Приклад. Tool Calling через OpenAI-сумісний API**

```python
import json

from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1/", api_key="ollama")
model = "qwen3:8b"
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
    },
}]
messages = [{"role": "user", "content": "Використай get_weather для Києва. Познач дані як демонстраційні."}]
message = client.chat.completions.create(
    model=model, messages=messages, tools=tools,
).choices[0].message

if message.tool_calls:
    messages.append(message)
    for call in message.tool_calls:
        if call.type != "function" or call.function.name != "get_weather":
            raise ValueError("Непідтримуваний інструмент")
        args = json.loads(call.function.arguments)
        if not isinstance(args, dict) or set(args) != {"city"} or not isinstance(args["city"], str):
            raise ValueError("Невалідні аргументи get_weather")
        result = {"city": args["city"], "temperature_c": 15, "demo": True}
        messages.append({
            "role": "tool",
            "tool_call_id": call.id,
            "content": json.dumps(result, ensure_ascii=False),
        })

    message = client.chat.completions.create(
        model=model, messages=messages,
    ).choices[0].message

if message.tool_calls:
    print("Модель запросила ще один раунд інструментів.")
else:
    print(message.content or "Завершеної текстової відповіді немає.")
```

*Перевірка.* Документація й реалізація сумісного endpoint підтверджують формат функції та зв’язок через `tool_call_id`. Локально виконано блок із заміною SDK, перевірено JSON-аргументи, відповідність ID, другий запит і відхилення невалідних аргументів. Реального запиту до Ollama не було. [Ollama — OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility), [Ollama — реалізація OpenAI-сумісного формату](https://github.com/ollama/ollama/blob/main/openai/openai.go).

## **Структурований вивід**

Локальний API приймає `format="json"` для JSON-режиму або об’єкт JSON Schema для обмеження форми відповіді. Після отримання результату застосунок валідує його окремо. Документація Ollama Cloud на дату перевірки виключає підтримку Structured Outputs. [Ollama — Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs).

```python
from ollama import Client
from pydantic import BaseModel, ValidationError


class CityInfo(BaseModel):
    name: str
    country: str
    language: str


client = Client(host="http://localhost:11434")
response = client.chat(
    model="qwen3:8b",
    messages=[{
        "role": "user",
        "content": "Поверни JSON за цими даними: місто Київ, країна Україна, мова українська.",
    }],
    format=CityInfo.model_json_schema(),
    options={"temperature": 0},
)

try:
    city = CityInfo.model_validate_json(response.message.content)
except ValidationError:
    print("Відповідь не пройшла перевірку схеми.")
else:
    print(f"{city.name}, {city.country}, {city.language}")
```

*Перевірка.* Виклик `format` і методи Pydantic 2 звірено з офіційним прикладом. Локально виконано блок із замінами SDK і валідатора на тестові об’єкти, перевірено успіх та обробку помилки. Генерацію за схемою на реальній моделі не запускали. [Ollama — Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs).

## **Режим Thinking (Reasoning)**

Підтримувані значення `think` і типова поведінка залежать від моделі. Якщо модель повертає `message.thinking`, це поле відокремлене від фінального `message.content`. Для GPT-OSS документація наводить `"low"`, `"medium"` і `"high"`. `false` запитує вимкнення thinking, а модель, яка його не вимикає, може використати найнижчий рівень. Для конкретного тега перевіряйте `thinking.values` через `/api/show` у версії сервера, яка повертає ці метадані. [Ollama — Thinking](https://docs.ollama.com/capabilities/thinking).

```python
from ollama import Client

client = Client(host="http://localhost:11434")
response = client.chat(
    model="deepseek-r1:1.5b",
    messages=[{"role": "user", "content": "Скільки літер «r» у слові strawberry?"}],
    think=True,
    stream=False,
)
print("Thinking у відповіді:", bool(response.message.thinking))
print("Відповідь:", response.message.content)
```

*Перевірка.* Документація показує `think=True` для DeepSeek-R1, а каталог підтверджує наведений тег. Локально виконано блок з імітацією SDK, перевірено, що поля thinking і відповіді обробляються окремо. Поведінку реальної моделі з цим тегом не запускали. [Ollama — Thinking](https://docs.ollama.com/capabilities/thinking), [Ollama — DeepSeek-R1 tags](https://ollama.com/library/deepseek-r1/tags).

## **Web Search API**

Вебпошук у цьому прикладі — хмарний `POST https://ollama.com/api/web_search`. Запит передається до Ollama й потребує Bearer-ключа `OLLAMA_API_KEY`. Документація вказує, що потрібен безкоштовний обліковий запис. Умови доступу й ліміти перевіряйте окремо. Python MCP-сервер із документації надає клієнтам обгортку для цього вебсервісу. [Ollama — Web search](https://docs.ollama.com/capabilities/web-search), [Ollama — Authentication](https://docs.ollama.com/api/authentication).

```python
import os

import requests

response = requests.post(
    "https://ollama.com/api/web_search",
    headers={"Authorization": f"Bearer {os.environ['OLLAMA_API_KEY']}"},
    json={"query": "Ollama tool calling documentation", "max_results": 3},
    timeout=15,
)
response.raise_for_status()

for result in response.json()["results"]:
    print(f"{result['title']}: {result['url']}")
```

*Перевірка.* За документацією підтверджено метод, URL, Bearer-заголовок, `query`, `max_results` і формат `results`. Локально виконано блок з імітацією HTTP-відповіді, перевірено успішний результат і зупинку при HTTP-помилці. Запит до хмарного сервісу та запуск MCP не виконувалися. [Ollama — Web search](https://docs.ollama.com/capabilities/web-search).

> ☝️ Ollama можна підключити до агентного застосунку через нативний або OpenAI-сумісний API. Під час переходу перевірте інтерфейс виклику інструментів, схему результату, доступні режими моделі та використовувані зовнішні сервіси.
