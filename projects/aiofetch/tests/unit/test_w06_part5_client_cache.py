import pytest

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI


@pytest.mark.asyncio
async def test_a_repeated_call_is_answered_from_the_cache():
    api = FlakyAPI()
    async with AiofetchClient("http://api.test", transport=api, cache_size=100) as client:
        first = await client.get_json("/items/7")
        again = await client.get_json("/items/7")
        await client.get_json("/items/7", {"fields": "id"})
    assert first == again and api.calls["/items/7"] == 2  # the params made the third a miss
    assert client.cache is not None and client.cache.hits == 1


@pytest.mark.asyncio
async def test_three_hundred_distinct_paths_never_grow_the_cache_past_its_size():
    async with AiofetchClient("http://api.test", transport=FlakyAPI(), cache_size=50) as client:
        for n in range(300):
            await client.get_json(f"/items/{n}")
    assert client.cache is not None
    assert len(client.cache) == 50 and client.cache.evictions == 250
