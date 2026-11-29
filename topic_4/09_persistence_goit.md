# Persistence для відновлення стану та довготривалого виконання в LangGraph

[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) у LangGraph — це вбудований механізм збереження стану виконання графа, реалізований через checkpointers. Під час виконання графа, скомпільованого з checkpointer’ом, система зберігає checkpoint стану на кожному super-step, а всі checkpoints акумулюються в межах thread. Саме наявність thread-історії робить можливими ключові production-властивості: Human-in-the-Loop (interrupt/resume), memory між взаємодіями, time-travel debugging, а також fault-tolerance (відновлення після помилок без повторного виконання вже успішних кроків).

![Checkpoints стану графа](images/09_01.png)

[*Джерело*](https://docs.langchain.com/oss/python/langgraph/persistence)

## Основні сутності persistence: thread, checkpoint, StateSnapshot

**Thread** — це потік виконання, ідентифікатор якого (`thread_id`) виступає ключем для збереження та відновлення checkpoints. Під час запуску графа з persistence thread_id передається у секції `configurable`, і без нього checkpointer не може ні зберегти стан, ні відновити виконання після interrupt, оскільки завантаження стану відбувається саме за thread_id. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/persistence))

**Checkpoint** — це знімок стану thread у конкретний момент часу. У LangGraph він репрезентований об’єктом **StateSnapshot**, який містить щонайменше: `values` (значення каналів стану), `next` (кортеж вузлів, що мають виконуватися наступними), `metadata` (зокрема записи/writes і номер кроку), а також `tasks` (інформацію про наступні задачі та можливі помилки; при динамічному interrupt у вузлі `tasks` додатково містить дані переривання). Така структура фіксує не лише “дані”, а й “керування потоком” (що саме виконувати далі), що критично для коректного відновлення.

Отримання стану в межах thread здійснюється через `graph.get_state(config)`. Стан можна запитувати як “останній” (за thread_id), так і “історичний” (за thread_id + checkpoint_id). Це дає основу для форензики виконання та відтворення зі збереженого стану.

## Інтерфейс BaseCheckpointSaver і поняття pending writes

Усі checkpointers реалізують єдиний інтерфейс **BaseCheckpointSaver**. На рівні протоколу він включає методи: `.put` (зберегти checkpoint), `.put_writes` (зберегти проміжні записи — *pending writes*), `.get_tuple` (отримати checkpoint за thread_id + checkpoint_id) і `.list` (отримати перелік checkpoints для історії виконання). Для асинхронного виконання (`ainvoke/astream/abatch`) використовуються асинхронні аналоги цих методів (`.aput/.aput_writes/.aget_tuple/.alist`).

Ключовий для production аспект — **pending writes** і **fault tolerance**. Якщо на певному super-step одна з гілок/задач падає, LangGraph може відновлювати виконання з останнього успішного кроку. При цьому система зберігає **pending checkpoint writes** від тих вузлів, які на цьому ж super-step уже завершилися успішно, щоб при повторному відновленні не виконувати їх повторно. Це принципово відрізняє persistence-архітектуру від “перезапуску з нуля” і зменшує повторні витрати (LLM-виклики, tool calls, дорогі обчислення).

## Бібліотеки checkpointers і вибір бекенду з погляду на надійність

У Python-стеку LangGraph базові реалізації checkpointers покривають як dev-режим, так і production-персистентність; додатково існують async-реалізації для високонавантажених систем.

| Checkpointer | Бекенд | Довговічність (після перезапуску) | Конкурентний доступ / масштабування | Типовий контекст застосування |
| --- | --- | --- | --- | --- |
| **InMemorySaver** | оперативна пам’ять | ні | обмежено процесом | навчання, тести, швидкі прототипи |
| **SqliteSaver** | SQLite-файл | так | зазвичай single-node, обмеження по конкурентності | локальна/односерверна експлуатація, компактна персистентність |
| **AsyncSqliteSaver** | SQLite-файл (async) | так | як SQLite, але з async I/O | async-стек (FastAPI/async pipeline), легка персистентність |
| **PostgresSaver** | PostgreSQL | так (ACID) | придатний для multi-server і паралельних воркерів | production-сценарії з вимогами до надійності та конкурентності |
| **AsyncPostgresSaver** | PostgreSQL (async) | так (ACID) | придатний для high-throughput async | високонавантажені async-системи |

Для database-backed persistence важливим є аспект **міграцій/схеми**: для реалізацій, які потребують явної ініціалізації (наприклад, PostgreSQL), метод `setup()` або його асинхронний еквівалент має бути викликаний перед першим використанням. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/add-memory))

