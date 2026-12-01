"""Telemetry: one request id per call, log events, spans and a bounded counter."""

import logging
import re
from collections.abc import Mapping
from contextvars import ContextVar
from enum import StrEnum

import httpx
from opentelemetry import metrics, propagate, trace

from aiofetch._version import __version__

log = logging.getLogger("aiofetch")
SECRET_HEADERS = frozenset({"authorization", "proxy-authorization", "x-api-key", "cookie"})

# the current call's id: set once per get_json, read by every outbound request
request_id: ContextVar[str | None] = ContextVar("aiofetch_request_id", default=None)

tracer = trace.get_tracer("aiofetch", __version__)
meter = metrics.get_meter("aiofetch", __version__)
requests = meter.create_counter("aiofetch.requests", unit="{request}", description="get_json calls")
ID_SEGMENT = re.compile(r"\d+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class Event(StrEnum):
    """Every log event's name: one fixed spelling, so a search for it finds them all."""

    SEND = "send"
    RETRY = "retry"
    DONE = "done"
    FAILED = "failed"
    CACHE_HIT = "cache_hit"


def redact(headers: Mapping[str, str]) -> dict[str, str]:
    """The headers with every secret's value replaced, safe to log or attach to a span."""
    return {k: "[redacted]" if k.lower() in SECRET_HEADERS else v for k, v in headers.items()}


def route_of(path: str) -> str:
    """The path's template: ids become {id}, so /items/7 and /items/8 are one route."""
    return "/".join("{id}" if ID_SEGMENT.fullmatch(part) else part for part in path.split("/"))


async def correlate(request: httpx.Request) -> None:
    """An httpx request hook: stamp the call's id and the trace context on the way out."""
    rid = request_id.get()
    if rid is not None:
        request.headers["x-request-id"] = rid
    propagate.inject(request.headers)  # adds traceparent while a span is recording
    extra = {"event": Event.SEND, "request_id": rid, "headers": redact(request.headers)}
    log.debug("sending %s %s", request.method, request.url.path, extra=extra)
