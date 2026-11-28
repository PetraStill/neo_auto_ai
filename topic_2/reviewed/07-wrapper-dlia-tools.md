# Wrapper для tools: тайм-аути, retries, логування

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52488116)  
Дата збереження — 2026-11-28

Коли інструмент працює із зовнішнім API чи базою даних, повільна відповідь, обрив зв’язку та частково виконана операція потребують різних дій. Тайм-аут обмежує конкретне очікування. Повторна спроба залежить від типу збою й безпечності повтору. Логування фіксує те, що потрібно для діагностики, а журнал аудиту допомагає простежити виконані дії.

## **Тайм-аути: що саме вони обмежують**

| Тайм-аут | Що обмежує | Приклад для HTTPX |
| --- | --- | --- |
| **Connect** | Очікування встановлення з’єднання з хостом. Після вичерпання виникає `ConnectTimeout`. | `connect=3.0` |
| **Read** | Очікування чергового фрагмента даних відповіді, включно з першим. Якщо фрагменти продовжують надходити, повна відповідь може тривати довше за ліміт. | `read=10.0` |
| **Write** | Очікування надсилання чергового фрагмента даних запиту. | `write=5.0` |
| **Pool** | Очікування доступного з’єднання з пулу. Застосовується до клієнтів `Client` та `AsyncClient` з пулом. | `pool=2.0` |
| **Дедлайн операції** | Час виконання асинхронного блока до запиту на скасування. Межі блока визначають, чи враховано спроби й паузи між ними. | Окремий `asyncio.timeout(...)` у Python 3.11+ |

`httpx.Timeout(10.0)` задає однаковий ліміт для всіх чотирьох фаз. Це не сукупний ліміт запиту. `timeout=None` вимикає відповідні тайм-аути HTTPX, але інші дедлайни або мережеві помилки все ще можуть завершити запит. Requests окремо приймає пару `(connect, read)`. Там `read` також обмежує очікування між даними, а не весь час завантаження.

**Приклад для `tool_wrapper.py`.** Значення ілюстративні. У цьому асинхронному виклику 12 секунд застосовуються до одного `client.get()`, який у звичайному режимі читає тіло відповіді перед поверненням. Якщо потрібен спільний дедлайн з асинхронними повторами, блок має охопити весь цикл із його паузами. `asyncio.timeout()` покладається на кооперативне скасування. Сервер може продовжити вже розпочату дію.

```python
import asyncio

import httpx

HTTP_TIMEOUT = httpx.Timeout(connect=3.0, read=10.0, write=5.0, pool=2.0)

async def get_with_deadline(client: httpx.AsyncClient, path: str) -> httpx.Response:
    async with asyncio.timeout(12.0):
        return await client.get(path, timeout=HTTP_TIMEOUT)
```

Для синхронного виклику нижче ліміти фаз застосовуються до кожної спроби, а кількість спроб задає Tenacity. Синхронна обгортка вимірює тривалість, але не зупиняє довільну функцію за часом. Значення тайм-аутів підбирають за виміряною затримкою та бюджетом операції.

## **Tenacity: гнучкі retry-стратегії**

Tenacity дає змогу окремо задати умову повтору, ліміт спроб, паузу й обробку фінальної помилки.

| Компонент | Що контролює |
| --- | --- |
| `stop_after_attempt(3)` | Щонайбільше три спроби разом із першою. |
| `stop_after_delay(30)` | Перевіряє минулий час після спроби. Запланована пауза або виконання спроби може вийти за межу. |
| `stop_before_delay(30)` | Враховує заплановану паузу перед наступною спробою. Уже запущений виклик може тривати довше. |
| `wait_exponential(multiplier=1, min=1, max=10)` | Без jitter паузи після послідовних невдач становлять 1, 2, 4, 8 і далі 10 секунд до завершення повторів. |
| `wait_random_exponential(multiplier=1, max=10)` | Випадкова пауза в експоненційно зростаючому вікні з верхньою межею. |
| `retry_if_exception_type(...)`, `retry_if_exception(...)`, `retry_if_result(...)` | Умова за класом винятку, за предикатом винятку або за результатом. |
| `before_sleep` | Хук перед паузою, якщо буде наступна спроба. Для логування нижче він отримує лише вибрані метадані. |

