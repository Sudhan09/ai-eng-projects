"""The retention harness: 10,000 seeded calls, with the heap measured every 1,000.

A line of code whose memory grows at every checkpoint is an unbounded retention site: in a
service that runs for days, it is a leak. `python perf/stability.py` prints each checkpoint and
the sites it found, and writes perf/rss.csv for the graph in PERF.md.
"""

import asyncio
import gc
import itertools
import random
import sys
import tracemalloc
from pathlib import Path

import objgraph
import psutil

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI

ITERATIONS, EVERY = 10_000, 1_000
GROWTH = 10 * 1024  # bytes a site must gain overall, on top of growing at every checkpoint


async def no_wait(seconds: float) -> None:
    pass


async def calls(client: AiofetchClient, rng: random.Random, n: int) -> None:
    for _ in range(n):
        await client.get_json(f"/items/{rng.randrange(5_000)}")  # 5,000 distinct keys


def sites(snapshot: tracemalloc.Snapshot) -> dict[str, int]:
    """Bytes held per line of aiofetch code."""
    held: dict[str, int] = {}
    for stat in snapshot.statistics("lineno"):
        frame = stat.traceback[0]
        if Path(frame.filename).parent.name == "aiofetch":  # the package, not this repo folder
            key = f"{Path(frame.filename).name}:{frame.lineno}"
            held[key] = held.get(key, 0) + stat.size
    return held


async def main(cache_size: int = 256) -> int:
    rng, process = random.Random(6), psutil.Process()  # noqa: S311  (seeded test traffic)
    api = FlakyAPI(fail_rate=0.05, retry_after="0", seed=6)
    tracemalloc.start()
    history: list[dict[str, int]] = []
    rows = ["iteration,rss_mib,traced_kib"]
    async with AiofetchClient(
        "http://api.test", transport=api, sleep=no_wait, cache_size=cache_size
    ) as client:
        for done in range(EVERY, ITERATIONS + 1, EVERY):
            await calls(client, rng, EVERY)
            gc.collect()
            history.append(sites(tracemalloc.take_snapshot()))
            if done == EVERY:
                objgraph.growth()  # the baseline: object counts by type after the warm-up
            rss = process.memory_info().rss / 2**20
            traced = tracemalloc.get_traced_memory()[0] / 1024
            rows.append(f"{done},{rss:.1f},{traced:.0f}")
            print(f"{done:>6} calls: RSS {rss:.1f} MiB, traced {traced:,.0f} KiB")

    def grew(site: str) -> bool:
        sizes = [checkpoint.get(site, 0) for checkpoint in history[1:]]  # after warm-up
        return all(a < b for a, b in itertools.pairwise(sizes)) and sizes[-1] - sizes[0] > GROWTH

    growing = [site for site in history[-1] if grew(site)]
    Path(__file__).with_name("rss.csv").write_text("\n".join(rows) + "\n")
    grown = objgraph.growth(limit=3)  # the types with more live objects than after the warm-up
    print("objgraph, types grown since the warm-up:", [(name, extra) for name, _, extra in grown])
    print(f"completed {ITERATIONS:,} calls; unbounded retention sites: {len(growing)}")
    for site in growing:
        print(f"  {site}: {history[1].get(site, 0):,} -> {history[-1][site]:,} bytes")
    return 0 if not growing else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
