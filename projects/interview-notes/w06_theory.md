# Week 6 - Theory notes

One takeaway per concept. Practical templates and interview notes: [[w06_practical]].

---

- **C1. One file declares the package:** pyproject.toml is the package's label: name, Python version, dependencies. Hatchling only packs the code. The version lives in one place, _version.py.

---

- **C2. Ranges, lockfile, SemVer:** Give every dependency a floor and a ceiling, stopping before the next major (httpx>=0.28,<1). Commit uv.lock so laptop and CI install the same versions.

---

- **C3. What ships, and proving it:** Keep optional libraries in an extra like [ml]. Before uploading: build, twine check, then a fresh install that imports every module, with and without the extra.

---

- **C4. Environments and workspaces:** Each project gets its own .venv. uv run --with is for one-off tries only. A workspace links aiofetch live into stream-svc. Pin private packages to your own index.

---

- **C5. Fixtures:** Write setup and cleanup once in a yield fixture; cleanup runs even when the test fails. Keep the default scope. Passes alone, fails with others? Suspect a shared object.

---

- **C6. Parametrize and markers:** One test, a table of cases; each row is its own test, so every broken case shows. Keep --strict-markers on so a marker typo fails loudly.

---

- **C7. Async tests and mocks:** If code awaits it, fake it with AsyncMock, not MagicMock. Check await_count to prove it really ran.

---

- **C8. Mock the network, not your code:** Fake only the transport, so retry, breaker and limiter really run. Patch a name where your code uses it (aiofetch.client.uuid4), not where it was born. Use respx only when the code uses httpx; for the requests library use responses, or pass your own fake transport (like FlakyAPI).

---

- **C9. Test pyramid and coverage:** Many fast unit tests, fewer integration tests, a few evals on top; each catches what the others miss. Use branch coverage: line coverage can say 100% while an if's false path never ran.

---

- **C10. VCR cassettes:** Record the real API once, then replay it offline. Scrub your key and IP before saving. Match strictly on method, URL and body, so a changed call fails instead of getting an old answer.

---

- **C11. Hypothesis:** Write a property (a rule true for every input, like "never crashes"), a strategy feeds it odd inputs, and Hypothesis shrinks any failure to the smallest case (a long string down to just "²"), so the bug is easy to see. Turn on derandomize so CI is repeatable. Use it where a clear rule must always hold and inputs vary wildly (parsers, maths, data cleaning, trading numbers); plain example tests stay the default.

---

- **C12. Structured logs:** Log JSON lines with named fields; every line of one call carries the same request_id, kept in a ContextVar (each task its own slot; a global gets overwritten at an await). No double prints: the library adds only a NullHandler (prints nothing, keeps it quiet by default); the app sets up one real handler at the root, once. Don't turn propagate off in the library: its lines would skip the app's handler, so the app loses control of format and levels. Use StrEnum for event names: a fixed menu (a typo crashes at once), and each item is a real string, so it equals "retry" and goes into JSON; a plain Enum does neither.

---

- **C13. Spans and traces:** One total time says a call was slow, not why. A span times one piece (name, start, end, attributes); each attempt is a child span inside the get_json span, and the tree is a trace. Read it: one long attempt blames the service; many short attempts with gaps blame retries and backoff. The library uses only the OpenTelemetry API (spans are no-ops until the app installs the SDK). The traceparent header carries the trace ID (same for every attempt) and the span ID (one per attempt) to the server; that's propagation, not the logging one from C12.

---

- **C14. Nothing secret, nothing unbounded:** Mask secrets and personal data (keys, emails, names, IPs) before they reach logs, spans, metrics or cassettes: redact keeps the header but swaps its value, and aiofetch logs URL templates, never full URLs. A counter keeps one time series per set of labels, so label only with small fixed sets (status code, "/items/{id}"); a label with endless values (full path, user ID, email, request ID) is high cardinality: memory and cost grow with no limit. Put each ID in logs or spans instead.

---

- **C15. The quality gate:** Machines catch simple mistakes in seconds, before a reviewer. ruff flags style and risky code (like keys made with random); mypy --strict checks types (what each function takes and returns) without running the code. pre-commit runs every hook on each git commit and blocks it if one fails, so you fix it on your laptop; detect-secrets stops keys and a size check stops big files before they enter git history. CI runs the same gate on every push, because --no-verify can skip the hooks. mypy is a local hook (uv run mypy), because it must see installed libraries like httpx; ruff reads each file alone, so its own isolated install is fine.

---
