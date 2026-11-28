# ReAct-агент для планування подорожей

## 1. Опис проєкту
У проєкті реалізовано ReAct-агента у LangGraph для домену подорожей. Агент використовує цикл `agent -> tools -> agent`, підтримує структурований фінальний формат відповіді та захисні механізми від зациклення й зависання. Інструменти реалізовані через Pydantic v2-схеми для валідації вхідних параметрів. Рішення працює з двома провайдерами (`gemini` або `openai`) через `.env`, а також у локальному fallback-режимі scripted LLM без API.

## 2. Доменна задача
- **Домен:** подорожі
- **Що вирішує агент:** відповідає на запити про погоду, бюджет поїздки, конвертацію валют і підбір визначних місць.
- **Важливо:** погода, курси валют і бюджети беруться з mock-словників у проєкті (демонстраційні дані, не live API).
- **Інструменти (tools):**
 - `get_weather` — короткий прогноз погоди для міста
 - `search_attractions` — підбір місць за категорією (museum, nature, food, history)
 - `convert_currency` — конвертація сум між підтримуваними валютами
 - `estimate_trip_budget` — оцінка бюджету подорожі за тривалістю, кількістю людей і рівнем комфорту

## 3. Архітектура
- LLM-провайдер: Google Gemini або OpenAI (вибір через `LLM_PROVIDER` у `.env`)
- Граф: `agent + safe tools + conditional router + guard + formatter`
- Захисні механізми: `max_steps=10`, `timeout=90s`, `LoopDetector(max_repeats=3)`
- Structured output: модель `TravelAnswer(answer, confidence, sources, stop_reason)`

```mermaid
flowchart LR
    startNode([START]) --> agent
    agent -->|"є tool_calls і ліміти не перевищено"| tools
    agent -->|"немає tool_calls"| formatter
    agent -->|"max_steps / timeout / loop"| guard
    tools --> agent
    guard --> formatter
    formatter --> endNode([END])
```

## 4. Інструкція запуску
1. Перейти в директорію:
   `cd hw1_react_agent`
2. Створити й активувати віртуальне оточення:
   `python3 -m venv .venv && source .venv/bin/activate`
3. Встановити залежності:
   `pip install -r requirements.txt`
4. Налаштувати API-ключ (для реального запуску Gemini):
   - скопіювати `.env.example` у `.env`
   - для Gemini:
     - `LLM_PROVIDER=gemini`
     - `LLM_MODEL=gemini-3.8-flash`
     - `GOOGLE_API_KEY=...`
   - для OpenAI:
     - `LLM_PROVIDER=openai`
     - `LLM_MODEL=gpt-5.2`
     - `OPENAI_API_KEY=...`
5. Запустити тести:
   `pytest`
6. Запустити демонстрацію захистів:
   `python demo_safety.py`
7. Запустити тест-кейси:
   `python test_runner.py`
8. Примусовий локальний режим без API (коли квота Gemini вичерпана):
   `FORCE_FALLBACK=1 python test_runner.py`
9. Запустити тільки один кейс:
   `python test_runner.py --test-id TC-001 --max-retries 0`
10. Об'єднати кілька одно-кейсових JSON у фінальний файл:
   `python merge_results.py --inputs runs/tc001.json runs/tc002.json runs/tc003.json runs/tc004.json runs/tc005.json --output test_results.json`

## 5. Результати тестування
Фінальний `test_results.json` зібрано з п'яти окремих реальних прогонів OpenAI (`runs/tc001.json`...`runs/tc005.json`) через `merge_results.py`, після чого переоцінено локально без API (`test_runner.py --reevaluate-file test_results.json`).

У зведеному файлі перевірка `merge_results.py` показує:
- `missing_cases=[]`
- `duplicate_test_ids=[]`
- `provider_model_variants=[openai/gpt-5.2]`
- `provider_model_inconsistent=false`

