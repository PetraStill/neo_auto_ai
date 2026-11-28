# Wrapper для tools: тайм-аути, retries, логування

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52488116)  
Дата збереження — 2026-11-28

У тестовому середовищі інструменти агента зазвичай виконуються миттєво та завжди успішно. У **production-середовищі** картина кардинально інша: зовнішні API можуть відповідати із затримкою в кілька секунд, бази даних — тимчасово перебувати на технічному обслуговуванні, а мережеві з’єднання — несподівано обриватися. Якщо агент не має механізмів захисту від таких збоїв, він або **зависне назавжди**, або **поверне помилку без жодної спроби відновлення**, або — у найгіршому випадку — **пошкодить стан системи** частково завершеними операціями.

  

Тому кожен інструмент, що взаємодіє із зовнішніми ресурсами, потребує трьох ключових механізмів захисту:

- **Тайм-аути (Timeouts)** — встановлюють максимальний час очікування відповіді від сервісу.
- **Повторні спроби (Retries)** — автоматично перезапускають операцію після тимчасового збою.
- **Логування та аудит (Logging & Audit Trail)** — фіксують кожен виклик, його результат і тривалість для діагностики та безпеки.

  

> 💡Ключова ідея: інструмент без обгортки — це як автомобіль без ременів безпеки. Він буде їздити, але лише доки нічого не станеться.

  

  

## **Тайм-аути: чому вони критично важливі**

Тайм-аут — це **максимально допустимий час очікування** відповіді від зовнішнього сервісу. Якщо сервіс не відповів за відведений час, з’єднання примусово розривається і повертається помилка. Без тайм-ауту один повільний сервіс може заблокувати весь агентський процес на невизначений час.

  

**Розрізняють кілька видів тайм-аутів:**

<div id="47031">

| Тип тайм-ауту | Що вимірює | Типове значення | Де налаштовується |
|----|----|----|----|
| **Connect timeout** | Час встановлення TCP-з'єднання | 2–5 секунд | `httpx`, `requests` |
| **Read timeout** | Час очікування першого байта відповіді | 5–30 секунд | `httpx`, `requests` |
| **Write timeout** | Час відправки запиту | 5–10 секунд | `httpx` |
| **Pool timeout** | Час отримання з'єднання з пулу | 1–5 секунд | `httpx AsyncClient` |
| **Total timeout** | Загальний час операції | 30–120 секунд | `httpx Timeout` |

</div>

  

  

Бібліотека `httpx` дозволяє налаштовувати кожен тип окремо через об’єкт `httpx.Timeout`:

``` bash
import httpx

# Детальне налаштування тайм-аутів
timeout = httpx.Timeout(
    connect=3.0,   # 3 сек на встановлення з'єднання
    read=10.0,     # 10 сек на читання відповіді
    write=5.0,     # 5 сек на відправку запиту
    pool=2.0       # 2 сек на отримання з'єднання з пулу
)

# Або спрощено: однакове значення для всіх
timeout = httpx.Timeout(timeout=10.0)

response = httpx.get(
    '<https://api.example.com/data>',
    timeout=timeout
)
```

  

**Стратегія вибору значень тайм-аутів**. Занадто малі значення призводять до хибних помилок у нормально працюючих, але повільних сервісах. Занадто великі — до тривалих зависань. Практичні рекомендації:

- Для внутрішніх мікросервісів: connect = 1–2 с, read = 5–10 с
- Для зовнішніх публічних API: connect = 3–5 с, read = 15–30 с
- Для LLM API (OpenAI, Anthropic): read = 60–120 с (генерація може бути довгою)
- Для batch-операцій або файлових завантажень: read = 300+ с

  

> 💡**Антипатерн:** `timeout=None`. Ніколи не встановлюйте `timeout=None` у production-коді — це означає «чекати нескінченно». Навіть якщо сервіс недоступний, агент чекатиме вічно, споживаючи ресурси.

  

  

  

## **Tenacity: гнучкі retry-стратегії**

Бібліотека tenacity — це промисловий стандарт Python для реалізації retry-логіки. Вона підтримує різні стратегії очікування між спробами, умови для повтору та хуки для логування.

**Встановлення:** `pip install tenacity`

  

**Основні компоненти tenacity:**

<div id="b84q2">

