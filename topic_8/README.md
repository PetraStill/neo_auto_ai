# Тема 8. MCP та A2A: протоколи інтеграції агентів

Повна виправлена версія 11 письмових секцій GoIT про Model Context Protocol (MCP) та Agent-to-Agent Protocol (A2A). Презентація і субтитри доступні у відповідних розділах.

## Відповідність платформі

| Секція платформи | URL | Локальний Markdown-файл | Статус опрацювання |
| --- | --- | --- | --- |
| Вступ | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53775761) | [00_intro_goit.md](00_intro_goit.md) | Опрацьовано повний текст |
| Model Context Protocol (MCP): архітектура та концепції | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53775792) | [01_mcp_architecture_goit.md](01_mcp_architecture_goit.md) | Опрацьовано повний текст |
| Створення MCP Server з FastMCP | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850313) | [02_fastmcp_server_goit.md](02_fastmcp_server_goit.md) | Опрацьовано повний текст |
| MCP Client: підключення до серверів | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850316) | [03_mcp_client_goit.md](03_mcp_client_goit.md) | Опрацьовано повний текст |
| Просунуті патерни MCP | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850321) | [04_mcp_patterns_goit.md](04_mcp_patterns_goit.md) | Опрацьовано повний текст |
| Agent-to-Agent Protocol (A2A) | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850326) | [05_a2a_protocol_goit.md](05_a2a_protocol_goit.md) | Опрацьовано повний текст |
| MCP та A2A разом: комплексна інтеграція | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850334) | [06_mcp_a2a_integration_goit.md](06_mcp_a2a_integration_goit.md) | Опрацьовано повний текст |
| Безпека MCP та A2A: OWASP ASI03 та мітигації | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850337) | [07_owasp_asi03_goit.md](07_owasp_asi03_goit.md) | Опрацьовано повний текст |
| Тренди розвитку MCP та A2A у 2026 році | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850344) | [08_trends_2026_goit.md](08_trends_2026_goit.md) | Опрацьовано повний текст |
| Підсумки | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850345) | [09_summary_goit.md](09_summary_goit.md) | Опрацьовано повний текст |
| Глосарій | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/training?blockId=53850348) | [10_glossary_goit.md](10_glossary_goit.md) | Опрацьовано повний текст |
| Матеріали | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/extras) | [11_materials_goit.md](11_materials_goit.md) | Опрацьовано, збережено презентацію та її додаткові ілюстрації |
| Уроки | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224867/lessons) | [12_lessons_goit.md](12_lessons_goit.md) | Перевірено два пункти, збережено субтитри YouTube |

## Версії та запуск

Команди запускайте з каталогу `topic_8`. Приклади FastMCP використовують MCP Python SDK 1.26.0 з життєвим циклом редакції 2025-11-25. Формат HTTP-прикладів A2A відповідає версії 1.0. Приклади CrewAI й Google ADK зафіксовано на SDK A2A 0.3.22 та протоколі A2A 0.3. Порівняння з новими редакціями є в [розділі про тренди](08_trends_2026_goit.md).

Створіть окреме середовище Python 3.13 для потрібної групи. Використовуйте залежності з відповідного рядка таблиці.

```bash
python3.13 -m venv .venv-mcp
source .venv-mcp/bin/activate
python -m pip install "mcp==1.26.0" "aiosqlite==0.22.1" tzdata
```

