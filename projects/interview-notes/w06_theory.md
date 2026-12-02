# Week 6 - Theory notes

One takeaway per concept, in short numbered points. Practical templates and interview notes: [[w06_practical]].

---

### C1. One file declares the package

1. **The label:** pyproject.toml holds the name, the Python version and the dependencies. PEP 621 sets the rules for this project table.
2. **The packer:** the build-system table names hatchling. It only packs the code, so it never goes in dependencies.
3. **One version:** the version lives only in `_version.py`. Hatchling and aiofetch both read it, so one edit updates both.

---

### C2. Ranges, the lockfile and SemVer

1. **Floor and ceiling:** give every dependency both, stopping before the next major: `httpx>=0.28,<1`.
2. **SemVer:** MAJOR.MINOR.PATCH. Patch fixes bugs, minor adds features, major may break code.
3. **Below 1.0:** SemVer promises nothing there, so only uv.lock keeps you safe.
4. **uv.lock:** pins exact versions, so laptop and CI install the same. It's only for your repo; outside users only see your range.

---

### C3. What ships, and proving it

1. **Extras:** heavy optional libraries go in an extra like `[ml]`, so plain users stay light.
2. **Console script and py.typed:** `[project.scripts]` makes the `aiofetch` command; `py.typed` lets type checkers read your hints.
3. **Before upload:** build, then `twine check`, then a fresh install. Uploads can't be undone.
4. **Fresh install:** import every module, with and without the extra. `import aiofetch` alone never touches the other modules.

---

### C4. Environments, one-off runs, workspaces and indexes

1. **.venv:** each project gets its own, so versions never clash.
2. **Editable install:** links .venv to your src folder, so edits work with no reinstall. uv does it for you.
3. **One-off runs:** `uv run --with` tries a library once. Real code puts it in pyproject.toml and uv.lock.
4. **Workspace:** aiofetch and stream-svc under one root with one uv.lock; `{ workspace = true }` uses the live aiofetch.
5. **Pin the index:** a private package comes only from your index (`explicit = true`), so a fake on PyPI can't sneak in.

---

### C5. Fixtures

1. **Setup once:** a fixture builds what a test needs; pytest hands it over by name.
2. **Cleanup always:** code after `yield` runs even when the test fails.
3. **Scope:** keep the default, a fresh one per test. Wide scopes share one object, so use them only for things nothing changes.
4. **Scripts:** with no pytest, `ExitStack` does the cleanup, in reverse order.

---

### C6. One test, many cases

1. **Parametrize:** one test runs once per table row, like `(503, True)`.
2. **Every case shows:** each row is its own test, so every broken case appears. A for loop stops at the first.
3. **Markers:** label tests like `integration`; `pytest -m "not integration"` skips them.
4. **Strict markers:** list them in pyproject.toml with `--strict-markers`, so a typo stops the run.

---

### C7. Async tests and async mocks

1. **Async tests:** pytest-asyncio plus `@pytest.mark.asyncio` runs them on one event loop.
2. **AsyncMock:** fakes anything your code awaits. You set what it returns, and it records every await.
3. **MagicMock:** only for normal (sync) functions. On awaited code it crashes, or passes while nothing ran.
4. **Check awaits:** `await_count == 2` or `assert_awaited_once_with(7.0)`, not just calls.

---

### C8. Mock the network, not your code

1. **Fake the bottom:** fake only the transport, so retry, breaker and limiter really run.
2. **Patch where it's used:** `aiofetch.client.uuid4`, not `uuid.uuid4`. The client keeps its own copy.
3. **Which tool:** respx fakes httpx only; for requests use responses, or pass your own fake transport like FlakyAPI.
4. **ID makers:** `secrets.token_urlsafe` for keys, never `random`; uuid4 for fresh IDs, uuid5 for the same ID from the same name.

---

### C9. The test pyramid and coverage

1. **Three layers:** many fast unit tests, fewer integration tests, a few evals on top. Each catches what the others miss.
2. **Evals:** score a property, not exact text, over 3 or more seeded runs.
3. **Branch coverage:** line coverage can say 100% while an `if`'s false path never ran. Branch coverage catches it.
4. **The gate:** `fail_under = 90` blocks untested code in CI.

---

### C10. Record the real API once: VCR

1. **Record once:** save the real exchange in a cassette, then replay it offline.
2. **Scrub:** remove the key and your IP before saving.
3. **Strict matching:** match method, URL and body, so a changed call fails instead of getting an old answer.
4. **Refresh:** delete the stale cassette, record once, read the diff, commit.

---

### C11. Hypothesis makes up the inputs

1. **Property:** a rule true for every input, like "never crashes".
2. **Strategy:** describes the inputs Hypothesis invents.
3. **Shrinking:** a failure gets cut down to the smallest case, like a long string down to just "²".
4. **Derandomize:** CI tries the same inputs every run.
5. **When to use it:** a clear rule and wildly different inputs: parsers, maths, data cleaning, trading numbers. Example tests stay the default.

---

### C12. Structured logs

1. **Named fields:** log JSON lines with fields like event and attempt, not plain prints.
2. **One ID per call:** every line of a call carries the same `request_id`, kept in a ContextVar. A global gets overwritten at an await.
3. **No double prints:** the library adds only a NullHandler; the app sets up one real handler at the root, once.
4. **Keep propagation on:** turning it off makes library lines skip the app's handler, so the app loses control.
5. **StrEnum:** a fixed menu of event names, each a real string, so it equals "retry" and goes into JSON.

---

### C13. Spans and traces