Для [`PostgresSaver` / `AsyncPostgresSaver`](https://pypi.org/project/langgraph-checkpoint-postgres/) у пакеті `langgraph-checkpoint-postgres` також зафіксовані технічні вимоги до підключення (зокрема `autocommit=True` і `row_factory=dict_row` при ручному створенні з’єднання), інакше можливі збої доступу до рядків/схеми.

Окремо слід відрізняти “ручну” конфігурацію checkpointer’а від серверного режиму: при використанні **Agent Server** persistence-інфраструктура (checkpointing) забезпечується сервером автоматично і не потребує ручного підключення checkpointer’а в коді графа.

**Відновлення виконання після збою: семантика `get_state()` та `invoke(None, config)`**

Відновлення після збою у LangGraph спирається на те, що останній checkpoint містить не лише `values`, а й `next` (які вузли мають бути виконані далі). Після перезапуску процесу/сервера, якщо checkpoint збережено в постійному сховищі, можна звернутися до thread за його `thread_id`, отримати поточний StateSnapshot і продовжити виконання “з тієї точки”, передаючи `None` як input (тобто “продовжити за збереженим станом, без нових даних”). Така модель відновлення сумісна як з аваріями процесу, так і з мережевими таймаутами або перериваннями довготривалих runs. Механіка `get_state`/`next`/`values` описана в офіційній специфікації persistence.

~~~python
config = {"configurable": {"thread_id": "research-042"}}

state = graph.get_state(config)
print(state.next)                     # які вузли мають виконуватися наступними
print(len(state.values["messages"]))  # дані стану збережені

result = graph.invoke(None, config)   # None = продовжити виконання з checkpoint
~~~

## Time-travel і replay як властивість persistence

Persistence у LangGraph включає не лише “останній стан”, а й **історію збережених checkpoints**. `graph.get_state_history(config)` повертає ітератор StateSnapshot для thread, причому **найновіший checkpoint є першим елементом**. Це надає формальну основу для time-travel: вибір `checkpoint_id`, відтворення траєкторії виконання та аналіз причин розходжень у поведінці агента.

Окремо визначений механізм **replay**: якщо викликати `invoke` з `thread_id` та `checkpoint_id`, то для кроків **до** відповідного checkpoint використовуються збережені результати, а кроки **після** нього виконуються заново. Для перевірки альтернативних гілок зі зміненим станом використовують **fork**.

## Cross-thread persistence: Store API як довготривала пам’ять

Checkpointer забезпечує **thread-level persistence** (короткострокова пам’ять), тобто збереження стану в межах одного thread. Однак у багатьох застосунках потрібні дані, доступні **між різними threads** (наприклад, профіль користувача, переваги, “факти”, накопичені знання). У persistence-документації прямо вказано, що **лише checkpointers недостатньо** для обміну даними між threads, і саме це мотивує використання **Store**-інтерфейсу.

Store у LangGraph зберігає long-term memories як **JSON-документи**, організовані за схемою **namespace + key** (namespace подібний до “папки”, key — до “назви файла”). Така структура підтримує ієрархічну організацію пам’яті та кероване розмежування даних.

Для розробки/тестів використовується `InMemoryStore`, а для production — персистентні реалізації на кшталт `PostgresStore` або `RedisStore`.

| Механізм | Що зберігає | Область видимості | Основне призначення |
| --- | --- | --- | --- |
| **Checkpointer** | checkpoints стану графа (StateSnapshot, next/tasks) | within-thread | відновлення, interrupt/resume, time-travel, fault-tolerance |
| **Store API** | довготривалі JSON-факти (namespace/key) | cross-thread | глобальна пам’ять між сесіями/threads; профілі, правила, накопичені знання |

Компіляція графа може включати **і checkpointer, і store**: checkpointer відповідає за відтворюваність виконання та відновлення, а store — за сталі дані між сесіями. У документації підкреслюється, що при використанні LangGraph API/Agent Server інфраструктура storage може керуватися сервером автоматично.

## Серіалізація та формат збереження

Збереження стану потребує серіалізації значень каналів. У persistence-моделі LangGraph це винесено в окремий рівень **serializer**, причому за замовчуванням використовується реалізація, яка підтримує широкий спектр типів (включно з примітивами LangChain/LangGraph, datetime, enum тощо). Це забезпечує практичну сумісність state-об’єктів із persistence-бекендами та стабільність відновлення.
