# Створення MCP-сервера з FastMCP

FastMCP — це високорівневий Python API для створення MCP-серверів у складі офіційного MCP Python SDK. Його головна ідея — дати розробнику можливість описувати інструменти, ресурси та промпти звичайними Python-функціями з type hints і docstrings, а всю протокольну частину — реєстрацію примітивів, побудову схем параметрів, серіалізацію результатів і обробку MCP-повідомлень — взяти на себе.

FastMCP використовує підхід **convention over configuration**. Якщо розробник оголошує функцію з чіткими параметрами, типами та docstring, то цього вже достатньо, щоб сервер експонував її як MCP tool, resource або prompt. Type hints автоматично перетворюються на опис параметрів, default values — на optional-аргументи, а docstrings стають описами, які читає не лише людина, а й LLM.

Саме тому якість docstrings у FastMCP має практичне значення: від неї залежить, наскільки правильно модель зрозуміє, коли використовувати інструмент і які аргументи в нього передавати. Офіційні приклади MCP Python SDK демонструють саме цю модель роботи: `FastMCP` + декоратори `@mcp.tool()`, `@mcp.resource()`, `@mcp.prompt()`.

FastMCP підтримує як синхронні, так і асинхронні функції. Синхронні функції добре підходять для простих локальних обчислень або легких utility-операцій. Асинхронні функції варто використовувати для I/O-bound задач: HTTP-запитів, роботи з базами даних, віддалених API, файлових операцій або будь-яких сценаріїв, де очікування відповіді зовнішньої системи є суттєвим.

## Інсталяція MCP SDK

