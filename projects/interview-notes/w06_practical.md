# Week 6 - Practical: aiofetch v1.0.0

Theory takeaways: [[w06_theory]].

## Templates

Reusable checklists from each Part's "Reuse it" (checked against the video scripts).

- [[#Part 1 template - Release (every Python library I ship)]]
- [[#Part 2 template - Unit tests (every async client)]]
- [[#Part 3 template - Test pyramid (every project's test layers)]]
- [[#Part 4 template - Telemetry and the gate (every service I instrument)]]
- [[#Part 5 template - Measured, bounded and flat (every long-running client)]]

---

### Part 1 template - Release (every Python library I ship)

**1. pyproject.toml** (swap `mypkg` for the package name)

```toml
[project]
name = "mypkg"
dynamic = ["version"]                 # never type the version here
requires-python = ">=3.12"
dependencies = [                      # every runtime import; each >=tested,<next major
    "httpx>=0.28,<1",                 # below 1.0, only uv.lock truly protects you
    "pydantic>=2.13,<3",
]

[project.optional-dependencies]
ml = ["numpy>=2,<3"]                  # heavy imports, grouped by job; users ask for mypkg[ml]

[project.scripts]
mypkg = "mypkg.__main__:run"          # the terminal command -> run() in __main__.py

[build-system]
requires = ["hatchling>=1.32,<2"]     # build tool only, never in dependencies
build-backend = "hatchling.build"

[tool.hatch.version]
path = "src/mypkg/_version.py"        # hatchling reads the version here
```

Dev-only tools (twine, pytest) go in with `uv add --dev <tool>`.

**2. One version, one place**

- `src/mypkg/_version.py`: `__version__ = "1.0.0"`
- `src/mypkg/__init__.py`: `from ._version import __version__` (and add `"__version__"` to `__all__`)
- New release = edit `_version.py` only.

**3. The command**

- `src/mypkg/__main__.py`: `run()` prints `mypkg <version>` for `--version` and exits 0; anything else goes to `main()`.
- Import `__version__` there too, or `--version` crashes.

**4. uv.lock**

- Commit it. CI runs `uv sync --locked`, so laptop and CI install the same versions.

**5. Checks (tests/integration/)**

- Version test: pyproject says `dynamic = ["version"]` and `mypkg.__version__` is right.
- Import test: read every file in `src/mypkg/` with `ast` (never run it); every outside import must be in dependencies or an extra.
- Command test: fake `sys.argv`, catch `SystemExit`, check exit 0 and the printed version (`monkeypatch`, `capsys`).

**6. Proof before upload (scripts/verify_dist.py)**

1. Delete old files in `dist/`, then `uv build` (wheel + sdist).
2. `twine check` both files: 2 of 2 PASSED.
3. Open the wheel as a zip: list its modules, check `py.typed` is inside.
4. Make an empty venv, install the plain wheel, import every module. Only extra-only modules may fail.
5. Install `wheel[ml]` and import every module again: 0 failures.
6. Run the installed command with `--version`.
7. Exit 0 only if all of that holds.

Order: build -> twine check -> empty venv -> import every module -> upload.

---

### Part 2 template - Unit tests (every async client)

```text
fixture      the fake service, and a client open on it, closed after yield (tests/conftest.py)
mock         the transport (respx under httpx), never the code under test
sleep        AsyncMock(), so backoff costs no time and is counted
script       the answers, in order: 503, 503, 200
assert       calls made, awaits counted, stats read
patch        a name where it's looked up: "package.module.name"
```

Example, from Part 2 Step 2 (503, 503, then 200):

```python
URL = "https://api.test"
pytestmark = [pytest.mark.asyncio, pytest.mark.respx(base_url=URL)]

async def test_retries_then_succeeds(respx_mock):
    sleep = AsyncMock()                   # stands in for asyncio.sleep, counts awaits
    route = respx_mock.get("/items/7").mock(
        side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(200, json={"id": 7})]
    )
    async with AiofetchClient(URL, sleep=sleep) as client:
        assert await client.get_json("/items/7") == {"id": 7}
    assert route.call_count == 3          # calls made
    assert sleep.await_count == 2         # one backoff before each retry
    assert client.stats.retries == 2      # stats read
```

My own review checklist (not from the video) for AI-written tests: is the fake at the network (not get_json)? is sleep an AsyncMock? are awaits checked, not just calls? is the patch at the use site?

---

### Part 3 template - Test pyramid (every project's test layers)

```text
unit          scripted answers, every layer real, under 2 s       runs on every save
property      a rule for every input: @given, 200 examples        <- blank 1: the rule
integration   real HTTP recorded once; scrub, match strictly      <- blank 2: what to scrub
eval          a score, not exact text; >= 3 seeded runs; a mean   <- blank 3: the threshold
coverage      branch = true, fail_under = 90                      runs with the full suite
```

The blanks, as Part 3 fills them for aiofetch:

1. The rule: `retry_after(header)` is a wait of 0 or more seconds, or None, and never a crash. Hypothesis: `@settings(max_examples=200, derandomize=True)`.
2. What to scrub: the Authorization header (`filter_headers`) and the IP that httpbin echoes in the body (`before_record_response`). Match on method, scheme, host, port, path, query and body. Record once with `VCR_RECORD=once`; otherwise replay only.
3. The threshold: every token of a 200-token answer delivered in order, so 100% on seeds 1, 2 and 3.

Coverage gate in pyproject.toml:

```toml
[tool.coverage.run]
branch = true
source = ["aiofetch"]

[tool.coverage.report]
fail_under = 90
show_missing = true
```

The video's "your turn": seeds 1 and 2 pass, seed 3 scores 96%. Don't ship. One run losing tokens means a retry path drops pages. Find it from seed 3's retries, fix it, keep seed 3 as a regression run, then evaluate seeds 1 to 5: every score must be 100.

---

### Part 4 template - Telemetry and the gate (every service I instrument)

**Takeaway (my words):** one request id per call, carried on every structured log line; one span for the whole call plus one per attempt; redact keys and personal data, and keep counter labels small; pre-commit gates every commit on my laptop, and CI runs the same gate on every push.

```text
logs      library: one logger, a NullHandler; fields in extra, event names in a StrEnum
id        one per call, in a ContextVar; stamped on each request    <- blank 1: header name
spans     one INTERNAL per call, one CLIENT per attempt
metrics   labels from small fixed sets only                         <- blank 2: the labels
secrets   redact() before anything is emitted
gate      ruff, format, large files, secrets, mypy --strict          <- blank 3: the CI command
```

The blanks, as Part 4 fills them for aiofetch:

1. Header name: `x-request-id`.
2. The labels: the URL template (`/items/{id}`) and the outcome. Never a full path, user ID, email or request ID.
3. The CI command: `uv run pre-commit run --all-files` (a commit can skip hooks with `--no-verify`, CI can't).

The video's "your turn": a teammate wants the user's email on every span. No: an email is personal data, and spans get copied to vendors and dashboards. Use the request ID, and keep the user-to-ID link inside your own service. `get_json` already puts that ID on its span (`aiofetch.request_id`), so nothing to write.

---

### Part 5 template - Measured, bounded and flat (every long-running client)

**Takeaway:** every cache has both limits (size and age) and stores the answer after the await; anything kept per call gets a limit; a seeded 10,000-call harness proves memory stays flat.

```text
cache     TTLCache(maxsize, ttl): both required; store after the await   <- blank 1: the key
lists     anything appended per call has a bound: deque(maxlen=N)
harness   N seeded calls; snapshot every N/10; gc.collect() first
leak      a line that grows at every checkpoint, by more than T           <- blank 2: T
report    RSS beside traced memory, so fragmentation shows                <- blank 3: the file
```

The blanks, as Part 5 fills them for aiofetch:

1. The key: the path plus its parameters as sorted pairs, so the same parameters in any order make one key (a tuple, because a dict can't be hashed).
2. T: `GROWTH = 10 * 1024` bytes overall. The cache's line grows then stops at maxsize, so it isn't a leak.
3. The file: `perf/rss.csv`, for the graph in PERF.md.

The planned mistake: Week 4's `timed` decorator appended every call's time to `Stats.seconds`, a list nothing emptied. Fix: `deque(maxlen=1000)`.

The video's "your turn": a teammate adds `self.seen.add(path)` to get_json. The set grows with every new path, so its line grows at every checkpoint and the run exits 1. Fix: count route templates with a `Counter` instead; 10,000 paths make one key.

---

## Open questions

## My clarifying questions

## The rules, in my words

## The call's path, drawn from memory

## Part log
| Part | Branch | Tests | Measurement | What I'd tell the interviewer |

## The question in each part

## Measurements
- twine check:            wheel size:        warm sync:        import time:
- unit suite:             tests collected:   real network calls:
- branch coverage:        Hypothesis examples / crashes:        eval runs / scores:
- ruff / mypy findings:   pre-commit:        spans for a three-attempt call:
- 10,000 calls: retention sites:        RSS drift after warm-up:        time saved by concurrency:

## Debug round and gauntlet

## My best three bug stories (seven beats each)

## Follow-up answers

## Mock score

## Cold quiz score, rebuild time, and the gauntlet time