1. **Why spans:** one total time says slow, not why.
2. **Span and trace:** a span times one piece; each attempt is a child of the get_json span, and the tree is a trace.
3. **Reading it:** one long attempt blames the service; many short attempts with gaps blame retries and backoff.
4. **API only:** the library uses the OpenTelemetry API; spans do nothing until the app installs the SDK.
5. **traceparent:** carries the trace ID (same for every attempt) and the span ID (one per attempt) to the server.

---

### C14. Nothing secret, nothing unbounded

1. **Mask before it leaves:** keys and personal data (emails, names, IPs) never reach logs, spans, metrics or cassettes.
2. **redact:** keeps the header, swaps its value. Log URL templates, never full URLs.
3. **Time series:** a counter keeps one series per set of labels.
4. **Safe labels:** small fixed sets, like a status code or `/items/{id}`.
5. **High cardinality:** a label with endless values (full path, user ID, email, request ID) grows memory and cost forever. IDs go in logs or spans.

---

### C15. The quality gate

1. **ruff:** style and small mistakes, plus risky code like a key made with `random`.
2. **mypy --strict:** checks what each function takes and returns, without running the code.
3. **pre-commit:** runs every hook on each commit and blocks it if one fails, so you fix it on your laptop.
4. **Secrets and big files:** detect-secrets and a size check stop them before they enter git history.
5. **CI too:** `--no-verify` can skip the hooks, so CI runs the same gate on every push.
6. **Local mypy hook:** it must see installed libraries like httpx; ruff reads each file alone.

---

### C16. Measure first: two profilers

1. **Measure, don't guess:** guesses about time are usually wrong.
2. **cProfile:** deterministic, records every call; too slow for production.
3. **Reading the table:** tottime = time inside the function, cumtime = plus what it calls. Sort by tottime to find the real worker.
4. **py-spy:** sampling, snapshots from outside, safe on a live server, draws a flamegraph. Add `--idle`, or it leaves out waiting.
5. **The fix:** I/O-bound (aiofetch: 91% waiting) means overlap the waits. CPU work like parsing big JSON needs a faster parser, smaller answers or more processes.

---

### C17. Caches and lazy generators

1. **Size limit:** when full, evict the least recently used.
2. **Age limit:** a time to live (TTL), so changing data expires. Tests move the clock instead of sleeping.
3. **Async trap:** await first and cache the answer, never the coroutine. A coroutine works once, like a torn ticket.
4. **Generators:** make each value only when asked (a million items: 208 bytes, not 8 MB).
5. **Windows:** aiofetch reads paths in batches, so only one window of results sits in memory.

---

### C18. How Python frees memory, and how memory grows

1. **Reference count:** an object is freed the moment nothing points at it.
2. **Cycles:** objects pointing at each other; the garbage collector frees them on its own.
3. **gc.garbage:** stays empty unless `gc.set_debug(gc.DEBUG_SAVEALL)` keeps what it collects, to inspect.
4. **Two kinds of growth:** a retention leak (something holds objects) or fragmentation (freed, but not handed back). Both raise RSS.
5. **Find it:** tracemalloc shows which line grows (climbs = leak; flat while RSS climbs = fragmentation); `gc.get_referrers` shows who holds it.
6. **The harness:** 10,000 calls, a snapshot every 1,000. A bounded cache levels off; a leak keeps growing.
7. **Hold less:** `__slots__` fixes the fields (96 bytes down to 56); a WeakValueDictionary points without keeping objects alive.

---

### C19. Looking inside: pdb and py-spy dump

1. **Don't rerun:** the crash already knows where it happened.
2. **pdb post-mortem:** opens at the crash; print values, `up` goes to the caller, `down` comes back.
3. **breakpoint():** pauses at a line you pick. `PYTHONBREAKPOINT=0` switches them all off, so a live server never freezes.
4. **py-spy dump:** shows the line each thread of a hung live server is stuck on, without stopping it.
5. **Permission:** ptrace needs an admin (sudo), the parent process, or `SYS_PTRACE` in a container.

---

### C20. Identity is not equality, and names can hide builtins

1. **is vs ==:** `is` asks "same object?", `==` asks "same value?". Twins are equal, but two people.
2. **Interning:** CPython shares small ints (-5 to 256), so `200 is 200` works by chance and `404 is 404` can be False. Never rely on it.
3. **When to use is:** only for one-of-a-kind values: None, True, False, your own sentinels. `x is None` is the everyday one.
4. **Shadowing:** a variable named `list` hides the builtin in that function, so `list(...)` fails. Ruff flags it.

---

### C21. Floats need a tolerance; money needs Decimal

1. **Why floats drift:** they're binary fractions, so 0.1 is stored a hair off; `0.1 + 0.2 == 0.3` is False.
2. **Compare with a tolerance:** check the gap is tiny, or use `math.isclose`. Pick the tolerance from the problem.
3. **Money as whole cents:** integers never drift (price_cents from Week 4).
4. **Decimal from strings:** `Decimal("0.10")`, never from a float; round with `quantize(..., ROUND_HALF_UP)` like a receipt.
5. **In a database:** a numeric column with two places, never a float type.

---

### C22. Importing a module runs it

1. **Import side effects:** importing runs the whole top level, so a print or network call there runs for every importer.
2. **The main guard:** `if __name__ == "__main__":` keeps script-only code quiet when imported.
3. **Import time:** `python -X importtime` shows each module's cost.
4. **Settings on first use:** read config inside a function (aiofetch's get_settings), so a missing value fails where it's needed, not on import.

---

### C23. The coroutine nobody awaited, and the except that caught too much

1. **Missing await:** calling an async function without `await` never runs it; the coroutine object counts as True, so a check always "passes". Only a warning shows it.
2. **Bare except:** `except:` catches BaseException, including CancelledError, so a cancelled task keeps running and shutdown hangs.
3. **The fix:** catch `Exception`; if you must catch everything, clean up and raise again (aiofetch's breaker does).

---
