# PERF

Runtime evidence for Week 6 Part 5 (aiofetch 1.0.0). Measured on 2026-12-02.

## Memory over 10,000 calls

`uv run python perf/stability.py`: 10,000 seeded calls through a client with `cache_size=256`, a tracemalloc snapshot every 1,000 calls (after `gc.collect()`). A line of aiofetch code that grows at every checkpoint, by more than 10 KiB overall, is an unbounded retention site.

| Run | Unbounded retention sites |
|---|---|
| First run | 1: `client.py:50`, the `@timed` line, 64,128 -> 325,120 bytes. `Stats.seconds` was a list that gained one float per call. |
| After the fix (`deque(maxlen=1000)`) | 0, exit 0 |

RSS and traced memory at each checkpoint, after the fix (`perf/rss.csv`):

| Calls | RSS (MiB) | Traced (KiB) |
|---|---|---|
| 1,000 | 44.2 | 310 |
| 3,000 | 44.5 | 394 |
| 5,000 | 44.8 | 491 |
| 8,000 | 45.1 | 537 |
| 10,000 | 45.4 | 557 |

RSS drifted 0.9 MiB from 3,000 to 10,000 calls. Traced memory rises slowly while the cache fills and the fake API sees new paths (both bounded: 256 cache slots, 5,000 distinct paths), and no single line grows at every checkpoint.

## The cache

- `TTLCache(maxsize, ttl)`: both bounds required; a full cache of 2 evicts the least recently used.
- In the client it is off by default (`cache_size=0`). A repeat is a hit with no network call; 300 paths through a cache of 50 leave exactly 50 entries after 250 evictions.
