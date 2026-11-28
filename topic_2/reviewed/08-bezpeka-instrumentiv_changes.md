# Журнал змін — Безпека інструментів

Перевірено 28 листопада 2026 року. Збережено приклад аналітичного агента, порівняння списків дозволеного й забороненого та розділ про ліміти. Додано приклад підтвердження надсилання листа.

## 1. Три перевірки перед виконанням

- **Було** → основний захист описано через allowlist, схему й загальний перехід у режим запису або підтвердження людиною.
- **Стало** → окремо описано валідацію форми та бізнес-правил, авторизацію конкретної операції над ресурсом і підтвердження окремої дії. Вказано, де кожну перевірку виконує застосунок. Додано приклад прив’язки підтвердження до параметрів листа та перевірки перед фактичним надсиланням.
- **Чому** → схема визначає допустимі аргументи, а права походять з автентифікованого контексту. Підтвердження має стосуватися тієї дії, яку виконає сервер. Зміна істотних параметрів потребує нового рішення, а одноразовий дозвіл має бути захищений від повторного використання.
- **Джерело** → [OWASP — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP — Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html), [OWASP — Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), [MCP — Tools, Security Considerations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#security-considerations).

## 2. Allowlist, denylist і бюджет

- **Було** → allowlist подано як механізм найменших привілеїв із загальною оцінкою стійкості. Фіксований ліміт викликів наведено в історії про інцидент.
- **Стало** → список для моделі розмежовано із серверним дозволом на виклик. Для denylist вказано допоміжну роль. Окремо описано ліміт частоти й бюджет виконання воркфлоу.
- **Чому** → OWASP рекомендує мінімізувати доступні функції й перевіряти права на кожен запит до бекенду. Ліміти обмежують споживання ресурсів. Робочі значення залежать від потреб застосунку.
- **Джерело** → [OWASP — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP — Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP — Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), [OWASP — Unbounded Consumption](https://genai.owasp.org/llmrisk/llm102025-unbounded-consumption/).

## 3. Аналітичний агент і доступ до БД

- **Було** → описано видалення таблиці як фактичний інцидент без джерела. Захист пов’язано зі структурованими параметрами, реплікою й лімітом.
- **Стало** → сценарій позначено як умовний. У прикладі код визначає структуру SQL, передає значення окремими параметрами та зіставляє структурний вибір із дозволеними варіантами. Окремо описано обмежену роль БД і перевірку доступу до даних.
- **Чому** → тип рядка не відокремлює дані від SQL. Це робить параметризація, а параметризовані значення не замінюють політику доступу до рядка, таблиці чи звіту.
- **Джерело** → [OWASP — SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [Psycopg — Passing parameters to SQL queries](https://www.psycopg.org/psycopg3/docs/basic/params.html), [PostgreSQL — Privileges](https://www.postgresql.org/docs/current/ddl-priv.html), [PostgreSQL — Hot Standby](https://www.postgresql.org/docs/current/hot-standby.html).

## 4. Недовірені результати інструментів

- **Було** → згадано загальну ідею відокремлення даних від інструкцій.
- **Стало** → додано перевірку формату, обсягу й полів результату до передавання моделі. Зовнішній текст позначається як дані, а наступна дія проходить власні перевірки. Для вебінтерфейсу зазначено екранування.
- **Чому** → зовнішній текст може впливати на модель навіть у коректно сформованому результаті. Відповідність схемі описує допущену структуру. Авторизація та підтвердження залежать від стану застосунку, а відображення — від правил цільового інтерфейсу.
- **Джерело** → [OWASP — Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), [OWASP — Improper Output Handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/), [MCP — Tools, Security Considerations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#security-considerations).

## 5. Логування та аудит

- **Було** → журнал аудиту загально описано як спосіб відновити повну картину дій.
- **Стало** → визначено дозволені метадані, події відмови, вилучення секретів і сирих даних та окрему перевірку логів SDK, HTTP-клієнта й трасування. Узгоджено із секцією 07.
- **Чому** → кореляційні метадані допомагають простежити виконання. Сирі аргументи, результати, винятки та URL можуть містити чутливі поля. Контроль доступу, цілісність і строк зберігання задаються на рівні журналу.
- **Джерело** → [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [HTTPX — Logging](https://www.python-httpx.org/logging/), [MCP — Tools, Security Considerations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#security-considerations).
