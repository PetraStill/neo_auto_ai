# LangGraph Memory: short-term, long-term, cross-thread

> LangGraph реалізує пам’ять через **два ключові механізми**: checkpointers (для short-term/within-thread state) та Store (для long-term/cross-thread знань). Розуміння різниці між ними — основа для побудови агентів, які “не забувають” ні в межах сесії, ні між сесіями.

## Short-term memory: Checkpointers та InMemorySaver

Short-term memory у LangGraph — це **thread-level persistence**: стан конкретного потоку виконання (`thread_id`) зберігається у **шарі збереження стану** (persistence layer), який реалізований через **checkpointers**. Коли граф скомпільовано з checkpointer’ом, він зберігає **checkpoint (snapshot state)** на кожному *super-step* і прив’язує ці snapshots до thread, щоб після завершення виконання або переривання можна було відновити стан і продовжити роботу з того ж `thread_id`.

Цей механізм відкриває одразу кілька практичних можливостей: **fault-tolerance** (відновлення після збоїв із останнього успішного кроку), **human-in-the-loop** (можливість зупинити граф, переглянути стан, змінити його й продовжити), а також **time-travel debugging** — перегляд і відтворення історичних станів або “форк” виконання з попереднього `checkpoint_id`. Стан потоку можна читати як “останній snapshot” через `graph.get_state(config)` або отримати всю історію через `graph.get_state_history(config)`, а для перегляду конкретного моменту достатньо вказати `checkpoint_id` у `configurable`.

> 💡 У **JavaScript** прикладах часто використовується `MemorySaver`, тоді як у **Python** канонічний in-memory checkpointer у документації — `InMemorySaver` .

**InMemorySaver — найпростіший checkpointer (in-memory):**

```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, MessagesState, START, END
from langchain_openai import ChatOpenAI

# LLM (GPT-5.4 mini; temperature не передаємо)
model = ChatOpenAI(model="gpt-5.4-mini")

def chatbot(state: MessagesState) -> dict:
    # MessagesState перетворює вхідні словники на об’єкти повідомлень.
    reply = model.invoke(state["messages"])
    return {"messages": [reply]}

# 1) Будуємо граф
builder = StateGraph(MessagesState)
builder.add_node("chatbot", chatbot)
builder.add_edge(START, "chatbot")
builder.add_edge("chatbot", END)

# 2) Додаємо short-term memory (thread-level persistence)
checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)

# 3) Один і той самий thread_id => діалог продовжується
config = {"configurable": {"thread_id": "user-session-42"}}

# Перше повідомлення
r1 = graph.invoke(
    {"messages": [{"role": "user", "content": "Мене звати Олексій."}]},
    config,
)
print(r1["messages"][-1].content)

# Друге повідомлення (контекст підхопиться з checkpoint)
r2 = graph.invoke(
    {"messages": [{"role": "user", "content": "Як мене звати?"}]},
    config,
)
print(r2["messages"][-1].content)  # очікувано: "Олексій"

# (Опційно) подивитися поточний state цього thread
snap = graph.get_state(config)
print(len(snap.values["messages"]), "messages in thread")
```

InMemorySaver зберігає checkpoints **у пам’яті процесу**, тому при рестарті все зникає. Для production використовують **персистентні checkpointers** на SQLite/Postgres. У LangGraph вони підключаються так само (через `builder.compile(checkpointer=...)`), але бекенди для SQLite/Postgres забезпечуються окремими бібліотеками (`langgraph-checkpoint-sqlite`, `langgraph-checkpoint-postgres`).

**Checkpointers у LangGraph**

| Checkpointer (Python) | Backend | Коли використовувати |
| --- | --- | --- |
| InMemorySaver | In-memory (RAM) | Розробка, тести, демо. Не переживає рестарт процесу. |
| SqliteSaver | SQLite файл | Локальна розробка з persistence (одна машина, простий деплой). |
| PostgresSaver | PostgreSQL | Production, мультисервер, shared state між інстансами. Потрібен `.setup()` при першому запуску. |
| AsyncPostgresSaver | PostgreSQL (async) | High-load production з async-пайплайнами/пулом з’єднань. |

**Приклад застосування Postgres checkpointer (через** `from_conn_string`**):**