Після вичерпання політики повтору Tenacity за замовчуванням піднімає `RetryError`. Для політики за винятками `reraise=True` піднімає останній виняток. Виняток поза політикою одразу йде до виклику, який обробляє помилки.

**Політика прикладу для читання погоди.** Продовження `tool_wrapper.py`. Повтор дозволено для `ConnectTimeout`, `ReadTimeout` та HTTP 502, 503 і 504 без `Retry-After`. `raise_for_status()` в HTTPX може підняти `HTTPStatusError` для будь-якої відповіді поза 2xx, зокрема для перенаправлення. Сам предикат вирішує, які статуси повторювати.

```python
def weather_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout)):
        return True
    return (
        isinstance(exc, httpx.HTTPStatusError)
        and exc.response.status_code in {502, 503, 504}
        and "Retry-After" not in exc.response.headers
    )

def fetch_weather_once(client: httpx.Client, city: str) -> dict:
    response = client.get("/v1/current", params={"city": city}, timeout=HTTP_TIMEOUT)
    response.raise_for_status()
    return response.json()
```

| Ситуація | Поведінка в цьому прикладі |
| --- | --- |
| 429 або вибраний статус із `Retry-After` | Помилка передається застосунку. Застосунок може окремо відкласти запит за політикою сервісу та власним бюджетом. Сервер може надіслати `Retry-After` у відповіді 429. |
| 3xx, 400, 401, 404, 500 | Один запит. Політика не повторює ці статуси автоматично. |
| `WriteTimeout`, `PoolTimeout`, загальний `ConnectError` | Один запит. Вони поза вибраним набором. |
| Некоректний JSON та помилки валідації | Повтор не запускається. Обробіть помилку на межі інструмента. |

**Коли повтор дублює дію.** Наприклад, сервіс міг прийняти `send_email`, але клієнт отримав `ReadTimeout` до підтвердження. Повторне надсилання може відправити другий лист. Аналогічний ризик є у бронювання чи оплати. Для операції зі зміною стану потрібна підтверджена ідемпотентність, перевірка статусу або достовірне свідчення, що попередню дію не застосовано. Якщо API підтримує дедуплікацію, повторюють ту саму логічну операцію з тим самим ключем ідемпотентності. Новий ключ означає окрему операцію. За невідомого стану застосунок спочатку намагається звірити результат із сервісом.

## **Декоратор-обгортка**

Обгортка нижче синхронна. Вона задає політику повтору явно, вимірює час усіх спроб із паузами за монотонним годинником і записує безпечні метадані. Вона передає виняток далі. На межі застосунку його можна перетворити на погоджений код помилки без сирого повідомлення. Налаштування повторів у SDK, транспорті та обгортці слід враховувати разом, бо кожен шар може мати власні спроби.

**Продовження `tool_wrapper.py`.** Реєстрація LangChain відбувається після обгортання функції.

