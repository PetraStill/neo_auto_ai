# Журнал змін — Wrapper для tools

Перевірено 28 листопада 2026 року. Локальне середовище: Python 3.14.7, HTTPX 0.29.0, Tenacity 9.2.1, pytest 9.2.0, Pydantic 2.14.4, langchain-core 1.8.5 і LangSmith 0.16.2. HTTP-приклади використовували підмінний транспорт.

## 1. Межі тайм-аутів

- **Було** → read обмежував лише перший байт, write — увесь запит, pool згадувався лише для AsyncClient, а `httpx.Timeout` описано як загальний дедлайн. Параметр `timeout` синхронної обгортки не використовувався.
- **Стало** → визначено межі чотирьох фаз HTTPX. Додано окремий дедлайн одного асинхронного виклику через `asyncio.timeout()`. Пояснено межі для всього циклу повторів, кооперативне скасування й поведінку Requests. Прибрано невикористаний параметр обгортки та універсальні діапазони затримок.
- **Чому** → read і write обмежують очікування чергового фрагмента, pool — отримання з’єднання. Скалярне значення HTTPX розподіляється на фази. Загальний дедлайн потребує окремої межі, а локальне скасування може не зупинити серверну дію. Локально перевірено передавання чотирьох фаз і скасування асинхронної корутини в підмінному транспорті.
- **Джерело** → [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/), [Requests — Timeouts](https://requests.readthedocs.io/en/latest/user/advanced/#timeouts), [Python 3.14 — asyncio Timeouts](https://docs.python.org/3.14/library/asyncio-task.html#timeouts).

## 2. Умови повтору, спроби та фінальний виняток

- **Було** → приклад повторював усі `TimeoutException` і `HTTPStatusError`, а коментар обмежував їх мережею та 5xx. Першу паузу експоненційного backoff наведено як 2 секунди. У коді з `reraise=True` очікувався `RetryError`, а фінальне пояснення стверджувало, що типовий режим піднімає первинний виняток.
- **Стало** → предикат повторює лише `ConnectTimeout`, `ReadTimeout` та 502/503/504 без `Retry-After` для читання погоди. 429 і вибрані відповіді із `Retry-After` передаються застосунку. Виправлено ряд пауз, уточнено `stop_after_delay` і `stop_before_delay`, `max_attempts` рахує першу спробу, задокументовано обидва режими фінального винятку.
- **Чому** → `raise_for_status()` охоплює також неуспішні відповіді поза 5xx, зокрема 302. Tenacity перевіряє політику після спроби. `stop_before_delay` ураховує заплановану паузу й не скасовує вже запущену спробу. Локально повторювані випадки дали два запити при успіху другої спроби, решта протестованих статусів — один. Після трьох тайм-аутів з `reraise=True` отримано `ReadTimeout`, а без нього після вичерпання політики — `RetryError`.
- **Джерело** → [HTTPX — QuickStart, Response Status Codes](https://www.python-httpx.org/quickstart/#response-status-codes), [HTTPX — Exceptions](https://www.python-httpx.org/exceptions/), [Tenacity — Error Handling and Callbacks](https://tenacity.readthedocs.io/en/latest/#error-handling), [Tenacity — реалізація stop](https://github.com/jd/tenacity/blob/main/tenacity/stop.py), [Tenacity — реалізація wait](https://github.com/jd/tenacity/blob/main/tenacity/wait.py), [RFC 6585, §4 — 429](https://www.rfc-editor.org/rfc/rfc6585#section-4), [RFC 9110, §10.2.3 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3).

## 3. Повтор операції зі зміною стану

- **Було** → декоратор автоматично повторював `send_email` після мережевих помилок, а приклади походили від невизначених `db` та `email_client`.
- **Стало** → виконуваний приклад повторів працює для читання. Для надсилання листа пояснено сценарій втраченої відповіді й ризик дублювання. Уточнено перевірку стану, повтор із тим самим ключем за підтримки дедуплікації та сумарні спроби SDK і обгортки.
- **Чому** → тайм-аут читання, розрив зв’язку або деякі серверні помилки можуть настати після побічного ефекту. Без підтвердженої ідемпотентності або відомого статусу повтор може ще раз виконати дію.
- **Джерело** → [RFC 9110, §9.2.2 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2), [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests), [HTTPX — HTTP Transport](https://www.python-httpx.org/advanced/transports/#http-transport).

## 4. Метадані функції й LangChain

- **Було** → застосовано `functools.wraps`, але пояснено лише ім’я й докстрінг. Перевірка посилалася на невизначене `decorated`.
- **Стало** → уточнено анотації, `__wrapped__` та інтроспекцію сигнатури. Обгортка застосовується перед реєстрацією. Клієнт передано через замикання. Тест порівнює сигнатури та перевіряє створений об’єкт LangChain.
- **Чому** → `inspect.signature()` типово розгортає `__wrapped__`. Після реєстрації в langchain-core 1.8.5 збережено ім’я `get_weather`, оригінальний опис та схему з обов’язковим рядком `city`. Під викликом `.invoke()` тестовий HTTP-транспорт повернув температуру 20.
- **Джерело** → [Python 3.14 — functools.wraps](https://docs.python.org/3.14/library/functools.html#functools.wraps), [Python 3.14 — inspect.signature](https://docs.python.org/3.14/library/inspect.html#inspect.signature), [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools), [LangChain Core — tool](https://reference.langchain.com/python/langchain-core/tools/convert/tool).

## 5. Логування, аудит та ілюстрація

- **Було** → обгортка логувала `kwargs`, текст винятків і повертала сирі повідомлення. Журнал у пам’яті описано як незмінний, а код посилався на невизначений `audit_log`.
- **Стало** → дозволено фіксовані метадані, додано UUID та монотонне вимірювання часу. Навчальний буфер аудиту має явні поля й повертає глибоку копію. Розмежовано атрибути `LogRecord`, JSON-форматування, захист запису й перевірку цілісності. Ілюстрацію залишено з приміткою про вхідні й вихідні дані та виправленим шляхом.
- **Чому** → повідомлення винятків і логи HTTP-клієнта можуть містити URL із чутливими параметрами. У встановленій версії типовий `before_sleep_log` включав текст винятку. Тест підставив синтетичний ключ та аргумент, перевірив записи обгортки й підтвердив, що значення в них відсутні. `deepcopy()` захищає копію на межі читання. Незмінне зберігання потребує окремих механізмів.
- **Джерело** → [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude), [Python — logging](https://docs.python.org/3.14/library/logging.html), [Python — copy](https://docs.python.org/3.14/library/copy.html), [HTTPX — Logging](https://www.python-httpx.org/logging/), [Tenacity — Before and After Retry, and Logging](https://tenacity.readthedocs.io/en/latest/#before-and-after-retry-and-logging), [Google Cloud — Cloud Audit Logs](https://docs.cloud.google.com/logging/docs/audit), [AWS CloudTrail — Log file integrity](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html), [AWS S3 — Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [ілюстрація](../original/images/07-01.png).

## 6. Локальне виконання тестів

- **Було** → оригінальний `test_httpx_mocktransport` використав `base_url` у кутових дужках. Тест Tenacity підміняв `tenacity.nap.sleep` після створення декоратора й очікував `TimeoutException`. Pydantic-тест залежав від поточної дати.
- **Стало** → використано коректну тестову адресу, підмінний транспорт, явно переданий `sleep` і фіксовану дату через контекст Pydantic. Виправлено приклад пошуку імені для `unittest.mock.patch`. Додано очікування для метаданих LangChain, підрахунку спроб, журналювання, тайм-ауту й захисту копії аудиту.
- **Чому** → оригінальний HTTP-тест дав `1 failed` через 404. Оригінальний тест повторів дав `1 failed` через `RetryError` після трьох спроб і приблизно трьох секунд очікування. Виправлений набір дав `21 passed, 17 warnings`. Попередження походили з LangSmith і стосувалися застарілого `asyncio.iscoroutinefunction`. Тести перевіряють окреслену локальну поведінку. Реальні мережеві тайм-аути та віддалені побічні ефекти потребують інтеграційної перевірки.
- **Джерело** → [HTTPX — Mock Transports](https://www.python-httpx.org/advanced/transports/#mock-transports), [Tenacity — Documentation](https://tenacity.readthedocs.io/en/latest/), [pytest — Managing logging](https://docs.pytest.org/en/stable/how-to/logging.html), [Python — Where to patch](https://docs.python.org/3.14/library/unittest.mock.html#where-to-patch), [Pydantic — Validation context](https://docs.pydantic.dev/latest/concepts/validators/#validation-context), [Hypothesis — Documentation](https://hypothesis.readthedocs.io/en/latest/), [Pact — Documentation](https://docs.pact.io/).