| Компонент | Опис | Приклад |
|----|----|----|
| `stop_after_attempt(n)` | Зупинитись після n спроб | `stop_after_attempt(3)` |
| `stop_after_delay(s)` | Зупинитись після s секунд загального часу | `stop_after_delay(30)` |
| `wait_fixed(s)` | Фіксоване очікування між спробами | `wait_fixed(2)` |
| `wait_exponential(...)` | Зростаюче очікування (1s, 2s, 4s, 8s...) | `wait_exponential(multiplier=1, max=10)` |
| `wait_random(min, max)` | Випадкове очікування (уникає thundering herd) | `wait_random(1, 5)` |
| `retry_if_exception_type(...)` | Повторювати лише для певних типів помилок | `retry_if_exception_type(TimeoutError)` |
| `retry_if_result(...)` | Повторювати якщо результат не задовольняє умову | `retry_if_result(lambda r: r is None)` |
| `before_sleep_log(...)` | Логувати перед кожним очікуванням | `before_sleep_log(logger, WARNING)` |

</div>

  

**Exponential Backoff** — найпоширеніша стратегія очікування в розподілених системах. Ідея: чим більше спроб, тим довше очікування між ними. Це зменшує навантаження на вже перевантажений сервіс:

``` routeros
# Спроба 1: одразу
# Спроба 2: чекати 1 * 2^1 = 2 секунди
# Спроба 3: чекати 1 * 2^2 = 4 секунди
# Спроба 4: чекати 1 * 2^3 = 8 секунди (але max=10, тому 8)
# Спроба 5: чекати min(1 * 2^4=16, max=10) = 10 секунд

wait=wait_exponential(multiplier=1, min=1, max=10)
```

  

**Повний приклад з tenacity:**

``` python
import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    wait_random,
    retry_if_exception_type,
    before_sleep_log,
    RetryError
)
import logging

logger = logging.getLogger(__name__)

@retry(
    stop=stop_after_attempt(3),
    # Exponential backoff + jitter для запобігання thundering herd
    wait=wait_exponential(multiplier=1, min=1, max=10) + wait_random(0, 1),
    # Повторювати лише при мережевих помилках та 5xx статусах
    retry=retry_if_exception_type((httpx.TimeoutException, httpx.HTTPStatusError)),
    # Логувати кожне очікування
    before_sleep=before_sleep_log(logger, logging.WARNING),
    # Перекинути виняток після вичерпання спроб
    reraise=True
)
def call_weather_api(city: str) -> dict:
    """Виклик зовнішнього API з retry та таймаутом."""
    response = httpx.get(
        f'<https://api.weather.com/v1/current>',
        params={'city': city},
        timeout=5.0
    )
    # raise_for_status кидає HTTPStatusError для 4xx/5xx
    response.raise_for_status()
    return response.json()

# Виклик з обробкою RetryError
try:
    weather = call_weather_api('Kyiv')
except RetryError as e:
    logger.error(f'Вичерпано всі спроби: {e}')
    weather = {'error': 'Сервіс недоступний'}
```

  

> 💡**Thundering Herd Problem.**  
> Якщо 1000 агентів одночасно отримують помилку і всі чекають рівно 2 секунди перед повтором, то вони знову одночасно звернуться до сервісу, створивши «хвилю» навантаження.
>
> **Рішення:** додати `wait_random()` — невеликий випадковий компонент до часу очікування (jitter). Це «розмиває» одночасні спроби по часу.

  

  

**Коли НЕ варто робити retry.**

Важливо розуміти, що retry підходить не для всіх помилок:

<div id="1gr9u">

| Тип помилки | Retry? | Пояснення |
|----|----|----|
| **429 Too Many Requests** | Так, з великим delay | Сервер явно просить зачекати |
| **503 Service Unavailable** | Так | Тимчасова недоступність |
| **500 Internal Server Error** | Так (обережно) | Може бути тимчасовою помилкою |
| **400 Bad Request** | Ні | Помилка у запиті — retry не допоможе |
| **401 Unauthorized** | Ні | Потрібна нова автентифікація |
| **404 Not Found** | Ні | Ресурс не існує — retry марний |
| **Таймаут з'єднання** | Так | Мережева нестабільність |
| **Помилка валідації Pydantic** | Ні | Програмна помилка — треба виправляти код |

</div>

  

  

## **Універсальний декоратор-обгортка**

