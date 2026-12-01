"""Request ids: one per get_json call, sent with every attempt of it."""

from contextvars import ContextVar

import httpx

# the current call's id: set once per get_json, read by every outbound request
request_id: ContextVar[str | None] = ContextVar("aiofetch_request_id", default=None)


async def correlate(request: httpx.Request) -> None:
    """An httpx request hook: stamp the call's id on the way out."""
    rid = request_id.get()
    if rid is not None:
        request.headers["x-request-id"] = rid
