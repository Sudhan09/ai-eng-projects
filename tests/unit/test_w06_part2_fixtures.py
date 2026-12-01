import pytest


@pytest.mark.asyncio
async def test_the_client_fixture_is_open_on_its_own_flaky_api(client, api):
    assert await client.get_json("/items/7") == {"id": "7", "name": "item 7"}
    assert api.total == 1  # the request went to this test's FlakyAPI
