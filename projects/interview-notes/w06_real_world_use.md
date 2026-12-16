# Week 6 - Real-world use

How I use Week 6 in my own projects. Theory: [[w06_theory]]. Templates: [[w06_practical]].

---

## Habit 1. Ship it properly

**Goal:** someone else can install my code with one command and trust it, without reading it.

### The path from my code to someone's install

```mermaid
flowchart TD
    A[My code in src/] --> B[pyproject.toml<br/>name, version, ranges]
    B --> C[uv.lock<br/>exact versions, committed]
    C --> D[uv build<br/>wheel + sdist]
    D --> E{twine check}
    E -- fails --> B
    E -- passes --> F[Install in an empty venv<br/>import every module]
    F -- a module fails --> B
    F -- all import --> G[Ship it]
```

### The steps, in plain words

1. **One label file:** pyproject.toml says the name, the Python version, and every library my code imports. If my code imports it, it must be listed.
2. **One version, one place:** the version number lives only in `_version.py`. To release, I change it there and nowhere else.
3. **Safe ranges:** each library gets a lowest and a highest version: `>=` the one I tested, `<` the next big (major) version. A major version may break my code.
4. **Lock file:** uv.lock writes down the exact version of everything. I commit it, so my laptop and CI install the same things.
5. **Heavy extras:** big optional libraries (like numpy) go in an extra, such as `[ml]`. People who don't need them don't download them.
6. **Build and check:** `uv build` makes the files people install. `twine check` checks their details before any upload. An upload can't be undone.
7. **Test the installed copy:** install the built wheel in an empty environment and import every module. My own setup can hide a missing library; an empty one can't.

### Quick check before I ship

- [ ] Every import is listed in pyproject.toml
- [ ] Every range has a ceiling below the next major
- [ ] uv.lock is committed
- [ ] twine check: 2 of 2 PASSED
- [ ] A fresh install imports every module

### Technical things I need to know

| Need | Tool | What to remember |
|---|---|---|
| Describe the package | `pyproject.toml` (PEP 621) | `[project]`: name, `requires-python`, `dependencies`; `dynamic = ["version"]` |
| Build it | hatchling | `[build-system]` `requires = ["hatchling>=1.32,<2"]`; never in dependencies |
| One version | `_version.py` | `[tool.hatch.version] path = "src/<pkg>/_version.py"`; `__init__.py` imports it |
| Version ranges | SemVer | `>=tested,<next major`; below 1.0, only the lock protects you |
| Same versions everywhere | `uv.lock` | `uv lock`, commit it; CI runs `uv sync --locked` |
| Optional heavy libraries | extras | `[project.optional-dependencies] ml = [...]`; install `pkg[ml]` |
| A terminal command | console script | `[project.scripts] name = "pkg.__main__:run"` |
| Type hints ship | `py.typed` | an empty file in the package |
| Make the release files | `uv build` | a wheel (installs fast) and an sdist (source) in `dist/` |
| Check them | twine | `uv run twine check dist/*`; before any upload, since uploads can't be undone |
| Try a library once | `uv run --with lib` | throwaway only; real code goes in pyproject.toml |
| Private packages | index pin | `[[tool.uv.index]] explicit = true` + `[tool.uv.sources]`, so a fake on PyPI can't sneak in |

### Asking an AI to prove it works on someone else's machine

At the start of a project:

> "Set up this Python package with pyproject.toml (PEP 621) and hatchling. Put the version only in src/<pkg>/_version.py. Give every dependency a range from the version you tested to below the next major. Put heavy libraries in an extra. Commit uv.lock."

Before shipping:

> "Write scripts/verify_dist.py: run uv build, twine check both files, install the wheel in a new empty venv, import every module (with and without each extra), and run the console script. Exit 1 if anything fails."

Check the AI's answer for:

1. **No ceiling:** a dependency like `httpx>=0.28` with no `<1`.
2. **Two versions:** the version typed in pyproject.toml and in the code.
3. **Builder in dependencies:** hatchling listed where users would install it.
4. **Lazy install check:** only `import <pkg>`, which never touches the other modules.
5. **Missing lock:** uv.lock left out of git.
6. **Heavy core:** numpy or similar in the main dependencies instead of an extra.

---

## Habit 2. Prove it works

**Goal:** tests check my code every time I change it, so I can change it without fear.

