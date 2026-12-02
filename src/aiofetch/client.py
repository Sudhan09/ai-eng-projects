import asyncio
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Concatenate, Protocol, Self
from uuid import uuid4

from opentelemetry.trace import SpanKind
from tenacity import RetryCallState

from .breaker import CircuitBreaker, State
from .cache import TTLCache
from .errors import FetchError, PermanentError, TransientError
from .limiter import Clock, DualLimiter, Sleep
from .models import ITEM_RESPONSE, ApiError, ItemFound, ItemMissing, ItemMoved
from .results import Result
from .retry import retrying
from .telemetry import Event, log, request_id, requests, route_of, tracer
from .transport import HttpTransport, HttpxTransport, error_for, make_client

if TYPE_CHECKING:
    from .settings import Settings


CacheKey = tuple[str, tuple[tuple[str, str], ...]]  # (path, sorted params)


@dataclass
class Stats:
    attempts: int = 0
    retries: int = 0
    breaker_state: State = "CLOSED"
    seconds: deque[float] = field(default_factory=lambda: deque(maxlen=1000))  # the last 1,000 only


class HasStats(Protocol):
    stats: Stats


def timed[S: HasStats, **P, R](
    fn: Callable[Concatenate[S, P], Awaitable[R]],
) -> Callable[Concatenate[S, P], Awaitable[R]]:
    async def wrapper(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        try:
            return await fn(self, *args, **kwargs)
        finally:
            self.stats.seconds.append(time.perf_counter() - start)

    return wrapper


class AiofetchClient:
    def __init__(
        self,
        base_url: str,
        *,
        max_concurrency: int = 20,
        attempts: int = 4,
        requests_per_minute: float | None = None,
        tokens_per_minute: float | None = None,
        failure_threshold: int = 5,
        reset_timeout: float = 30.0,
        timeout: float = 10.0,
        backoff_base: float = 0.5,
        backoff_cap: float = 30.0,
        transport: HttpTransport | None = None,
        headers: Mapping[str, str] | None = None,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
        logger: logging.Logger | None = None,
        cache_size: int = 0,
        cache_ttl: float = 60.0,
    ) -> None:
        self.base_url = base_url
        self.max_concurrency = max_concurrency
        self.attempts = attempts
        self.timeout = timeout
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.transport = transport
        self.headers = headers
        self.sleep = sleep
        self.logger = logger
        # off by default; when on, bounded both ways: a size and an age
        self.cache: TTLCache[CacheKey, object] | None = (
            TTLCache(cache_size, cache_ttl, clock=clock) if cache_size else None
        )
        self.stats = Stats()
        if requests_per_minute is None:
            self.limiter: DualLimiter | None = None
        else:
            if tokens_per_minute is None:
                tokens_per_minute = requests_per_minute
            self.limiter = DualLimiter(
                requests_per_minute, tokens_per_minute, clock=clock, sleep=sleep
            )
        self.breaker = CircuitBreaker(failure_threshold, reset_timeout, clock=clock)
        self.sem = asyncio.BoundedSemaphore(max_concurrency)

    @classmethod
    def from_settings(cls, settings: "Settings", *, transport: HttpTransport | None = None) -> Self:
        url = str(settings.base_url)
        if transport is None:
            key = settings.api_key.get_secret_value()
            client = make_client(
                url,
                max_connections=settings.max_concurrency,
                timeout=settings.timeout,
                headers={"authorization": f"Bearer {key}"},
            )
            transport = HttpxTransport(client)
        return cls(
            url,
            max_concurrency=settings.max_concurrency,
            attempts=settings.attempts,
            requests_per_minute=settings.requests_per_minute,
            timeout=settings.timeout,
            transport=transport,
        )

    def _transport(self) -> HttpTransport:
        if self.transport is None:
            raise RuntimeError("use AiofetchClient inside 'async with'")
        return self.transport

    async def __aenter__(self) -> Self:
        if self.transport is None:
            client = make_client(
                self.base_url,
                max_connections=self.max_concurrency,
                timeout=self.timeout,
                headers=self.headers,
            )
            self.transport = HttpxTransport(client)
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._transport().aclose()

    async def _attempt(
        self, path: str, params: Mapping[str, str] | None, number: int = 1
    ) -> object:
        self.stats.attempts += 1
        route = route_of(path)
        attributes: dict[str, str | int] = {"http.request.method": "GET", "url.template": route}
        if number > 1:
            attributes["http.request.resend_count"] = number - 1
        # one CLIENT span per attempt: a retried call shows each try, and each try's error
        with tracer.start_as_current_span(
            f"GET {route}", kind=SpanKind.CLIENT, attributes=attributes
        ) as span:
            try:
                async with asyncio.timeout(self.timeout):
                    response = await self._transport().get(path, params)
            except TimeoutError:
                raise TransientError(path, "timeout") from None
            span.set_attribute("http.response.status_code", response.status)
            if response.status >= 400:
                raise error_for(path, response)
            return response.json()

    @timed
    async def get_json(
        self, path: str, params: Mapping[str, str] | None = None, *, tokens: float = 1
    ) -> object:
        logger = self.logger or log
        key: CacheKey = (path, tuple(sorted((params or {}).items())))
        if self.cache is not None and (cached := self.cache.get(key)) is not None:
            fields = {"event": Event.CACHE_HIT, "route": route_of(path)}
            logger.debug("cache hit", extra=fields)
            return cached
        rid = str(uuid4())  # random, so two calls never share an id
        token = request_id.set(rid)
        route = route_of(path)  # a template, never the full path: see Event and requests
        outcome = "error"
        try:
            with tracer.start_as_current_span(
                "aiofetch.get_json", attributes={"url.template": route, "aiofetch.request_id": rid}
            ):
                value = await self._admitted(path, params, tokens)
            outcome = "ok"
        except Exception as exc:
            fields = {"event": Event.FAILED, "request_id": rid, "route": route}
            logger.warning("failed: %s", exc, extra=fields)
            raise
        finally:
            requests.add(1, {"url.template": route, "outcome": outcome})
            request_id.reset(token)
        logger.debug("done", extra={"event": Event.DONE, "request_id": rid, "route": route})
        if self.cache is not None:
            self.cache.put(key, value)  # the awaited answer, never a coroutine or a failure
        return value

    async def _admitted(self, path: str, params: Mapping[str, str] | None, tokens: float) -> object:
        async with self.sem:
            if self.limiter is not None:
                await self.limiter.acquire(tokens)

            async def retried_call() -> object:
                return await self._with_retries(path, params)

            try:
                return await self.breaker.call(retried_call, path)
            finally:
                self.stats.breaker_state = self.breaker.state

    async def get_item(self, item_id: int) -> ItemFound | ItemMissing | ApiError:
        path = f"/v2/items/{item_id}"
        data = await self.get_json(path)
        answer = ITEM_RESPONSE.validate_python(data)
        if isinstance(answer, ItemMoved):
            data = await self.get_json(f"/v2/items/{answer.moved_to}")
            answer = ITEM_RESPONSE.validate_python(data)
            if isinstance(answer, ItemMoved):
                raise PermanentError(path, "moved twice")
        return answer

    async def _with_retries(self, path: str, params: Mapping[str, str] | None) -> object:
        policy = retrying(
            self.attempts,
            base=self.backoff_base,
            cap=self.backoff_cap,
            sleep=self.sleep,
            logger=self.logger,
            on_retry=self._count_retry,
        )
        async for attempt in policy:
            with attempt:
                return await self._attempt(path, params, attempt.retry_state.attempt_number)
        raise RuntimeError("the retry policy always returns or raises before this")

    def _count_retry(self, state: RetryCallState) -> None:
        self.stats.retries += 1

    async def fetch_many(self, paths: Iterable[str]) -> list[Result[object]]:
        tasks: list[asyncio.Task[Result[object]]] = []
        async with asyncio.TaskGroup() as tg:
            for path in paths:
                tasks.append(tg.create_task(self._one(path)))
        results: list[Result[object]] = []
        for task in tasks:
            results.append(task.result())
        return results

    async def _one(self, path: str) -> Result[object]:
        start = time.perf_counter()
        try:
            value = await self.get_json(path)
        except FetchError as exc:
            return Result(path, error=exc, seconds=time.perf_counter() - start)
        return Result(path, value=value, seconds=time.perf_counter() - start)
