# Журнал змін — Failure Modes ReAct-агентів

Перевірено 29 листопада 2026 року. Для кожного збою уточнено ознаку, ймовірну причину й реакцію застосунку. Приклад вузла виконано локально з підставним запитом моделі та підставним сервісом.

## 1. Повтори, відсутність прогресу і пропуск інструмента

- **Було** → зациклювання визначалося за ідентичними запитами, а thrashing — за великою кількістю кроків. Для пропуску інструмента разом запропоновано strict та обов’язковий виклик.
- **Стало** → повтори оцінюються за операцією, нормалізованими аргументами та прогресом. Thrashing охоплює і різні дії без просування. Пропуск оцінюється на етапах, де інструмент реально потрібен. Режим вибору інструмента відокремлено від строгості аргументів.
- **Чому** → повторний ID виклику сам по собі не описує сенсу дії чи прогресу. У статті ReAct повтори та неінформативний пошук були спостережуваними випадками збоїв. Обов’язковий виклик задається політикою вибору і залежить від провайдера та моделі.
- **Джерело** → [Yao та ін. — ReAct, §3.3 і додаток E.1](https://arxiv.org/html/2210.03629), [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Anthropic — Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools).

## 2. Невідомий інструмент, дозволи й невалідні аргументи

- **Було** → відсутність імені в allowlist трактувалася як галюцинація. Помилки формату, схеми й нелогічні аргументи зведено до одного `ValidationError`.
- **Стало** → розмежовано реєстр, серверний дозвіл, помилку розбору виклику та помилку перевірки розібраних аргументів. У прикладі валідуються ISO-форма дати, календарна дата, початок тижня та зайві ключі. Політика дозволів надходить через контекст графа.
- **Чому** → права можуть змінитися незалежно від вибору моделі. `AIMessage.invalid_tool_calls` і `ToolInvocationError` сигналізують про різні проблеми. Перевірки ресурсу й підтвердження дій належать застосунку, як у секції 08.
- **Джерело** → [LangChain Core — AIMessage](https://reference.langchain.com/python/langchain-core/messages/ai/AIMessage), [LangGraph — ToolInvocationError](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolInvocationError), [Pydantic — Validators](https://docs.pydantic.dev/latest/concepts/validators/), [OWASP — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [LangGraph — Runtime context](https://docs.langchain.com/oss/python/langgraph/graph-api#runtime-context).

## 3. Сервісні збої, повтори й неповний звіт

- **Було** → один 503 названо невідновлюваною помилкою. Відсутність рядків автоматично пояснювалася синхронізацією. Контролер зупинки нібито дозволяв продовжити після трьох повторів.
- **Стало** → 503 описано як сигнал поточної недоступності. Повтор HTTP і новий запит моделі обліковуються окремо. У сценарії застосунок отримує явний `pending_sync`, блокує негайний повтор і обирає незалежне джерело, відкладення або завершення. Частковий звіт залежить від наявності перевірених даних.
- **Чому** → 503 може бути тимчасовим і містити `Retry-After`. Як у секції 07, повтор має бути обмежений і безпечний. Якщо сервер міг уже застосувати зміну, застосунок звіряє статус або використовує підтверджену ідемпотентність. Порожній результат має окрему семантику й сам по собі не означає очікування синхронізації.
- **Джерело** → [RFC 9110, §15.6.4 — 503](https://www.rfc-editor.org/rfc/rfc9110#section-15.6.4), [RFC 9110, §9.2.2 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2), [Tenacity — Documentation](https://tenacity.readthedocs.io/en/latest/), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance).

## 4. Вичерпання лімітів і контекст

- **Було** → ліміт кроків, бюджет токенів і переповнення контексту згадано разом. Скорочення історії й Observation подано без умов.
- **Стало** → виокремлено прикладні бюджети, дедлайн, `recursion_limit` і вікно одного запиту. Залишок перевіряється перед наступним викликом з урахуванням розміру пакета. Для скорочення історії зазначено цілі групи повідомлень виклику та результатів.
- **Чому** → LangGraph рахує супер-кроки й при вичерпанні ліміту піднімає `GraphRecursionError`. Межа контексту залежить від моделі та API. Історія має залишатися сумісною з вимогами провайдера до пар виклику й результату, як у секції 09.
- **Джерело** → [LangGraph — Recursion limit](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit), [LangGraph — Memory](https://docs.langchain.com/oss/python/langgraph/add-memory), [LangChain — Prebuilt middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in), [OpenAI — Conversation state](https://developers.openai.com/api/docs/guides/conversation-state#managing-the-context-window).

## 5. Контрольовані помилки, аудит і локальний результат

- **Було** → приклад залежав від невизначених `tools` і стану, вручну формував усі повідомлення й підставляв сирий текст винятку до результату моделі. Текст приписував вузлу аудит, відсутній у коді.
- **Стало** → наведено самодостатній граф з `ToolNode`, синхронним `wrap_tool_call` і явною політикою помилок. Повертаються фіксовані коди й відповідний `tool_call_id`. Неочікувані винятки поширюються до обробника збою запуску. Для логів і трасування узгоджено дозволені метадані із секціями 07–08.
- **Чому** → Python 3.14.7, LangGraph 1.2.24, langgraph-prebuilt 1.1.3, langchain-core 1.8.5 та Pydantic 2.14.4 локально відхилили невідоме ім’я, відсутність дозволу, некоректну дату, пропуск поля, дату поза початком тижня та зайвий ключ до бекенду. Підставна залежність отримала чотири звернення. Перевірено `pending_sync`, код недоступності, успішний результат і поширення `RuntimeError`. У повідомленнях збережено ID викликів, синтетичне приватне значення в результатах відсутнє. Виклики зовнішньої моделі та HTTP-сервісу не виконувалися.
- **Джерело** → [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode), [LangGraph — ToolCallRequest](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolCallRequest), [LangChain — Messages](https://docs.langchain.com/oss/python/langchain/messages), [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