| Група | Прямі залежності й середовище |
| --- | --- |
| MCP-сервери та клієнт | `mcp==1.26.0`, для SQLite `aiosqlite==0.22.1`, для HTTP-прикладу `httpx` встановлюється як залежність MCP. `tzdata` дає базу часових поясів там, де вона відсутня в операційній системі. Секрети не потрібні. |
| Google ADK | `"google-adk[mcp,a2a]==2.14.0" "mcp==1.26.0" "a2a-sdk[http-server]==0.3.22" uvicorn`. Задайте `GOOGLE_MODEL` як назву доступної моделі Gemini, `GOOGLE_API_KEY` зі сховища секретів і `GOOGLE_GENAI_USE_VERTEXAI=FALSE` для Gemini Developer API. |
| LangChain | `"langchain==1.2.10" "langgraph==1.0.10" "langgraph-prebuilt==1.0.8" "langchain-mcp-adapters==0.2.1" "langchain-google-genai==4.2.1" "mcp==1.26.0"`. Задайте `GOOGLE_MODEL`, `GOOGLE_API_KEY` і `GOOGLE_GENAI_USE_VERTEXAI=FALSE`. |
| CrewAI | Python 3.13 і `"crewai[a2a,google-genai]==1.15.0" "mcp==1.26.0" "a2a-sdk==0.3.22"`. Задайте `GOOGLE_MODEL` без префікса `gemini/` та `GEMINI_API_KEY`. Для ізоляції локальних даних у тесті можна задати `CREWAI_STORAGE_DIR` як абсолютний шлях. |
| Microsoft AutoGen | `"autogen-agentchat==0.7.5" "autogen-ext[mcp]==0.7.5" "mcp==1.26.0"`. Приклад із `McpWorkbench` працює без модельного ключа. AG2 Classic використовує власний SDK. |
| Готові сервери | Для Filesystem і DBHub потрібні Node.js 24 та npm. Для GitHub — запущений Docker і `GITHUB_PERSONAL_ACCESS_TOKEN` з потрібними правами. Для DBHub — сервер PostgreSQL і `DBHUB_DSN` з роллю читання. Див. [конфігурації та команди](02_fastmcp_server_goit.md). |

### Локальні приклади без моделі

| Приклад | Команда |
| --- | --- |
| Клієнт stdio і базовий сервер | `python code/03_01_stdio_client.py`. Клієнт сам запускає [демонстраційний сервер](code/02_02_demo_server.py). |
| Прямі тести FastMCP | `python code/04_03_test_fastmcp.py` |
| Робочий набір Microsoft AutoGen | `python code/03_06_autogen_mcp.py` |
| Шаблони ресурсів | `npx -y @modelcontextprotocol/inspector python code/04_01_resource_templates.py` |
| Життєвий цикл сервера | `npx -y @modelcontextprotocol/inspector python code/04_02_lifespan.py` |
| Контекст і прогрес | `npx -y @modelcontextprotocol/inspector python code/04_04_context.py` |
| Асинхронний HTTP і SQLite | `npx -y @modelcontextprotocol/inspector python code/04_05_async_tools.py`. Дія `fetch_url` звертається до `example.com`. |
| Streamable HTTP | `python code/04_06_streamable_http.py`. У клієнті або Inspector вкажіть `http://127.0.0.1:8080/mcp`. |
| Журналювання | `npx -y @modelcontextprotocol/inspector python code/04_08_logging.py` |
| Демонстраційна база продажів | `npx -y @modelcontextprotocol/inspector python code/06_01_analytics_db.py` |

MCP Inspector потребує Node.js і npm. Сервери stdio можна запустити безпосередньо командою `python code/назва.py`, але для обміну вони очікують протокольний клієнт на stdin/stdout.

### Приклади з моделлю

| Приклад | Команда |
| --- | --- |
| MCP + Google ADK | `python code/03_02_adk_mcp.py` |
| MCP + LangChain | `python code/03_03_langchain_mcp.py` |
| MCP + CrewAI | `python code/03_04_crewai_mcp.py` |
| Сервер A2A + Google ADK | `python -m uvicorn --app-dir code 05_04_adk_a2a:a2a_app --host 127.0.0.1 --port 8001`. Картку можна прочитати без виклику моделі з `http://127.0.0.1:8001/.well-known/agent-card.json`. |

Звернення до модельного API можуть тарифікуватися провайдером. Фрагменти для кількох серверів, конфігурації Claude Desktop, HTTP-кадри та приклади захисту позначено в секціях. JSON-файли конфігурацій містять заповнювачі, а HTTP-кадри — умовні дані для читання та адаптації.