```bash
pip install -U "psycopg[binary,pool]" langgraph langgraph-checkpoint-postgres
```

```python
from langgraph.checkpoint.postgres import PostgresSaver

DB_URI = "postgresql://postgres:postgres@localhost:5442/postgres?sslmode=disable"

# Найпростіший і надійний варіант
with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
    checkpointer.setup()  # виконати один раз: створює таблиці/міграції
    graph = builder.compile(checkpointer=checkpointer)

    config = {"configurable": {"thread_id": "user-session-42"}}
    graph.invoke({"messages": [{"role": "user", "content": "Привіт!"}]}, config)
```

> 💡 Під час першого використання Postgres-checkpointer’ів обов’язково викличте `checkpointer.setup()` для `PostgresSaver` або `await checkpointer.setup()` для `AsyncPostgresSaver`, щоб створити потрібні таблиці.

> 💡 Якщо ви **вручну** створюєте підключення до Postgres і передаєте його в `PostgresSaver` або `AsyncPostgresSaver`, переконайтеся, що задано `autocommit=True` та `row_factory=dict_row` ( `from psycopg.rows import dict_row` ). Повний приклад наведено [тут](https://docs.langchain.com/oss/python/langgraph/add-memory#use-in-production).

**Що саме зберігає checkpointer:**

Checkpointer зберігає **checkpoint tuple**: snapshot збережуваних значень state + службові метадані для навігації по історії виконання. Також він зберігає **writes**, які дозволяють коректно відновлювати виконання (у API є окремі методи `put_writes/aput_writes`).

**Типово всередині є:**

- `thread_id` (до якого потоку належить стан),
- `checkpoint_id` і `parent_checkpoint_id` (ланцюжок/дерево checkpoint’ів; ці назви прийшли на зміну старим `thread_ts/parent_ts`),
- `ts` (час checkpoint), `step` і `source` (службові метадані виконання),
- `writes/pending writes` — записи, пов’язані з кроками/тасками, що допомагають resume/replay.

## Long-term memory: Store API

Long-term memory у LangGraph — це **Store API**: key-value сховище, доступне з будь-якого thread (тобто “пам’ять застосунку/користувача”, а не окремого діалогу). Дані організуються як `(namespace, key)`, де `namespace` — кортеж рядків (ієрархічний шлях), а `key` — ідентифікатор запису в цьому просторі.

**Доступ до store всередині вузла.** Сховище доступне через `runtime.store` або `get_store()` всередині вузла, якщо граф був скомпільований з `store=...`.

```python
from dataclasses import dataclass
from langgraph.runtime import Runtime
from langgraph.graph import MessagesState

@dataclass
class Context:
    user_id: str

def agent_node(state: MessagesState, runtime: Runtime[Context]) -> dict:
    store = runtime.store  # рекомендований спосіб доступу до store
    namespace = (runtime.context.user_id, "preferences")

    store.put(namespace, "prefs", {"language": "uk", "verbosity": "detailed"})

    item = store.get(namespace, "prefs")
    prefs = item.value if item is not None else {"language": "en", "verbosity": "normal"}

    results = store.search(namespace)
    all_values = [r.value for r in results]

    return {"messages": [{"role": "system", "content": f"prefs={prefs}, stored={len(all_values)}"}]}
```

Наведений приклад показує, як **довготривала пам’ять** у LangGraph реалізується через **Store API**, який доступний **поза межами одного thread**. Store передається в граф під час компіляції (`.compile(store=store)`), після чого він стає доступним у виконанні через `runtime.store` (це частина об’єкта `Runtime`: він містить `context`, `store` і службові речі для стрімінгу).

- `Context` — це схема “контексту виконання” (dependency injection). Тут у контексті зберігається `user_id`, щоб **не хардкодити** ідентифікатор користувача в логіці вузла: `runtime.context.user_id` підставляється під час виклику/налаштування графа.
- `namespace = (runtime.context.user_id, "preferences")` — **ієрархічна адреса** (кортеж рядків), яка групує записи за користувачем і типом даних. Далі `store.put(namespace, "prefs", {...})` записує/оновлює JSON-подібний словник у Store за ключем `"prefs"`.
- `store.get(...)` повертає `Item | None`, тому код правильно робить fallback: якщо запису немає, береться дефолт. Значення лежить у `item.value`.
- `store.search(namespace)` повертає список елементів `SearchItem`, тому `all_values = [r.value for r in results]` — це правильний спосіб “дістати дані”. Якщо увімкнено ранжування/семантичний пошук, у результатів може з’являтися `score`.

> 💡 Важливо: **semantic search** у Store вимикається за замовчуванням; щоб `query` у `search(...)` працював як векторний пошук, треба створити store з `index=...`. Інакше `index`-аргументи можуть ігноруватися.

**Ключові операції Store**

| Операція | Метод | Опис |
| --- | --- | --- |
| Запис/оновлення | `store.put(namespace, key, value)` | Створити або оновити запис у namespace. |
| Читання | `store.get(namespace, key)` | Повертає `Item` або `None`, якщо запису немає. |
| Пошук | `store.search(namespace, ...)` | Пошук у namespace (з опціями filter/query залежно від бекенду/індексу). |
| Видалення | `store.delete(namespace, key)` | Видалити запис. |
| Async-аналоги | `aput / aget / asearch / adelete` | Для async сценаріїв. |

## Cross-thread memory: обмін знаннями між сесіями

> **Cross-thread memory** — це здатність агента переносити “сталі” знання між різними сесіями: факти про користувача, уподобання, правила взаємодії, ключові рішення в проєкті.

На відміну від short-term пам’яті (checkpointer), яка “живе” в межах одного `thread_id` і відновлює стан саме цього потоку, cross-thread пам’ять повинна бути **глобально адресованою** та **явно керованою**: що записувати, коли записувати, як ізолювати різних користувачів/тенантів, як довго зберігати. У LangGraph це робиться через **Store API**: key-value сховище з ієрархічним `namespace`, яке передається у граф під час компіляції (`compile(store=...)`) і далі доступне всередині вузлів через `runtime.store`.

Практично cross-thread пам’ять реалізують двома стабільними патернами: **bootstrap** і **consolidation**. *Bootstrap* — на старті кожного нового thread агент підтягує релевантні факти зі Store (наприклад, “ім’я користувача”, “мова”, “рівень деталізації”) і додає їх у контекст як `SystemMessage` або як окремий блок правил. *Consolidation* — наприкінці thread-агент витягує нові сталі знання з діалогу й записує їх у Store, але не “все підряд”: зазвичай запис проходить через фільтр (write-gate), щоб не засмічувати пам’ять і не накопичувати помилки. Для ізоляції використовується `namespace`, який майже завжди включає `user_id`/`org_id`/`tenant_id` та тип даних (наприклад, `("users", user_id, "facts")`).

**Приклад:** **LangGraph Store + cross-thread**

```python
from dataclasses import dataclass
from datetime import datetime, timezone

from langgraph.runtime import Runtime
from langgraph.graph import MessagesState
from langchain_core.messages import SystemMessage

@dataclass
class Context:
    user_id: str

def load_user_context(state: MessagesState, runtime: Runtime[Context]) -> dict:
    store = runtime.store
    user_id = runtime.context.user_id
    
    # namespace_prefix positional-only
    items = store.search(("users", user_id, "facts"), limit=50)
    facts = [it.value for it in items]  # Item.value
    if not facts:
        return {}

    context_msg = "Known facts about this user:\n" + "\n".join(
        f"- {f.get('key', '')}: {f.get('value', '')}" for f in facts
        if f.get("key") and f.get("value")
    )
    return {"messages": [SystemMessage(content=context_msg)]}

def save_learned_facts(state: MessagesState, runtime: Runtime[Context]) -> dict:
    store = runtime.store
    user_id = runtime.context.user_id

    # має повертати [{"key":..., "value":...}, ...]
    new_facts = extract_facts_from_conversation(state["messages"])
    now = datetime.now(timezone.utc).isoformat()

    for fact in new_facts:
        store.put(
            ("users", user_id, "facts"),
            key=fact["key"],
            value={
                "key": fact["key"],
                "value": fact["value"],
                "source": "conversation",
                "updated_at": now,
            },
        )
    return {}
```

Показаний фрагмент реалізує **cross-thread memory** у стилі *bootstrap + consolidation* через **LangGraph Store API**: на старті нового діалогу підтягнути збережені “сталі факти” користувача зі Store і додати їх у контекст, а наприкінці — записати в Store нові факти, які було виявлено в поточній розмові. Ключовий технічний момент: Store доступний всередині вузлів через `runtime.store`, а `user_id` (та інші залежності) приходять через `runtime.context` — це офіційна модель dependency injection у [LangGraph Runtime](https://docs.langchain.com/oss/python/langchain/runtime):

**1.** `Context` **і** `runtime: Runtime[Context]` **.** `Context` — це проста dataclass-схема для **статичного runtime-контексту** (у прикладі — `user_id`). LangGraph автоматично інжектить `Runtime` у вузол, якщо ви додаєте параметр `runtime: Runtime[...]` у сигнатуру функції. Через `runtime.context.user_id` ви отримуєте ідентифікатор користувача **без зберігання його в state**, а через `runtime.store` — доступ до довготривалого сховища.

**2.** `load_user_context`**: bootstrap — завантажити факти на початку thread:**

- `items = store.search(("users", user_id, "facts"), limit=50)` робить пошук у Store **в межах prefix-namespace**. Тут важливо, що в сигнатурі `search(namespace_prefix, /, *, ...)` перший аргумент є **positional-only**, тому він і переданий позиційно, а не як `namespace=...`. Метод підтримує `query`, `filter`, `limit`, `offset` і т. ін.
- `facts = [it.value for it in items]` коректний, бо `Item/SearchItem` у Store повертаються як об’єкти з полями `namespace`, `key`, `value`, `created_at`, `updated_at` (а `value` — це JSON-словник).
- Далі формується `SystemMessage` з переліком фактів і повертається `{"messages": [SystemMessage(...)]}`. Оскільки `MessagesState` — це prebuilt state з ключем `messages` і reducer’ом `add_messages`, повернений список повідомлень буде **додано до історії**, наприкінці історії. Щоб подати факти на початку контексту, їх треба розмістити там під час формування prompt для моделі.

> **Практична порада:** такий system-блок краще робити коротким (2–10 рядків) і включати лише **стабільні** факти (ім’я, мова, стиль відповіді), щоб не перевантажувати контекст.

**3.** `save_learned_facts`**: consolidation — записати нові факти в Store:**

- `new_facts = extract_facts_from_conversation(state["messages"])` — це зовнішня функція-екстрактор, яка *має* повертати список словників виду `{"key": "...", "value": "..."}` (інакше `.put(... key=fact["key"] ...)` впаде).
- `now = datetime.now(timezone.utc).isoformat()` — правильний спосіб фіксувати timestamp у UTC.
- `store.put(("users", user_id, "facts"), key=fact["key"], value={...})` записує (або оновлює) елемент у Store за парою `(namespace, key)`. Саме така модель “namespace + key + value” є базовою абстракцією Store (в reference вона навіть оформлена як `PutOp`).
- Функція повертає `{}`: це означає, що вона **не змінює state напряму** (жодних нових повідомлень), а робить лише side-effect у Store.

> 💡 **Практична порада:** у production майже завжди додають **write-gate** (політику запису), щоб не зберігати “все підряд” і не накопичувати помилки summarization/галюцинації. Для критичних фактів — підтвердження або валідація.

**4. Чому namespace саме** `("users", user_id, "facts")` **.** Namespace у Store — це ієрархічний шлях (кортеж), який працює як “каталог”: він групує дані за користувачами й типами знань. Для ізоляції застосунок має отримувати `user_id` із довіреного контексту та перевіряти права доступу. Самі елементи Store теж містять `namespace` та `key`, і ці поля частина контракту `Item`.

**5. Важливий нюанс про semantic search.** В цьому разі `search(...)` тут використовується як “перебір по namespace”. Якщо ви захочете робити `search(..., query="...")` як **семантичний (vector) пошук**, Store має бути створений з індексом/embeddings. Інакше параметри індексації можуть [ігноруватися бекендом](https://langchain-mongodb.readthedocs.io/en/latest/langgraph_store_mongodb/base/langgraph.store.mongodb.base.MongoDBStore.html) (“якщо store не ініціалізовано з індексацією — `index` буде проігноровано”).
