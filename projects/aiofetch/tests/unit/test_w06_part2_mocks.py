from unittest.mock import AsyncMock

import httpx
import pytest

from aiofetch.client import AiofetchClient

URL = "https://api.test"
pytestmark = [pytest.mark.asyncio, pytest.mark.respx(base_url=URL)]


async def test_a_503_then_a_200_is_retried_through_the_real_httpx_client(respx_mock):
    sleep = AsyncMock()  # stands in for asyncio.sleep: calling it returns an awaitable
    route = respx_mock.get("/items/7").mock(
        side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(200, json={"id": 7})]
    )
    async with AiofetchClient(URL, sleep=sleep) as client:
        assert await client.get_json("/items/7") == {"id": 7}
    assert route.call_count == 3
    assert sleep.await_count == 2  # one backoff before each retry
    assert client.stats.retries == 2
