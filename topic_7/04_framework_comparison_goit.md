# Порівняння фреймворків

Вибір фреймворку варто робити за тим, де саме лежить складність системи.

| Критерій | LangGraph | CrewAI | AutoGen AgentChat | Google ADK |
|----|----|----|----|----|
| Парадигма | Граф стану з вузлами й ребрами | Команди, завдання й Flows | Агенти, команди й умови зупинки | Агенти та робочий процес у коді |
| Рівень абстракції | Низький | Високий / середній | Середній | Середній |
| Ліцензія | MIT | MIT | MIT | Apache 2.0 |
| Модель оркестрації | Граф з правилами коду | Crew/process orchestration | Team-based conversation | Workflow agents + session |
| Збереження стану | Контрольні точки й відновлення виконання | Збереження стану Flows і окрема пам’ять для агентів | `save_state()` / `load_state()`; збереження організовує застосунок | Сервіси сесій, зокрема зі сховищем у базі даних |
| Code execution | Через власні tools | Через інструмент, код і політику виконання. Старий параметр `allow_code_execution` не використано в прикладах. | CodeExecutorAgent | BuiltInCodeExecutor |
| MCP | Через адаптери інтеграції | Інтеграції MCP у CrewAI | Через `autogen-ext` | `McpToolset` |
| Async-модель | Sync + async | Sync-first + async entry points | Async-first | Async-first (run_async) |

## Коли який фреймворк обирати

| Сценарій | Рекомендований фреймворк | Обґрунтування |
|----|----|----|
| Складний workflow з нестандартною логікою переходів | LangGraph | Явний граф, durability, checkpointing |
| Швидкий прототип MAS за кілька днів | CrewAI | Мінімум boilerplate, crews/tasks |
| Group chat між агентами | AutoGen | Teams, termination conditions |
| Code-generation / code-execution | AutoGen | CodeExecutorAgent |
| Gemini-first проєкт або Google Cloud | Google ADK | Workflow agents, sessions,`adk web` |
| Deterministic orchestration без manager-LLM | LangGraph або ADK | Orchestration кодом |

## Витрати на координацію

У таблиці наведено окремі виклики для вибору маршруту. Виклики для роботи агентів, повтори, додаткові перевірки й інструменти рахуються окремо.

| Фреймворк | Режим | Додаткові LLM-виклики на координацію |
|----|----|----|
| LangGraph | Переходи, повністю задані кодом | 0 окремих модельних викликів для вибору переходу |
| CrewAI | Process.sequential | 0 |
| CrewAI | `Process.hierarchical` | Залежить від кількості дій менеджера та делегувань |
| AutoGen | RoundRobinGroupChat | 0 |
| AutoGen | `SelectorGroupChat` | Модель викликається за потреби. Вибір кодом або єдиний кандидат можуть обійтися без виклику, повтори можуть збільшити кількість. |
| Google ADK | SequentialAgent, ParallelAgent, LoopAgent | 0 |

[Керування станом AutoGen](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/state.html) · [Селектор групового чату](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html) · [Збереження стану LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence)
