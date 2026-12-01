"""An eval: read a 200-token answer through a flaky provider, score it, repeat with new seeds."""

import asyncio
from collections.abc import Mapping

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI, json_response
from aiofetch.transport import Response

ANSWER = [f"tok{n}" for n in range(200)]  # the answer every run must deliver
PAGE = 8


class TokenStream:
    """A model's answer served in pages of tokens, failing as a seeded FlakyAPI fails."""

    def __init__(self, seed: int) -> None:
        self.flaky = FlakyAPI(fail_rate=0.2, limit_rate=0.05, retry_after="0", seed=seed)

    async def get(self, path: str, params: Mapping[str, str] | None = None) -> Response:
        answer = await self.flaky.get(path)  # 503, 429 or 200, decided by the seed
        if answer.status != 200:
            return answer
        start, count = int((params or {})["start"]), int((params or {})["count"])
        return json_response(200, {"tokens": ANSWER[start : start + count]})

    async def aclose(self) -> None:
        pass


async def no_wait(seconds: float) -> None:
    pass


def score(expected: list[str], got: list[str]) -> float:
    """The percent of expected tokens delivered in their place: 100 means all of them, in order."""
    right = sum(a == b for a, b in zip(expected, got, strict=False))
    return 100 * right / max(len(expected), len(got))


async def one_run(seed: int) -> tuple[float, int]:
    """One read of the whole answer: its score, and how many retries it needed."""
    async with AiofetchClient(
        "http://model.test", transport=TokenStream(seed), attempts=6, sleep=no_wait
    ) as client:
        got: list[str] = []
        for start in range(0, len(ANSWER), PAGE):
            page = await client.get_json("/v1/tokens", {"start": str(start), "count": str(PAGE)})
            assert isinstance(page, dict)
            got.extend(page["tokens"])
    return score(ANSWER, got), client.stats.retries


def evaluate(seeds: list[int]) -> list[tuple[int, float, int]]:
    return [(seed, *asyncio.run(one_run(seed))) for seed in seeds]


if __name__ == "__main__":
    runs = evaluate([1, 2, 3])
    for seed, points, retries in runs:
        print(f"seed {seed}: score {points:.0f}%, {retries} retries")
    print(f"mean score over {len(runs)} runs: {sum(r[1] for r in runs) / len(runs):.0f}%")
