# Векторні бази даних

> 💡 **Vector database (або “vector search engine”)** — це клас систем, які роблять одну ключову річ дуже добре: зберігають embedding-вектори та швидко знаходять найближчі до запиту вектори (nearest neighbor/similarity search).

На практиці це означає, що будь-який контент (текст, зображення, аудіо, код) спочатку перетворюється ембеддером на вектор фіксованої розмірності, і далі пошук стає задачею геометрії: “знайди точки в просторі, які найближчі до точки запиту”. У класичних реляційних БД та key-value системах основа пошуку — це точні збіги та індекси на значеннях (B-tree, hash), а в full-text пошуку (BM25) — статистика термінів у документах і запиті. Векторний пошук принципово інший: він працює не зі словами, а з відстанями/схожістю між векторами, і саме це дає семантичну здатність знаходити “про те саме”, навіть коли слова різні.

![Перетворення зображень на embeddings і зберігання їх у векторній базі](images/09_vector_search.png)

[*Джерело*](https://www.altexsoft.com/blog/vector-database/)

На великих масивах точний kNN може бути дорогим, тому векторні БД часто використовують approximate nearest neighbor (ANN), тобто наближений пошук. Залежно від системи й розміру вибірки також доступний точний пошук. Сенс ANN у тому, що система будує індекс, який дозволяє дуже швидко “звузити” простір пошуку до невеликої підмножини кандидатів. Найпоширеніша сім’я індексів сьогодні — HNSW (графова структура), а також IVF/IVF-PQ та квантізація (коли важливо зменшити пам’ять). Це створює типову інженерну тріаду: вам потрібно налаштовувати компроміс між latency, recall та footprint. Умовно кажучи, ви можете зробити пошук “майже як exact”, але платитимете часом/пам’яттю; або зробити дуже швидко й дешево, але втратити частину релевантних сусідів. Саме тому векторні системи часто дають параметри на кшталт `ef_search`, `M`, `nprobe`, `hnsw_ef`, які впливають на якість/швидкість.

Окремий нюанс, який часто ламає інтерпретацію результатів: система може повертати або similarity score (де більше — краще), або distance (де менше — краще). Cosine similarity і cosine distance — не одне й те саме, і в різних клієнтських бібліотеках можна побачити різні формати. Крім того, cosine зазвичай інтерпретується найпростіше, коли вектори нормалізовані; для векторів, нормалізованих до одиничної довжини, dot product дорівнює cosine similarity. Через це в production-пайплайні завжди важливо уніфікувати шкалу: що саме ви отримали, який напрямок “краще”, чи треба перетворювати distance → similarity і як це впливає на пороги, reranking та цитування.

Сучасні vector DB майже ніколи не обмежуються “просто зберегти вектори”. Для RAG вирішальними стають метадані (payload) та фільтри. Реальний retrieval майже завжди має умови доступу (tenant_id, access_level), тип документу, мову, часовий діапазон, джерело, версію, а іноді й складніші обмеження. Тому сильні векторні системи дозволяють робити filtering під час запиту, а не постфактум. Далі йде наступний практичний еволюційний крок: гібридний пошук. Вектори чудово ловлять семантику, але іноді програють у точному keyword-збігу (імена, коди, артикли, специфічні терміни). Тому багато платформ підтримують hybrid: поєднання dense-векторів і sparse/keyword сигналів (BM25 або sparse-вектори), а результати зводяться через fusion. У RAG це часто дає стабільніше покриття й менше “провалів”.

У підсумку, vector database — це не просто “де зберігати embeddings”, а ключова частина retrieval-інфраструктури, де важливо розуміти, який індекс використовується, яку метрику і яку шкалу результатів ви отримуєте, чи підтримуються фільтри під час пошуку, чи потрібен hybrid, і як ця система буде поводитися під навантаженням та оновленнями. У RAG це прямо впливає на якість відповідей, стабільність, вартість і керованість, бо retrieval — це перший “воротар” істини до LLM.

## ChromaDB

![Огляд ChromaDB та прикладів її застосування](images/09_chroma.png)

[ChromaDB](https://docs.trychroma.com/docs/overview/introduction) — open-source векторна база даних, орієнтована на “local-first” сценарії та швидку інтеграцію в RAG-застосунки. Вона може працювати як embedded компонент у тому ж процесі, що й застосунок (через PersistentClient з даними на диску), або як окремий сервер у client-server режимі (CLI chroma run --path ... + підключення клієнтом HttpClient).

[*Джерело*](https://towardsdev.com/chroma-vector-db-for-ai-development-a-complete-guide-64e8098f5cd5)

Дані в Chroma організовані в **collections**: кожен запис має `id`, може містити `document` (текст), `metadata` (payload) і/або `embeddings` (вектори). Колекція підтримує `add/get/query/update/delete`, а результат запитів можна розширювати параметром `include`, який дозволяє повертати, зокрема, `documents`, `metadatas`, `embeddings`, `uris`, `distances` (ідентифікатори повертаються завжди).

Критично важлива для RAG властивість — можливість “прикріпити” до колекції **embedding function**. Тоді при `query_texts=...` Chroma автоматично ембедить запит і виконає similarity search; якщо колекція не має embedding function, потрібно передавати `query_embeddings` вручну. Якщо власну функцію не вказати під час створення колекції в Python, Chroma зазвичай використовує `DefaultEmbeddingFunction`. Для OpenAI є готова `OpenAIEmbeddingFunction`, яка бере API-ключ з environment variable (дефолт — `CHROMA_OPENAI_API_KEY`, але можна вказати іншу змінну через `api_key_env_var`).

У локальному однонодовому Chroma пошук виконується через ANN-індекс HNSW. Distributed Chroma та Chroma Cloud використовують SPANN. Метрика простору задається параметром `space`, який визначає як саме розуміти “близькість”: підтримуються `l2`, `cosine`, `ip` (inner product). У версіях 1.0+ рекомендовано задавати це через `configuration={"hnsw": {"space": "cosine"}}`; legacy-налаштування через `metadata={"hnsw:space": "cosine"}` залишені для сумісності, але вважаються застарілими.

Для production-логіки retrieval важливо, що Chroma підтримує фільтрацію **до** ранжування векторами. Для метаданих використовується `where` з операторами порівняння та логіки (типово `$eq`, `$ne`, `$gt`, `$gte`, `$lt`, `$lte`, `$in`, `$nin`, а також композиція через `$and` і `$or`). Окремо доступна фільтрація по вмісту документа через `where_document`: full-text умови `$contains` / `$not_contains` та регулярні вирази `$regex` / `$not_regex`. Це дозволяє реалізувати permission-aware retrieval (ACL), multi-tenant відбір та “гібридні” обмеження (спершу жорстко обмежити кандидатів фільтрами, потім виконати vector similarity).

**Приклад.** **Ініціалізація ChromaDB (PersistentClient) та базовий векторний пошук.**

```python
import os

import chromadb
import chromadb.utils.embedding_functions as embedding_functions

# -----------------------------
# Embedded + persistence on disk
# -----------------------------
client = chromadb.PersistentClient(path="./chroma_db")

openai_ef = embedding_functions.OpenAIEmbeddingFunction(
    api_key_env_var="OPENAI_API_KEY",
    model_name="text-embedding-3-small",
)

collection = client.get_or_create_collection(
    name="knowledge_base",
    embedding_function=openai_ef,
    configuration={"hnsw": {"space": "cosine"}},
)

collection.add(
    ids=["doc1", "doc2", "doc3"],
    documents=[
        "LangGraph supports stateful graph execution with checkpoints.",
        "Plan-and-execute separates planning from execution for reliability.",
        "Vector databases store embeddings for efficient similarity search.",
    ],
    metadatas=[
        {"source": "docs", "topic": "langgraph", "access_level": "public"},
        {"source": "docs", "topic": "planning", "access_level": "public"},
        {"source": "docs", "topic": "vectors", "access_level": "internal"},
    ],
)

results = collection.query(
    query_texts=["How does planning work in agents?"],
    n_results=3,
    where={"access_level": "public"},
    include=["documents", "metadatas", "distances"],
)

for doc, meta, dist in zip(
    results["documents"][0],
    results["metadatas"][0],
    results["distances"][0],
):
    print(f"[distance={dist:.4f}] {doc[:80]}... | {meta}")

# -----------------------------
# Compound metadata filters
# -----------------------------
results_acl = collection.query(
    query_texts=["stateful execution checkpoints"],
    n_results=5,
    where={
        "$and": [
            {"access_level": "public"},
            {"topic": {"$in": ["langgraph", "planning"]}},
        ]
    },
    include=["documents", "metadatas", "distances"],
)

# -----------------------------
# Document-content filtering (where_document)
# -----------------------------
results_doc_filter = collection.query(
    query_texts=["retrieval reliability"],
    n_results=5,
    where={"access_level": "public"},
    where_document={"$contains": "execution"},
    include=["documents", "metadatas", "distances"],
)
```

**Приклад. Client-server mode**

```python
import chromadb

# -----------------------------
# Client-server mode (separate process)
# -----------------------------
# CLI (shell):
#   chroma run --path /db_path
#
# Python:
server_client = chromadb.HttpClient(host="localhost", port=8000)
server_collection = server_client.get_or_create_collection(
    name="knowledge_base",
    configuration={"hnsw": {"space": "cosine"}},
)
```

**Що виконує код, представлений вище:**

- Імпорти підключають [Chroma](https://docs.trychroma.com/docs/run-chroma/clients) та модуль з готовими embedding-функціями. Далі створюється `PersistentClient(path="./chroma_db")` — це локальний (embedded) режим із збереженням даних на диск у вказану директорію, щоб колекції переживали перезапуски застосунку. `OpenAIEmbeddingFunction(...)` задає, як Chroma буде автоматично будувати embeddings для текстів/запитів, беручи ключ із змінної середовища. Колекція `get_or_create_collection(...)` відкриває або створює сховище, а `configuration={"hnsw": {"space": "cosine"}}` налаштовує метрику векторного простору для індексу HNSW (cosine). Далі `collection.add(...)` додає документи разом із метаданими, а `collection.query(...)` робить семантичний пошук із ACL-фільтром `where={"access_level": "public"}` та повертає (через `include`) тексти, метадані і відстані. Цикл `for ... zip(...)` просто красиво друкує top-результати: фрагмент документа, його метадані та значення distance (у Chroma менша відстань означає ближчий результат за обраною метрикою).
- **Блок “Compound metadata filters”.** Тут показано складніший `where`, де використовується логічний оператор `$and`: обидві умови мають виконуватись одночасно (публічний доступ і тема з переліку). Оператор `"$in"` дозволяє перевіряти, що поле `topic` входить у заданий список значень.
- **Блок “Document-content filtering (where_document)”.** Окрім фільтрів по метаданих (`where=...`), Chroma дозволяє відфільтрувати записи за вмістом самого документа через `where_document`. У прикладі використано `{"$contains": "execution"}` — тобто залишаються лише ті документи, в тексті яких є цей підрядок.
- **Блок “Client-server mode (separate process)”.** У цьому режимі Chroma запускається окремим процесом командою `chroma run --path /db_path`, а застосунок під’єднується до нього через `chromadb.HttpClient(host="localhost", port=8000)`. Після підключення робота з колекцією така сама (`get_or_create_collection(...)`), але дані і індекси живуть у серверному процесі, а клієнт лише надсилає запити.

> ☝️ Отже, ChromaDB покриває все, що потрібно для базового RAG: зберігання документів із метаданими, автоматичне ембедування, семантичний пошук і фільтрацію до ранжування. Завдяки двом режимам роботи її зручно використовувати і для локальних прототипів, і як окремий сервіс.

> 💡 **Додатковий матеріал**
>
> **Нижче розглянуто Qdrant — векторну базу, орієнтовану на production:** з розширеною фільтрацією за метаданими, гібридним пошуком і масштабуванням у кластері. Блок допоможе порівняти інструменти для складніших систем, а для роботи в курсі достатньо ChromaDB.

## Qdrant

Qdrant — це open-source векторна база даних і рушій семантичного пошуку, написаний на Rust, який з самого початку проєктувався як “production-ready” сервіс для зберігання, пошуку та керування **points**: векторів із додатковим **payload** (метаданими). Саме “вектори + payload” — ключова відмінність: система не просто знаходить найближчі embeddings, а робить це разом із бізнес-обмеженнями (тенант, доступ, дата, категорія, географія), тобто підтримує “vector search з фільтрами” як першу класову можливість.

Архітектурно робота відбувається в межах **collections**. При створенні колекції задаються розмірність вектора та метрика (cosine / dot / euclid; також є Manhattan з певних версій). Для cosine Qdrant робить оптимізацію: нормалізує вектор під час вставки, а на етапі пошуку порівняння зводиться до швидкої dot-операції (SIMD), що дає високу пропускну здатність на CPU. Для прискорення пошуку використовується ANN-індексація (зокрема HNSW), яка будує граф близьких векторів і дозволяє швидко знаходити “майже k-найближчих” замість повного перебору.

Сильна сторона Qdrant у RAG-сценаріях — **rich payload filtering** і правильна індексація під фільтри. Qdrant розділяє “векторний індекс” та “payload-індекси”: перший прискорює kNN, а другі прискорюють відбір кандидатів і дають системі змогу планувати запит залежно від кардинальності фільтра (скільки записів лишається після умов). Це важливо, бо в реальній системі retrieval майже завжди “permission-aware”: спочатку обмежується доступне (tenant_id, access_level), а вже потім ранжується за близькістю. Крім простих умов `match`, доступні числові діапазони, складні композиції (`must/should/must_not`), а також спеціальні типи умов: геофільтри й **nested**-фільтри для масивів об’єктів, коли важливо перевіряти умови “в межах одного елемента масиву”, а не по всьому документу загалом.

Окремий напрям розвитку — **гібридний пошук** (dense + sparse) і “універсальний” Query API. Qdrant підтримує **sparse vectors** як формат для keyword-сигналу (у sparse-вектора немає фіксованої довжини; зберігаються лише ненульові індекси/значення), а в hybrid-режимі можна виконувати кілька prefetch-запитів до різних named-векторів (наприклад, dense і sparse) та зводити результати через RRF (Reciprocal Rank Fusion). Це дозволяє поєднати семантичну “м’якість” embeddings з точністю термінів, що часто критично для технічних текстів, ідентифікаторів, назв і помилок.

З точки зору інтерфейсів Qdrant надає REST і gRPC API; у типовому Docker-запуску REST доступний на 6333, gRPC — на 6334, а також є Web UI на `/dashboard`. Для розробки зручно, що Python-клієнт підтримує **local mode** без окремого сервера: `QdrantClient(":memory:")` піднімає in-memory інстанс у межах процесу, а `QdrantClient(path="...")` дає локальну персистентність на диск.

Для production-експлуатації важливі операційні можливості. Qdrant підтримує **snapshots** як tar-архіви даних і конфігурації колекції на конкретному вузлі в конкретний момент часу; у distributed-кластері снапшоти робляться для кожного вузла окремо. Масштабування досягається через **sharding** (розбиття колекції на шарди між вузлами) та **replication** (реплікація шардів для відмовостійкості). У кластері реплікація підвищує надійність, бо кілька копій шарда рознесені по різних вузлах; за відмови одного вузла дані можуть лишатись доступними через репліки.

**Приклад мінімального циклу роботи з Qdrant:**

```python
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)
from langchain_openai import OpenAIEmbeddings

COLLECTION = "knowledge"

# Local mode: in-memory (for prototyping/testing).
# For server mode: QdrantClient(url="http://localhost:6333")
client = QdrantClient(":memory:")

# OpenAI embeddings: text-embedding-3-small -> 1536 dims by default.
embedder = OpenAIEmbeddings(model="text-embedding-3-small")

client.create_collection(
    collection_name=COLLECTION,
    vectors_config=VectorParams(
        size=1536,
        distance=Distance.COSINE,
    ),
)

texts = [
    "Memory poisoning occurs when malicious data enters the vector store.",
    "Checkpointers save state snapshots for recovery and debugging.",
    "Reranking uses cross-encoders to improve retrieval precision.",
]
vectors = embedder.embed_documents(texts)

points = []
for i, (text, vec) in enumerate(zip(texts, vectors)):
    points.append(
        PointStruct(
            id=i,
            vector=vec,
            payload={
                "text": text,
                "source": "lecture",
                "tenant_id": "tenant-A",
                "access_level": "public",
            },
        )
    )

client.upsert(
    collection_name=COLLECTION,
    points=points,
)

query_vec = embedder.embed_query("How to protect against memory attacks?")

query_filter = Filter(
    must=[
        FieldCondition(
            key="tenant_id",
            match=MatchValue(value="tenant-A"),
        ),
        FieldCondition(
            key="access_level",
            match=MatchValue(value="public"),
        ),
    ]
)

results = client.query_points(
    collection_name=COLLECTION,
    query=query_vec,
    limit=3,
    query_filter=query_filter,
    with_payload=True,
)

for p in results.points:
    print(f"[score={p.score:.4f}] {p.payload['text'][:80]}...")
```

Показаний вище фрагмент коду показує повний мінімальний цикл роботи з Qdrant: створення сховища, індексація текстів як векторів із метаданими (payload), а потім пошук за вектором запиту з одночасною фільтрацією по payload.

На початку імпортується `QdrantClient` і типи моделей Qdrant (`VectorParams`, `PointStruct`, `Filter`, `FieldCondition`, `MatchValue`, `Distance`). Вони потрібні, щоб описати параметри колекції (розмірність і метрика), структуру точки (id + vector + payload) і умови фільтрації. Далі імпортується `OpenAIEmbeddings` з LangChain — це зручна обгортка, яка перетворює тексти на embedding-вектори; `client = QdrantClient(":memory:")` запускає Qdrant у **local mode** “в пам’яті” — без окремого сервера, що зручно для прототипування і тестів; у production зазвичай використовують підключення до сервера за URL на кшталт `http://localhost:6333`. Такий local mode прямо підтримується Python-клієнтом Qdrant; `embedder = OpenAIEmbeddings(model="text-embedding-3-small")` задає модель ембеддингу. Далі при створенні колекції вказано `size=1536` — це розмірність вектора для `text-embedding-3-small` за замовчуванням у документації [OpenAI embeddings](https://developers.openai.com/api/docs/guides/embeddings), тому розмірність у `VectorParams` має з нею збігатися; `client.create_collection(...)` створює колекцію (аналог таблиці/індексу) з параметрами векторів: розмірність і метрика. `Distance.COSINE` задає косинусну схожість для скорингу. У серверному режимі цю метрику використовує також векторний індекс. У наведеному local mode клієнт обчислює схожість без серверного HNSW.

Далі формується список текстів `texts`, а `vectors = embedder.embed_documents(texts)` перетворює кожен текст у embedding-вектор. Після цього будується масив `points`: кожна точка (`PointStruct`) має числовий `id`, сам `vector` і `payload` — словник метаданих. Payload тут використовується як практична “бізнес-розмітка”: `tenant_id` і `access_level` для multi-tenant та ACL, `source` для походження, `text` як зручне зберігання первинного тексту поруч із вектором (щоб одразу повертати його в результатах). Концептуально в Qdrant дані зберігаються як **points** (вектор + payload), і саме з такими об’єктами працюють операції insert/search; `client.upsert(...)` вставляє (або оновлює) ці точки в колекції `knowledge`. Це типова операція для індексації: якщо точка з таким `id` вже була, вона буде оновлена; якщо ні — створена.

Пошуковий запит “How to protect against memory attacks?” також ембедиться: `query_vec = embedder.embed_query(...)`. Далі формується `query_filter`: це фільтр Qdrant, який каже “враховувати лише точки, де `tenant_id == tenant-A` і `access_level == public`”. У Qdrant фільтр складається з умов (`FieldCondition`) і комбінується списками `must/should/must_not` (тут використано `must`, тобто обидві умови мають виконатись). Це і є payload filtering, який дозволяє робити permission-aware retrieval; `client.query_points(...)` виконує власне пошук: він бере `query=query_vec`, обмежує видачу `limit=3`, застосовує `query_filter` і (важливо) просить повертати payload через `with_payload=True`. Параметри `with_payload/with_vectors` у Qdrant потрібні, щоб контролювати, що саме повертати у відповіді (і не передавати зайві дані).

На завершення цикл `for p in results.points:` друкує результат: `p.score` — це числовий score, за яким Qdrant ранжує знайдені точки (для обраної в прикладі `Distance.COSINE` більший score означає більшу схожість), а `p.payload["text"]` витягує текст, який ви зберегли в payload, щоб показати зміст знайденого фрагмента.

Отже, код демонструє “класичний” RAG-підхід із Qdrant — **зберігаємо embeddings + payload**, робимо **vector search**, і одночасно накладаємо **ACL/tenant-фільтри**. Для фактичної ізоляції сервер має визначати ці фільтри за автентифікованим контекстом і застосовувати їх до кожного запиту.

> ☝️ Qdrant варто розглядати, коли RAG-система виходить за межі прототипу і потребує складних фільтрів доступу, гібридного пошуку та відмовостійкості.
