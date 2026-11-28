# Журнал змін — Structured Outputs і Tool/Function Calling

Перевірено 28 листопада 2026 року. Локально виконано приклад OpenAI з підмінним HTTP-транспортом на Python 3.14.7, OpenAI Python SDK 3.60.0 і jsonschema 4.26.0. Поведінку серверних режимів усіх чотирьох провайдерів звірено за першоджерелами.

## 1. Фінальна відповідь, аргументи і виконання

- **Було** → Structured Outputs загалом подавалися як гарантія правильного інструмента та формату, а фінальну відповідь описано як сценарій без інструментів.
- **Стало** → розділено схему фінальної відповіді, схему аргументів і фактичне виконання. Уточнено синтаксичну роль JSON mode та обробку відмов і незавершених відповідей.
- **Чому** → обмеження генерації задають допустиму структуру. Вибір інструмента залежить від політики виклику, успіх дії — від виконання. Сумісні режими дозволяють отримати структуровану фінальну відповідь після використання інструмента.
- **Джерело** → [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI — constrained decoding](https://openai.com/index/introducing-structured-outputs-in-the-api/), [Anthropic — Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).

## 2. OpenAI — API, строгий режим і приклад

- **Було** → приклад Chat Completions підписано як спільний для обох API. `units` мав тип із `null`, але `enum` містив лише рядки. Згадку про обробку нових схем подано без уточнення моделі.
- **Стало** → додано окремі обгортки Chat Completions і Responses, формати фінальної відповіді, спосіб повернення результату й типову поведінку обох API за відсутності `strict`. Поле `units` обов’язкове, а `null` додано до `enum`. Уточнено ліміти схеми, обмеження паралельності та застереження для донавчених моделей.
- **Чому** → `type` і `enum` перевіряються одночасно. Локально початкова схема відхилила явне `null`. Виправлена прийняла `null` і `celsius`, відхилила пропуск поля, `kelvin` і зайвий ключ. SDK на підмінному транспорті сформував запити до обох шляхів і прочитав аргументи тестових викликів. Дотримання схеми на сервері звірено за документацією.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI — GPT-5.2](https://developers.openai.com/api/docs/models/gpt-5.2), [OpenAI — Python SDK helpers](https://github.com/openai/openai-python/blob/main/helpers.md), [OpenAI — Web search](https://developers.openai.com/api/docs/guides/tools-web-search), [JSON Schema Draft 2020-12 — Validation](https://json-schema.org/draft/2020-12/json-schema-validation).

## 3. Anthropic Claude — Messages API, обмеження та кеш

- **Було** → обидва режими названо, але бракувало опису виконання, обмежень схеми й точних умов міграції зі старого API.
- **Стало** → описано `output_config.format`, `strict: true` для `input_schema`, клієнтський цикл `tool_use` / `tool_result` і серверні інструменти. Уточнено обробку відмов, вичерпання токенів, регістр значень, поведінку SDK v1.0+ й умови інвалідації кешу.
- **Чому** → режими поділяють підмножину JSON Schema. Сирий запит із непідтримуваним ключовим словом може отримати 400, а SDK-хелпер може перетворювати схему. Депрекований REST-параметр вимагає бета-заголовка. Бета Tool Runner запускає клієнтські функції в застосунку. Кеш відлічує 24 години від останнього використання.
- **Джерело** → [Anthropic — Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [Anthropic — Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use), [Anthropic — Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), [Anthropic — Tool use overview](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview), [Anthropic — Tool runner](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner).

## 4. Gemini — GenerateContent, Interactions і Python SDK

- **Було** → описано тільки режими function calling. Гарантію `ANY` та мітку Preview для `VALIDATED` подано без прив’язки до API.
- **Стало** → додано структуровану фінальну відповідь для обох API. Розмежовано конфігурацію, форму схем, межі генерації, ручне виконання та автоматичний запуск Python callable в SDK. Мітку Preview прив’язано до документованого поєднання інструментів зі структурованою відповіддю.
- **Чому** → `ANY` вимагає запит на виклик, `VALIDATED` дозволяє також текст і обмежує згенерований виклик схемою. Доступність та форма параметрів залежать від API та моделі. Google документує, що деякі обмеження структурованої відповіді, зокрема `minLength` і `uniqueItems`, ігноруються рушієм генерації. Автоматизація SDK виконується в клієнтському процесі.
- **Джерело** → [Google — Function calling](https://ai.google.dev/gemini-api/docs/function-calling), [Google — Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output), [Google — GenerateContent API](https://ai.google.dev/api/generate-content), [Google — протокол FunctionCallingConfig](https://github.com/googleapis/googleapis/blob/master/google/ai/generativelanguage/v1beta/content.proto), [Google — протокол GenerationConfig](https://github.com/googleapis/googleapis/blob/master/google/ai/generativelanguage/v1beta/generative_service.proto), [Google — Python SDK](https://googleapis.github.io/python-genai/#function-calling), [Google — вбудований Google Search](https://ai.google.dev/gemini-api/docs/google-search).

## 5. Mistral — схема відповіді, аргументи й виконання

- **Було** → наведено два формати відповіді й перелік `tool_choice` без розбору гарантій схеми аргументів або виконання.
- **Стало** → додано кінцеві точки Chat Completions і Responses, вимогу явно просити JSON у JSON mode, поля REST і Python SDK для сирої схеми, іменований вибір функції та окреме поле `tools[].function.strict`. Описано повернення результату клієнтської функції і серверні інструменти.
- **Чому** → API reference документує відповідність фінальної відповіді наданій схемі в `json_schema` та окремо перелічує `strict` у визначенні функції. Для останнього довідник не наводить повної матриці підтримки моделей і ключових слів. Приклад SDK використовує `schema_definition`, а REST-приклад — `schema`. Політика `tool_choice` визначає вибір виклику. Результат повертає застосунок або сервіс, що виконав дію.
- **Джерело** → [Mistral — Chat API](https://docs.mistral.ai/api/endpoint/chat), [Mistral — Custom Structured Outputs](https://docs.mistral.ai/inference/conversations/structured-output/custom), [Mistral — приклад Python SDK](https://github.com/mistralai/client-python/blob/main/examples/mistral/chat/structured_outputs_with_json_schema.py), [Mistral — Function Calling](https://docs.mistral.ai/inference/conversations/function-calling), [Mistral — Responses](https://docs.mistral.ai/inference/conversations/responses), [Mistral — Agent Tools](https://docs.mistral.ai/studio/agents/agent-tools/function-calling), [Mistral — Large 4](https://docs.mistral.ai/models/mistral-large-4-0).

## 6. Юзкейс із посилкою

- **Було** → наведено 40% помилкових викликів і 97% точності після зміни описів без джерела вимірювань.
- **Стало** → збережено умовний сценарій і приклад уточнення описів.
- **Чому** → документація обґрунтовує призначення чітких описів функцій. Числа з оригіналу не підтверджені наведеними джерелами.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Anthropic — Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools).
