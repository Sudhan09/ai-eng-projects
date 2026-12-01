import uuid
from unittest.mock import AsyncMock

import httpx
import pytest

from aiofetch.client import AiofetchClient

URL = "https://api.test"
pytestmark = [pytest.mark.asyncio, pytest.mark.respx(base_url=URL)]


async def no_wait(seconds):
    pass


async def test_every_attempt_of_a_call_carries_the_same_request_id(respx_mock, mocker):
    mocker.patch("aiofetch.client.uuid4", return_value=uuid.UUID(int=7))  # where it's looked up
    route = respx_mock.get("/items/7").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={})]
    )
    async with AiofetchClient(URL, sleep=no_wait) as client:
        await client.get_json("/items/7")
    ids = {call.request.headers["x-request-id"] for call in route.calls}
    assert ids == {"00000000-0000-0000-0000-000000000007"}


async def test_a_429_with_retry_after_7_waits_exactly_7_seconds(respx_mock):
    sleep = AsyncMock()  # the wait is recorded and costs no time
    respx_mock.get("/items/7").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, json={}),
        ]
    )
    async with AiofetchClient(URL, sleep=sleep) as client:
        await client.get_json("/items/7")
    sleep.assert_awaited_once_with(7.0)
