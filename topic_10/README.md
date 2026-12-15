# Тема 10. Мультиагентні системи, MCP та посилення захисту

Виправлені матеріали практичної роботи № 2 курсу Autonomous Agent Design. Мультиагентна система (Multi-Agent System, **MAS**) служби підтримки демонструє розподіл ролей і переходи між агентами. Протокол контексту моделей (Model Context Protocol, **MCP**) підключає до системи інструменти та довідковий ресурс. Ризикова операція у вправі моделюється на фікстурах і проходить погодження людиною (Human-in-the-Loop, **HITL**). [Виправлення та результати перевірок](CHANGES.md).

## Зміст і відповідність платформі

| Секція платформи | URL | Локальний Markdown | Статус опрацювання |
| --- | --- | --- | --- |
| Вступ | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/training?blockId=53752396) | [00_intro_goit.md](00_intro_goit.md) | Опрацьовано |
| Теоретичні відомості | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/training?blockId=53752402) | [01_theory_goit.md](01_theory_goit.md) | Опрацьовано, зокрема розмежування Microsoft AutoGen, AG2 Classic і AG2 1.x |
| Хід роботи | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/training?blockId=53752408) | [02_work_goit.md](02_work_goit.md) | Опрацьовано всі 12 послідовних блоків |
| Підсумки | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/training?blockId=53752413) | [03_summary_goit.md](03_summary_goit.md) | Опрацьовано |
| Варіанти завдань для самостійної практики | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/training?blockId=53752939) | [04_practice_variants_goit.md](04_practice_variants_goit.md) | Опрацьовано шість варіантів і 12 підказок із кодом |
| Домашнє завдання | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224869/homework) | [05_homework_goit.md](05_homework_goit.md) | Опрацьовано вимоги, формат здачі й таблицю критеріїв |

## Запуск локальних прикладів

Запускайте команди з каталогу `topic_10`. Приклади підготовлено для Python 3.13, частину локальних перевірок виконано з Python 3.14. Інструменти, що працюють через `stdio`, запускають сервер як підпроцес тим самим Python. Кошти, оцінки, кадрові пропозиції й інфраструктурні дії у вправах не змінюють стан реальних систем.

### MCP, LangGraph і тести без моделі

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install mcp==1.26.0 langgraph==1.0.10 langchain-core==1.9.4 langchain-mcp-adapters==0.2.1 pytest==8.4.2
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false

python code/check_mcp_stdio.py
python -m pytest -v code/test_mcp_server.py code/test_guardrails.py
python code/mas_langgraph.py
python code/langchain_mcp_agent.py --discover-only
python code/guardrails.py
python code/tool_guardrail_extension.py
python code/hitl_langgraph.py --order-id ORD-001 --reason 'Дефект товару'
python code/tracing_setup.py
```

Бібліотека `langchain-mcp-adapters` архівована й активно не підтримується; зафіксована версія `0.2.1` працює для цього прикладу, але для нових проєктів перевірте актуальну рекомендацію [LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp).

Залиште `SUPPORT_USE_GEMINI` незаданою або встановіть `0` для локального режиму LangGraph. Для погодження введіть «так» або «ні». Щоб оглянути сервер вручну в MCP Inspector, потрібен Node.js із `npx`. У серверному процесі ввід і вивід служать транспорту MCP.

```sh
npx @modelcontextprotocol/inspector python code/mcp_server.py
```

Зразок для самостійної практики можна запустити з тими самими залежностями через Inspector. Політика кожного варіанта запускається як самоперевірка Python, а її підключення до оркестратора є частиною роботи.

```sh
npx @modelcontextprotocol/inspector python code/variants/01_ecommerce_server.py
python code/variants/01_ecommerce_policy.py
```

### Приклади з Gemini

У середовищі MCP і LangGraph додайте залежності для Gemini. Установіть `GOOGLE_API_KEY` із власного сховища секретів і `GEMINI_MODEL` з ідентифікатором моделі Gemini, доступної вашому проєкту. Перед запуском звірте підтримку виклику інструментів у каталозі моделі. Ці команди роблять зовнішні модельні виклики. [Каталог Gemini](https://ai.google.dev/gemini-api/docs/models).

```sh
python -m pip install langchain==1.2.10 langchain-google-genai==4.2.1
SUPPORT_USE_GEMINI=1 python code/mas_langgraph.py
python code/langchain_mcp_agent.py
```

CrewAI використовує власну залежність Gemini. Створіть окреме середовище. Скрипт сам додає префікс `gemini/` до `GEMINI_MODEL`.

```sh
python3.13 -m venv .venv-crew
source .venv-crew/bin/activate
python -m pip install 'crewai[google-genai]==1.15.0'
python code/mas_crewai.py
```

Для Google ADK створіть окреме середовище. Встановіть `GOOGLE_GENAI_USE_VERTEXAI=false` для наведеного запуску через Gemini Developer API з `GOOGLE_API_KEY`. Discovery працює локально без ключа.

```sh
python3.13 -m venv .venv-adk
source .venv-adk/bin/activate
python -m pip install 'google-adk[mcp]==2.14.0' mcp==1.26.0
python code/adk_agent.py --discover-only
GOOGLE_GENAI_USE_VERTEXAI=false python code/adk_agent.py
```

### Трасування

Для хмарного експорту використовуйте один із режимів нижче. У прикладі передаються лише логічні підсумки двох перевірок. Додаючи трасування до реальної оркестрації, перевірте правила приховування даних і встановіть потрібний проєкт до запуску. [LangSmith Privacy](https://docs.langchain.com/langsmith/mask-inputs-outputs), [Langfuse Instrumentation](https://langfuse.com/docs/observability/sdk/instrumentation).

| Режим | Потрібні змінні |
| --- | --- |
| LangSmith | `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, `LANGSMITH_PROJECT` |
| Langfuse | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` для вашого примірника |

```sh
python -m pip install langsmith==0.16.12 langfuse==3.15.0
LANGSMITH_TRACING=true python code/tracing_setup.py --backend langsmith
python code/tracing_setup.py --backend langfuse
```

## Порівняння базових реалізацій

У таблиці підраховано фізичні рядки файлів зі сценарієм, включно з порожніми рядками й документаційними рядками, і без спільних модулів. Для власного кейсу заповніть [шаблон звіту](code/report_template.md).

| Критерій | LangGraph | CrewAI |
| --- | --- | --- |
| Рядки коду | 102 | 57 |
| Хто обирає виконавця | Явне умовне ребро за результатом класифікації | Ієрархічний менеджер делегує спеціалісту |
| Як перевіряти стан і завершення | Поля стану та ребро `END` | `CrewOutput`, події делегування, ліміт ітерацій |
| Інтеграція MCP | Приклад клієнта на `MultiServerMCPClient` (бібліотека архівована) | Теорія описує поле `mcps` |
| Людське погодження | Окремий граф `interrupt` з контрольним станом | Точка погодження залежить від конкретного завдання та процесу |
| Час розробки, токени і вартість | Порівняльний замір не проводився | Порівняльний замір не проводився |
