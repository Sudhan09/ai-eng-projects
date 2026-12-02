# BENCHMARKS

The evidence behind each Part of Week 6 (aiofetch 1.0.0). Measured on 2026-12-02 on the merged `main` (Parts 1 to 4).

| What | Result |
|---|---|
| Release artifacts (Part 1) | 2 of 2 PASSED `twine check`: the wheel (17 KiB, `py.typed` shipped) and the sdist |
| Fresh install (Part 1) | 16 of 17 modules import; only `embed` needs `[ml]`, and with it 17 of 17 do; `aiofetch --version` prints 1.0.0 |
| Unit tests (Part 2) | 7 Week 6 unit tests in `tests/unit` pass in 1.03 s; respx refuses any request it wasn't told about, so 0 real network calls |
| Full suite | 131 passed |
| Branch coverage (Part 3) | 96.5% of 741 statements and 200 branches (gate: 90%) |
| Property (Part 3) | `retry_after`: 200 passing examples, 0 failing, 0 invalid |
| Recorded HTTP (Part 3) | `anything.yaml` holds no key and no IP; a changed request is refused |
| Eval (Part 3) | 3 seeded runs, each 100% of 200 tokens delivered in order (14, 8 and 7 retries) |
| Quality gate (Part 4) | 5 of 5 pre-commit hooks pass; 0 `mypy --strict` errors in 17 files; detect-secrets baseline empty |
| Spans (Part 4) | a call that takes three attempts: 1 parent span and 3 attempt spans |
| Metric series (Part 4) | 200 distinct ids make 1 series with a total of 200 |