```python
import logging
import time
from functools import wraps
from uuid import uuid4

from langchain_core.tools import tool
from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_random_exponential

logger = logging.getLogger(__name__)

def tool_wrapper(*, retry_on, max_attempts=3, sleep=time.sleep):
    if max_attempts < 1:
        raise ValueError("max_attempts має бути щонайменше 1")

    def decorate(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            call_id = uuid4().hex
            started = time.monotonic()

            def before_sleep(state):
                logger.warning("tool_retry", extra={
                    "tool": func.__name__,
                    "call_id": call_id,
                    "attempt": state.attempt_number,
                })

            run = Retrying(
                stop=stop_after_attempt(max_attempts),
                wait=wait_random_exponential(multiplier=1, max=10),
                retry=retry_if_exception(retry_on),
                before_sleep=before_sleep,
                sleep=sleep,
                reraise=True,
            )
            status = "error"
            try:
                result = run(func, *args, **kwargs)
                status = "ok"
                return result
            finally:
                logger.info("tool_finished", extra={
                    "tool": func.__name__,
                    "call_id": call_id,
                    "status": status,
                    "attempts": run.statistics.get("attempt_number", 0),
                    "duration_seconds": round(time.monotonic() - started, 4),
                })
        return wrapped
    return decorate

def make_weather_function(client: httpx.Client, *, sleep=time.sleep):
    @tool_wrapper(retry_on=weather_retryable, sleep=sleep)
    def get_weather(city: str) -> dict:
        """Повернути поточну погоду для вказаного міста."""
        return fetch_weather_once(client, city)
    return get_weather

def make_weather_tool(client: httpx.Client):
    return tool(make_weather_function(client))
```

`functools.wraps` переносить ім’я, докстрінг і анотації та встановлює `__wrapped__`. `inspect.signature()` за замовчуванням іде за цим посиланням до вихідної сигнатури, хоча сама обгортка приймає `*args, **kwargs`. У локальному тесті LangChain побудував інструмент `get_weather` з оригінальним описом і обов’язковим рядковим аргументом `city`. HTTP-клієнт передано через замикання, тож він не є аргументом інструмента.

## **Журнал дій агента**

Журнал аудиту має давати змогу простежити дію за ідентифікатором виклику, часом, кодом результату та кількістю спроб. Для стійкого аудиту потрібне зовнішнє сховище з контрольованим записом, доступом і політикою зберігання. Google Cloud описує записи Cloud Audit Logs як незмінні. AWS CloudTrail може перевіряти цілісність доставлених файлів. S3 Object Lock захищає конкретні версії об’єктів у межах налаштованого режиму та строку.

![Складові журналу аудиту агента, зокрема кореляційні ідентифікатори та контроль доступу до даних](../original/images/07-01.png)

