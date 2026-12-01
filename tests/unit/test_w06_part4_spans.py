import pytest

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI


async def no_wait(seconds: float) -> None:
    pass


@pytest.mark.asyncio
async def test_a_call_that_takes_three_attempts_is_one_parent_and_three_child_spans(spans):
    api = FlakyAPI(script={"/items/7": [503, 503, 200]})
    async with AiofetchClient("https://api.test", transport=api, sleep=no_wait) as client:
        await client.get_json("/items/7")
    finished = spans.get_finished_spans()
    parents = [s for s in finished if s.name == "aiofetch.get_json"]
    attempts = [s for s in finished if s.name == "GET /items/{id}"]
    assert len(parents) == 1 and len(attempts) == 3
    assert {s.parent.span_id for s in attempts} == {parents[0].context.span_id}
    assert [s.attributes.get("http.request.resend_count") for s in attempts] == [None, 1, 2]