Not the same as Habit 1's fresh install: that checks the code *installs* on someone else's machine. This checks the code *behaves* correctly.

### The test pyramid

```mermaid
flowchart TD
    U[Unit tests<br/>many, small, under 2 s<br/>fake network with respx] --> P[Property tests<br/>Hypothesis, random inputs]
    P --> I[Integration tests<br/>real replies, recorded once with VCR]
    I --> G{Coverage gate<br/>90% of branches?}
    G -- below 90% --> X[Build fails: add tests]
    G -- 90% or more --> OK[Proven]
```

### The five ways, in plain words

1. **Unit tests:** small, fast checks on one piece at a time, like "a 429 with Retry-After 7 waits exactly 7 seconds". They run on every save.
2. **Fake network (respx):** I tell respx what reply each URL gives, and it catches my client's requests before they reach the internet. Only the network is fake, so all my real code (retries, breaker, limiter) still runs.
3. **Property tests (Hypothesis):** I write a rule that must always hold, like "never crashes". Hypothesis throws hundreds of odd inputs at it, and when one breaks it, shrinks it to the smallest input that still breaks it.
4. **Recordings (VCR):** a real server reply is recorded once into a cassette file, with the key and IP scrubbed out. After that, tests replay the cassette, offline. A changed request is refused, not answered with an old reply.
5. **Coverage gate:** the build fails if tests run less than 90% of the code's branches. Branch coverage also catches an `if` whose other side never ran.

### Quick check before I trust my tests

- [ ] The fake sits at the network, never on my own functions
- [ ] Anything my code awaits is faked with AsyncMock, not MagicMock
- [ ] Unit tests make 0 real network calls
- [ ] Cassettes hold no keys or personal data
- [ ] Branch coverage is 90% or more

### Technical things I need to know

| Need | Tool | What to remember |
|---|---|---|
| Run tests | pytest | `uv run pytest -q`; files start `test_`; plain `assert` |
| Shared setup | fixtures in `tests/conftest.py` | code after `yield` is cleanup; default scope = fresh per test |
| Many cases | `@pytest.mark.parametrize` | one row = one test |
| Async tests | pytest-asyncio | `@pytest.mark.asyncio`; `asyncio_mode = "strict"` |
| Fake what my code awaits | `unittest.mock.AsyncMock` | check `await_count`, `assert_awaited_once_with(...)` |
| Fake the network | respx (for httpx) | `respx_mock.get("/path").mock(side_effect=[...])`; unmatched requests fail |
| Odd inputs | Hypothesis | `@given(strategy)` + a property; `derandomize=True` in CI |
| Real replies, offline | vcrpy | record with `VCR_RECORD=once`; `filter_headers`, scrub the body; `match_on` method, URL, body |
| How much is tested | pytest-cov | `uv run pytest --cov --cov-branch`; `fail_under = 90` in pyproject.toml |
| Labels for slow tests | markers | register them; `--strict-markers`; `-m "not integration"` |

### Asking an AI to prove it works

At the start of a project:

> "Write tests in layers. Unit tests under 2 seconds with no real network: fake only the HTTP layer with respx, never my own functions. Use AsyncMock for anything awaited. Put shared setup in tests/conftest.py. Add one Hypothesis property for any parser. Record real API replies once with vcrpy, scrubbing keys and IPs, matching on method, URL and body. Add a branch-coverage gate at 90%."

Check the AI's tests for:

1. **Patching my own code:** a patch on `get_json` (or any function I wrote) means my real logic never ran.
2. **Wrong mock:** MagicMock on something awaited passes while nothing ran.
3. **Calls, not awaits:** `assert_called_once` instead of `assert_awaited_once_with`.
4. **Loops instead of parametrize:** a loop hides every failure after the first.
5. **Leaky cassettes:** a key, token or IP inside a recorded file.
6. **Real network in unit tests:** anything that would fail with Wi-Fi off.

---

## Habit 3. See inside it, and measure, don't guess

**Goal:** when something is slow, broken, leaking or stuck, I find out why from evidence, not hunches.

