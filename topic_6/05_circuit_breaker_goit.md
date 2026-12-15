# Circuit Breaker: запобігання каскадним retry

``` ql-blockquote
Circuit breaker — це патерн відмовостійкості, за якого система тимчасово припиняє виклики до зовнішнього сервісу, якщо той починає систематично збоїти. 
```

  

Ідея полягає не в тому, щоб «ретраїти ще більше», а навпаки — якомога
раніше перейти до fail-fast поведінки: не витрачати час, мережеві
ресурси, токени і внутрішній бюджет агента на запити, які з високою
ймовірністю знову завершаться помилкою. У LLM-агентних конвеєрах це
особливо важливо, тому що кожен зайвий retry збільшує латентність,
навантажує зовнішні API і в багатьох сценаріях спричиняє додаткові
витрати на модельні виклики або повторне виконання вузлів.

  

Класичний circuit breaker має три стани. У стані **CLOSED** всі виклики
проходять нормально, а система лише підраховує послідовні збої. Якщо
кількість невдач перевищує заданий поріг, breaker переходить у стан
**OPEN**: нові виклики до проблемного сервісу більше не робляться, а
клієнт одразу отримує помилку або fallback-відповідь. Після завершення
`cooldown` breaker переходить у **HALF_OPEN** і пропускає обмежену
кількість пробних викликів. Якщо проба успішна, стан повертається в
**CLOSED**; якщо пробний виклик знову провалюється, breaker негайно
повертається в **OPEN** і дає сервісу ще один інтервал на відновлення.

  

![](images/05_01.png)

<a href="https://martinfowler.com/bliki/CircuitBreaker.html"
rel="noopener noreferrer" target="_blank"><em>Джерело</em></a>

  

Важливо розрізняти retry та circuit breaker. Retry призначений для
**поодиноких транзієнтних збоїв**: коротких мережевих відмов, тимчасових
timeout, rate limit або короткої деградації сервісу. Circuit breaker
призначений для **серійних або систематичних** збоїв, коли подальші
спроби вже не підвищують шанс успіху, а лише погіршують ситуацію. Саме
тому в надійних агентних системах ці два механізми не замінюють один
одного, а працюють разом: retry намагається відновити одиничний збій, а
circuit breaker зупиняє каскад безнадійних повторів. Для backoff і
jitter <a href="https://tenacity.readthedocs.io/en/latest/api.html"
rel="noopener noreferrer" target="_blank">Tenacity</a> прямо підтримує
`wait_exponential`, `wait_exponential_jitter` та
`wait_random_exponential`.

  

``` ql-blockquote
☝️ Отже, retry і circuit breaker працюють на різних рівнях: перший дає шанс одиничній невдалій спробі, другий вчасно зупиняє повтори, коли сервіс збоїть систематично. Разом вони захищають агента і від випадкових збоїв, і від каскаду безнадійних викликів.
```

  

``` ql-blockquote
💡 Додатковий матеріал

Нижче розглянуто реалізацію circuit breaker для асинхронних викликів інструментів: перемикання між станами, захист від конкурентного доступу і правила, на які помилки breaker має реагувати. Блок допоможе перенести патерн у робочий код, а для роботи в курсі достатньо розуміти його концепцію з основного тексту.
```

  

**Приклад: Circuit Breaker для асинхронних tool-викликів**

