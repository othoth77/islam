# Local CI on `bfb2fc0` (PR #2) — run 20261220T233951Z

**This is not GitHub Actions.** It does not satisfy the branch protection on `main`, which requires a `validate`
check from GitHub Actions (app 15368). GitHub Actions cannot run on this account because of a billing lock
([A6](../../2026-12-20/A6-github-actions-diagnosis.md)), so release gate **G8 FAILS** and the release is
**BLOCKED**.

| | |
|---|---|
| Run ID | `20261220T233951Z` (started 2026-12-20 23:39:51 UTC, finished 23:56:32 UTC) |
| Commit | `bfb2fc0984484517fa596a5a8bcd71f2a797b4c8`, PR #2 head; the leak check fix (F1: files git ignores are not read) |
| Log | [local-ci.log](local-ci.log), the original run log, copied byte for byte and not edited. sha256 `d22273cd37929f71d56679f2f5320e9412a5c08d195f38e03169aea80c49dac6`. The host name was redacted by the harness as it wrote the log; nothing was removed afterwards |
| Harness | the same files as [../../2026-12-20/rereview/local-ci/harness/](../../2026-12-20/rereview/local-ci/harness/) (`tamper_more.sh` sha256 `39a34449…0bbf`, `c1_tamper.sh` `179e9a41…fc50`). The launcher was `lci-islam.sh` pointed at that harness folder; the log's first line gives its hash prefix |
| Isolation | fresh clone from GitHub at the SHA; rootless podman CI image with no capabilities, no credentials and no network (pasta only for `verify_upstream`); release gate on the host, because G8 reads the GitHub API. The repository is not registered in MLCI Direct, and no Local CI setting was changed (the log shows it disabled, timer off) |

## Results (exit codes as returned; none set by hand)

| Check | Result |
|---|---|
| validate_quran | PASS: 114 surah files, 6,236 ayat checked against the source |
| validate_markdown | PASS |
| build_quran and build_register rebuilds | PASS: empty `git diff` and `git status` |
| check_sources (including the leak check) | PASS |
| check_duplicates | PASS |
| verify_upstream (online) | PASS: Tanzil source lock; 27/27 quarantined works' pinned evidence resolves |
| unit tests | PASS: **91 tests**, OK |
| C1 tamper | PASS: the section-index tamper is caught by the tests and by the rebuild diff (the `FAILED (failures=1)` line in the log is that deliberate tamper) |
| tamper_more | PASS: **23/23 cases caught** (F1, F2, F3, F4, F5, F2-R1…R4, F3-R1, F4-R1 ×2, F5-R1, N1, N2, N2b, N4, N8, `&nbsp;`, N11, N13) |
| C2 | PASS: 166 `last_published` hashes equal the git objects, 0 mismatches |
| SHA before and after | `bfb2fc0` in the clone, the local checkout, origin and PR #2; unchanged; all trees clean |

Release gate `v1.0.0`:

```
PASS  G1 validators and tests: all pass
PASS  G2 required documentation: all present
PASS  G3 reproducible generated files: rebuild gives zero diff
PASS  G4 redistribution basis of published works: all 1 defended
PASS  G5 quarantine respected: no quarantined files in tree
PASS  G6 changelog entry: looked for a heading '## [1.0.0]'
PASS  G7 scope limitations recorded: quran-qalun=not-imported, quran-warsh=not-imported
FAIL  G8 GitHub CI 'validate' succeeded: othoth77/islam@bfb2fc098448: failure (latest completed run decides)
release v1.0.0: BLOCKED
```

The GitHub `validate` run on this commit failed before a runner started: "The job was not started because your
account is locked due to a billing issue."

The commit that adds this folder changes only `audits/`.
