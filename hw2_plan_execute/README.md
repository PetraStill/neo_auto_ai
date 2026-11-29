# HW2: Plan-and-Execute з memory та HITL

Проєкт реалізує агента на LangGraph з архітектурою `planner -> executor -> replanner`, persistence через `SqliteSaver`, agentic RAG на `ChromaDB` та Human-in-the-Loop для ризикового інструмента бронювання.

## 1) Архітектура

```mermaid
flowchart LR
    startNode([START]) --> planner
    planner --> executor
    executor -->|"безпечні tools / search_knowledge"| replanner
    executor -->|"ризиковий tool: pending_action"| humanReview
    humanReview -->|"approve / edit / reject"| replanner
    replanner -->|continue| executor
    replanner -->|replan| executor
    replanner -->|finish| endNode([END])
```

- `planner`: генерує структурований `Plan(goal, steps)` через `with_structured_output`.
- `executor`: виконує один крок за ітерацію (mini ReAct), викликає tools.
- `replanner`: повертає `ReplanDecision(action, updated_steps, reasoning, final_answer)`.
- `human_review`: окремий вузол з `interrupt()` для `book_hotel`.

Ключове рішення: `executor` не виконує `interrupt()` напряму. На ризиковому tool він лише записує `pending_action`, а `human_review` керує approve/edit/reject. Це робить resume після interrupt ідемпотентним.

## 2) Структура проєкту

- `config.py` - завантаження `.env`, вибір OpenAI/Gemini, `build_llm()`.
- `tools.py` - 4 tools з ДЗ1 + ризиковий `book_hotel`, `safe_invoke`, журнал `bookings.json`.
- `knowledge.py` - ChromaDB `PersistentClient`, 12 документів, tool `search_knowledge`.
- `hitl.py` - `human_review_node`, `EDITABLE_FIELDS`, approve/edit/reject flow.
- `plan_execute.py` - state, Pydantic-моделі, вузли графа, роутери, `open_checkpointer()`.
- `demo_plan_execute.py` - 3 приклади для Task 1.
- `demo_persistence.py` - фази `start/resume/threads` для Task 2.
- `demo_rag.py` - expected vs actual tools для Task 3.
- `demo_hitl.py` - approve/reject/edit/interactive + pause/resume між процесами.
- `tests/` - unit-тести tools, RAG, HITL.
- `agent_state.db` - SQLite файл persistence (генерується після демо).

## 3) Встановлення

```bash
# з каталогу, де розпаковано цей архів/репозиторій
cd <project_root>
python3 -m venv .venv_hw2
source .venv_hw2/bin/activate
pip install -r hw2_plan_execute/requirements.txt
cp hw2_plan_execute/.env.example hw2_plan_execute/.env
```

## 4) Налаштування `.env`

Основний варіант (OpenAI):

```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-5.2
OPENAI_API_KEY=...
EMBEDDINGS=default
```

Опційно Gemini:

```env
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.8-flash
GOOGLE_API_KEY=...
```

Опційно для кращих мультимовних ембедінгів:

```env
EMBEDDINGS=openai
```

## 5) Запуск демонстрацій

```bash
source .venv_hw2/bin/activate
python -m hw2_plan_execute.demo_plan_execute
python -m hw2_plan_execute.demo_persistence --phase start --thread-id persist-demo-001
python -m hw2_plan_execute.demo_persistence --phase resume --thread-id persist-demo-001
python -m hw2_plan_execute.demo_persistence --phase threads --thread-id persist-demo-001 --thread-id-2 persist-demo-002
python -m hw2_plan_execute.demo_rag
python -m hw2_plan_execute.demo_hitl --scenario approve
python -m hw2_plan_execute.demo_hitl --scenario reject
python -m hw2_plan_execute.demo_hitl --scenario edit
python -m hw2_plan_execute.demo_hitl --phase pause --thread-id hitl-cross
python -m hw2_plan_execute.demo_hitl --phase resume --thread-id hitl-cross --decision approve
```

Артефакти прогонів зберігаються у `hw2_plan_execute/runs/`.
У демо `demo_rag.py` та `demo_plan_execute.py` додатково рахується явний статус `PASS/FAIL`
за фактичними викликами tools.

## 6) Knowledge Base (Agentic RAG)

У `knowledge.py` завантажується 12 змістовних документів (2-5 речень кожен):

- візові правила та ETIAS;
- туристичні податки (Париж/Рим/Барселона);
- музейні обмеження, транспорт;
- політики скасування бронювань;
- страхування, безпека;
- каталоги готелів по містах.

`search_knowledge(query, k=3)` повертає top-k з `id`, `city/topic` та distance.

## 7) Ризиковий tool та HITL flow

Ризиковий інструмент: `book_hotel`.

- Перед виконанням граф зупиняється в `human_review_node` через `interrupt(payload)`.
- Payload містить сирі параметри дії (`action`, `args`), ризик, `editable_fields`, `options`.
- Resume:
  - `approve` -> виконує бронювання;
  - `edit` -> застосовує allow-list полів, перевалідує, виконує;
  - `reject` -> не виконує tool, пише причину відмови.

Кожне рішення логуються в `approval_log` (timestamp, approver_id, decision, reason/edits).

## 8) Persistence та відновлення

- Checkpointer: `SqliteSaver(sqlite3.connect("agent_state.db", check_same_thread=False))`.
- `thread_id` визначає сесію.
- `demo_persistence.py` показує:
  - часткове виконання (`start`);
  - відновлення стану і продовження з `invoke(None, config)` (`resume`);
  - незалежність `thread_id` (`threads`).

## 9) Тестування

```bash
source .venv_hw2/bin/activate
python -m pytest hw2_plan_execute/tests -q
```

Поточний стан: `12 passed`.

## 10) Аналіз фактичних результатів

### Успішні сценарії

- **Plan-and-Execute:** `runs/plan_execute_demo.json` містить 3 завершені сценарії з планами та проміжними результатами.
- **Persistence:** `runs/persistence_start.json`, `runs/persistence_resume.json`, `runs/persistence_threads.json` показують відновлення після зупинки та незалежність `thread_id`.
- **Agentic RAG:** `runs/rag_decisions.json` містить окремі сценарії для довідкового, обчислювального та погодного запитів з розділенням очікуваних/фактичних tools.
- **Змішаний RAG-сценарій:** перевіряється в одному проході, а результат позначається як `PASS/FAIL` за фактичним покриттям обох частин (`search_knowledge` + `estimate_trip_budget`).
- **HITL:** `runs/hitl_approve.json`, `runs/hitl_reject.json`, `runs/hitl_edit.json` демонструють approve/reject/edit через `interrupt()/resume`.

### Потенційно нестабільні місця та як їх контролювати

- **Поведінка реальної LLM недетермінована.** Для відтворюваності демонстрацій використовуйте рекомендовані запити з `demo_*.py` і за потреби повторіть запуск.
- **RAG для українських запитів залежить від embedding-моделі.** Для кращої релевантності увімкніть `EMBEDDINGS=openai`.
- **HITL у повному графі залежить від того, чи дійде planner/executor до `book_hotel`.** Для обов'язкової демонстрації approval-flow використовується детермінований сценарій у `demo_hitl.py`.

## 11) Обмеження

- Доменні дані (погода, курси, бюджети) є mock.
- Для продакшен-навантажень краще `PostgresSaver`, ніж SQLite.
- Якість RAG залежить від embedding-моделі (особливо для українських запитів).
