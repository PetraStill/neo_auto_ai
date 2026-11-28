# Журнал змін — Інструмент як контракт

Перевірено 28 листопада 2026 року. Суттєві виправлення стосуються меж валідації, поведінки пропущених полів і залежності схем від API. Структуру секції, таблиці й навчальні приклади збережено.

## 1. Межі контракту й виконання

- **Було** → інструмент описано як універсальний контракт. Виконання й повернення Observation повністю віднесено до застосунку.
- **Стало** → для підключеної функції модель формує запит із назвою та аргументами. Застосунок перевіряє реєстр, аргументи, дозволи й бізнес-правила, запускає функцію та зіставляє результат із викликом. Деякі вбудовані інструменти виконує провайдер. Observation позначено як термін ReAct.
- **Чому** → формати виклику й результату залежать від API та типу інструмента. Схема аргументів, схема виходу інструмента й схема структурованої відповіді моделі описують різні дані.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Anthropic — Tool use with Claude](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview), [Yao та ін. — ReAct](https://arxiv.org/abs/2210.03629).

## 2. Компоненти, опис, побічні ефекти

- **Було** → назву, опис і `parameters` подано як обов’язкові компоненти, `billing.calculate_tax` — як загальний приклад імені, а `idempotency_key` — як спосіб уникнути дублювання.
- **Стало** → назву, опис і схему подано як типовий опис функції. Схему результату показано як окрему домовленість із прикладами полів MCP та Gemini. Уточнено роль контексту у виборі інструмента, перевірку прав і підтверджень та вимогу дедуплікації в бекенді або зовнішньому API.
- **Чому** → OpenAI Chat Completions допускає функції без схеми параметрів і обмежує символи в назві функції. Anthropic використовує `input_schema`. Прапорець у схемі описує аргумент, а підтримка пробного запуску чи ідемпотентного повтору залежить від реалізації.
- **Джерело** → [OpenAI — Chat Completions API Reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create), [Anthropic — Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools), [MCP — Tools, редакція 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [Google — FunctionDeclaration](https://ai.google.dev/api/generate-content#FunctionDeclaration), [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

## 3. JSON Schema, формати й календарні дати

- **Було** → `additionalProperties: false` описано як поведінку за замовчуванням. `oneOf` і `anyOf` запропоновано як взаємозамінні. У прикладі з датою наведено непідтверджені 15% і повне зникнення помилок.
- **Стало** → заборону зайвих ключів задано явно. Розрізнено рівно одну гілку в `oneOf` і щонайменше одну в `anyOf`. Приклад позначено як умовний. Показано, що `2026-02-30` проходить рядковий шаблон, а календарна перевірка його відхиляє. Відносні дати прив’язано до часового поясу бронювання.
- **Чому** → у Draft 2020-12 `format` типово є анотацією, а `pattern` перевіряє регулярний вираз. Перевірка календаря, доступності кімнати й поточного стану потребує відповідного валідатора або коду застосунку.
- **Джерело** → [JSON Schema — object](https://json-schema.org/understanding-json-schema/reference/object), [JSON Schema — Combining schemas](https://json-schema.org/understanding-json-schema/reference/combining), [JSON Schema Draft 2020-12 — Validation](https://json-schema.org/draft/2020-12/json-schema-validation), [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339#section-5.6).

## 4. Приклад пошуку рейсів

- **Було** → усім пропущеним необов’язковим полям приписано автоматичні дефолти. Діапазон та `enum` подано як гарантію того, що модель завжди передасть правильне значення.
- **Стало** → три обов’язкові ключі збережено. Решту можна пропустити, а явне `null` відхиляється для кожного поля. Для `adults` додано навчальний дефолт `1`, який підставляє застосунок. Без `max_price` ціновий фільтр не застосовується, а `0` є допустимим числом. Для `cabin` і `currency` приклад не задає дефолтів. Уточнено перевірки форми коду, його існування та доступності маршруту.
- **Чому** → `required` регулює наявність ключа, тип і обмеження визначають допустимі значення, а `default` лишається анотацією. Шаблон IATA-коду можна перевірити локально, а належність коду аеропорту підтверджує довідник.
- **Джерело** → [JSON Schema — object](https://json-schema.org/understanding-json-schema/reference/object), [JSON Schema — Annotations](https://json-schema.org/understanding-json-schema/reference/annotations), [JSON Schema Draft 2020-12 — Validation](https://json-schema.org/draft/2020-12/json-schema-validation), [IATA — Airline and Airport Code Search](https://www.iata.org/en/publications/directories/code-search/).

## 5. Залежність від провайдера, API й режиму

- **Було** → приклад із `parameters` наведено без застереження щодо його переносності.
- **Стало** → приклад позначено як навчальний. Пояснено, як обов’язковий, але nullable ключ `max_price` працює в OpenAI strict, які числові обмеження лишаються в застосунку для Anthropic strict, і які поля використовує Gemini `generateContent`.
- **Чому** → OpenAI strict вимагає всі оголошені ключі в `required` і `additionalProperties: false` для кожного об’єкта. У JSON Schema обмеження `type` і `enum` діють одночасно. OpenAI додатково документує обмеження для донавчених моделей. Anthropic strict підтримує власну підмножину схеми, а Gemini `generateContent` розрізняє `parameters` та `parametersJsonSchema`.
- **Джерело** → [OpenAI — Strict mode](https://developers.openai.com/api/docs/guides/function-calling#strict-mode), [OpenAI — Supported schemas](https://developers.openai.com/api/docs/guides/structured-outputs#supported-schemas), [JSON Schema Draft 2020-12 — Validation](https://json-schema.org/draft/2020-12/json-schema-validation), [Anthropic — Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use), [Anthropic — JSON Schema limitations](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#json-schema-limitations), [Google — FunctionDeclaration](https://ai.google.dev/api/generate-content#FunctionDeclaration).

## 6. Pydantic v2 і сумісність із v1

- **Було** → модель названа «єдиним джерелом правди» без прикладів обов’язковості, `None` чи дефолтів.
- **Стало** → генерацію схеми відділено від локальної валідації. Наведено чотири оголошення полів із різними комбінаціями обов’язковості, `None` і значення за замовчуванням. Згадано `model_fields_set`, `validate_default=True`, приведення типів і `extra="forbid"`.
- **Чому** → у v2 анотація `Optional[T]` без дефолту означає обов’язковий ключ із допустимим `None`. У v1 поведінка відрізнялася. Pydantic v2 за замовчуванням пропускає перевірку дефолтів, а його строгість залежить від типу й форми вхідних даних. Згенерована схема може потребувати адаптації до API.
- **Джерело** → [Pydantic — Migration Guide](https://docs.pydantic.dev/latest/migration/#required-optional-and-nullable-fields), [Pydantic — Fields](https://docs.pydantic.dev/latest/concepts/fields/#validate-default-values), [Pydantic — Models](https://docs.pydantic.dev/latest/concepts/models/), [Pydantic — Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/), [Pydantic — JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/).

## 7. Помилки та повторні спроби

- **Було** → будь-який збій мав повертатися моделі. Для помилок виконання запропоновано повтор, а помилки схеми й предметної області перетиналися.
- **Стало** → у таблиці окремо показано невідповідність схемі, порушення бізнес-правила, відмову в доступі, невідому назву й збій виконання. Очікувані помилки передаються у форматі результату API, а автоматичні повтори обмежено тимчасовими збоями за умови безпечного повтору.
- **Чому** → тайм-аут може настати після фактичного виконання дії. Безпечність повтору залежить від семантики операції й підтримки ідемпотентності. Помилки аргументів і помилки доступу потребують інших дій.
- **Джерело** → [Anthropic — Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools), [AWS Builders’ Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/), [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).
