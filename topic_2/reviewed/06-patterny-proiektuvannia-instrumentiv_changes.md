# Журнал змін — Патерни проєктування інструментів для LLM-агентів

Перевірено 28 листопада 2026 року. Збережено основні підрозділи, порівняльну таблицю й тревел-юзкейс. Приклади ілюструють архітектурні рішення.

## 1. Навчальні назви та межі контракту

- **Було** → thin, smart та orchestrator tools подано як архітектурні категорії без пояснення їхнього статусу. Виконання описано для всіх інструментів єдиним способом.
- **Стало** → позначено навчальну термінологію. Механіку виконання застосунком сформульовано для клієнтської функції. Окремо описано, хто визначає наступний крок.
- **Чому** → документація описує цикл виклику, моделі та воркфлоу власними термінами. Поділ у секції допомагає показати, де лежить відповідальність. Підтримка серверних інструментів залежить від API.
- **Джерело** → [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling#the-tool-calling-flow), [Anthropic — Building effective agents](https://www.anthropic.com/research/building-effective-agents).

## 2. Thin і smart tools, схеми й оцінювання

- **Було** → thin tool названо атомарним. Smart tool прирівняно до structured tool з `args_schema`. У таблиці одному підходу приписано нижчу надійність, а іншому — вищу.
- **Стало** → thin tool описано як вузьку операцію. Для smart tool уточнено рішення в коді та роль моделі після отримання результату. `args_schema` описано як спосіб задання схеми незалежно від внутрішньої логіки. Таблиця показує три варіанти, місце ухвалення рішень і те, що потрібно перевіряти.
- **Чому** → вузька операція може мати кілька технічних ефектів і не забезпечує атомарності сама по собі. Валідація схеми й обробка за бізнес-правилами є окремими. Надійність, затримку та витрати слід оцінювати на конкретному сценарії.
- **Джерело** → [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), [Anthropic — Writing effective tools for AI agents](https://www.anthropic.com/research/writing-tools-for-agents).

## 3. Приклади пошуку та бронювання

- **Було** → приклад «5 thin-викликів замість одного smart» називав `book_best_flight` orchestrator tool. Усі п’ять операцій виконувалися обов’язково. Наведено близько 12 секунд і 8000 токенів без джерела вимірювань.
- **Стало** → для п’яти thin tools і окремого запиту карти місць явно зазначено рішення моделі. Для smart tool додано навчальний приклад `rank_flight_offers`, де код фільтрує та сортує пропозиції. Для `book_best_flight` позначено рішення воркфлоу, умовні перевірки й застосування правил перед бронюванням. Приклад позначено як умовний, цифри вилучено.
- **Чому** → зовнішній tool call може запускати кілька внутрішніх операцій. Ранжування виконує локальне правило, а бронювання охоплює переходи між операціями й має побічний ефект. Ціна оцінюється серед доступних сценарію пропозицій. Окремі службові звернення залежать від запиту.
- **Джерело** → [OpenAI — Function calling, Best practices](https://developers.openai.com/api/docs/guides/function-calling#best-practices), [Anthropic — Building effective agents](https://www.anthropic.com/research/building-effective-agents), [MCP — Tools, Security Considerations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#security-considerations).

## 4. Orchestrator tool, підграф і контроль переходів

- **Було** → підграф LangGraph подано як вузол батьківського графа, що зовні виглядає як інструмент. Orchestrator tool визначено через послідовність кроків.
- **Стало** → розмежовано додавання підграфа як вузла, виклик із вузла з перетворенням стану й окрему реєстрацію обгортки як інструмента. Додано приклад умовного переходу та пояснено, як він відрізняється від патерна Anthropic orchestrator-workers.
- **Чому** → LangGraph дозволяє задавати маршрути за поточним станом. Підключення підграфа до графа саме по собі не робить його доступним моделі через tool calling. В Anthropic orchestrator-workers підзадачі визначає центральна модель, тоді як у прикладі бронювання переходи задають правила воркфлоу.
- **Джерело** → [LangGraph — Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs), [LangGraph — Conditional edges](https://docs.langchain.com/oss/python/langgraph/graph-api#conditional-edges), [Anthropic — Workflow: Orchestrator-workers](https://www.anthropic.com/research/building-effective-agents#workflow-orchestrator-workers).

## 5. Часткові збої, комбінування та антипатерни

- **Було** → структуровану помилку або частковий результат рекомендовано загалом. Гібридний підхід названо таким, що найчастіше працює в продакшені.
- **Стало** → наведено явний стан невідомого результату бронювання та перевірку статусу перед повтором. У комбінованому прикладі зазначено, що вибір зовнішнього інструмента робить модель, а обробку й внутрішні переходи ведуть код та воркфлоу. Уточнено роль компактних результатів, опису побічних ефектів і перевірок доступу.
- **Чому** → відсутність підтвердження не доводить, що дія не відбулася. Повтор залежить від ідемпотентності. Виграш від компонування й дизайну відповіді залежить від задач і підлягає вимірюванню.
- **Джерело** → [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), [Anthropic — Writing effective tools for AI agents](https://www.anthropic.com/research/writing-tools-for-agents), [MCP — Tools, Error Handling and Security](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#error-handling).
