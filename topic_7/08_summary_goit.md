# Підсумки

У цій темі ми вивчили:

**Мультиагентні системи як набір парадигм координації:** state graph, role-based crews, group chat teams і code-first workflow agents. Фреймворки різняться способом координації, передаванням даних і поведінкою після завершення чи зупинки.

**CrewAI** формалізує MAS через зв'язку Agent → Task → Crew → Process. Ключові концепції: ролі, цілі, backstory, залежності через `context`, structured output через Pydantic-моделі, guardrails, два режими оркестрації — `Process.sequential` та `Process.hierarchical`. Дає високу швидкість прототипування.

**AutoGen** розглядає MAS як систему агентів, teams і termination conditions. Основні патерни: `RoundRobinGroupChat`, `SelectorGroupChat`, `Swarm`, `GraphFlow`. Окрема сильна сторона — вбудоване виконання коду через `CodeExecutorAgent`. Запуск агентів і команд асинхронний; тут використано Microsoft AutoGen AgentChat 0.7.5.

**Google ADK** описується через Agent, Tool, Session, Runner. Ключові концепції: `LlmAgent`, workflow agents (`SequentialAgent`, `ParallelAgent`, `LoopAgent`), callback-система, Dev UI, multi-model інтеграція через LiteLLM, ієрархічне передавання керування через `sub_agents` і `transfer_to_agent`. Вирізняється детермінованою workflow-оркестрацією без manager-LLM.

**Swarm-патерн** — децентралізована координація через handoff rules без центрального supervisor-вузла. Реалізований в AutoGen Swarm, ADK sub-agents, LangGraph Swarm.

**OWASP ASI10: Rogue Agents** — ризик виходу агента за межі ролі. Ефективне зниження ґрунтується на least privilege, guardrails, явній матриці handoff-переходів, аудиті, sandboxing, runtime limits і kill switch.

**Вибір фреймворку** визначається типом завдання: LangGraph — для durable execution і максимального контролю; CrewAI — для швидких role-based прототипів; AutoGen — для team conversation і code execution; ADK — для workflow agents і Gemini-first систем.

Для самоперевірки поясніть, як кожна з чотирьох реалізацій передає результат дослідника авторові, хто завершує виконання і де встановлено ліміт. Платформа згадує квіз у підсумку; окремого пункту квізу в меню теми не було.