Two halves: **see inside** (the code reports what it's doing while it runs) and **measure** (tools that find where time and memory go).

### From "something's wrong" to the cause

```mermaid
flowchart TD
    S[Something's wrong] --> Q{What kind?}
    Q -- one call failed --> L[Logs: filter by its request_id]
    Q -- slow --> T[Spans: which attempt or stage took the time]
    T --> W{Waiting or working?}
    W -- waiting --> C[Run things side by side, cache repeats]
    W -- working --> F[Profile: cProfile / py-spy --idle, fix the hot function]
    Q -- memory climbs --> M{tracemalloc climbs too?}
    M -- yes --> R[Leak: find the line, then who holds it]
    M -- no, only RSS --> FR[Fragmentation]
    Q -- frozen --> D[py-spy dump: where each thread is stuck]
```

### The steps, in plain words

1. **Logs with one ID:** every log line is JSON with named fields, and every line of one call carries the same `request_id`. To follow one failing call, filter by its ID.
2. **Spans:** one timed block per call, plus one per attempt or stage. A slow call shows whether one attempt was slow, or many short ones with gaps (retries).
3. **Metrics:** running counts, like requests by route and outcome. Labels stay small and fixed, never a user ID or full path.
4. **Nothing secret:** keys and personal data are masked before anything is logged, traced or counted.
5. **Profile before fixing:** cProfile on a script, py-spy on a running one. Sort by tottime to find the function doing the work.
6. **Waiting vs working:** waiting for the network or disk means overlap the waits; busy CPU means faster code or more processes.
7. **Memory over time:** a long seeded run with tracemalloc snapshots. A line that grows at every checkpoint is a leak; a cache that grows then stops is fine.
8. **Stuck programs:** `py-spy dump --pid <id>` shows the line each thread is stuck on, without stopping it.

### Quick check before I say "it's fine"

- [ ] Every log line has a request ID, and no key anywhere
- [ ] A slow call shows its attempts as spans
- [ ] Counters only use small fixed labels
- [ ] I profiled before optimising
- [ ] A 10,000-call run shows no line growing every checkpoint
- [ ] Every cache and per-call list has a size limit

### Technical things I need to know

| Need | Tool | What to remember |
|---|---|---|
| Logs as JSON | logging + python-json-logger (or structlog) | fields in `extra=`; event names in a `StrEnum` |
| One ID per call | `contextvars.ContextVar` | set at the start of a call, `reset(token)` in `finally` |
| Library logging | `logging.NullHandler()` | the library adds only this; the app sets up output once |
| Spans | OpenTelemetry API | `tracer.start_as_current_span(...)`; the app installs the SDK |
| Carry the trace | `traceparent` header | `propagate.inject(headers)` in a request hook |
| Counters | OpenTelemetry metrics | `counter.add(1, {"url.template": ..., "outcome": ...})` |
| Mask secrets | `redact()` | swap secret header values; log URL templates, not full URLs |
| Where time goes | cProfile | `python -m cProfile -s tottime script.py` |
| Live program | py-spy | `py-spy record --idle`; `py-spy dump --pid <id>` (needs sudo) |
| Where memory goes | tracemalloc | compare two snapshots; `gc.get_referrers` finds the holder |
| Bounded memory | `TTLCache`, `deque(maxlen=N)`, `__slots__` | every cache needs a size and an age |
| Crash details | pdb | `python -m pdb script.py`, post-mortem at the crash; `up` to the caller |

### Asking an AI to make it observable

At the start of a project:

> "Add structured JSON logging with a request_id ContextVar set per job and fixed event names in a StrEnum; the library adds only a NullHandler. Add an OpenTelemetry span per job and per stage, using only the API. Count jobs by stage and outcome, never by ID. Redact secret headers before logging. Bound every cache with maxsize and ttl."

When it's slow or leaking:

> "Before changing code, profile it: run cProfile sorted by tottime and py-spy record --idle, and tell me if it's waiting or working. For memory, run N seeded iterations with tracemalloc snapshots every N/10 and list lines that grow at every checkpoint."

Check the AI's answer for:

1. **A global for the ID:** it gets overwritten at an await; it must be a ContextVar.
2. **basicConfig in a library:** lines print twice; the library adds only a NullHandler.
3. **IDs as labels:** a user ID or full path on a counter grows forever.
4. **Secrets in logs:** a key or token in a log line or span.
5. **Optimising without numbers:** a "faster" change with no profile behind it.
6. **Unbounded growth:** a cache, list, set or dict kept per call with no limit.
7. **A bare except:** it swallows cancellation, so shutdown hangs.

---
