# Журнал змін — Вступ

Перевірено 28 листопада 2026 року. Суттєві уточнення стосуються меж між запитом на виклик, відповідністю схемі й виконанням інструмента, а також причин збоїв і зупинки циклу.

## 1. Запит на виклик і виконання

- **Було** → «модель отримує контрольований канал доступу до зовнішнього світу».
- **Стало** → модель формує запит із назвою й аргументами. Застосунок перевіряє запит, виконує підключену функцію за потреби й передає результат моделі. Деякі вбудовані інструменти виконує провайдер.
- **Чому** → запит і результат виконання є різними етапами. Сторона виконання залежить від типу інструмента й API. Це розмежування додано й до першого навчального результату.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling#the-tool-calling-flow), [Anthropic — Tool use with Claude](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview), [Google — Function calling](https://ai.google.dev/gemini-api/docs/function-calling).

## 2. Контракт, строгість і причини збоїв

- **Було** → «За кожним викликом інструмента стоїть контракт» із JSON Schema. Нечіткий контракт названо «головною причиною збоїв агентів».
- **Стало** → назву, опис і схему параметрів описано як типовий контракт функції. Окремо згадано неправильний вибір інструмента, невалідні аргументи в нестрогому режимі та керування циклом. У вступній тезі якість контракту впливає на надійність.
- **Чому** → API можуть передбачати інструменти з довільним текстовим входом. Навіть для функцій обмеження схеми й поведінка строгого режиму різняться. Наприклад, без явного `strict` OpenAI Chat Completions працює в нестрогому режимі, а Responses API намагається нормалізувати схему для строгого режиму й може перейти в нестрогий. Документація описує різні механізми збоїв і не дає підстав ранжувати нечіткість контракту як головну причину.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [LangGraph — Recursion limit](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance).

## 3. Pydantic v2 і перевірка даних

- **Було** → Pydantic v2 названо «єдиним джерелом правди».
- **Стало** → модель Pydantic v2 описує поля та обмеження, слугує основою для генерації JSON Schema й перевірки даних у застосунку. Сумісність схеми з API перевіряють окремо. У навчальних результатах уточнено, що перевіряють аргументи та результати функції.
- **Чому** → генерація схеми через `model_json_schema()` і валідація даних через `model_validate()` або `model_validate_json()` є окремими операціями. API зі строгим режимом можуть приймати лише підмножину JSON Schema.
- **Джерело** → [Pydantic — JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/), [Pydantic — Models](https://docs.pydantic.dev/latest/concepts/models/), [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Google — Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).

## 4. ReAct, ліміт кроків і повторні спроби

- **Було** → агент чергує міркування, виклик інструмента й обробку результату. Поруч згадано зупинку до вичерпання бюджету токенів і retries без уточнення.
- **Стало** → результати дій впливають на наступні кроки ReAct. Умови завершення й аварійний ліміт кроків графа описано окремо від бюджету токенів. Повторні спроби названо обмеженими, а «Спойлер» описує здатність агентів обробляти збої.
- **Чому** → у ReAct після дії агент отримує спостереження. У LangGraph `recursion_limit` обмежує кількість супер-кроків графа й у разі перевищення спричиняє `GraphRecursionError`. Значення за замовчуванням залежить від версії. Вбудовані тайм-аути й обробники помилок на рівні вузлів доступні з `langgraph>=1.2`. Політика повторних спроб може обмежити кількість спроб і визначити, які помилки повторювати.
- **Джерело** → [Yao та ін. — ReAct](https://arxiv.org/abs/2210.03629), [LangGraph — Recursion limit](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance).

## 5. Structured Outputs у різних API

- **Було** → «порівняєте Structured Outputs у різних провайдерів».
- **Стало** → окремо названо схему відповіді моделі, схему аргументів функції, строгий режим там, де він доступний, і результат виконання. У навчальних результатах уточнено назви провайдерів і критерії вибору режиму.
- **Чому** → в OpenAI для структурованої відповіді застосовують `text.format` у Responses API або `response_format` у Chat Completions, а строгість аргументів задається у визначенні функції. В Anthropic Messages API схема відповіді задається через `output_config.format`, а строгий режим інструмента — через `strict: true`. У Gemini можливість поєднати структуровану відповідь та інструменти залежить від серії моделі й API. Mistral AI розрізняє JSON mode і режим зі схемою, а назва параметра залежить від API (`response_format` у Chat Completions, `text.format` у Responses). Схема описує допустиму структуру даних, а результат виконання показує, чи відбулася дія.
- **Джерело** → [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Anthropic — Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [Google — Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output), [Mistral AI — Custom Structured Outputs](https://docs.mistral.ai/inference/conversations/structured-output/custom), [Mistral AI — Responses API](https://docs.mistral.ai/inference/conversations/responses).

## 6. Додатковий матеріал

- **Було** → Toolformer і Tenacity згадані як теми для самостійного опрацювання.
- **Стало** → формулювання збережено.
- **Чому** → Toolformer є дослідженням навчання моделей користуватися інструментами, а Tenacity підтримує налаштування повторних спроб.
- **Джерело** → [Schick та ін. — Toolformer](https://arxiv.org/abs/2302.04761), [Tenacity — документація](https://tenacity.readthedocs.io/en/latest/).
