# Agent-to-Agent Protocol (A2A)

> **Agent-to-Agent Protocol (A2A)** — відкритий протокол, представлений Google у квітні 2025 року для стандартизованої комунікації між ШІ-агентами. Якщо MCP вирішує проблему «агент ↔ ресурс» (як агент отримує дані та виконує дії), то A2A вирішує проблему «агент ↔ агент» (як агенти різних фреймворків та організацій взаємодіють між собою).  

Історичний контекст: до A2A кожен фреймворк мав свій механізм міжагентної комунікації — LangGraph Command API, AutoGen Swarm handoffs, CrewAI delegation. Але ці механізми працюють тільки всередині одного фреймворку. Для делегування між LangGraph і CrewAI потрібен спільний зовнішній контракт або спеціальний адаптер. A2A вирішує цю проблему через HTTP-based протокол, незалежний від конкретного фреймворку.

A2A при запуску підтримали понад 50 технологічних партнерів, серед яких SAP, Salesforce, ServiceNow і MongoDB. Йдеться про учасників запуску та внесок у стандарт. [Оголошення Google](https://developers.googleblog.com/en/a2a-a-new-era-of-agent-interoperability/) Це свідчить про реальну потребу enterprise у стандартизованій міжагентній комунікації. На момент виходу A2A 1.0 протокол інтегрували в кілька поширених фреймворків: Google ADK, CrewAI, LangChain.

Ключова мотивація A2A: у корпоративному середовищі різні команди будують агентів на різних фреймворках (LangGraph, CrewAI, AutoGen, ADK, власні рішення). Ці агенти повинні співпрацювати без необхідності переписувати код або використовувати один фреймворк. A2A надає HTTP-based інтерфейс, через який сумісні агенти можуть делегувати завдання за умови доступу й узгодженого інтерфейсу, незалежно від його реалізації.

A2A базується на кількох фундаментальних принципах дизайну. Перший — **opaque agents**: A2A не вимагає розкривати внутрішню реалізацію агента. Клієнт знає лише Agent Card (можливості) та кінцеву точку HTTP, але не знає, чи це LangGraph, CrewAI, або простий Python-скрипт всередині. Другий — **task-centric**: тривалі операції можуть мати об’єкт Task, а на просте повідомлення сервер може відповісти об’єктом Message. Третій — **multi-modal**: A2A підтримує різні типи контенту (текст, файли, зображення) через MIME types, що робить його придатним для складних робочих процесів з різними типами даних.

Порівняння з альтернативними підходами до міжагентної комунікації допомагає зрозуміти нішу A2A. Direct API calls (REST/gRPC) прості, але не стандартизовані для agent-specific сценаріїв: немає понять Task lifecycle, multi-turn, Agent Card. Message queues (RabbitMQ, Kafka) хороші для async communication, але не підтримують structured agent discovery. Webhook-based інтеграції (Zapier, n8n) зручні для простих сценаріїв, але не масштабуються для складних мультиагентних процесів. A2A поєднує переваги всіх підходів: HTTP simplicity + structured tasks + agent discovery + multi-turn support.

## A2A проти MCP: різні рівні інтеграції

| Характеристика | MCP | A2A |
|----|----|----|
| Призначення | Агент ↔ інструменти / ресурси(`agent-to-tool`) | Агент ↔ агент(`agent-to-agent`, delegation / collaboration) |
| Аналогія | USB-C для підключення зовнішніх можливостей до агента | HTTP для взаємодії між незалежними сервісами / агентами |
| Хто надає сервіс | MCP Server: надає tools, resources, prompts | A2A Server / remote agent: виконує задачі та повертає messages /artifacts |
| Стан | Протокольна сесія можлива у 2025-11-25. Ядро 2026-07-28 не підтримує протокольні сесії | Stateful: Task має lifecycle і може тривати довго |
| Багатокроковий обмін | Доступні механізми запиту додаткового вводу. Вони залежать від редакції MCP | Так, через messages, contextId і Task / context continuation |
| Discovery | Конфігурація вручну / registry / connector settings | Agent Card через well-known discovery URI |
| Streaming | Так: Streamable HTTP; legacy HTTP+SSE для сумісності | Потокові й push-сповіщення залежать від можливостей інтерфейсу |
| Автентифікація | Через transport / server auth: для protected remote MCP — OAuth 2.1;для local stdio часто локальні облікові дані або env-based auth | Картка описує схеми. Сервер застосовує автентифікацію й авторизацію |
| Доповнюють один одного? | Так — MCP дає агенту доступ до інструментів, API і ресурсів | Так — A2A дає агенту стандартизовану взаємодію з іншими агентами |

MCP та A2A не конкурують, а доповнюють один одного. Найкраща аналогія: MCP — це як USB-порти на ноутбуці (підключення зовнішніх пристроїв: клавіатура, монітор, диск), а A2A — як мережевий інтерфейс (з’єднання з іншими комп’ютерами). Обидва необхідні, обидва працюють на різних рівнях. Агент може одночасно читати файли, базу даних та API через MCP і делегувати задачі спеціалізованим агентам через A2A. Кількість з’єднань визначає архітектура.

![A2A з’єднує агентів, а MCP з’єднує їх з інструментами](images/05_01.png)

*Шляхи на схемі позначають архітектурні ролі. Можливості й дозволи належать конкретному підключенню.*

[*Джерело*](https://ai.plainenglish.io/a2a-protocol-complete-overview-95b792cc24d6)

## Архітектура A2A: Agent Card, Task, Message, Artifact

## Agent Card: опис можливостей

Agent Card — це JSON-документ, що описує ідентичність агента, його можливості, skills, endpoint і вимоги до автентифікації. Для актуальної A2A-специфікації стандартною точкою discovery є URL `/.well-known/agent-card.json`. Саме за цією адресою A2A-клієнт може отримати базову інформацію про віддаленого агента перед початком взаємодії. У старіших матеріалах та ранніх прикладах можна зустріти шлях `/.well-known/agent.json`, але станом на весну 2026 року краще використовувати саме `/.well-known/agent-card.json`, щоб узгоджуватися з актуальною специфікацією та сучасними SDK. 12 березня 2026 року вийшла стабільна версія A2A 1.0, у якій змінилася структура Agent Card: адресу агента тепер вказують у списку `supportedInterfaces` (окремий запис для кожного protocol binding), автентифікацію описують через `securitySchemes` і `securityRequirements`, для кожного skill обов’язкові теги `tags`, а формати даних задаються MIME-типами.


**Фрагмент метаданих · A2A 1.0 · умовна адреса аналітичного агента** · [05_01_agent_card_v1.json](code/05_01_agent_card_v1.json)

```json
{
    "name": "Data Analysis Agent",
    "description": "Агент для аналізу даних та генерації звітів",
    "supportedInterfaces": [
        {
            "url": "https://analytics.example.com/a2a",
            "protocolBinding": "HTTP+JSON",
            "protocolVersion": "1.0"
        }
    ],
    "version": "1.0.0",
    "capabilities": {
        "streaming": true,
        "pushNotifications": false
    },
    "defaultInputModes": ["text/plain"],
    "defaultOutputModes": ["text/plain"],
    "skills": [
        {
            "id": "analyze_data",
            "name": "Data Analysis",
            "description": "Аналіз структурованих даних з генерацією звіту",
            "tags": ["analytics", "reports"],
            "inputModes": ["text/plain", "text/csv"],
            "outputModes": ["text/plain", "application/pdf"]
        },
        {
            "id": "generate_chart",
            "name": "Chart Generation",
            "description": "Генерація графіків та діаграм",
            "tags": ["charts"],
            "inputModes": ["text/plain"],
            "outputModes": ["image/png"]
        }
    ],
    "securitySchemes": {
        "bearer": {
            "httpAuthSecurityScheme": {
                "scheme": "bearer"
            }
        }
    },
    "securityRequirements": [
        {
            "schemes": {
                "bearer": {"list": []}
            }
        }
    ]
}
```


Картка описує агента та його інтерфейси. Підпис картки, довірений каталог і політика підключення належать до окремої перевірки. Тип MIME (Multipurpose Internet Mail Extensions) визначає формат даних, наприклад `text/plain` або `image/png`. [Специфікація A2A 1.0](https://a2a-protocol.org/v1.0.0/specification/) · [Оголошення 1.0](https://a2a-protocol.org/latest/announcing-1.0/)
- **Task: одиниця роботи**

Task — об’єкт роботи, який за потреби створює сервер. Типовий шлях проходить через подання та оброблення до завершення, відмови або скасування. Стани очікування вводу чи автентифікації можуть потребувати додаткових дій клієнта. Для 1.0 у JSON представлено переліки на кшталт `TASK_STATE_INPUT_REQUIRED` та `TASK_STATE_COMPLETED`. Кінцеву задачу не поновлюють тим самим ідентифікатором.

- **Message та Artifact**

Message передає запит, уточнення або відповідь у формі частин. Він може бути пов’язаний із задачею або повернутися самостійно. Artifact є окремим об’єктом результату задачі, наприклад текстом, даними або посиланням на файл. Частини артефакту можуть передаватися поступово.

> ☝️ Отже, A2A описує взаємодію агентів через чотири базові сутності: Agent Card повідомляє, що агент уміє, Task задає одиницю роботи з власним життєвим циклом, а Message та Artifact передають запити, відповіді й результати. Цього достатньо, щоб агенти різних фреймворків могли знаходити один одного і співпрацювати, не знаючи внутрішньої реалізації партнера.  

> 💡 **Додатковий матеріал**  
> Нижче розглянуто, як A2A працює на рівні протоколу: операції поверх HTTP(S), покроковий потік взаємодії, multi-turn сценарії, а також приклади взаємодії між фреймворками в CrewAI і Google ADK. Блок допоможе перейти від концепції A2A до реальної інтеграції агентів, а для роботи в курсі достатньо основного тексту.  

## A2A Protocol: взаємодія поверх HTTP(S)

A2A використовує HTTP(S) як транспорт, але його не варто сприймати як довільний самописний REST API між агентами. У сучасній специфікації A2A взаємодія будується навколо стандартизованих елементів: Agent Card для discovery, Task як stateful одиниця роботи, структурованих повідомлень і артефактів, а також механізмів streaming та асинхронного виконання. Практично це означає, що клієнт працює не просто з набором URL, а з формалізованим протоколом взаємодії між A2A Client і A2A Server.

Технічно A2A підтримує кілька protocol bindings. У специфікації окремо визначені JSON-RPC binding, gRPC binding і HTTP+JSON/REST binding. Agent Card повідомляє, хто цей агент і що він уміє; service endpoint приймає стандартизовані запити клієнта; Task проходить через власний lifecycle; а streaming дозволяє отримувати оновлення про прогрес, часткові результати або завершення асинхронної роботи.

## Типовий набір операцій (HTTP+JSON/REST binding)

Шляхи операцій у таблиці відносні до URL інтерфейсу. Якщо картка оголосила `https://analytics.example.com/a2a`, операція `/message:send` надходить на `/a2a/message:send`. Виявлення картки в прикладі відбувається за кореневою well-known адресою. Клієнт 1.0 передає `A2A-Version: 1.0` в операційних запитах. [Прив’язка HTTP+JSON](https://a2a-protocol.org/v1.0.0/specification/#11-httpjson-rest-protocol-binding)

| Endpoint | Метод | Призначення |
|----|----|----|
| `/.well-known/agent-card.json` | GET | Отримати Agent Card для discovery |
| `/message:send` | POST | Надіслати повідомлення агенту, отримати Message або створити чи продовжити Task |
| `/message:stream` | POST | Надіслати повідомлення з потоковими оновленнями |
| `/tasks/{id}` | GET | Отримати статус і результат Task |
| `/tasks` | GET | Отримати список задач |
| `/tasks/{id}:cancel` | POST | Скасувати активну Task |
| `/tasks/{id}:subscribe` | POST | Підписатися на оновлення Task |

## Детальний потік взаємодії

Розглянемо потік взаємодії між A2A Client та A2A Server на прикладі сценарію: coordinator-агент делегує аналітичне завдання analyst-агенту.

- **Крок 1 — Discovery.** Client робить HTTP GET до `/.well-known/agent-card.json` сервера. У відповідь він отримує Agent Card з описом identity, можливості, skills, service endpoint і authentication requirements. На основі Agent Card клієнт визначає, чи підходить цей агент для задачі та як саме з ним взаємодіяти.
- **Крок 2 — Надсилання повідомлення / створення Task.** Client надсилає повідомлення через `POST /message:send`. Сервер повертає Message або Task. Для продовження активної задачі клієнт передає її `taskId` і відповідний `contextId` в новому повідомленні. Якщо потрібні потокові оновлення в реальному часі, клієнт замість цього використовує `POST /message:stream`.
- **Крок 3 — Виконання.** Server переходить у стан обробки задачі. Якщо агенту потрібна додаткова інформація, Task може перейти в стан очікування вводу `TASK_STATE_INPUT_REQUIRED`, а сервер повертає повідомлення з уточненням. Client відповідає новим повідомленням, і взаємодія триває в межах того самого контексту.
- **Крок 4 — Завершення та отримання результату.** Під час виконання Client може перевіряти стан через `GET /tasks/{id}` або підписатися на оновлення через `POST /tasks/{id}:subscribe`. Якщо Task завершено, клієнт отримує фінальний status, повідомлення та artifacts. За потреби Task можна скасувати через `POST /tasks/{id}:cancel`.


**Фрагмент HTTP-обміну · A2A 1.0 · підставте реальний URL, повідомлення, ID і токен** · [05_02_a2a_rest_v1.http](code/05_02_a2a_rest_v1.http)

```http
# ── A2A HTTP+JSON/REST binding: приклад взаємодії ──────────────────

###

# 1. Discovery
GET /.well-known/agent-card.json HTTP/1.1
Host: analytics.example.com

###

# 2. Send message / create task
POST /a2a/message:send HTTP/1.1
Host: analytics.example.com
Content-Type: application/a2a+json
A2A-Version: 1.0
Authorization: Bearer <ANALYTICS_ACCESS_TOKEN>

{
  "message": {
    "role": "ROLE_USER",
    "parts": [
      {
        "text": "Проаналізуй продажі за Q1 2026"
      }
    ],
    "messageId": "msg-001"
  }
}

###

# 3. Альтернатива кроку 2: окрема задача з потоковими оновленнями.
POST /a2a/message:stream HTTP/1.1
Host: analytics.example.com
Content-Type: application/a2a+json
A2A-Version: 1.0
Authorization: Bearer <ANALYTICS_ACCESS_TOKEN>

{
  "message": {
    "role": "ROLE_USER",
    "parts": [
      {
        "text": "Проаналізуй продажі за Q1 2026"
      }
    ],
    "messageId": "msg-002"
  }
}

###

# 4. Get task status
GET /a2a/tasks/task-12345 HTTP/1.1
Host: analytics.example.com
A2A-Version: 1.0
Authorization: Bearer <ANALYTICS_ACCESS_TOKEN>

###

# 5. Підписка на активну задачу (сервер підтримує streaming).
POST /a2a/tasks/task-12345:subscribe HTTP/1.1
Host: analytics.example.com
A2A-Version: 1.0
Authorization: Bearer <ANALYTICS_ACCESS_TOKEN>

###

# 6. Запит на скасування активної задачі.
POST /a2a/tasks/task-12345:cancel HTTP/1.1
Host: analytics.example.com
A2A-Version: 1.0
Authorization: Bearer <ANALYTICS_ACCESS_TOKEN>
```

A2A є **stateful**: Task зберігає стан між запитами, а клієнт може продовжувати взаємодію новими повідомленнями, поки задача не завершена. Саме це відрізняє A2A від простого stateless API-виклику між сервісами.

**A2A Push Notifications та Streaming.** A2A підтримує кілька способів отримання оновлень про довгі задачі. Найпростіший варіант — **polling**, коли Client періодично викликає `GET /tasks/{id}` і перевіряє поточний статус. Ефективніший варіант — **streaming**, коли клієнт використовує `POST /message:stream` або `POST /tasks/{id}:subscribe` і отримує події в реальному часі. У системах з асинхронною оркестрацією також можуть використовуватись **push notifications**, якщо це підтримується сервером і його можливості.

## A2A Multi-turn Interactions

Важлива особливість A2A — підтримка multi-turn взаємодії. Server може не лише виконати задачу, а й запросити уточнення, якщо наданих даних недостатньо. Це дозволяє будувати робочий процес, у яких агент не просто "разово відповідає", а веде керований діалог у межах одного Task або спільного контексту.

Приклад multi-turn сценарію:

1.  Client: «Проаналізуй продажі».
2.  Server: «За який період і які саме метрики потрібні?» (`TASK_STATE_INPUT_REQUIRED`).
3.  Клієнт надсилає нове повідомлення з `taskId` та `contextId`: «Перший квартал 2026 року, дохід і кількість замовлень».
4.  Server: «Аналіз готовий» (`TASK_STATE_COMPLETED`, з артефактом або підсумковим повідомленням у статусі).

Багатокроковий діалог можна реалізувати й у власному HTTP API. A2A стандартизує продовження активної задачі та обмін результатами. Застосунок вибирає постійне сховище стану, межі очікування і правила скасування.

## A2A: cross-framework communication

Основний сценарій використання A2A — cross-framework communication. Наприклад, LangGraph-агент делегує задачу агенту CrewAI через A2A, не знаючи деталей його реалізації.

Ключова перевага A2A перед прямою інтеграцією: A2A Server — це чорний ящик. Клієнту не потрібно знати, що всередині — LangGraph, CrewAI, простий Python-скрипт або навіть людина. Клієнт знає лише Agent Card (можливості) та кінцеву точку HTTP. Це дозволяє замінювати реалізацію сервера без зміни клієнта.

![Взаємодія агента LangGraph з агентом CrewAI через A2A](images/05_02.png)

*HTTP+JSON є одним із прив’язувань A2A. Для наведеного коду CrewAI зафіксовано A2A 0.3.*

## A2A інтеграція з CrewAI

У CrewAI 1.15.0 конфігурація `A2AServerConfig` описує навички й параметри агента для A2A-сервера. Для публікації потрібен окремий застосунок або розгортання CrewAI з підтримкою A2A. `A2AClientConfig.endpoint` вказує на URL картки віддаленого агента. Приклад використовує `a2a-sdk==0.3.22` і моделі даних A2A 0.3. Для цього SDK потрібен сумісний інтерфейс 0.3. [Конфігурація A2A в CrewAI](https://docs.crewai.com/en/enterprise/features/a2a)


**Фрагмент конфігурації · CrewAI 1.15.0 · a2a-sdk 0.3.22 · потрібні ASGI-сервер і завдання CrewAI** · [05_03_crewai_a2a.py](code/05_03_crewai_a2a.py)

```python
# ── Інсталяція залежностей для CrewAI A2A ────────────────────────
# Див. точні залежності в README.md.

import os

from a2a.types import AgentSkill
from crewai import Agent
from crewai.a2a.config import A2AServerConfig, A2AClientConfig

# ── Агент як A2A Server (приймає завдання) ───────────────────────
def create_analyst() -> Agent:
    """Налаштувати виконавця для розгортання в A2A-застосунку."""
    return Agent(
        role='Data Analyst',
        goal='Аналізувати дані за запитом',
        backstory='Аналітик з досвідом у data science.',
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        a2a=A2AServerConfig(
            skills=[
                AgentSkill(
                    id='analyze',
                    name='Data Analysis',
                    description='Аналіз структурованих даних',
                    tags=['analytics', 'data'],
                ),
            ],
        ),
    )


# ── Агент як A2A Client (делегує завдання зовнішньому агенту) ────
def create_coordinator() -> Agent:
    """Налаштувати клієнта для виклику розгорнутого агента."""
    return Agent(
        role='Project Coordinator',
        goal='Координувати роботу команди',
        backstory='Координатор проєктів.',
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        a2a=A2AClientConfig(
            endpoint='http://127.0.0.1:8001/.well-known/agent-card.json',  # URL A2A Server
        ),
    )
```

## A2A інтеграція з Google ADK

Google ADK 2.14.0 надає інтеграцію A2A. У цій конфігурації використано A2A 0.3 через `a2a-sdk==0.3.22`. HTTP-приклади вище ілюструють інтерфейс A2A 1.0 і потребують сервера з підтримкою саме 1.0. Найпростіший спосіб експонувати ADK-агента через A2A в Python — скористатися функцією `to_a2a()`, яка обгортає існуючого агента, автоматично формує A2A-сумісний застосунок і може автогенерувати Agent Card на основі конфігурації агента.


**Самодостатній ASGI-застосунок · ADK 2.14.0 · a2a-sdk 0.3.22 · див. команду uvicorn** · [05_04_adk_a2a.py](code/05_04_adk_a2a.py)

```python
import os

from google.adk import Agent
from google.adk.a2a.utils.agent_to_a2a import to_a2a

root_agent = Agent(
    name="report_generator",
    model=os.environ["GOOGLE_MODEL"],
    instruction=(
        "Ти генератор звітів. Створюй аналітичні звіти "
        "на основі наданих даних."
    ),
)

# Створити A2A-сумісний застосунок на основі ADK-агента
a2a_app = to_a2a(root_agent, host="127.0.0.1", port=8001)

# Далі застосунок можна віддати через uvicorn, наприклад:
# python -m uvicorn --app-dir code 05_04_adk_a2a:a2a_app --host 127.0.0.1 --port 8001
#
# Після запуску Agent Card буде доступна за адресою:
# http://127.0.0.1:8001/.well-known/agent-card.json
```


Після запуску прочитайте картку за допомогою `curl --fail http://127.0.0.1:8001/.well-known/agent-card.json`. Виклик моделі відбувається після надходження завдання, прив’язаного до агента. [Публікація агента ADK через A2A](https://google.github.io/adk-docs/a2a/quickstart-exposing/) · [Специфікація A2A 0.3](https://a2a-protocol.org/v0.3.0/specification/)
У такій моделі ADK-агент стає повноцінним A2A Server: інші агенти можуть знайти його через Agent Card, надсилати йому повідомлення, відстежувати Task lifecycle і отримувати результати через стандартизований протокол.

> 🔎 **Навчальний сценарій. Enterprise з кількома командами та фреймворками**  
> Назви організацій і кількісні результати наведено як ілюстрацію з матеріалу курсу. Першоджерело цих вимірювань не вказане.  
> Фінансова корпорація "GlobalFinance Corp." має 5 команд розробки ШІ-агентів: команда ризик-менеджменту (використовує LangGraph для складних робочих процесів аналізу ризиків), команда клієнтського сервісу (CrewAI для multi-agent support), команда аналітики (Google ADK з Gemini для обробки фінансових даних), команда compliance (AutoGen для перевірки відповідності регуляторним вимогам) та команда DevOps (власний Python-агент для інфраструктури). До впровадження A2A ці команди не могли інтегрувати своїх агентів: кожна працювала в ізольованій екосистемі.  
> Після впровадження A2A протоколу була створена мережа агентів: Coordinator Agent (LangGraph) приймає запити від бізнес-користувачів і делегує задачі відповідним спеціалізованим агентам через A2A. Наприклад, запит "Оціни ризик кредиту для компанії XYZ" тригерить ланцюжок: Coordinator → Risk Agent (LangGraph, аналіз фінансових показників) → Compliance Agent (AutoGen, перевірка регуляторних обмежень) → Analytics Agent (ADK, підготовка звіту). Кожен агент публікує Agent Card з описом своїх skills, і Coordinator автоматично обирає правильного агента на основі можливості match.  
> Ключова перевага A2A у цьому кейсі: кожна команда продовжує використовувати свій фреймворк, не переписуючи код. Risk Agent працює на LangGraph (бо потребує складні conditional branches), Compliance Agent на AutoGen (бо використовує multi-agent debate для перевірки відповідності), Analytics Agent на ADK (бо оптимізований для Gemini). A2A виступає "lingua franca" — спільною мовою, яка дозволяє різним системам взаємодіяти без tight coupling. Результат: час обробки кредитного запиту скоротився з 3 днів до 4 годин, а кількість помилок compliance зменшилась на 67%.  

> ☝️ **Головна думка:** A2A дає змогу кожній команді зберегти свій фреймворк, а агентам — співпрацювати через спільний протокол, не залежачи від реалізації один одного.
