"""Fixtures every layer shares: a flaky API and a client on it."""

import pytest
import pytest_asyncio

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI


async def no_wait(seconds: float) -> None:
    """A sleep that returns at once, so a test of backoff takes no time."""


@pytest.fixture
def api():
    return FlakyAPI()


@pytest_asyncio.fixture
async def client(api):
    async with AiofetchClient("http://api.test", transport=api, sleep=no_wait) as client:
        yield client  # the code after yield is teardown: the client is closed here