Замість того, щоб додавати retry та логування до кожного інструменту окремо, можна створити **універсальний декоратор** — обгортку, яка автоматично додає ці можливості до будь-якої функції. Це **патерн Decorator** у Python: функція, яка приймає іншу функцію та повертає її поліпшену версію.

  

**Декоратор tool_wrapper реалізує такі функції:**

- Вимірювання часу виконання — фіксує тривалість кожного виклику.
- Логування спроб і результатів — записує всі деталі у структуровані логи.
- Exponential backoff — між невдалими спробами зростає час очікування.
- Audit trail — незмінний журнал усіх викликів для безпеки та аудиту.
- Graceful degradation — у разі вичерпання спроб повертає структурований опис помилки.

``` python
import time
import functools
import logging
from typing import Callable, Any

logger = logging.getLogger(__name__)

def tool_wrapper(
    timeout: float = 30.0,
    max_retries: int = 3,
    log_calls: bool = True,
    retry_on: tuple = (TimeoutError, ConnectionError)
) -> Callable:
    """
    Універсальна обгортка для інструментів агента.
    
    Args:
        timeout: Максимальний час виконання (секунди)
        max_retries: Максимальна кількість спроб
        log_calls: Чи логувати кожен виклик
        retry_on: Типи винятків, при яких робити retry
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)  # Зберігає __name__, __doc__ оригінальної функції
        def wrapper(*args, **kwargs) -> Any:
            tool_name = func.__name__
            call_id = f'{tool_name}_{int(time.time()*1000)}'
            start_time = time.time()
            last_error = None

            for attempt in range(1, max_retries + 1):
                try:
                    if log_calls:
                        logger.info(
                            f'[{call_id}] Спроба {attempt}/{max_retries}',
                            extra={'tool': tool_name, 'args': kwargs}
                        )

                    result = func(*args, **kwargs)
                    elapsed = time.time() - start_time

                    if log_calls:
                        logger.info(
                            f'[{call_id}] Успіх за {elapsed:.3f}s',
                            extra={'duration': elapsed, 'attempt': attempt}
                        )

                    # Запис в audit trail
                    audit_log.record(
                        call_id=call_id,
                        tool=tool_name,
                        args=kwargs,
                        result='success',
                        duration=elapsed,
                        attempts=attempt
                    )
                    return result

                except retry_on as e:
                    last_error = e
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.warning(
                        f'[{call_id}] Спроба {attempt} не вдалась: {e}. '
                        f'Очікування {wait_time}s...'
                    )
                    if attempt < max_retries:
                        time.sleep(wait_time)

                except Exception as e:
                    # Критична помилка — не робити retry
                    elapsed = time.time() - start_time
                    logger.error(f'[{call_id}] Критична помилка: {e}')
                    audit_log.record(
                        call_id=call_id, tool=tool_name,
                        result='critical_error', error=str(e), duration=elapsed
                    )
                    return {'error': str(e), 'call_id': call_id}

            # Вичерпано всі спроби
            elapsed = time.time() - start_time
            logger.error(f'[{call_id}] Вичерпано {max_retries} спроб')
            audit_log.record(
                call_id=call_id, tool=tool_name,
                result='max_retries_exceeded', error=str(last_error),
                duration=elapsed, attempts=max_retries
            )
            return {
                'error': f'Сервіс недоступний після {max_retries} спроб',
                'call_id': call_id,
                'last_error': str(last_error)
            }

        return wrapper
    return decorator

# ===== ВИКОРИСТАННЯ =====

@tool_wrapper(timeout=10.0, max_retries=2, retry_on=(TimeoutError,))
def search_database(query: str) -> list:
    """Пошук у базі даних з автоматичним retry."""
    return db.search(query)

@tool_wrapper(timeout=30.0, max_retries=3)
def send_email(to: str, subject: str, body: str) -> dict:
    """Відправка email з retry при мережевих помилках."""
    return email_client.send(to=to, subject=subject, body=body)
```

  

LangChain використовує `name` та `doc` функції для автоматичної генерації опису інструменту в системному промпті. Якщо ім'я функції замінено на wrapper, агент не зможе коректно ідентифікувати та використовувати інструмент:

``` axapta
print(decorated.__name__)  # search_database
print(decorated.__doc__)   # оригінальна документація
```

  

  

