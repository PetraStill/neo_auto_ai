# Практичне завдання №1 — Варіант 1 «Travel Planner»

Проєкт реалізує повний цикл автономної агентної системи на LangGraph:
- 5 операційних доменних tools + 1 ризиковий HITL tool із Pydantic v2 схемами;
- ReAct-агент із guard-механізмами;
- Plan-and-Execute (planner -> executor -> replanner);
- checkpointer через SqliteSaver;
- agentic RAG на ChromaDB (10 документів);
- Human-in-the-loop через `interrupt_before`;
- тести `pytest`.

## 1) Структура

- `schemas.py` — Pydantic v2 моделі з `Field`, `field_validator`, `model_validator`
- `tools.py` — `weather_lookup`, `currency_converter`, `attraction_search`, `budget_calculator`, `distance_calculator`, `booking_confirm`
- `knowledge.py` — база знань ChromaDB + tool `search_knowledge`
- `react_agent.py` — ReAct-граф із захистами (`max_steps=10`, `timeout=120`, детекція повторів)
- `plan_execute.py` — вузли planner/executor/replanner + structured outputs
- `async_agent.py` — async-варіант (`ainvoke`, `AsyncSqliteSaver`)
- `compare.py` — порівняння ReAct vs Plan-and-Execute
- `demos/` — сценарії демо
- `tests/` — unit/integration тести
- `Task_001_Чіркова_1.ipynb` — ноутбук з кроками 1-10

## 2) Інструменти і формат відповіді

Кожен tool повертає JSON-рядок єдиного формату:
- успіх: `{"status":"ok","data":...}`
- помилка: `{"status":"error","error":"..."}`

Ризиковий інструмент:
- `booking_confirm(hotel, dates, total_cost)` — запис у `bookings.json` тільки після HITL-сценарію approve.

## 3) Mock-дані

- Міста: Kyiv, Lviv, Odesa, Paris, Rome, Barcelona, Lisbon.
- Валюти: EUR, USD, GBP, UAH.
- Відстані: mock-матриця у `DISTANCE_KM`.
- Знання RAG: 10 документів (city guides, ETIAS/90-180, transport, tourist tax, insurance, cancellation policy, traveler tips).

## 4) Встановлення і запуск

```bash
cd <repo_root>
python -m venv .venv_hw2
source .venv_hw2/bin/activate
pip install -r task_001_travel_planner/requirements.txt
cp task_001_travel_planner/.env.example task_001_travel_planner/.env
```

Заповніть ключі у `.env` (OpenAI або Gemini).

## 5) Демо-сценарії

```bash
source .venv_hw2/bin/activate
python -m task_001_travel_planner.demos.demo_react
python -m task_001_travel_planner.demos.demo_plan_execute
python -m task_001_travel_planner.demos.demo_persistence --phase start --thread-id persist-demo-004
python -m task_001_travel_planner.demos.demo_persistence --phase resume --thread-id persist-demo-004
python -m task_001_travel_planner.demos.demo_persistence --phase threads --thread-id persist-demo-001 --thread-id-2 persist-demo-002
python -m task_001_travel_planner.demos.demo_rag
python -m task_001_travel_planner.demos.demo_hitl --scenario approve --thread-id hitl-approve-001
python -m task_001_travel_planner.demos.demo_hitl --scenario reject --thread-id hitl-reject-001
python -m task_001_travel_planner.demos.demo_mermaid
python -m task_001_travel_planner.compare
```

Примітка щодо `--db-path`:
- якщо передати **відносний** шлях (наприклад, `manual_state.db`), файл створиться у поточній директорії запуску;
- щоб БД гарантовано створювалася в папці проєкту, використовуйте:
  `--db-path task_001_travel_planner/manual_state.db`
  або запускайте скрипт з директорії `task_001_travel_planner` і передавайте `--db-path ./manual_state.db`.