Ілюстрація показує, зокрема, збереження пар «вхід — вихід». У наведеній реалізації для аудиту зберігаються лише погоджені метадані. [Джерело ілюстрації — Auxiliobits](https://www.auxiliobits.com/blog/model-governance-audit-trails-applying-mlops-in-aws-sagemaker-and-azure-ml-to-track-agent-decisions/)

### **Навчальний клас `AuditLog`**

**Продовження `tool_wrapper.py`.** Це окремий буфер подій у пам’яті процесу. Передавайте в нього створений застосунком ідентифікатор, ім’я інструмента й погоджений код стану. `deepcopy()` захищає внутрішні записи від змін через повернену копію. Стійкість до змін сховища та збереження після перезапуску потребують окремої реалізації.

```python
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone

class AuditLog:
    def __init__(self):
        self._entries: list[dict] = []

    def record(self, *, call_id: str, tool: str, status: str,
               duration_seconds: float, attempts: int) -> None:
        self._entries.append({
            "call_id": call_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": tool,
            "status": status,
            "duration_seconds": duration_seconds,
            "attempts": attempts,
        })

    def get_entries(self) -> list[dict]:
        return deepcopy(self._entries)

    def get_summary(self) -> dict:
        return dict(Counter(entry["status"] for entry in self._entries))
```

## **Structured Logging**

Параметр `extra` додає атрибути до Python `LogRecord`. Для формату JSON потрібен відповідний форматер або обробник. У прикладі до записів потрапляють лише фіксовані події й дозволені поля. Уникайте сирих аргументів, ключів і токенів, тіла листа, URL із чутливими параметрами та `str(exc)`. Зокрема, `HTTPStatusError` може містити URL, а типовий `before_sleep_log` може включати текст винятку. Не передавайте ці дані у відповідь моделі. Налаштуйте також логи HTTP-клієнта і трасування застосунку. HTTPX на рівні `INFO` може записувати URL запиту незалежно від обгортки.

## **Тестування інструментів**

Для окремих перевірок використовуйте unit-тести, а для справжньої мережевої поведінки — інтеграційні. Контрактні тести на кшталт Pact перевіряють домовленість між споживачем і провайдером. Hypothesis генерує вхідні дані для перевірки властивостей. Для моків `unittest.mock.patch` змінює ім’я там, де код його шукає. Якщо `tools.weather` імпортує `get` через `from httpx import get`, патчиться `tools.weather.get`.

**Unit-тести Pydantic.** Помістіть блок у `test_wrapper.py`. Тести передають фіксовану поточну дату через контекст валідації. Без контексту приклад користується локальною датою процесу.

```python
from datetime import date
from typing import Self

import pytest
from pydantic import BaseModel, ConfigDict, Field, ValidationError, ValidationInfo, model_validator

class SearchFlightsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(pattern=r"^[A-Z]{3}$")
    destination: str = Field(pattern=r"^[A-Z]{3}$")
    date: date

    @model_validator(mode="after")
    def check_route(self, info: ValidationInfo) -> Self:
        if self.origin == self.destination:
            raise ValueError("Аеропорти не можуть збігатися")
        today = (info.context or {}).get("today")
        if today is None:
            today = date.today()
        if self.date < today:
            raise ValueError("Дата не може бути в минулому")
        return self

@pytest.mark.parametrize(("destination", "flight_date", "message"), [
    ("KBP", "2027-01-15", "Аеропорти не можуть збігатися"),
    ("WAW", "2026-12-31", "Дата не може бути в минулому"),
])
def test_flight_validation(destination, flight_date, message):
    with pytest.raises(ValidationError, match=message):
        SearchFlightsInput.model_validate(
            {"origin": "KBP", "destination": destination, "date": flight_date},
            context={"today": date(2027, 1, 1)},
        )
```

**HTTPX і Tenacity без мережі.** Додайте наступний блок до `test_wrapper.py`. `MockTransport` підміняє мережеві відповіді, перевіряє передані налаштування та дозволяє явно згенерувати виняток. Він не перевіряє мережеві фази й реальний час очікування. В асинхронному тесті окремо перевірено скасування локальної корутини. Для тестів повторів передано власний `sleep`, тож паузи не виконуються.

```python
import asyncio
import inspect
import logging

import httpx
import pytest
from tenacity import Retrying, RetryError, stop_after_attempt

from tool_wrapper import (
    AuditLog, get_with_deadline, make_weather_function, make_weather_tool,
)

def make_client(handler):
    return httpx.Client(
        transport=httpx.MockTransport(handler), base_url="https://weather.example"
    )

def test_httpx_mocktransport():
    def handler(request):
        assert request.url.path == "/v1/current"
        assert request.url.params["city"] == "Kyiv"
        assert request.extensions["timeout"] == {
            "connect": 3.0, "read": 10.0, "write": 5.0, "pool": 2.0,
        }
        return httpx.Response(200, json={"city": "Kyiv", "temp": 20})

    with make_client(handler) as client:
        assert make_weather_tool(client).invoke({"city": "Kyiv"})["temp"] == 20

@pytest.mark.parametrize("failure", [httpx.ConnectTimeout, httpx.ReadTimeout, 502, 503, 504])
def test_transient_failure_then_success(failure):
    calls = 0
    delays = []

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            if isinstance(failure, int):
                return httpx.Response(failure)
            raise failure("test timeout", request=request)
        return httpx.Response(200, json={"temp": 20})

    with make_client(handler) as client:
        assert make_weather_function(client, sleep=delays.append)("Kyiv")["temp"] == 20
    assert calls == 2
    assert len(delays) == 1

@pytest.mark.parametrize(("status", "headers"), [
    (302, {"Location": "/redirect"}), (400, {}), (401, {}), (404, {}),
    (429, {}), (429, {"Retry-After": "4"}), (500, {}), (503, {"Retry-After": "4"}),
])
def test_status_not_retried(status, headers):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(status, headers=headers)

    with make_client(handler) as client:
        with pytest.raises(httpx.HTTPStatusError) as error:
            make_weather_function(client)("Kyiv")
    assert error.value.response.status_code == status
    assert calls == 1

def test_exhaustion_and_safe_logging(caplog):
    calls = 0
    delays = []
    city = "synthetic-private-city"
    key = "synthetic-api-key"

    def handler(request):
        nonlocal calls
        calls += 1
        assert request.headers["Authorization"] == f"Bearer {key}"
        raise httpx.ReadTimeout(f"{request.url} {key}", request=request)

    caplog.set_level(logging.WARNING, logger="httpx")
    caplog.set_level(logging.INFO, logger="tool_wrapper")
    with make_client(handler) as client:
        client.headers["Authorization"] = f"Bearer {key}"
        with pytest.raises(httpx.ReadTimeout):
            make_weather_function(client, sleep=delays.append)(city)

    records = [record for record in caplog.records if record.name == "tool_wrapper"]
    assert [record.getMessage() for record in records] == [
        "tool_retry", "tool_retry", "tool_finished",
    ]
    assert len({record.call_id for record in records}) == 1
    assert records[-1].attempts == calls == 3
    assert records[-1].status == "error"
    assert len(delays) == 2
    for record in records:
        assert city not in repr(vars(record))
        assert key not in repr(vars(record))

def test_tenacity_default_raises_retry_error():
    def fail():
        raise httpx.ReadTimeout("test timeout")

    with pytest.raises(RetryError) as error:
        Retrying(stop=stop_after_attempt(2), sleep=lambda _: None)(fail)
    assert error.value.last_attempt.attempt_number == 2
    assert isinstance(error.value.last_attempt.exception(), httpx.ReadTimeout)

def test_langchain_tool_metadata():
    with make_client(lambda request: httpx.Response(200)) as client:
        wrapped = make_weather_function(client)
        original = wrapped.__wrapped__
        assert wrapped.__name__ == original.__name__ == "get_weather"
        assert wrapped.__doc__ == original.__doc__
        assert inspect.signature(wrapped) == inspect.signature(original)

        registered = make_weather_tool(client)
        assert registered.name == wrapped.__name__
        assert registered.description == wrapped.__doc__
        schema = registered.args_schema.model_json_schema()
        assert schema["required"] == ["city"]
        assert schema["properties"]["city"]["type"] == "string"

def test_async_deadline_cancels_local_wait():
    async def run():
        entered = False
        cancelled = False

        async def handler(request):
            nonlocal entered, cancelled
            entered = True
            try:
                await asyncio.Event().wait()
            finally:
                cancelled = True

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://weather.example"
        ) as client:
            with pytest.MonkeyPatch.context() as patch:
                # Запускаємо той самий дедлайн без 12 секунд очікування.
                original_timeout = asyncio.timeout
                patch.setattr(asyncio, "timeout", lambda _: original_timeout(0))
                with pytest.raises(TimeoutError):
                    await get_with_deadline(client, "/v1/current")

        assert entered and cancelled
    asyncio.run(run())

def test_audit_returns_independent_copy():
    audit = AuditLog()
    audit.record(call_id="test-call", tool="get_weather", status="ok",
                 duration_seconds=0.1, attempts=1)
    entries = audit.get_entries()
    entries[0]["status"] = "tampered"
    assert audit.get_summary() == {"ok": 1}
```

**Локальна перевірка.** Python 3.14.7, HTTPX 0.29.0, Tenacity 9.2.1, pytest 9.2.0, Pydantic 2.14.4 і langchain-core 1.8.5. Оригінальний `test_httpx_mocktransport` завершився з HTTP 404 через кутові дужки в `base_url`. Оригінальний тест Tenacity завершився з `RetryError` після трьох спроб і близько трьох секунд очікування. Виправлений набір пройшов усі 21 тест. Під час імпорту залежності LangSmith зафіксовано 17 попереджень про застарілий API `asyncio.iscoroutinefunction`. Зовнішніх HTTP-викликів не було.
