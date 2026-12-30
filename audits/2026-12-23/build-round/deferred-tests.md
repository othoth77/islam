# Postponed tests, build round of 2026-12-23

The owner decided to keep building and to run the heavy tests later, and asked for them on 2026-12-30: see
[Local CI for #9](../../2026-12-30/local-ci/README.md). A row that says `NOT RUN` has not passed. A postponed
test becomes a result only when someone runs it on the commit that will be merged and records the log.

Rules:
- One row per change that needs a test. Status is `NOT RUN` until the test has run; then `PASS` or `FAIL` with commit, date and log.
- Do not delete a row or an old failure. Add the later result to the row.
- A developer's light check (one test case, one index build) may be named in "Change", but it does not alter the status.
- "Needs" is one or more of: `network`, `shared lock` (the one heavy job slot of the CI machine), `person` (say who), `none`.

| ID | Change | Test or command | Why postponed | Needs | Status |
|---|---|---|---|---|---|
| D-01 | #8 at `851d9b6` | All steps of `validate.yml`, from the start | Run `20261223T185914Z-pr8docs3` failed at the download step (2 of 27 downloads timed out). The rerun was postponed by the owner | network, shared lock | Run 20261223T185914Z: FAIL, 6 of 10 steps. PASS at `851d9b6`, 2026-12-30, 10 of 10 steps, 256 tests, [log](../../2026-12-30/local-ci/pr9-d534d31.log) |
| D-02 | All `build/*` branches, after they are joined on one integration branch | All steps of `validate.yml`, the tamper cases, the release gate preview | New code; owner's decision | network, shared lock | FAIL at `d534d31`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-d534d31.log): 2 errors in 405 tests, `/tmp` full. PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log): 10 of 10 steps, 406 tests, 27 of 27 tamper cases, G1 to G7 PASS, G8 BLOCKED |
| D-03 | `engine/OPERATIONS.md`, restore checklist | `scripts/backup.py create`, `verify`, `restore-test`, then the checklist by hand | Heavy; owner's decision | shared lock, person (maintainer) | Machine part PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86-backup.log). Checklist by a person: NOT RUN |
| D-04 | Documents of `build/docs` | `scripts/check_sources.py`, `scripts/check_duplicates.py` | Outside the light checks allowed in this round | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-05 | Merge order with an eighth pull request | The rehearsal in [release-plan.md](../release-plan.md), extended by the new head | The new head does not exist yet | network | PASS at `9f70f86`, 2026-12-30, 8 of 8 merges, [log](../../2026-12-30/local-ci/pr9-9f70f86-post.log) |
| D-06 | `build/ranking` at `b190a77`: golden and modern-spelling sets | `python3 -m unittest tests.test_engine_quality` (the whole file) | Owner's decision; only parts were run | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-07 | `build/ranking` at `b190a77`: hardened `engine/eval/fetch_models.sh`, `run_model.sh`, `run_all.sh` | The steps of `engine/eval/README.md` that use them | Model downloads and containers are not allowed in this round | network, shared lock | NOT RUN. 2026-12-30: `fetch_models.sh` and `run_all.sh` refuse the existing work folder (its group can write to it); the owner decides |
| D-08 | `build/api` at `36e6f67`: new routes, error table, validators, page | `python3 -m unittest tests.test_engine_api` (the whole file) | Owner's decision; only parts were run | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-09 | `build/api` at `36e6f67`: server limits, part of D-08, listed by name because they depend on timing and load | `ShutdownTests`; in `ApiServerTests`: `test_connection_deadline_is_total`, `test_connection_limit`, `test_listen_backlog_covers_the_connection_limit`, and the raw-socket cases `test_blank_request_line_gets_a_response`, `test_duplicate_host_header`, `test_http09_refused_with_status_line`, `test_head_405_has_no_body`, `test_server_header_exact`, `test_malformed_request_line_gets_json` | Need a quiet machine | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log), inside the full suite in a one-CPU job, not on a quiet machine |
| D-10 | `build/api` at `36e6f67`: effect on the rest of the engine | `python3 -m unittest tests.test_engine tests.test_engine_quality tests.test_engine_stats tests.test_validators` | Owner's decision | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-11 | `build/api` at `36e6f67`: `/surahs`, `/surah/{n}` with a range, `/stats`, `/openapi.json` | Benchmark of time and memory per route, first and later `/stats` requests apart; no script exists yet | Benchmarks are not allowed in this round | shared lock | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86-post.log); memory for the whole run, not per route |
| D-12 | `build/api` at `36e6f67`: long operation | Soak test: mixed requests for hours, watching memory, threads and open files; no script exists yet | Heavy; owner's decision | shared lock | Soak PASS at `864ae28` (same engine code as `9f70f86`), 2026-12-30, 2 hours, 270,190 answers as expected, [log](../../2026-12-30/local-ci/soak-864ae28.log) |
| D-13 | `build/api` at `36e6f67`: `engine/web/index.html` | Use of the page with a screen reader and the keyboard only | Cannot be automated here | person (screen-reader user or accessibility tester) | NOT RUN |
| D-14 | `build/api` at `36e6f67`: `engine/openapi.py` | `/openapi.json` checked by an independent OpenAPI 3.1 validator | Needs a third-party tool that the project does not use | network | PASS at `9f70f86` code (run at `864ae28`), 2026-12-30: openapi-spec-validator 0.7.2 says OK |
| D-15 | `build/spelling` at `6976136`: modern-spelling mode; changes to `search.py` and `affix.py` | `python3 -m unittest tests.test_engine_spelling tests.test_engine_search_modes tests.test_engine tests.test_engine_quality tests.test_engine_stats tests.test_engine_api` | Owner's decision | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-16 | `build/spelling` with the reference set of `build/ranking`: comparison of `engine.spelling` with all 99 entries of `engine/golden/modern-spelling.json`. A developer's light check of the test passed on the branch; that is not the CI run | `python3 -m unittest tests.test_engine_spelling.SpellingTests.test_modern_reference_set` | Runs with the full suite in CI | none | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-17 | `build/security` at `838aa86`: download retries, time and size limits, redirects | `scripts/verify_upstream.py` against the real 27 files; so far it has run against fake servers only | The owner postponed the downloads | network, shared lock | PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log): 27 of 27, one real timeout recovered by a retry |
| D-18 | `build/security`: `backup.py`, `import_openiti.py`, `stats.py`, example unit | `python3 -m unittest tests.test_backup tests.test_validators tests.test_engine_stats`; the unit loaded by systemd | Only parts were run | none | Tests: PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log). Unit loaded by systemd: NOT RUN (needs root) |
| D-19 | `build/provenance` at `ea251f6`: evidence tool | `scripts/validate_quran.py`, `python3 -m engine.build_index --check`, `tests.test_engine_provenance` on the merged commit | Owner's decision | none | FAIL at `d534d31`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-d534d31.log): 2 errors in 405 tests, `/tmp` full. PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log) |
| D-20 | `build/api-modes` at `060f5e5`: `modern` and `ranked` over HTTP; start-up is slower (about 2.6 s instead of 1.0 s) | The whole of `tests.test_engine_api`, `ShutdownTests` first; benchmark and soak test (D-11, D-12) with both modes | Owner's decision | shared lock for the benchmark | Tests: PASS at `9f70f86`, 2026-12-30, [log](../../2026-12-30/local-ci/pr9-9f70f86.log), in the usual order of the suite. Benchmark PASS, [log](../../2026-12-30/local-ci/pr9-9f70f86-post.log). Soak PASS at `864ae28` (same engine code as `9f70f86`), 2026-12-30, 2 hours, 270,190 answers as expected, [log](../../2026-12-30/local-ci/soak-864ae28.log) |

## What was known about D-01 on 2026-12-23

- On `851d9b6` the first six steps passed. The seventh, `verify_upstream.py`, failed, so the three after it (index check,
  test suite, gate preview) did not run in that job.
- In the same run a local, simulated merge of all seven heads passed 10 of 10 steps with 256 tests. Its files are
  the same as those of `851d9b6`. That supports the code, but it is another commit and does not count as a pass of #8.
- `validate` on GitHub has not run because of the billing lock. Gate G8 stays BLOCKED.

## Add a row

```
| D-NN | branch, commit, what changed | exact test names or command | reason | network / shared lock / person / none | NOT RUN |
```
