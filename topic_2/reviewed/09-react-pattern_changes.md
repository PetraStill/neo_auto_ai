# Журнал змін — ReAct патерн

Перевірено 29 листопада 2026 року. Середовище локальної перевірки: Python 3.14.7, LangChain 1.5.2, langchain-core 1.8.5, LangGraph 1.2.24, langgraph-prebuilt 1.1.3 та Pydantic 2.14.4. Обидва варіанти агента виконано з підставною моделлю та локальним інструментом.

## 1. ReAct у статті та зв’язок із CoT

- **Було** → Thought, Action і Observation подано як обов’язкову трійку кожної ітерації. CoT приписано один прохід, а interleaved thinking описано як відновлення доступу до внутрішнього Thought.
- **Стало** → розрізнено чергування в задачах пошуку фактів і рідші міркування у задачах послідовного ухвалення рішень. Додано приклад `Finish[answer]` зі статті. CoT описано як промптування для проміжних міркувань, а блоки thinking — як можливість конкретної інтеграції.
- **Чому** → у §2 автори прямо описують різну частоту міркувань залежно від задачі. Research-протокол визначає дії на рівні середовища, а сучасні API можуть повертати інші представлення. Наприклад, Anthropic документує підсумовані блоки thinking для певних моделей і режимів.
- **Джерело** → [Yao та ін. — ReAct, §§2–4 та додаток C](https://arxiv.org/html/2210.03629), [Wei та ін. — Chain-of-Thought Prompting](https://arxiv.org/abs/2201.11903), [Anthropic — Extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking).

## 2. Приклад погоди, `@tool` і готовий агент

- **Було** → таблиця вимагала аргументи, яких функція не мала. Приклад дублював `get_weather` і додавав калькулятор з `eval()`. Назви `create_react_agent` і `create_agent` змішувалися, а кількість раундів за паралельних викликів була фіксованою.
- **Стало** → один інструмент і одна послідовність використовуються в таблиці, готовому агенті й ручному графі. Дані погоди позначено як тестові. Пояснено `args_schema`, `parse_docstring`, залежність паралельності від інтеграції та перехід на `create_agent` із `system_prompt`. Калькулятор вилучено.
- **Чому** → єдиний контракт дає змогу перевірити всю послідовність. Python документує, що `eval()` виконує довільний код, тому він непридатний для недовірених аргументів. LangGraph v1 позначає старий prebuilt застарілим, а LangChain v1 документує його заміну. Число викликів моделі залежить від групування запитів та конфігурації виконання.
- **Джерело** → [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools), [LangChain Core — tool](https://reference.langchain.com/python/langchain-core/tools/convert/tool), [LangChain — Models](https://docs.langchain.com/oss/python/langchain/models), [LangGraph — v1 migration guide](https://docs.langchain.com/oss/python/migrate/langgraph-v1), [LangChain — v1 migration guide](https://docs.langchain.com/oss/python/migrate/langchain-v1), [Python — eval](https://docs.python.org/3.14/library/functions.html#eval).

## 3. Виконання `ToolNode` і повернення через стан

- **Було** → `add_messages` описано як конкатенацію. Схема показувала перехід `tools → END`, хоча код і текст містили `tools → agent`.
- **Стало** → показано повну передачу `AIMessage.tool_calls` → `ToolNode` → `ToolMessage` → стан → модель. Розрізнено ID повідомлення та ID виклику. У ручному графі явно задано `handle_tool_errors=False`. Додано правильну схему маршруту. До старої схеми залишено посилання з поясненням розбіжності.
- **Чому** → `add_messages` може замінити наявне повідомлення з тим самим ID. `tool_call_id` пов’язує результат із запитом на інструмент. Повернення до моделі підтверджено перевіркою повідомлень, фактично переданих кожному наступному `.invoke()`.
- **Джерело** → [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode), [LangGraph — add_messages](https://reference.langchain.com/python/langgraph/graph/message/add_messages), [LangGraph — Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [LangChain — Messages](https://docs.langchain.com/oss/python/langchain/messages).

## 4. Завершення та межі лімітів

- **Було** → ручний граф міг завершитися після запису невиконаного виклику. Відсутність викликів трактувалася як достатність, а окремий `StopController` описано як інтегрований. Перевірку часу між кроками подано як тайм-аут виконання.
- **Стало** → ручний граф повертає окремі `answer` і `stop_reason`. Відповідь без викликів приймається на останньому дозволеному кроці, а новий чи некоректний виклик блокується до запису в історію. Розрізнено прикладний ліміт звернень до моделі, `recursion_limit`, тайм-аут вузла та дедлайн запуску. Інші критерії описано як розширення прикладу.
- **Чому** → протокол повідомлень очікує відповідь для записаного запиту на інструмент. `recursion_limit` вимірює супер-кроки й сигналізує про вичерпання винятком. Доступність тайм-аутів вузлів і типова політика обробки помилок залежать від версії. Перевірка між кроками може запобігти новій дії, а вже запущений виклик потребує власного тайм-ауту.
- **Джерело** → [LangChain — Messages](https://docs.langchain.com/oss/python/langchain/messages), [LangGraph — Recursion limit](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), [LangChain — Prebuilt middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in).

## 5. Фактичний результат локальної перевірки

- **Було** → приклад викликав зовнішню модель і не перевіряв, що саме вона отримує після виконання інструмента.
- **Стало** → локально виконано `create_agent` і ручний граф. Додано перевірки аргументів, порядку повідомлень, результатів, ідентифікаторів і фактичного контексту кожного звернення.
- **Чому** → обидва варіанти дали `human → ai → tool → ai → tool → ai` і результати `weather_kyiv: 7–9 °C`, `weather_warsaw: 4–6 °C`. Ручний граф завершився після трьох звернень із `no_tool_calls`. За ліміту два другий запит не виконано. Окремо підтверджено завершення без викликів на першому зверненні, блокування некоректного виклику та `GraphRecursionError` за `recursion_limit=1`. Зовнішні запити до моделі чи сервісу прогнозу не виконувалися.
- **Джерело** → [LangChain — Agents](https://docs.langchain.com/oss/python/langchain/agents), [LangChain Core — GenericFakeChatModel](https://reference.langchain.com/python/langchain-core/language_models/fake_chat_models/GenericFakeChatModel), [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode).

## 6. Ілюстрації

- **Було** → три відносні шляхи `images/09-*.png` розраховано на папку `original/`. Ілюстрацію CoT та схему контролера підписано без уточнення їхньої ролі.
- **Стало** → усі три посилання виправлено на `../original/images/`. Ілюстрацію CoT підписано як порівняння зі стандартним промптингом, схему лімітів описано як концептуальну. Помилковий маршрут у початковій схемі позначено й виправлено окремою діаграмою в тексті.
- **Чому** → усі файли доступні з `reviewed/`. Підписи узгоджують ілюстрації з фактично виконаним графом.
- **Джерело** → [ілюстрація CoT, Orq.ai](https://orq.ai/blog/what-is-chain-of-thought-prompting), [PNG 09-01](../original/images/09-01.png), [PNG 09-02](../original/images/09-02.png), [PNG 09-03](../original/images/09-03.png), [LangGraph — Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api).
