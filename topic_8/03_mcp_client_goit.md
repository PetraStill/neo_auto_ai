# Клієнт MCP: підключення до серверів

> **MCP Client** — це компонент, що підключається до MCP Server, отримує список доступних tools/resources/prompts та дозволяє їх використовувати. Python SDK надає як низькорівневий ClientSession, так і зручні обгортки для інтеграції з різними фреймворками.  

## Типовий порядок використання MCP Client

- Створити transport (stdio або HTTP);
- Відкрити ClientSession;
- Виконати initialize (capability negotiation);
- Отримати список tools/resources через list_tools()/list_resources();
- Викликати tools через call_tool() або прочитати resources через read_resource();
- Закрити з’єднання.

У SDK 1.26.0 транспорт і `ClientSession` мають асинхронні менеджери контексту. Запити виконують у межах відкритих контекстів. Довгоживучий сервіс може пов’язати їх зі своїм життєвим циклом або відкривати окрему сесію для операції, якщо це підтримує інтеграція.

Введення й виведення (I/O) виконуються асинхронно, щоб очікування мережі або дочірнього процесу не блокувало цикл подій. `asyncio.run()` підходить для точки входу окремого скрипта. В асинхронному вебзастосунку потрібен `await` у його циклі. Для синхронного застосунку можна винести весь життєвий цикл MCP в окремий виконавець, що володіє власним циклом. [Документація asyncio](https://docs.python.org/3/library/asyncio-runner.html)

## MCP Client на Python: базове використання


**Самодостатній клієнт у парі з 02_02_demo_server.py · MCP Python SDK 1.26.0** · [03_01_stdio_client.py](code/03_01_stdio_client.py)

```python
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent, TextResourceContents

async def main() -> None:
    script = Path(__file__).with_name("02_02_demo_server.py")
    params = StdioServerParameters(command=sys.executable, args=[str(script)])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("Інструменти:", [t.name for t in (await session.list_tools()).tools])
            print("Ресурси:", [str(r.uri) for r in (await session.list_resources()).resources])
            templates = await session.list_resource_templates()
            print("Шаблони ресурсів:", [r.uriTemplate for r in templates.resourceTemplates])
            result = await session.call_tool("add", {"a": 2, "b": 3})
            if result.isError:
                raise RuntimeError(f"add повернув помилку: {result.content}")
            for block in result.content:
                if isinstance(block, TextContent):
                    print("add(2, 3) =", block.text)
            resource = await session.read_resource("config://app/settings")
            for block in resource.contents:
                if isinstance(block, TextResourceContents):
                    print(block.text)
            print("Промпти:", [p.name for p in (await session.list_prompts()).prompts])

if __name__ == "__main__":
    asyncio.run(main())
```

## Інтеграція MCP з фреймворками

## Інтеграція MCP з Google ADK (McpToolset)

Google ADK має вбудовану підтримку MCP через клас McpToolset. Він автоматично підключається до MCP Server, отримує список tools та конвертує їх у ADK-інструменти, які агент може використовувати напряму.

Інтеграція ADK з MCP ілюструє важливий архітектурний патерн — adapter pattern. McpToolset виступає адаптером між двома інтерфейсами: MCP-інструменту зі схемою JSON Schema й інструментального інтерфейсу ADK. Розробнику не потрібно знати деталі цього перетворення — McpToolset робить це автоматично. Це приклад того, як стандартизація протоколу (MCP) дозволяє фреймворкам (ADK) будувати надійні інтеграції без tight coupling.


**Самодостатня програма · Google ADK 2.14.0 · Gemini та локальний сервер** · [03_02_adk_mcp.py](code/03_02_adk_mcp.py)

```python
import asyncio
import os
import sys
from pathlib import Path

from google.adk import Agent, Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.genai import types
from mcp import StdioServerParameters

async def main() -> None:
    script = Path(__file__).with_name("02_02_demo_server.py")
    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(command=sys.executable, args=[str(script)])
        ),
        tool_filter=["add", "get_current_time"],
    )
    try:
        agent = Agent(
            name="mcp_assistant",
            model=os.environ["GOOGLE_MODEL"],
            instruction="Користуйся інструментами для арифметики й часу. Відповідай українською.",
            tools=[toolset],
        )
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="mcp_demo", user_id="u1")
        msg = types.Content(role="user", parts=[types.Part(text="Порахуй 2 + 3.")])
        async with Runner(agent=agent, app_name="mcp_demo", session_service=sessions) as runner:
            async for event in runner.run_async(
                user_id="u1", session_id=session.id, new_message=msg
            ):
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text:
                            print(part.text)
    finally:
        await toolset.close()

if __name__ == "__main__":
    asyncio.run(main())
```

У ADK 2.14.0 використовуйте `McpToolset` і `StdioConnectionParams(server_params=...)`. Адаптер можна передати в `tools=[toolset]`. `await toolset.get_tools()` також дозволяє отримати перелік обгорток. При потоковому запуску використовуйте `async for` з `Runner.run_async()`. У прикладі замість стороннього файлового сервера використано локальний демонстраційний сервер. Для файлового сценарію замініть команду на `npx` з аргументами з розділу 02 й залиште дозволені інструменти, потрібні задачі. [Документація ADK з MCP](https://google.github.io/adk-docs/tools-custom/mcp-tools/)

> **Важливо:** закривайте набір інструментів за завершення й при помилках. Для цього приклад має `finally` з `await toolset.close()` для коректного закриття з’єднання. Без цього дочірній процес (для stdio) або HTTP-з’єднання залишиться відкритим.  

> 🔎 **Навчальний сценарій. ADK-агент з системою управління документами**  
> Назви організацій і кількісні результати наведено як ілюстрацію з матеріалу курсу. Першоджерело цих вимірювань не вказане.  
> Юридична фірма "LegalTech Partners" впровадила ШІ-агента на базі Google ADK для автоматизації роботи з документами. Фірма використовує корпоративну систему управління документами (DMS) NetDocuments, яка не має нативної інтеграції з ШІ-агентами. Команда розробників створила власний MCP-сервер "mcp-server-netdocuments", що надає tools для пошуку документів за metadata (клієнт, тип справи, дата), читання вмісту документів, та створення нових документів з шаблонів. ADK-агент підключається до цього сервера через McpToolset.  
> Архітектура виявилась особливо елегантною завдяки тому, що MCP-сервер інкапсулює всю складність NetDocuments API (OAuth 2.1 автентифікація, pagination, folder hierarchy) за простим tool interface. Юристи взаємодіють з агентом природною мовою: "Знайди всі контракти з клієнтом Acme Corp за останній рік" — і ADK-агент через MCP автоматично формує правильні API-запити до NetDocuments, обробляє результати та надає юристу структуровану відповідь.  
> Результати за перші 3 місяці: час на пошук документів скоротився з 15 хвилин до 30 секунд, кількість помилок при заповненні шаблонів зменшилась на 85%, і юристи звільнили в середньому 2 години на день для змістовної роботи. Ключовий фактор успіху — якість tool descriptions у MCP-сервері: вони були написані юристами (не програмістами), що забезпечило точне розуміння агентом юридичної термінології та контексту пошуку.  

## Інтеграція MCP з LangChain/LangGraph

Для відтворення інсталяції зафіксовано пару `langgraph==1.0.10` і `langgraph-prebuilt==1.0.8`. У перевіреній комбінації спроба встановити `langgraph-prebuilt==1.0.13` спричинила помилку імпорту `langgraph.runtime.ExecutionInfo`. Точні команди наведено в [README.md](README.md). [Версія LangGraph 1.0.10](https://pypi.org/project/langgraph/1.0.10/) · [Версія prebuilt 1.0.8](https://pypi.org/project/langgraph-prebuilt/1.0.8/)

Для LangChain/LangGraph існує пакет langchain-mcp-adapters, що конвертує MCP tools у LangChain BaseTool. Це дозволяє використовувати MCP-сервери з будь-яким LangChain-сумісним агентом.


**Самодостатня програма · LangChain 1.2.10 · Gemini та локальний сервер** · [03_03_langchain_mcp.py](code/03_03_langchain_mcp.py)

```python
import asyncio
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI

async def main():
    # ── Підключення до MCP Server ────────────────────────────────
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name('02_02_demo_server.py'))],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # ── Конвертувати MCP tools у LangChain tools ─────────
            lc_tools = await load_mcp_tools(session)
            print(f'LangChain tools: {[t.name for t in lc_tools]}')

            # ── Створити LangGraph агента з MCP tools ────────────
            llm = ChatGoogleGenerativeAI(model=os.environ['GOOGLE_MODEL'])
            agent = create_agent(llm, tools=lc_tools, name='mcp_agent')

            # ── Запуск ───────────────────────────────────────────
            result = await agent.ainvoke({
                'messages': [{'role': 'user', 'content': 'Обчисли 2 + 3 за допомогою add.'}],
            })
            print(result['messages'][-1].content)

if __name__ == "__main__":
    asyncio.run(main())
```

## Інтеграція MCP з CrewAI

CrewAI має вбудовану підтримку MCP через параметр mcps у Agent. Це найпростіший спосіб інтеграції — достатньо вказати конфігурацію сервера при створенні агента.

CrewAI 1.15.0 підтримує кілька типів MCP-підключень, зокрема MCPServerStdio для локальних серверів (через stdin/stdout) та MCPServerHTTP для віддалених серверів (через HTTP). Під час виконання завдання CrewAI збирає інструменти з налаштованих серверів. Параметр `tool_filter` дозволяє обмежити перелік окремого сервера. Це відбувається прозоро — розробнику не потрібно вручну управляти з’єднаннями.

Важлива перевага CrewAI: MCP tools автоматично об’єднуються з "рідними" tools агента (визначеними через @tool або BaseTool). Агент може одночасно використовувати і MCP tools, і локальні інструменти. Для передбачуваного вибору використовуйте однозначні імена.

Підхід CrewAI до MCP-інтеграції відрізняється від ADK та LangGraph своєю декларативністю. Замість явного управління з’єднаннями (async with, context managers, explicit close), CrewAI використовує декларативну конфігурацію: розробник описує, які сервери потрібні, а фреймворк автоматично управляє lifecycle. Декларативний режим спрощує код. Вимоги до повторів і відмов окремого сервера перевіряйте у вибраному випуску. [Інтеграція MCP у CrewAI](https://docs.crewai.com/en/mcp/overview) Для простих сценаріїв це ідеально, для production з вимогами до fault tolerance — може потребувати додаткової обробки.


**Самодостатня програма · CrewAI 1.15.0 · Gemini та локальний сервер** · [03_04_crewai_mcp.py](code/03_04_crewai_mcp.py)

```python
import os
import sys
from pathlib import Path

from crewai import Agent, Crew, Task
from crewai.mcp.config import MCPServerStdio
from crewai.mcp.filters import create_static_tool_filter

def main() -> None:
    server = MCPServerStdio(
        command=sys.executable,
        args=[str(Path(__file__).with_name("02_02_demo_server.py"))],
        tool_filter=create_static_tool_filter(allowed_tool_names=["add"]),
    )
    analyst = Agent(
        role="Асистент з арифметики",
        goal="Обчислити суму за допомогою MCP",
        backstory="Перевіряє результат за допомогою інструмента add.",
        mcps=[server],
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        max_iter=4,
    )
    task = Task(
        description="Обчисли 2 + 3 за допомогою інструмента add.",
        expected_output="Значення суми та назва використаного інструмента.",
        agent=analyst,
    )
    print(Crew(agents=[analyst], tasks=[task]).kickoff())

if __name__ == "__main__":
    main()
```

> 🔎 **Навчальний сценарій. Автоматизація code review з CrewAI та GitHub MCP**  
> Назви організацій і кількісні результати наведено як ілюстрацію з матеріалу курсу. Першоджерело цих вимірювань не вказане.  
> Команда розробників у компанії "DevFlow Inc." (12 backend-розробників, 3 frontend-розробники) стикнулась з проблемою: code review був bottleneck у їхньому development процесі. Кожен PR чекав в середньому 6 годин на review, а quality review (перевірка архітектури, security, performance) часто пропускались через навантаження. Команда впровадила CrewAI-систему з трьома агентами: SecurityReviewer (перевіряє безпеку), ArchitectureReviewer (перевіряє архітектурну відповідність), та StyleReviewer (перевіряє code style та best practices). Всі три агенти підключені до GitHub MCP Server через параметр mcps.  
> Workflow працює так: GitHub webhook тригерить CrewAI crew при створенні нового PR. SecurityReviewer через GitHub MCP Server отримує diff PR (pull_request_read з операцією get_diff), перевіряє зміни на типові вразливості (SQL injection, XSS, hardcoded secrets) і формує пропозиції коментарів. Публікація через `add_issue_comment` потребує окремого схваленого процесу з дозволом запису. ArchitectureReviewer перевіряє, чи зміни відповідають domain boundaries та не порушують dependency rules. StyleReviewer перевіряє formatting, naming conventions та документацію.  
> Результати за 3 місяці використання: час очікування code review скоротився з 6 годин до 15 хвилин (AI-review), кількість виявлених security-проблем зросла на 340% (AI знаходить те, що людина пропускає через втому), а людські reviewers зосередились на high-level архітектурних рішеннях замість рутинних перевірок. Важливий нюанс: AI-review не замінює людський, а доповнює його. Фінальний approve завжди робить людина, але AI-review значно зменшує кількість ітерацій.  

## Microsoft AutoGen і AG2

Microsoft AutoGen 0.7.5 використовує пакети `autogen-agentchat`, `autogen-core` та `autogen-ext`. Сучасний AgentChat має асинхронний API. Його MCP-адаптер `McpWorkbench` постачається в `autogen-ext[mcp]`. За потреби робочий набір можна передати в `AssistantAgent(workbench=workbench, ...)` і дочекатися завершення `await agent.run(task=...)` всередині `async with`. Модельний клієнт закривають у `finally` після виконання агента.

AG2 історично продовжує лінію AutoGen 0.2. AG2 Classic 0.14.1 використовує дистрибутив `ag2` і `autogen.mcp.create_toolkit`. Новіша документація AG2 використовує імпорти `ag2.*`. [Версійна документація AG2 Classic](https://classic.docs.ag2.ai/0.14.1/docs/user-guide/advanced-concepts/tools/mcp/client/) · [Документація AG2](https://docs.ag2.ai/docs/user-guide/tools/mcp_servers/) Однакова назва класу `AssistantAgent` у цих проєктах означає різні інтерфейси. MCP-інтеграцію AG2 конфігурують за документацією його випуску. Наступний приклад перевіряє робочий набір **Microsoft AutoGen 0.7.5** без моделі.


**Самодостатня локальна перевірка · Microsoft AutoGen 0.7.5 · ключ моделі не потрібен** · [03_06_autogen_mcp.py](code/03_06_autogen_mcp.py)

```python
import asyncio
import sys
from pathlib import Path

from autogen_ext.tools.mcp import McpWorkbench, StdioServerParams

async def main() -> None:
    server = Path(__file__).with_name("02_02_demo_server.py")
    params = StdioServerParams(command=sys.executable, args=[str(server)])
    async with McpWorkbench(params) as workbench:
        tools = await workbench.list_tools()
        print([tool["name"] for tool in tools])
        result = await workbench.call_tool("add", {"a": 2, "b": 3})
        if result.is_error:
            raise RuntimeError(f"Помилка MCP: {result}")
        print(result)

if __name__ == "__main__":
    asyncio.run(main())
```


[Microsoft AutoGen, міграція з 0.2](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/migration-guide.html) · [Microsoft AutoGen MCP API](https://microsoft.github.io/autogen/stable/reference/python/autogen_ext.tools.mcp.html) · [Офіційний репозиторій AG2](https://github.com/ag2ai/ag2)

## Інтеграція MCP з Claude Desktop

Claude Desktop — це перший MCP Host, розроблений Anthropic. Для підключення MCP-серверів достатньо додати їх до конфігураційного файлу. Це zero-code інтеграція: не потрібно писати жодного рядка Python — лише JSON-конфігурацію.

Claude Desktop підтримує два практичні класи MCP-підключень. Перший — локальні MCP-сервери, які конфігуруються через `claude_desktop_config.json` і зазвичай працюють як локальні процеси через stdio. Другий — remote MCP custom connectors, які додаються через інтерфейс Connectors у самому Claude Desktop і підключаються до віддалених MCP-серверів через мережу.

Після запуску Claude Desktop перевірте підключення та доступні інструменти в інтерфейсі програми. Елементи керування залежать від випуску клієнта. Локальні та віддалені підключення мають окремі потоки налаштування. [Налаштування локальних MCP-серверів](https://modelcontextprotocol.io/docs/develop/connect-local-servers)


**Фрагмент конфігурації · три локальні підключення** · [03_05_claude_desktop_config.json](code/03_05_claude_desktop_config.json)

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": [
        "-y",
        "@modelcontextprotocol/server-filesystem@2.3.0",
        "/Users/me/projects"
      ]
    },
    "github": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e",
        "GITHUB_PERSONAL_ACCESS_TOKEN",
        "-e",
        "GITHUB_READ_ONLY=1",
        "ghcr.io/github/github-mcp-server"
      ],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "REPLACE_USING_YOUR_LOCAL_SECRET_STORE"
      }
    },
    "postgres": {
      "command": "npx",
      "args": [
        "-y",
        "@bytebase/dbhub@2.2.0",
        "--transport",
        "stdio"
      ],
      "env": {
        "DSN": "postgresql://readonly:REPLACE_LOCALLY@localhost:5432/mydb"
      }
    }
  }
}
```


Типові шляхи локальної конфігурації: macOS — `~/Library/Application Support/Claude/claude_desktop_config.json`, Windows — `%APPDATA%/Claude/claude_desktop_config.json`. Для інших платформ використовуйте шлях, який пропонує встановлений клієнт.
> ⚠️ **Примітка.** Наведений JSON-конфіг стосується локальних MCP-серверів. Remote MCP connectors у Claude Desktop додаються окремо через `Customize` → `Connectors` і не підключаються через `claude_desktop_config.json`. Це окремий механізм, який використовують для віддалених MCP-серверів і власних конекторів.  

Після зміни конфігурації потрібно перезапустити Claude Desktop. Практичні поради для Claude Desktop + MCP:

- Починайте з одного сервера (наприклад, filesystem) і перевірте, що він працює;
- Додавайте сервери по одному, перевіряючи після кожного;
- Якщо Claude Desktop не бачить tools — перевірте command та args у конфігурації;
- Для дебагу додайте "--verbose" у args сервера (якщо підтримується).

Поле `env` передає процесу сервера явно задані значення. Приклади містять заповнювачі. Використовуйте локальне сховище секретів або окремий скрипт запуску, який підставляє потрібні значення. Програма, запущена з графічного інтерфейсу, може мати інше середовище, ніж термінал.

**Claude Desktop** — дуже зручний варіант для швидкого тестування MCP-серверів: локальні сервери можна підключити без коду через JSON-конфіг, а remote MCP connectors — через вбудований UI. **Google ADK та CrewAI** зручніші для програмного використання, коли MCP потрібно інтегрувати безпосередньо в код агента. **LangChain/LangGraph** дає найбільший контроль, але потребує більше ручного керування асинхронними сесіями та адаптерами.

## Decision matrix: який фреймворк для MCP-інтеграції обрати

| Сценарій | Рекомендований фреймворк | Обґрунтування |
|----|----|----|
| Швидкий прототип, 1 MCP-сервер | Claude Desktop (zero-code) | Мінімальний час setup, тільки JSON config |
| ШІ-агент з кількома MCP-серверами | Google ADK (McpToolset) | Мінімальний boilerplate, нативна підтримка multi-server |
| Мультиагентна система з MCP | CrewAI (mcps параметр) | Найпростіша інтеграція, автоматичне з’єднання |
| Складний pipeline з state management | LangGraph + langchain-mcp-adapters | Повний контроль над state та routing |
| Enterprise з A2A + MCP | Google ADK або CrewAI | Обидва підтримують і MCP, і A2A нативно |
| Cross-language (Python + TypeScript) | MCP Protocol напряму | Використання official SDK для кожної мови |

**Загальна рекомендація:** починайте з найпростішого варіанту (Claude Desktop для тестування, CrewAI або ADK для прототипу) і переходьте до більш складних фреймворків (LangGraph) тільки якщо потрібен повний контроль над поведінкою агента. MCP-сервер, написаний один раз, можна повторно використовувати в різних фреймворках без переписування його логіки — це головна перевага стандартизованого протоколу. Для цього потрібні сумісні версії протоколу, підтримуваний транспорт (stdio або Streamable HTTP), відповідні можливості клієнта й налаштований доступ (автентифікація, дозволи, мережеві правила); конфігурацію підключення на боці клієнта все одно доведеться адаптувати.

## Вибір MCP-сервера: критерії оцінки

Під час вибору MCP-сервера оцінюйте походження, підтримку, доступи й поведінку за помилок.

| Критерій | Що перевіряти | Red flags |
|----|----|----|
| Видавець | Офіційний (Anthropic, Google) vs community | Невідомий видавець без history, анонімні автори |
| Популярність | GitHub stars, npm/PyPI downloads, issues | Нуль downloads, відсутність issues (abandoned) |
| Безпека | Код відкритий, аудит, обмеження доступу | Закритий код, запити admin-привілеїв, надлишкові env vars |
| Оновлення | Дата останнього коміту, changelog | Більше 6 місяців без оновлень, deprecated залежності |
| Документація | README, приклади, список tools | Відсутня документація, незрозумілі tool descriptions |
| Сумісність | Версія MCP Protocol, Python version | Застаріла версія protocol, несумісні залежності |

**Золоте правило:** якщо ви не можете переглянути вихідний код MCP-сервера — не підключайте його до агента з доступом до чутливих даних. Завжди аудитуйте новий сервер перед розгортанням у робочому середовищі.

Додаткові рекомендації для enterprise: виконуйте security audit вихідного коду перед deployment, перевіряйте наявність тестів та CI/CD у репозиторії сервера, зверніть увагу на обробку помилок (чи сервер gracefully обробляє невалідні inputs, чи просто крашиться), перевірте підтримку журналювання (чи можна відстежити tool calls для аудиту) і обов’язково протестуйте під навантаженням, якщо плануєте використовувати в production.

## Рекомендований робочий процес для розробки з MCP

- Тестувати MCP-сервер через MCP Inspector (CLI);
- Перевірити інтеграцію через Claude Desktop (найпростіше);
- Підключити до агента через McpToolset (ADK) або mcps (CrewAI) для програмного використання;
- Додати monitoring та error handling для production.