| Test ID | Складність | Кроків | Tool calls | Extra tool calls | Статус | Task success |
|---------|------------|--------|------------|------------------|--------|--------------|
| TC-001 | simple | 2 | get_weather × 1 | 0 | success | true |
| TC-002 | medium | 2 | get_weather × 2 | 0 | success | true |
| TC-003 | medium | 2 | convert_currency × 1, search_attractions × 1 | 0 | success | true |
| TC-004 | complex | 3 | required: get_weather + estimate_trip_budget + convert_currency | 5 | success | true |
| TC-005 | edge | 2 | get_weather × 1 | 0 | success | true |

## 6. Аналіз результатів
**Чи правильно агент обирав tools?**  
Оцінювання переведено на правило «обов'язкові виклики з правильними аргументами». Додаткові виклики не валять кейс автоматично і виносяться в `extra_tool_calls` як сигнал ефективності. Саме тому TC-004 проходить із `extra_tool_calls=5`.

**Де агент помилявся і чому?**  
TC-004 генерує зайві дослідницькі виклики (`search_attractions` і додатковий `convert_currency` на 1 EUR). Це не помилка коректності, але це зайві кроки.

**Кроки: simple vs complex.**  
У фінальному наборі: simple/medium задачі здебільшого 2 кроки, складний TC-004 — 3 кроки та більше tool calls.

**Чи досягав агент max_steps або timeout?**  
У `test_runner.py` — ні. Окремо в `demo_safety.py` зафіксовано три сценарії:
- досягнення `max_steps`;
- спрацювання `timeout`;
- спрацювання детекції зациклення.

Додатково виправлено behavior timeout: дедлайн застосовується до самого виклику LLM, а не лише між кроками.

**Залежність часу виконання від складності.**  
За фінальним `test_results.json` кейси TC-001..TC-003 тривають приблизно 6.7-9.8 с, а TC-004 — близько 26.5 с через додаткові інструментальні кроки.

**Випадки, коли агент не використав tool, хоч мав би.**  
Для TC-005 дозволено коректне валідаційне пояснення і без tool call. Для TC-003/TC-004 перевіряються фактичні числові значення конвертації (22 727.27 UAH та 32 727.27 UAH), щоб уникнути хибних успіхів.

## 7. Висновки та обмеження
- Що працює добре: Pydantic-валідація, safe tool execution, обмеження циклу, JSON-логування траєкторії.
- Що можна покращити: розширити доменні дані, додати реальні API погоди/курсів, покращити якість фінальної відповіді у formatter.
- Відомі обмеження: поточні дані mock; free-tier Gemini має жорстку добову квоту (20 запитів/день). Для стабільного локального прогону доступний `FORCE_FALLBACK=1`.

## 8. Структура файлів
- `tools.py` — Pydantic-схеми та tools
- `agent.py` — LangGraph граф
- `safety.py` — `max_steps`, `timeout`, `LoopDetector`
- `logger.py` — `TrajectoryLogger`
- `test_runner.py` — тест-кейси + переоцінювання (`--reevaluate-file`)
- `merge_results.py` — валідація й об'єднання кількох `test_results*.json`
- `merge_trajectories.py` — збір фінального `trajectory.json` із збережених логів
- `demo_safety.py` — демонстрація захисних механізмів
- `tests/test_tools.py` — unit-тести tools
- `tests/test_safety.py` — unit-тести захисних механізмів
- `trajectory.json` — фінальна траєкторія (генерується)
- `test_results.json` — фінальні результати тестів (генерується)
- `demo_safety_results.json` — результати демонстрації захистів (генерується)

Примітка про траєкторії: у фінальному `trajectory.json` детальний покроковий лог є лише для TC-005, а для TC-001..TC-004 збережені summary-записи `summary_from_test_results` (без повного набору проміжних кроків).

## 9. Перед здачею
- Видалити з архіву `.venv`, `__pycache__`, `.pytest_cache` і службові папки на кшталт `__MACOSX`.
- Не включати `.env` з ключами.
- Після використання надісланого ключа OpenAI відкликати його в кабінеті провайдера і створити новий.
- Назвати архів за вимогою курсу: `HW1_Прізвище.zip`.