## **Журнал дій агента**

> **Audit trail (журнал аудиту)** — це незмінний, хронологічний запис усіх дій, які виконує агент. На відміну від звичайних логів, які можна перезаписати або видалити, audit trail проєктується як append-only структура. Це вимога не лише технічна, а й юридична та етична в системах з автоматизованим прийняттям рішень.

  

Audit trail дозволяє відповісти на запитання:

- Які саме дані отримав агент від зовнішніх API?
- Скільки разів і чому він повторював запити?
- Які інструменти він викликав для прийняття конкретного рішення?
- Чи не було підозрілих або аномальних патернів поведінки?

  

У керованих хмарних платформах цю ідею реалізують як сервісні audit logs:

- Google Cloud Audit Logs прямо позиціонується як журнал, що відповідає на «who did what, where, and when».
- Для деяких сервісів Google зазначає, що записи, які пишуться в Cloud Audit Logs, є **immutable** (незмінними).
- В AWS для доказовості часто додають механізми перевірки цілісності: CloudTrail log file integrity validation дозволяє визначити, чи лог було змінено або видалено, і використовує SHA-256 та цифровий підпис (SHA-256 with RSA).
- Для фізичної «незмінності» зберігання застосовують WORM-режими на кшталт **S3 Object Lock**, який забезпечує write-once-read-many і не дає перезаписувати/видаляти об’єкти протягом retention period.

  

![](images/07-01.png)

