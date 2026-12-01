import logging

import httpx
import pytest

from aiofetch.client import AiofetchClient
from aiofetch.telemetry import Event

URL = "https://api.test"


async def no_wait(seconds: float) -> None:
    pass


@pytest.mark.asyncio
@pytest.mark.respx(base_url=URL)
async def test_every_log_line_of_a_call_has_its_id_and_no_key(caplog, respx_mock):
    respx_mock.get("/items/7").mock(side_effect=[httpx.Response(503), httpx.Response(200, json={})])
    caplog.set_level(logging.DEBUG, logger="aiofetch")
    headers = {"authorization": "Bearer sk-test-0000"}
    async with AiofetchClient(URL, headers=headers, sleep=no_wait) as client:
        await client.get_json("/items/7")
    events = [record.event for record in caplog.records]
    assert events == [Event.SEND, Event.RETRY, Event.SEND, Event.DONE]
    assert len({record.request_id for record in caplog.records}) == 1
    assert "sk-test-0000" not in caplog.text
