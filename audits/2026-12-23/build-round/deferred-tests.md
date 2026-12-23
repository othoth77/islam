# Postponed tests, build round of 2026-12-23

The owner decided to keep building and to run the heavy tests later. **Nothing in this table has passed.** A postponed
test becomes a result only when someone runs it on the commit that will be merged and records the log.

Rules:
- One row per change that needs a test. Status is `NOT RUN` until the test has run; then `PASS` or `FAIL` with commit, date and log.
- Do not delete a row or an old failure. Add the later result to the row.
- A developer's light check (one test case, one index build) may be named in "Change", but it does not alter the status.
- "Needs" is one or more of: `network`, `shared lock` (the one heavy job slot of the CI machine), `person` (say who), `none`.

| ID | Change | Test or command | Why postponed | Needs | Status |
|---|---|---|---|---|---|
| D-01 | #8 at `851d9b6` | All steps of `validate.yml`, from the start | Run `20261223T185914Z-pr8docs3` failed at the download step (2 of 27 downloads timed out). The rerun was postponed by the owner | network, shared lock | NOT RUN again (last complete attempt: FAIL, 6 of 10 steps) |
| D-02 | All `build/*` branches, after they are joined on one integration branch | All steps of `validate.yml`, the tamper cases, the release gate preview | New code; owner's decision | network, shared lock | NOT RUN |
| D-03 | `engine/OPERATIONS.md`, restore checklist | `scripts/backup.py create`, `verify`, `restore-test`, then the checklist by hand | Heavy; owner's decision | shared lock, person (maintainer) | NOT RUN |
| D-04 | Documents of `build/docs` | `scripts/check_sources.py`, `scripts/check_duplicates.py` | Outside the light checks allowed in this round | none | NOT RUN |
| D-05 | Merge order with an eighth pull request | The rehearsal in [release-plan.md](../release-plan.md), extended by the new head | The new head does not exist yet | network | NOT RUN |
| D-06 | `build/ranking` at `b190a77`: golden and modern-spelling sets | `python3 -m unittest tests.test_engine_quality` (the whole file) | Owner's decision; only parts were run | none | NOT RUN |
| D-07 | `build/ranking` at `b190a77`: hardened `engine/eval/fetch_models.sh`, `run_model.sh`, `run_all.sh` | The steps of `engine/eval/README.md` that use them | Model downloads and containers are not allowed in this round | network, shared lock | NOT RUN |
| D-08 | `build/api` at `36e6f67`: new routes, error table, validators, page | `python3 -m unittest tests.test_engine_api` (the whole file) | Owner's decision; only parts were run | none | NOT RUN |
| D-09 | `build/api` at `36e6f67`: server limits, part of D-08, listed by name because they depend on timing and load | `ShutdownTests`; in `ApiServerTests`: `test_connection_deadline_is_total`, `test_connection_limit`, `test_listen_backlog_covers_the_connection_limit`, and the raw-socket cases `test_blank_request_line_gets_a_response`, `test_duplicate_host_header`, `test_http09_refused_with_status_line`, `test_head_405_has_no_body`, `test_server_header_exact`, `test_malformed_request_line_gets_json` | Need a quiet machine | none | NOT RUN |
| D-10 | `build/api` at `36e6f67`: effect on the rest of the engine | `python3 -m unittest tests.test_engine tests.test_engine_quality tests.test_engine_stats tests.test_validators` | Owner's decision | none | NOT RUN |
| D-11 | `build/api` at `36e6f67`: `/surahs`, `/surah/{n}` with a range, `/stats`, `/openapi.json` | Benchmark of time and memory per route, first and later `/stats` requests apart; no script exists yet | Benchmarks are not allowed in this round | shared lock | NOT RUN |
| D-12 | `build/api` at `36e6f67`: long operation | Soak test: mixed requests for hours, watching memory, threads and open files; no script exists yet | Heavy; owner's decision | shared lock | NOT RUN |
| D-13 | `build/api` at `36e6f67`: `engine/web/index.html` | Use of the page with a screen reader and the keyboard only | Cannot be automated here | person (screen-reader user or accessibility tester) | NOT RUN |
| D-14 | `build/api` at `36e6f67`: `engine/openapi.py` | `/openapi.json` checked by an independent OpenAPI 3.1 validator | Needs a third-party tool that the project does not use | network | NOT RUN |
| D-15 | `build/spelling` at `6976136`: modern-spelling mode; changes to `search.py` and `affix.py` | `python3 -m unittest tests.test_engine_spelling tests.test_engine_search_modes tests.test_engine tests.test_engine_quality tests.test_engine_stats tests.test_engine_api` | Owner's decision | none | NOT RUN |
| D-16 | `build/spelling` with the reference set of `build/ranking`: comparison of `engine.spelling` with all 99 entries of `engine/golden/modern-spelling.json`. A developer's light check of the test passed on the branch; that is not the CI run | `python3 -m unittest tests.test_engine_spelling.SpellingTests.test_modern_reference_set` | Runs with the full suite in CI | none | NOT RUN |
| D-17 | `build/security` at `838aa86`: download retries, time and size limits, redirects | `scripts/verify_upstream.py` against the real 27 files; so far it has run against fake servers only | The owner postponed the downloads | network, shared lock | NOT RUN |
| D-18 | `build/security`: `backup.py`, `import_openiti.py`, `stats.py`, example unit | `python3 -m unittest tests.test_backup tests.test_validators tests.test_engine_stats`; the unit loaded by systemd | Only parts were run | none | NOT RUN |
| D-19 | `build/provenance` at `862d740`: evidence tool | `scripts/validate_quran.py`, `python3 -m engine.build_index --check`, `tests.test_engine_provenance` on the merged commit | Owner's decision | none | NOT RUN |
| D-20 | `build/api-modes` at `060f5e5`: `modern` and `ranked` over HTTP; start-up is slower (about 2.6 s instead of 1.0 s) | The whole of `tests.test_engine_api`, `ShutdownTests` first; benchmark and soak test (D-11, D-12) with both modes | Owner's decision | shared lock for the benchmark | NOT RUN |

## What is known about D-01

- On `851d9b6` the first six steps passed. The seventh, `verify_upstream.py`, failed, so the three after it (index check,
  test suite, gate preview) did not run in that job.
- In the same run a local, simulated merge of all seven heads passed 10 of 10 steps with 256 tests. Its files are
  the same as those of `851d9b6`. That supports the code, but it is another commit and does not count as a pass of #8.
- `validate` on GitHub has not run because of the billing lock. Gate G8 stays BLOCKED.

## Add a row

```
| D-NN | branch, commit, what changed | exact test names or command | reason | network / shared lock / person / none | NOT RUN |
```