[*Джерело*](https://www.auxiliobits.com/blog/model-governance-audit-trails-applying-mlops-in-aws-sagemaker-and-azure-ml-to-track-agent-decisions/)

  

  

## **Що саме робить клас** **`AuditLog`** **у коді, наведеному вище**

**1. Імпорти:**

``` pgsql
from datetime import datetime, timezone
from typing import Any
import json
```

  

- `datetime, timezone` потрібні, щоб ставити **UTC-таймстемпи** (це важливо для кореляції подій у розподілених системах).
- `Any` тут формально не використовується.
- `json` у наведеній версії теж **не використовується** (можна прибрати, або використати для серіалізації/канонізації записів при експорті).

  

**2. Стан журналу в** **`__init__`** **:**

``` python
self._entries: list[dict] = []
        self._entry_count = 0
```

- `_entries` — сховище подій (у пам’яті процеса).
- `_entry_count` — монотонний лічильник, який використовується як внутрішній `id`.

Це робить журнал **послідовним і впорядкованим** (принаймні в межах одного процеса).

  

## **Метод** **`record(...)`** **приймає метадані виклику інструмента:**

- `call_id`: кореляційний ідентифікатор конкретного tool-виклику (зазвичай UUID або “trace id” з middleware).
- `tool`: ім’я інструмента (`"search_flights"`, `"get_weather"` тощо).
- `args`: аргументи, з якими інструмент викликався.
- `result`: короткий статус (`"success"`, `"error"`, `"blocked"`…).
- `duration`, `attempts`: для продуктивності та ретраїв.
- `error`: текст помилки (якщо був).
- `*extra`: довільні додаткові поля (наприклад, `model="gpt-5.2"`, `user_id=...`, `policy="denylist"`, `http_status=503`).

  

Далі формується `entry`:

``` lasso
entry = {
  'id': self._entry_count,
  'call_id': call_id,
  'timestamp': datetime.now(timezone.utc).isoformat(),
  'tool': tool,
  'args': args,
  'result': result,
  'duration_seconds': round(duration, 4),
  'attempts': attempts,
  ... optional error ...
  ... extra ...
}
```

  

**Ключові моменти:**

- `timestamp` у UTC і в ISO-форматі — хороший вибір для машинного парсингу та злиття з іншими логами.
- `duration_seconds` округлюється — добре для метрик (але для форензіки інколи зберігають і «raw» значення).
- `error` додається умовно (не засмічує записи, коли все добре).
- `extra` дає гнучкість, але в production бажано **контролювати allowlist полів**, щоб туди не «просочувалися» секрети.

  

Потім:

``` crystal
self._entries.append(entry)  # append-only
self._entry_count += 1
```

  

Тобто записи **лише додаються**.

  

  

## **Метод** **`get_entries()`: «читання без права змін»**

``` crystal
return list(self._entries)
```

  

Це повертає **новий list**, але важливий нюанс: це **shallow copy**. Самі словники `entry` всередині — ті самі об’єкти. Тобто зовнішній код може зробити

``` abnf
entries = audit_log.get_entries()
entries[0]["result"] = "tampered"
```

  

І це **змінить** внутрішній запис (бо dict той самий).

Якщо потрібна реальна захищеність від змін на рівні API, мінімально роблять **deep copy** або повертають **серіалізований JSON** (неідеально, але вже краще), або використовують immutable структури.

Малий сніпет з deep copy (короткий і читабельний):

``` python
import copy

def get_entries(self) -> list[dict]:
    return copy.deepcopy(self._entries)
```

  

## **Метод** **`get_summary()`: швидка статистика по журналу.**

Тут використовується `Counter`:

- `results` — скільки було success/error/blocked
- `tools` — скільки разів викликався кожен інструмент
- `avg_duration_seconds` — середня тривалість

Це корисно як «операційна панель» поверх аудиту: одразу видно, який tool найчастіше ламається або почав працювати повільніше.

  

  

## **Structured Logging**

Традиційне логування записує читабельні рядки тексту. **Structured logging (структуроване логування)** записує логи у форматі JSON або подібному, де кожне поле є окремим атрибутом. Це дозволяє автоматично аналізувати, фільтрувати та агрегувати логи у системах моніторингу.

<div id="0i4mp">

| Звичайне логування | Structured logging |
|----|----|
| Рядок тексту | JSON-об'єкт |
| `"[search_db] Успіх за 0.34s"` | `"tool": "search_db", "duration": 0.34, "status": "ok"` |
| Парсинг regex для аналізу | Прямий запит до поля |
| Складно агрегувати | SQL-like запити |
| Зручно читати людині | Зручно обробляти машині |

</div>

  

  

## **Тестування інструментів**

Інструменти агента майже завжди мають нечисті залежності: мережеві виклики, бази даних, файлову систему, черги, сторонні SDK. Якщо такі залежності тестувати напряму — тести швидко стають повільними, дорогими, нестабільними та погано відтворюваними. Тому базова практика — розділяти логіку інструмента (перевірки, перетворення даних, формування запитів, інтерпретація відповіді, формування стандартного error-контракту) і виклик зовнішнього світу, а в тестах зовнішні виклики замінювати моками або тестовими транспортами.

Щоб це було системно, зручно мислити «шарами» тестування: швидкі unit-тести повинні перевіряти максимум поведінки, а повільні інтеграційні — лише те, що неможливо адекватно змоделювати локально. Pytest дає для цього практичний інструментарій: фікстури, monkeypatch, caplog, маркери, параметризацію.

  

**Стратегії тестування інструментів**

<div id="ji44n">

| Стратегія | Що перевіряється | Типова «ціна» | Коли доречно |
|----|----|----|----|
| **Unit tests + mock** | Валідація входів/виходів, обробка помилок, формування запитів/відповідей, логування, retry-рішення | Низька | Постійно, для кожного tool |
| **Integration tests** | Реальна взаємодія з API/БД у staging | Висока | Перед релізом або за розкладом |
| **Contract tests** | Відповідність домовленій схемі між сервісами (consumer/provider) | Середня | Коли API часто змінюється або багато інтеграцій |
| **Property-based tests (Hypothesis)** | Граничні випадки й випадкові набори входів для валідації/парсингу | Низька–середня | Для складних валідаторів і парсерів |

</div>

  

Hypothesis спеціально створений для property-based підходу, а Pact — типовий вибір для consumer-driven contract testing. Розглянемо докладніше деякі приклади тестування інструментів.

  

**Unit-тести валідації (Pydantic) без зовнішніх викликів.** У інструментах з Pydantic-моделями окрему цінність має тестування **вхідного контракту**: правильні типи, заборона зайвих полів (closed schema), бізнес-обмеження (наприклад, різні аеропорти, дата не в минулому). Такі тести не потребують жодних моків — лише перевіряють, що модель або приймає дані, або дає керовану ValidationError.

``` python
import pytest
from datetime import date
from pydantic import BaseModel, Field, ValidationError, ConfigDict, model_validator

class SearchFlightsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: str = Field(min_length=3, max_length=3)
    destination: str = Field(min_length=3, max_length=3)
    departure_date: date

    @model_validator(mode="after")
    def _checks(self):
        if self.origin == self.destination:
            raise ValueError("Аеропорти не можуть збігатися")
        if self.departure_date < date.today():
            raise ValueError("Дата не може бути в минулому")
        return self

def test_rejects_same_airport():
    with pytest.raises(ValidationError) as e:
        SearchFlightsInput(origin="KBP", destination="KBP", departure_date="2026-03-15")
    assert "не можуть збігатися" in str(e.value)
```

  

Тут тест простий, детермінований і ловить значну частину помилок ще до виконання будь-яких HTTP/DB операцій.

  

**Моки зовнішніх сервісів.** У Python важливо патчити об’єкт **у просторі імен, де він використовується**, а не «оригінал десь у бібліотеці». Це прямо підкреслено в документації `unittest.mock`: patch має значення саме «де відбувається lookup».

Короткий приклад: якщо модуль `tools/weather.py` робить `import httpx` і викликає `httpx.get(...)`, тоді патчиться `tools.weather.httpx.get`, а не `httpx.get` глобально.

``` python
from unittest.mock import patch
import httpx

# tools/weather.py: def call_weather_api(city): return httpx.get(...)

@patch("tools.weather.httpx.get")  # патч у місці використання
def test_weather_timeout_then_success(mock_get):
    mock_get.side_effect = [
        httpx.TimeoutException("timeout"),
        type("R", (), {"json": lambda: {"temp": 20}, "raise_for_status": lambda: None})(),
    ]
    from tools.weather import call_weather_api
    assert call_weather_api("Kyiv")["temp"] == 20
    assert mock_get.call_count == 2
```

  

Якщо потрібні більш «строгі» моки, корисний `autospec`, який не дасть викликати мок з неправильними аргументами.

  

**HTTPX: тестувати без мережі через MockTransport або RESPX.**

Для HTTPX є більш «нативні» способи ніж MagicMock.

Найпрактичніші варіанти:

<div id="2thyn">

| Підхід | Ідея | Плюси | Мінуси |
|----|----|----|----|
| `httpx.MockTransport` | Власний handler повертає `httpx.Response` | Реалістичні Response/`raise_for_status`, без мережі | Потрібно трохи більше коду |
| `respx` | DSL для мокання маршрутів HTTPX | Зручно для багатьох ендпоїнтів | Додаткова залежність |
| pytest-плагіни (напр. `pytest-httpx`) | Фікстури для мокання HTTPX | Дуже зручно в pytest-стилі | Додаткова залежність |

</div>

  

У самій документації HTTPX окремо згадуються MockTransport та зовнішні бібліотеки на кшталт RESPX/pytest-httpx.

  

**Приклад з MockTransport:**

``` csharp
import httpx

def make_client():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/current" and request.url.params.get("city") == "Kyiv":
            return httpx.Response(200, json={"city": "Kyiv", "temp": 20})
        return httpx.Response(404, json={"error": "Not found"})

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="<https://api.weather.com>")

def test_httpx_mocktransport():
    client = make_client()
    r = client.get("/v1/current", params={"city": "Kyiv"})
    r.raise_for_status()
    assert r.json()["temp"] == 20
```

  

**Тестування retries (Tenacity) без реальних затримок.**

> **Ключова деталь:** Tenacity за замовчуванням після вичерпання спроб піднімає останній виняток, а не повертає `{"error": ...}`. Тому тест або очікує виняток, або інструмент має обгортку/колбек, що перетворює «остаточну помилку» у стандартний error-контракт.

Щоб unit-тести були швидкими, важливо прибрати реальний sleep. У документації Tenacity для `tenacity.nap.sleep` прямо зазначено, що це default-стратегія і її можна мокати в unit-тестах.

  

**Мінімальний приклад: monkeypatch’ити sleep, щоб retry-цикл не гальмував тест.**

``` python
import pytest
import tenacity
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, max=10))
def flaky():
    raise httpx.TimeoutException("timeout")

def test_tenacity_no_real_sleep(monkeypatch):
    monkeypatch.setattr(tenacity.nap, "sleep", lambda _: None)  # прибрати затримки
    with pytest.raises(httpx.TimeoutException):
        flaky()
```

  

Такий тест перевіряє саме **кількість спроб і фінальну поведінку**, а не витрачає секунди на backoff.