Артефакти:
- `trajectory.json`
- `runs/react_demo.json`
- `runs/plan_execute_demo.json`
- `runs/persistence_start.json`
- `runs/persistence_resume.json`
- `runs/persistence_threads.json`
- `runs/rag_decisions.json`
- `runs/hitl_approve.json`
- `runs/hitl_reject.json`
- `runs/react_vs_plan_execute.json`
- `graphs.md`

## 6) Checkpointer (SqliteSaver) і відновлення

У `demo_persistence.py`:
- фаза `start` показує зупинку перед ризиковим вузлом (`next_nodes = ["risky_tools"]`);
- фаза `resume` продовжує збережений thread до завершення і створює рівно 1 бронювання (`created_bookings = 1`);
- `get_state()` і `get_state_history()` демонструють стан між викликами;
- `threads` демонструє ізоляцію різних `thread_id`.

## 7) HITL результати

- `runs/hitl_approve.json`: `changed_storage = true`
- `runs/hitl_reject.json`: `changed_storage = false`

Це підтверджує вимогу: після reject операція не змінює mock-сховище.

## 8) Agentic RAG результати

`runs/rag_decisions.json`:
- reference-case: `search_knowledge` використано (`pass=true`);
- calculation-case: RAG не викликався (`pass=true`);
- operational weather-case: RAG не викликався (`pass=true`).

## 9) Порівняння ReAct vs Plan-and-Execute

`runs/react_vs_plan_execute.json`:
- ReAct: ~17.315s, 4 кроки, quality score = 4/4;
- Plan-and-Execute: ~95.012s, 5 кроків, quality score = 4/4.

Висновок: Plan-and-Execute стабільніше структурує відповідь, але повільніше на простій задачі.

## 10) Тести

Запуск:
```bash
source .venv_hw2/bin/activate
python -m pytest -v task_001_travel_planner/tests
```

Поточний результат: **34 passed** (`pytest_output.txt`).

Покриття вимог:
- `test_schemas.py` — 11 тестів валідації схем;
- `test_tools.py` — tools + JSON-формат;
- `test_react.py` — базовий ReAct-цикл;
- `test_hitl.py` — interrupt_before для ризикового tool.

Додатково:
- валідаційні помилки tools повертаються JSON через `handle_validation_error`;
- `trajectory.json` містить не тільки назви tools, а й `args`, `result`, `success`, `timeout_left_sec`.

## 11) Відповіді на аналітичні питання (варіант 1)

1. **Як ReAct-агент обирає перший tool?**  
   На першому циклі модель дивиться на запит і формує `tool_calls`; у `trajectory.json` це видно в полі `tool_calls` на кроці 1 (наприклад, `weather_lookup`, `attraction_search`).

2. **Коли доречний явний план, а коли достатньо ReAct?**  
   ReAct достатній для коротких фактологічних запитів (погода, конвертація). Для багатокрокової подорожі (погода + місця + бюджет + маршрут) явний план дає кращий контроль кроків.

3. **Як checkpointer допомагає при зміні дати після планування?**  
   Стан thread зберігається в SQLite; можна підняти `get_state()`, додати нове повідомлення про іншу дату і продовжити сценарій без втрати попереднього контексту.

4. **Три запити (документи / обчислення / оперативні дані):**  
   - Документи: «Які правила ETIAS і туристичний податок у Барселоні?» -> `search_knowledge`  
   - Обчислення: «Порахуй бюджет: готель 300, їжа 120, транспорт 50.» -> `budget_calculator`  
   - Оперативні дані: «Яка погода у Лісабоні на 2027-03-11?» -> `weather_lookup`

5. **Ризики автоматичного бронювання без HITL:**  
   Помилкові дати, неправильна сума, дубль-бронювання, неперевірені умови скасування. HITL додає людський контроль перед незворотною дією.

## 12) Додаткові пункти (bonus)

Виконано:
- візуалізація графа: `graphs.md` (через `draw_mermaid()`);
- fallback-стратегії: `fallback.py` + застосування у tools;
- async-версія агента: `async_agent.py`.

