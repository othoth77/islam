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