Для створення сервера використаємо `mcp==1.26.0` з офіційним `mcp.server.fastmcp.FastMCP`. Додаткова група залежностей `mcp[cli]` встановлює засоби командного рядка (Command-Line Interface, CLI). У гілці 2.x офіційного SDK (Software Development Kit, набір засобів розробки) цей клас перейменовано на `MCPServer`. Окремий пакет `fastmcp` має власний API і цикл випусків. Сумісність адаптерів перевіряють за вимогами їхніх конкретних версій. [Документація SDK 1.x](https://py.sdk.modelcontextprotocol.io/v1/) · [Міграція на SDK 2.x](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md) · [Окремий пакет FastMCP](https://gofastmcp.com/)


**Команди встановлення · Python 3.13 і Node.js за потреби** · [02_01_install_mcp.sh](code/02_01_install_mcp.sh)

```bash
# Базове встановлення MCP Python SDK (гілка 1.x — див. примітку вище)
python -m pip install "mcp==1.26.0" tzdata


# Зручний варіант для локальної розробки та CLI-утиліт
python -m pip install "mcp[cli]==1.26.0"


# Перевірка, що FastMCP доступний
python -c "from mcp.server.fastmcp import FastMCP; print('MCP SDK OK')"


# Приклади окремих готових серверів
npm install -g @modelcontextprotocol/server-filesystem@2.3.0   # потрібен Node.js
pip install mcp-server-fetch
```

## Базовий MCP-сервер з інструментами, ресурсами та промптами

Мінімальний MCP-сервер зазвичай містить три типи примітивів:

- **tools** — дії, які може виконувати агент;
- **resources** — дані, які сервер надає агенту як контекст;
- **prompts** — шаблони, що допомагають моделі ефективніше взаємодіяти із сервером.

Нижче наведено базовий, синтаксично коректний і безпечніший приклад, ніж варіант із `eval`. У ньому показано два tools, два resources і один prompt.


**Самодостатній сервер · MCP Python SDK 1.26.0 · запуск у парі з клієнтом** · [02_02_demo_server.py](code/02_02_demo_server.py)

```python
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.fastmcp import FastMCP

# ── Створення сервера ───────────────────────────────────────────────
mcp = FastMCP(
    "demo_server",
    instructions="Сервер для демонстрації MCP tools, resources та prompts.",
)

# ── Tool: дія, яку може виконати агент ─────────────────────────────
@mcp.tool()
def add(a: int, b: int) -> int:
    """Додати два цілі числа.

    Args:
        a: Перше число.
        b: Друге число.

    Returns:
        Сума двох чисел.
    """
    return a + b

@mcp.tool()
def get_current_time(timezone: str = "UTC") -> str:
    """Отримати поточний час у заданому часовому поясі.

    Args:
        timezone: Часовий пояс, наприклад "UTC" або "Europe/Kyiv".

    Returns:
        Поточний час у форматі ISO 8601.
    """
    try:
        tz = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"Невідомий часовий пояс: {timezone}") from error

    return datetime.now(tz).isoformat()

# ── Resource: дані для контексту агента ────────────────────────────
@mcp.resource("config://app/settings")
def get_app_settings() -> str:
    """Повернути конфігурацію демонстраційного застосунку."""
    return (
        "app_name: Demo MCP Server\n"
        "version: 1.0.0\n"
        "debug: true\n"
        "max_retries: 3"
    )

@mcp.resource("data://users/{user_id}")
def get_user(user_id: str) -> str:
    """Повернути інформацію про користувача за ID.

    Args:
        user_id: Ідентифікатор користувача.
    """
    users = {
        "1": "Alice (admin)",
        "2": "Bob (developer)",
        "3": "Carol (analyst)",
    }
    return users.get(user_id, f"User {user_id} not found")

# ── Prompt: шаблон для ефективної взаємодії ────────────────────────
@mcp.prompt()
def code_review(code: str, language: str = "python") -> str:
    """Побудувати промпт для code review.

    Args:
        code: Код для рев'ю.
        language: Мова програмування.
    """
    return (
        f"Проведи code review для наступного {language} коду:\n\n"
        f"[ПОЧАТОК КОДУ: {language}]\n"
        f"{code}\n"
        f"[КІНЕЦЬ КОДУ]\n\n"
        "Перевір:\n"
        "1. Коректність логіки\n"
        "2. Обробку помилок\n"
        "3. Безпеку\n"
        "4. Стиль коду\n"
        "5. Продуктивність"
    )

# ── Запуск сервера ─────────────────────────────────────────────────
def main() -> None:
    # Локальний запуск через stdio
    mcp.run(transport="stdio")

    # Для віддаленого доступу через Streamable HTTP:
    # mcp.run(transport="streamable-http")

if __name__ == "__main__":
    main()
```

FastMCP автоматично будує описи примітивів і схеми параметрів на основі сигнатур функцій та docstrings. Саме тому в подібних випадках не потрібно вручну описувати JSON Schema для кожного tool або resource. Практично це означає, що розробник зосереджується на логіці інструмента, його типах і якісному docstring, а не на ручному конструюванні протокольного шару.

> 🔎 **Навчальний сценарій. Стартап будує MCP-сервер для бази знань**  
> Назви організацій і кількісні результати наведено як ілюстрацію з матеріалу курсу. Першоджерело цих вимірювань не вказане.  
> Стартап "SupportAI" розробляє платформу для автоматизації customer support. Їхня основна проблема: база знань компанії-клієнта зберігається в різних системах (Confluence, Notion, Google Docs, SharePoint), і агент підтримки повинен мати доступ до всіх цих джерел одночасно. Замість написання окремих інтеграцій для кожної системи документації, команда SupportAI створила єдиний MCP-сервер "knowledge-base-mcp", який абстрагує доступ до всіх джерел через уніфікований інтерфейс: tool search_knowledge(query, source="all") для пошуку, resource kb://article/{id} для отримання конкретної статті, та prompt answer_question() для оптимального формулювання відповідей на основі знайденої інформації.  
> Архітектурне рішення виявилось надзвичайно вдалим. Коли новий клієнт SupportAI використовує Zendesk замість Confluence, достатньо додати новий adapter всередині MCP-сервера, не змінюючи ані агент підтримки, ані API для кінцевих користувачів. Це class adapter pattern, реалізований через MCP. За 6 місяців SupportAI інтегрувала 12 різних систем документації, обслуговуючи 45 корпоративних клієнтів, і жоден клієнт не потребував модифікації агента.  
> Ключовий технічний insight: MCP-сервер knowledge-base-mcp внутрішньо використовує vector search (ChromaDB) для семантичного пошуку по всіх джерелах, а tool description написаний так, щоб LLM розумів, коли шукати по конкретному джерелу, а коли — по всіх одразу. Якість description виявилась критичною: коли description був занадто загальним ("шукає інформацію"), LLM часто пропускав tool. Після додавання конкретних прикладів у docstring ("шукає відповіді на питання клієнтів у базі знань: FAQ, документація продукту, troubleshooting guides") accuracy використання tool зросла з 67% до 94%.  

## Популярні MCP-сервери

Екосистема MCP-серверів розвивається дуже стрімко. Розглянемо найпопулярніші — ті, що найчастіше використовуються в agentic-системах.

Вибір правильного MCP-сервера з екосистеми — це архітектурне рішення, що впливає на безпеку, продуктивність та надійність всієї агентної системи. Еталонні сервери проєкту MCP (`@modelcontextprotocol/*`) та офіційні сервери самих вендорів (наприклад, GitHub чи Slack) підтримуються їхніми розробниками, але частину reference-серверів уже архівовано, тому перед використанням варто перевіряти статус репозиторію.  Community-сервери можуть бути більш функціональними для специфічних задач, але потребують додаткової перевірки перед розгортанням у робочому середовищі. Рекомендація: для критичних систем використовуйте сервери з перевіреним походженням, супроводом і контрольованими дозволами.

![Огляд популярних MCP-серверів з матеріалу курсу](images/02_01.png)

*Ілюстрація відображає історичний зріз. Актуальний стан еталонних і вендорських серверів перевіряйте за репозиторіями та таблицею нижче.*

[*Джерело*](https://aishwaryasrinivasan.substack.com/p/most-popular-mcp-servers-and-what)

## MCP Server: файлова система (mcp-server-filesystem)

Еталонний сервер проєкту MCP для роботи з файлами. Він перевіряє дозволені шляхи. Права самого процесу, параметри монтування й правила доступу до даних обмежують його незалежно від цієї перевірки. Конфігурація нижче використовує окремий робочий каталог. [Офіційний сервер файлової системи](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem)


**Команди запуску · потрібні зовнішні сервери або облікові дані за описом** · [02_03_filesystem.sh](code/02_03_filesystem.sh)

```bash
# ── Інсталяція (потрібен Node.js) ────────────────────────────────
npm install -g @modelcontextprotocol/server-filesystem@2.3.0


# ── Запуск через CLI: дозволені директорії передаються аргументами ─
mcp-server-filesystem /path/to/allowed/dir
```

**Фрагмент конфігурації Claude Desktop · заповніть локальні значення** · [02_03_filesystem.json](code/02_03_filesystem.json)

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
    }
  }
}
```

При цьому mcp-server-filesystem надає такі інструменти: read_file, write_file, edit_file, create_directory, list_directory, move_file, search_files, get_file_info. Всі операції обмежені директорією, вказаною при запуску.

| Tool | Параметри | Опис | Безпека |
|----|----|----|----|
| read_text_file (read_file — сумісний псевдонім) | path: str | Прочитати вміст файлу | Обмежено allowed_dir |
| write_file | path: str, content: str | Записати вміст у файл | Path traversal захист |
| edit_file | path, edits: [{oldText, newText}], dryRun? | Застосувати зміни або переглянути різницю | Перевірка дозволеного шляху та прав процесу |
| create_directory | path: str | Створити директорію | Обмежено allowed_dir |
| list_directory | path: str | Показати вміст директорії | Тільки в allowed_dir |
| move_file | source, destination | Перемістити/перейменувати файл | Обидва шляхи в allowed_dir |
| search_files | path: str, pattern: str, excludePatterns? | Знайти файли за glob-паттерном | Рекурсивний пошук |
| get_file_info | path: str | Метадані файлу (розмір, дата) | Read-only |

> **Важливо.** Дозволені каталоги обмежують операції. Для сценарію лише читання застосовуйте обмеження на рівні файлової системи, контейнера або режиму сервера, який підтримує встановлена версія. Перевіряйте, як конкретний випуск обробляє символьні посилання, жорсткі посилання та MCP Roots. [Випуски еталонних серверів](https://github.com/modelcontextprotocol/servers/releases)

## MCP Server: GitHub

Приклад Docker вмикає `GITHUB_READ_ONLY=1`. Дозволи токена також обмежте читанням потрібного репозиторію.

Офіційний GitHub MCP Server розробляє та підтримує сам GitHub (репозиторій github/github-mcp-server). Він надає доступ до репозиторіїв, issues, pull requests, файлів та комітів через GitHub API і в локальному прикладі використовує персональний токен доступу (Personal Access Token, PAT). Старий reference-сервер @modelcontextprotocol/server-github архівовано, і він більше не отримує оновлень безпеки.


**Команди запуску · потрібні зовнішні сервери або облікові дані за описом** · [02_04_github.sh](code/02_04_github.sh)

```bash
# Задайте GITHUB_PERSONAL_ACCESS_TOKEN у середовищі зі сховища секретів.
# ── Запуск GitHub MCP Server ─────────────────────────────────────
# Через Docker (офіційний образ від GitHub):
docker run -i --rm -e GITHUB_PERSONAL_ACCESS_TOKEN -e GITHUB_READ_ONLY=1 ghcr.io/github/github-mcp-server
```

**Фрагмент конфігурації Claude Desktop · заповніть локальні значення** · [02_04_github.json](code/02_04_github.json)

```json
{
  "mcpServers": {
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
    }
  }
}
```

GitHub Server надає tools: create_or_update_file, search_repositories, create_issue, create_pull_request, get_file_contents, push_files, list_commits та інші. Набір доступних інструментів залежить від конфігурації та дозволів. Для автоматизованого перегляду pull request (PR) достатньо читання. Додавання коментаря або відкриття PR потребує окремого дозволу. [Офіційний GitHub MCP Server](https://github.com/github/github-mcp-server)

## MCP Server: PostgreSQL

Приклад використовує DBHub 2.2.0 та Node.js 24. Рядок підключення передається через змінну `DSN`. У командному рядку нижче значення береться із `DBHUB_DSN`. [Випуск DBHub 2.2.0](https://github.com/bytebase/dbhub/releases/tag/v2.2.0)

PostgreSQL MCP Server дозволяє агенту виконувати SQL-запити та отримувати інформацію про схему бази даних. Критично важливо обмежити доступ — використовувати роль лише для читання та за потреби дозволений набір запитів. Reference-сервер @modelcontextprotocol/server-postgres архівовано, тому в прикладі використано community-сервер DBHub (@bytebase/dbhub), який підтримує PostgreSQL та інші СУБД.


**Команди запуску · потрібні зовнішні сервери або облікові дані за описом** · [02_05_dbhub.sh](code/02_05_dbhub.sh)

```bash
# DBHub читає DSN зі змінної середовища; задайте DBHUB_DSN зі сховища секретів.
DSN="${DBHUB_DSN:?Задайте DSN користувача лише для читання}" npx -y @bytebase/dbhub@2.2.0 --transport stdio
```

**Фрагмент конфігурації Claude Desktop · заповніть локальні значення** · [02_05_dbhub.json](code/02_05_dbhub.json)

```json
{
  "mcpServers": {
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

> ⚠️ **Безпека:** Для аналітичного сценарію надайте ролі тільки необхідні права читання на визначені таблиці або подання. Застосуйте обмеження у самій системі керування базою даних і завантажуйте рядок підключення з локального сховища секретів. [DBHub](https://github.com/bytebase/dbhub)  

## MCP Server: Slack

Slack MCP Server дозволяє агенту читати та надсилати повідомлення в Slack-каналах. Корисно для агентів підтримки, notification systems та моніторингу. Reference-сервер @modelcontextprotocol/server-slack архівовано. Замість нього Slack надає офіційний hosted MCP-сервер ([офіційна документація Slack MCP](https://docs.slack.dev/ai/slack-mcp-server/)). Він працює через OAuth із правами конкретного користувача, а не через bot token, тому підключається як remote connector у клієнті (наприклад, у Claude Desktop через Customize → Connectors), а не через claude_desktop_config.json.

## Огляд екосистеми MCP-серверів

| Сервер | Пакет / Команда | Що надає | Типовий сценарій використання |
|----|----|----|----|
| Filesystem | `@modelcontextprotocol/server-filesystem` | Читання/запис файлів з обмеженням директорії | Робота з проєктом, аналіз логів |
| GitHub | `github/github-mcp-server` (Docker або remote) | Repos, issues, PRs, файли | Code review, автоматизація PR |
| PostgreSQL | `@bytebase/dbhub` (community; офіційний сервер архівовано) | SQL-запити, схема БД | Аналітика, data exploration |
| Slack | офіційний hosted-сервер Slack (`mcp.slack.com`, OAuth) | Читання/відправка повідомлень | Підтримка, нотифікації |
| Fetch | `mcp-server-fetch` | HTTP-запити, web scraping | Збір даних з інтернету |
| Memory | `@modelcontextprotocol/server-memory` | Knowledge graph, persistent memory | Довгострокова пам’ять агента |
| Brave Search | `@brave/brave-search-mcp-server` | Веб-пошук через Brave API | Дослідження, пошук фактів |
