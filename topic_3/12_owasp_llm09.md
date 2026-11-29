# OWASP LLM09:2026 — Vector and Embedding Weaknesses

OWASP Top 10 for LLM Applications (версія 2026, серпень 2026 року) включає окрему категорію LLM09: Vector and Embedding Weaknesses. Ця категорія описує вразливості, пов’язані із генерацією, зберіганням та витягуванням embeddings у RAG-системах та інших LLM-застосунках.

## Основні ризики для vector store

Наведені нижче формулювання походять із [LLM08:2025](https://genai.owasp.org/llmrisk/llm082025-vector-and-embedding-weaknesses/).

- **Unauthorized Access & Data Leakage:** недостатні або помилкові контролі доступу до векторного сховища/чанків можуть призвести до несанкціонованого retrieval і розкриття чутливих даних (PII, внутрішні документи, proprietary інформація).
- **Cross-Context Information Leaks & Federation Knowledge Conflict:** витоки контексту між користувачами/контекстами (зокрема в multi-tenant системах зі спільною векторною БД) та конфлікти знань при федерації джерел, коли різні джерела (або “старі знання” моделі) суперечать новим retrieved-даним.
- **Embedding Inversion Attacks:** спроби відновити значущу частину вихідного тексту/даних з embeddings (інверсія embedding), що компрометує конфіденційність.
- **Data Poisoning Attacks:** навмисне або випадкове “отруєння” даних, що потрапляють у retrieval (через індексацію, імпорт, незавірені провайдери тощо), внаслідок чого модель отримує маніпулятивний контекст і генерує спотворені результати.
- **Behavior Alteration:** retrieval-augmentation може змінювати поведінку базової моделі (навіть якщо зростає фактологічність), наприклад, погіршуючи інші якості відповіді залежно від домену/контексту.

У редакції [LLM09:2026](https://genai.owasp.org/llm2026/llm092026-vector-and-embedding-weaknesses/) OWASP зосереджується на ризиках, які залежать від embeddings і механіки пошуку за схожістю. Поряд із порушеннями контролю доступу, інверсією embeddings і отруєнням на етапі retrieval у ній виділено порушення доступності пошуку (retrieval jamming), виявлення наявності документа в індексі, отруєння семантичного кешу та дедуплікації, а також отруєння мультимодальних embeddings. Непряму prompt injection через retrieved-контент описано в LLM01:2026, а отруєння embedding-моделі під час навчання — в LLM05:2026.

## Рекомендації для захисту RAG/vector систем

Таблиця поєднує рекомендації LLM09:2026 і практичні доповнення для застосунку, зокрема TLS та TTL.

| Рекомендація | Що робити | Як реалізувати |
| --- | --- | --- |
| Access Control | Впровадити ACL на рівні документів/chunks | metadata filter у кожному query; server-side enforcement |
| Input Sanitization | Перевіряти документи перед індексацією | Content filtering, prompt injection detection |
| Tenant Isolation | Ізолювати дані різних tenant’ів | Перевірений сервером `tenant_id` filter усередині запиту до індексу; окремі індекси для чутливих даних |
| Encryption | Шифрувати embeddings at rest та in transit | Disk encryption, TLS для API |
| Monitoring | Моніторити аномальні patterns у retrieval | Logging queries, alerting on unusual access |
| TTL / Retention | Видаляти застарілі дані | Видалення embeddings після видалення джерела в установлений строк; TTL як додаткова політика |
| Audit trail | Логувати всі операції з vector store | Незмінний журнал retrieval: tenant scope, query, ID результатів і scores |

## Чеклист безпеки vector store (за OWASP LLM09 і практичними доповненнями)

- Сервер визначає і перевіряє tenant scope та права на рівні чанків, а фільтри діють під час запиту до індексу.
- Документи перевіряються на prompt injection перед індексацією.
- Embedding model використовує validated, trusted inputs.
- Усі retrieval-операції логуються з tenant scope, query, ID результатів і scores.
- Застосовується TTL для автоматичного видалення застарілих даних.
- Rate limiting обмежує можливості масового вилучення (exfiltration) через retrieval API.
- Embeddings зашифровані at rest; API захищений TLS.
- Регулярний аудит доступу та перегляд retention policies.
