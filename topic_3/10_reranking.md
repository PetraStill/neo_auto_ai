# Reranking: підвищення точності retrieval

> 💡 **Додатковий матеріал**
>
> **Нижче розглянуто reranking** — додаткове уточнення результатів пошуку, під час якого знайдені векторним пошуком кандидати переоцінюються точнішою моделлю. Блок допоможе підвищити точність retrieval у складніших RAG-системах, а для роботи в курсі достатньо базового векторного пошуку.

Similarity search у векторній БД майже завжди робиться через **bi-encoder**: запит і документ кодуються **окремо** в два embeddings, після чого система швидко рахує близькість (cosine/L2/dot) і повертає top-k. Це дуже швидко й добре масштабується, але має фундаментальне обмеження: коли запит і документ “зустрічаються” лише на етапі простої метрики між двома векторами, модель не може явно перевірити тонкі відповідності на рівні фраз, заперечень, умов, причинно-наслідкових зв’язків та контекстних уточнень. Саме тому на практиці перший етап retrieval часто дає хороший **recall** (знайшли “щось поруч”), але не гарантує високий **precision** (це саме те, що треба).

**Reranking** додає другий етап, де кандидатні документи оцінюються точніше: **cross-encoder** (або rerank-модель/LLM) отримує **пару (query, document)** разом і повертає новий score. На відміну від бі-енкодера, крос-енкодер “бачить” взаємодію токенів запиту й документа в одному проході, тому краще відрізняє справді релевантні фрагменти від “семантично схожих, але не по суті”. У термінах retrieval-інженерії це зазвичай оформлюють як двоступеневий конвеєр: перший етап дає широку вибірку кандидатів швидко, другий — перебудовує порядок і відсікає зайве, але працює вже на невеликому списку.

![Конвеєр RAG з reranking між первинним пошуком і генерацією](images/10_reranking_pipeline.png)

[*Джерело*](https://medium.com/@sahin.samia/what-is-reranking-in-retrieval-augmented-generation-rag-ee3dd93540ee)

Практично це виглядає так: спочатку векторна БД повертає, наприклад, 20–50 документів/чанків (або більше, якщо корпус “шумний”), а reranker зводить їх до 3–5 найкращих. Перевага тут не лише в точності відповіді: кращий контекст на вході LLM може зменшити кількість галюцинацій, менше “відповідей по сусідніх темах” і меншу потребу в додаткових ітераціях (rewrite/повторний retrieval). Ціна — додаткова латентність, бо reranker має обробити k пар (query+doc); саме тому reranking майже ніколи не роблять по всьому індексу, а тільки по short-list з першого етапу.

Для реалізації reranking у сучасних RAG-системах є два типово зручні варіанти. Перший — локальний легкий cross-encoder reranker, наприклад, [**FlashRank**](https://reference.langchain.com/python/langchain-community/document_compressors/flashrank_rerank/FlashrankRerank), який спеціально оптимізований під “останню милю” retrieval і має маленькі моделі з хорошою точністю. FlashRank прямо наводить лінійку моделей (від дуже маленьких до більш точних) і підкреслює, що **max_length** треба підбирати під реальну довжину “query + passage”, бо завищений `max_length` (наприклад 512 замість потрібних 128–256) прямо погіршує швидкість. Другий — хмарні rerank-ендпоїнти, наприклад **Cohere Rerank**, де сервіс приймає `query` і список `documents`, повертає відсортований список за релевантністю; у Cohere це окремий Rerank API, а в актуальних моделях є різні “профілі” (наприклад, v4 fast/pro, v3.5, англомовні/мультимовні).

```python
from flashrank import Ranker, RerankRequest

# Для англомовного reranking часто обирають MiniLM v2 як "best precision"
# при малому розмірі
# (модельний ряд і рекомендації описані в FlashRank README).
ranker = Ranker(
    model_name="ms-marco-MiniLM-L-12-v2",
    max_length=256,
    cache_dir="./flashrank_cache",
)

candidates = [
    {"id": "doc1", "text": "Plan-and-execute separates planning from execution."},
    {"id": "doc2", "text": "Vector databases store embeddings for semantic search."},
    {"id": "doc3", "text": "Reranking improves precision using cross-encoders."},
    {"id": "doc4", "text": "Python is a popular programming language."},
]

query = "How does reranking improve RAG quality?"

req = RerankRequest(
    query=query,
    passages=[{"id": c["id"], "text": c["text"]} for c in candidates],
)

reranked = ranker.rerank(req)

for item in reranked:
    score = float(item["score"])
    text = item["text"]
    print(f"[score={score:.4f}] {text[:60]}...")
```

FlashRank також має мультимовний варіант `ms-marco-MultiBERT-L-12` (помітно більший), а загальна рекомендація проста: як тільки корпус або мова змінюються, модель reranker і `max_length` треба підбирати під дані, бо reranking — це “дорогий” етап і його ефективність критична.

У LangChain reranking часто підключають як “компресію” контексту: базовий retriever дістає багато кандидатів, а `ContextualCompressionRetriever` пропускає їх через reranker-компресор і повертає тільки top-n. Для FlashRank це робиться через `FlashrankRerank`, для Cohere — через `CohereRerank`; у документації LangChain показано саме обгортання базового retriever у `ContextualCompressionRetriever`.

```python
try:
    from langchain_classic.retrievers.contextual_compression import (
        ContextualCompressionRetriever,
    )
except ImportError:
    from langchain.retrievers import ContextualCompressionRetriever

from langchain_community.document_compressors import FlashrankRerank

# base_retriever має бути вашим retriever'ом з vector DB
# напр.: vector_store.as_retriever(search_kwargs={"k": 20})
compressor = FlashrankRerank(
    model="ms-marco-MiniLM-L-12-v2",
    top_n=5,
)

compression_retriever = ContextualCompressionRetriever(
    base_compressor=compressor,
    base_retriever=base_retriever,
)

docs = compression_retriever.invoke("How does reranking work?")
```

Для Cohere важливо, що **model є обов’язковим параметром** у rerank-викликах/інтеграціях, і LangChain окремо на цьому наголошує. У Cohere також описано, що для кожного документа в rerank-запиті по суті враховуються токени **query + document**, і якщо вони перевищують контекстне вікно на документ, сервіс може обробляти кілька фрагментів залежно від моделі та API. У Rerank API v2 довгі документи також обрізаються за `max_tokens_per_doc` (за замовчуванням 4096), тож довжину кандидатних чанків варто контролювати.

```python
try:
    from langchain_classic.retrievers.contextual_compression import (
        ContextualCompressionRetriever,
    )
except ImportError:
    from langchain.retrievers import ContextualCompressionRetriever

from langchain_cohere import CohereRerank

# Можна використовувати v4.0 fast/pro або новішу v5.0 fast/pro (вибір — за балансом latency/quality).
reranker = CohereRerank(
    model="rerank-v4.0-fast",
    top_n=5,
)

compression_retriever = ContextualCompressionRetriever(
    base_compressor=reranker,
    base_retriever=base_retriever,
)

docs = compression_retriever.invoke("How does reranking improve RAG quality?")
```

З інженерної точки зору reranking варто розглядати як “quality gate” між retrieval і генерацією: він не замінює хороший chunking або правильні фільтри доступу в vector DB, але може підвищити точність того, що потрапляє в контекст LLM. Найкращий ефект зазвичай дає комбінація: (а) широкий recall з векторної БД (і, за потреби, hybrid), (б) rerank top-k з контрольованою довжиною кандидатів, (в) фінальна генерація з цитуванням/перевіркою підтримки тверджень.