``` python
import asyncio
import time
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import TypeVar

T = TypeVar("T")

class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitOpenError(Exception):
    """Виклик заблоковано, бо circuit breaker відкритий."""

# Використовуємо той самий TransientError,
# що був визначений у попередніх підпунктах лекції.

class CircuitBreaker:
    """Асинхронний circuit breaker для зовнішніх викликів.

    Призначення:
    - відсікати каскадні retry при систематичних збоях;
    - швидко переходити на fallback;
    - пропускати лише одну пробну спробу в HALF_OPEN.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        cooldown_seconds: float = 60.0,
        name: str = "default",
    ) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.name = name

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at: float | None = None

        # Захист від одночасної мутації стану
        # кількома asyncio-задачами.
        self._lock = asyncio.Lock()

        # У HALF_OPEN дозволяємо лише одну пробну спробу.
        self._probe_in_flight = False

    async def _before_call(self) -> None:
        """Перевіряє, чи можна виконувати виклик."""
        async with self._lock:
            now = time.monotonic()

            if self.state == CircuitState.CLOSED:
                return

            if self.state == CircuitState.OPEN:
                if (
                    self.opened_at is None
                    or now - self.opened_at < self.cooldown_seconds
                ):
                    raise CircuitOpenError(
                        f"Circuit '{self.name}' is OPEN."
                    )

                # Cooling period завершився:
                # переходимо до пробного режиму.
                self.state = CircuitState.HALF_OPEN
                self._probe_in_flight = False

            if self.state == CircuitState.HALF_OPEN:
                if self._probe_in_flight:
                    raise CircuitOpenError(
                        f"Circuit '{self.name}' is HALF_OPEN "
                        "and probe is already running."
                    )
                self._probe_in_flight = True

    async def _record_success(self) -> None:
        """Успішний виклик закриває circuit і скидає лічильник."""
        async with self._lock:
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.opened_at = None
            self._probe_in_flight = False

    async def _record_failure(self) -> None:
        """Транзієнтний збій наближає або переводить circuit в OPEN."""
        async with self._lock:
            self.failure_count += 1
            self._probe_in_flight = False

            if (
                self.state == CircuitState.HALF_OPEN
                or self.failure_count >= self.failure_threshold
            ):
                self.state = CircuitState.OPEN
                self.opened_at = time.monotonic()

    async def execute(
        self,
        func: Callable[..., Awaitable[T]],
        *args,
        fallback: Callable[..., Awaitable[T]] | None = None,
        **kwargs,
    ) -> T:
        """Виконує асинхронну функцію через circuit breaker.

        Важливо: breaker «трипаємо» лише на TransientError.
        Перманентні або валідаційні помилки не повинні
        відкривати circuit, бо вони не характеризують
        здоров'я зовнішнього сервісу.
        """
        try:
            await self._before_call()
        except CircuitOpenError:
            if fallback is not None:
                return await fallback(*args, **kwargs)
            raise

        try:
            result = await func(*args, **kwargs)
        except TransientError:
            await self._record_failure()
            raise
        except Exception:
            # Не вважаємо перманентні помилки
            # ознакою деградації сервісу.
            await self._record_success()
            raise
        else:
            await self._record_success()
            return result
# Приклад використання

search_breaker = CircuitBreaker(
    failure_threshold=3,
    cooldown_seconds=30.0,
    name="web_search",
)

async def safe_search(query: str) -> str:
    return await search_breaker.execute(
        web_search_api,
        query,
        fallback=cached_search,
    )
```

У цій версії є три важливі рішення, які покращують роботу:

- По-перше, для `cooldown` використано `time.monotonic()`, а не
  `time.time()`: монотонний годинник не залежить від корекції системного
  часу і краще підходить для вимірювання інтервалів.
- По-друге, зміна стану захищена через `asyncio.Lock`, тому кілька
  одночасних асинхронних задач не зламають лічильник помилок і не
  переведуть breaker у неконсистентний стан.
- По-третє, у `HALF_OPEN` дозволяється лише **один** probe-виклик; без
  цього кілька конкурентних задач могли б одночасно “пробити” сервіс і
  звести нанівець сенс напіввідкритого режиму.

⚠️ **Важливе практичне уточнення до цього прикладу.** Для production
версії потрібно окремо обробляти `asyncio.CancelledError`, щоб
гарантовано очищати `_probe_in_flight`. Також бажано вводити «покоління»
стану breaker (або еквівалентний маркер), щоб запізнілий успішний
виклик, який стартував до переходу в `OPEN`, не закривав breaker
передчасно і не оминав `cooldown`.

  

Ще одна принципова деталь — **breaker повинен реагувати не на всі
винятки, а лише на ті, що справді характеризують нестабільність
зовнішнього сервісу**. У наведеному прикладі це `TransientError`, тобто
timeout, тимчасова недоступність, rate limit або інші збої, які вже були
класифіковані як транзієнтні в попередніх підпунктах лекції. Натомість
валідаційна помилка, помилка бізнес-логіки або некоректний аргумент не
повинні «відкривати» circuit, бо вони не означають, що downstream-сервіс
перевантажений або впав. Це і є
<a href="https://martinfowler.com/bliki/CircuitBreaker.html"
rel="noopener noreferrer" target="_blank">правильний спосіб</a>
пов’язати circuit breaker з таксономією помилок.

  

Наведена реалізація є **process-local**: вона зберігає стан у пам’яті
процесу і синхронізується лише між `asyncio`-задачами через `Lock`. Для
одного воркера цього достатньо, але в багатопроцесній або
багаторепліковій системі такий breaker буде «локальним» для кожного
інстанса окремо. У production-сценаріях із кількома репліками стан
circuit breaker зазвичай виносять у спільне сховище на кшталт Redis або
іншого coordination layer, інакше кожен процес бачитиме власну картину
збоїв.
