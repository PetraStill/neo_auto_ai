# Гарантована структура даних: Structured Outputs і Tool/Function Calling у провайдерів

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52487981)  
Дата збереження — 2026-11-28

Коли LLM використовується як «ядро прийняття рішень» в агентних workflow, текстових відповідей уже недостатньо: зовнішній runtime має або викликати інструмент із коректними аргументами, або прийняти від моделі структурований результат (наприклад, витягнуті сутності, план дій, параметри пошуку) без «вільної творчості» у форматі. Саме тут з’являється ключова відмінність між просто **JSON-режимом** і **Structured Outputs**.

  

**JSON mode** зазвичай гарантує лише те, що відповідь буде *валідним JSON* (синтаксично), але не гарантує відповідності конкретній схемі: можуть з’являтися зайві поля, пропущені required, «не ті» типи тощо. **Structured Outputs** піднімають планку: модель обмежується так, щоб результат **відповідав заданій JSON Schema** (або схемі аргументів інструмента). В OpenAI це прямо [описується](https://developers.openai.com/api/docs/guides/structured-outputs/) як режим, де відповідь узгоджується зі схемою, а JSON mode — це лише «valid JSON» без гарантії схеми.

  

Технічно така гарантія досягається не «силою промпту», а **обмеженням генерації** (constrained decoding / constrained sampling) на рівні граматики/допустимих токенів: модель просто не може згенерувати те, що виходить за межі дозволеної структури. Це підкреслюється як [у матеріалах OpenAI](https://openai.com/index/introducing-structured-outputs-in-the-api/) (про constrained decoding і компіляцію граматики зі схеми), так і в Anthropic (про compiled grammar artifacts, кешування та латентність першого запиту).

  

**На практиці існує дві різні задачі, які часто змішують:**

1.  **Валідні аргументи для tool calling.** Тут Structured Outputs потрібні, щоб модель викликала *правильний інструмент* із *правильними типами* та *без вигаданих полів*.
2.  **Структурована фінальна відповідь (без tool).** Наприклад, модель одразу повертає JSON за схемами «CalendarEvent», «Entities», «RubricEvaluation» тощо — і downstream-код може це одразу парсити.

У сучасних SDK обидва підходи, як правило, підтримуються: або «строга» схема на tools, або «строга» схема на формат текстової відповіді.

  

  

## **OpenAI — strict tool calling і structured output формату відповіді**

У [OpenAI](https://developers.openai.com/api/docs/guides/function-calling/) strict-валідація для tool calling вмикається параметром `strict: true` у визначенні інструмента. Типово одночасно фіксується «закритість» схеми через `additionalProperties: false`, а optional поля задаються через `type: ["<type>", "null"]` (щоб строгість не ламала опційність).

Важливий нюанс про паралельність: модель може захотіти викликати **кілька** функцій за один крок. Якщо потрібна поведінка «0 або 1 tool call», паралельність вимикається `parallel_tool_calls=false`. При цьому документація прямо зазначає, що для fine-tuned моделей strict може бути **відключений** у тих випадках, коли модель усе ж викликає кілька функцій за один turn.

  

Мінімальний приклад (OpenAI Python SDK; логіка незмінна і для Chat Completions, і для Responses):

``` routeros
from openai import OpenAI

client = OpenAI()

tools = [{
  "type": "function",
  "function": {
    "name": "get_weather",
    "description": "Get current weather for the given location.",
    "strict": True,
    "parameters": {
      "type": "object",
      "properties": {
        "location": {"type": "string"},
        "units": {"type": ["string", "null"], "enum": ["celsius", "fahrenheit"]}
      },
      "required": ["location", "units"],
      "additionalProperties": False
    }
  }
}]

resp = client.chat.completions.create(
  model="gpt-5.2",
  messages=[{"role": "user", "content": "What's the weather in Paris?"}],
  tools=tools,
  parallel_tool_calls=False
)
```

  

Окремо від tools, OpenAI дає можливість змусити модель видати JSON, що відповідає схемі, через [structured output формат](https://developers.openai.com/api/docs/guides/structured-outputs/) відповіді (у документації це описано як Structured Outputs для `text.format`/`response_format`, а також є готові хелпери `parse()` для Pydantic-моделей).

  

  

## **Anthropic Claude — JSON outputs і strict tool use**

У Claude ці дві задачі теж розділені явно:

- **JSON outputs** керують тим, *що саме* модель повертає у тексті: через `output_config.format` із `type: "json_schema"`.
- [**Strict tool use**](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) гарантує, що *виклик інструмента* (назва tool і його `input`) валідні й відповідають `input_schema`, якщо для інструмента виставлено `strict: true`.

Окремо зазначено, що старий `output_format` переміщено в `output_config.format`, а бета-хедери більше не обов’язкові (старий `structured-outputs-2025-11-13` ще працює протягом перехідного періоду).

Ще одна важлива «агентна» деталь: structured outputs у Claude використовують compiled grammar artifacts, що додає латентність на першому запиті зі схемою, а потім кешуються (типово на 24 години). Кеш інвалідовується при зміні схеми або набору tools. Це впливає на дизайн: надто динамічні схеми можуть коштувати продуктивності.

  

  

## **Google Gemini — режими function calling і гарантія схеми**

У Gemini поведінка function calling контролюється через `function_calling_config.mode`. Документація описує принаймні такі режими:

- `AUTO` (дефолт): модель сама вирішує — відповідати текстом чи запропонувати function call.
- `ANY`: модель завжди повертає function call і гарантує дотримання схеми функції.
- `NONE`: function calling заборонено (навіть якщо declarations передані).
- `VALIDATED` (Preview): модель може обрати або function call, або звичайну відповідь, але у випадку [function call](https://ai.google.dev/gemini-api/docs/function-calling?example=meeting) також забезпечується дотримання схеми.

Це зручно саме в агентних системах: `ANY` можна вмикати на кроках, де потрібна дія (tool), а `AUTO` або `VALIDATED` — на кроках, де допускається або дія, або пояснення чи уточнення.

  

  

## **Mistral — JSON mode і JSON schema mode + tool_choice**

У Mistral чітко розмежовано:

- `response_format: {"type": "json_object"}` — JSON mode, який гарантує валідний JSON-об’єкт, але все одно рекомендується явно просити JSON у промпті.
- `response_format: {"type": "json_schema"}` — режим, який гарантує, що відповідь буде і JSON, і відповідатиме [наданій схемі](https://docs.mistral.ai/api).

Для tool calling додатково керується політика вибору інструмента через `tool_choice`: `auto/none/any/required`, а також можна примусити single-call через `parallel_tool_calls=false` (аналогічна ідея, що й в інших провайдерів).

  

Надійність будується не на «сильному промпті», а на поєднанні **закритої схеми**, **строгого режиму** (де доступно) і **контрольованої стратегії викликів** (0 або 1, або дозволена паралельність). Якщо потрібна максимальна передбачуваність, зазвичай виграє підхід «strict tool inputs + wrapper-логіка в runtime», а structured JSON-вивід без tools варто залишати для тих місць, де downstream-код очікує саме структурований артефакт (картка, форма, запис у БД). При цьому треба пам’ятати про «вартість строгості»: і OpenAI, і Anthropic [описують компіляцію](https://developers.openai.com/api/docs/guides/function-calling/) й кешування схем і граматик, а також пов’язані з цим латентність першого запиту та наслідки частих змін схем.

  

> 🔎**Юзкейс : «Чому бот-асистент плутає інструменти»**
>
> Команда будує Telegram-бота для логістичної компанії. Є два інструменти: `track_parcel(tracking_id)` — відстежити посилку, і `find_parcel(description)` — знайти посилку за описом, якщо клієнт загубив трекінг-номер. Описи обох інструментів були: *«Знайти інформацію про посилку»*.
>
> **Результат:** модель у 40% випадків викликала `find_parcel`, навіть коли клієнт надавав трекінг-номер.
>
> **Виправлення:** для `track_parcel` поставили description *«Відстежити статус посилки за відомим трекінг-номером формату XX-1234567. Використовуй, коли клієнт надав номер»*, а для `find_parcel` — *«Знайти посилку, коли клієнт НЕ знає трекінг-номер і описує вміст/дату відправки. НЕ використовуй, якщо трекінг-номер відомий»*. Після цього точність вибору зросла до 97%.
>
> **Висновок для проєктування:** name і description — це не документація для людини, а «політика вибору» для моделі.
