# Local CI for #8 and the stack, 2026-12-23

Local CI is not GitHub CI. GitHub's `validate` has not run: the job is refused by the account's billing lock, so release
gate G8 is BLOCKED.

| Tested commit | Result | Log |
|---|---|---|
| `7780da4` | 14 steps PASS; release gate G1 to G7 PASS, G8 BLOCKED | [pr8-7780da4.log](pr8-7780da4.log) |
| `960a9c0` (evidence only, on top) | the same | [pr8-960a9c0.log](pr8-960a9c0.log) |

The commit that adds this folder is tested too. A log cannot be part of the commit it tests, so that result is a comment on #8.

In both: 256 tests passed, 26 of 27 tamper cases were caught and one did not run (point 3 below), 0 differences in the rebuilt index, 166 of 166
fingerprints match, and the digest of `quran/` and `sources/` was the same before and after. The line `FAILED (failures=1)`
in the log is the expected result of a tamper test (`c1_section_indexes`), not a failed suite.

The same 256 tests also passed directly (outside Local CI) on Python 3.12.14, the minor version that `validate.yml` uses.

## Three weaknesses of the harness, and the corrections

1. The container set `PYTHONDONTWRITEBYTECODE=1`, which GitHub does not. That hid a defect in **#2** (`45d8a02`): it has no
   `.gitignore`, so the scripts leave `scripts/__pycache__/` behind and the `git status --porcelain` step of `validate.yml`
   fails. Earlier Local CI passes of #2 do not cover this. #3 to #8 have the ignore file; `b24c515` of #8 passed the step
   without the variable. **Fixed in #2 by `22f2a37`**, which is merged into #8. The ignore file
   of #3 is not enough: with it the clean-tree step passes, and then `check_sources.py` of #2 fails on the `.pyc` files (#3
   also changes that script). Setting `PYTHONDONTWRITEBYTECODE: "1"` for the job in `validate.yml` is enough for every step
   from the first to `check_duplicates.py`. The later steps were replayed afterwards, see the next section.
2. In `7780da4`, six tamper cases were counted as caught without a printed reason. A crash would have looked the same.
   In `960a9c0` every case prints its reason; five of the six are refused for the intended one.
3. The sixth, "F3 G8 with GITHUB_ACTIONS env and no API access", **never ran in the container**: it set a `PATH` without
   `python3`, and exit code 127 was counted as a catch. Both logs here say "caught" for it, and that is wrong. The older
   logs in `audits/2026-12-20/` and `audits/2026-12-21/` that list this case use the same command, so they do not prove it
   either. Run directly, without `gh`, the gate answers "gh not available: not evaluated" and refuses, as intended.

[harness/lci-engine4.sh](harness/lci-engine4.sh) no longer sets the variable.
[harness/tamper_more.v3.sh](harness/tamper_more.v3.sh) runs the F3 case, prints every reason, and does not count a crash or
a command that did not start as a catch. The other
scripts are the ones in [the earlier harness](../../2026-12-20/local-ci/README.md). Local paths are replaced by placeholders.

## All seven heads: the steps of `validate.yml`, replayed locally

Later the same day the `run:` steps of each head's own `validate.yml` were replayed, with only the environment that file
sets, and the release gate was run on each head. This is Local CI on Python 3.14, not GitHub Actions (Python 3.12).
The runs are `20261223T093639Z-final` and `20261223T144825Z-final3`. Their logs are on the CI machine, not in this repository.

| PR | Head | Workflow steps | Tests | Release gate |
|---|---|---|---|---|
| #2 | `22f2a37` | 9 of 9 | 96 | G1 to G7 PASS, G8 BLOCKED |
| #3 | `d59dfb4` | 10 of 10 | 144 | the same |
| #5 | `663028a` | 10 of 10 | 167 | the same |
| #4 | `5f02368` | 10 of 10 | 215 | the same |
| #6 | `91e73c9` | 10 of 10 | 216 | the same |
| #7 | `29f2227` | 10 of 10 | 216 | the same |
| #8 | `b24c515` | 10 of 10 | 256 | the same |

- #2, #3, #5 and #4 failed the download step first, because the machine had lost its network. They passed in a full second run.
- In the second run of #5, the informational gate preview showed one failed G1: 26 of 27 pinned sources resolved. The preview
  cannot fail the job on a branch. The same check passed before it in that run, in the separate gate run, and twice more
  afterwards. A short download failure is likely, but the output does not name the cause. `verify_upstream.py` does not retry, so a real
  `validate` run can fail the same way; re-run it then. (True for the heads tested here. The branch `build/security` of the
  later build round adds bounded retries for transient network errors.)
- On every head, 166 of 166 fingerprints match and `quran/` and `sources/` are the same.
- 27 of 27 tamper cases were caught on #2, #7 and #8. They were not run on #3, #5, #4 and #6, whose `scripts/`, `quran/` and
  `sources/` equal those of #7.
- The merges of all seven in order, simulated locally, gave no conflict, and the last commit passed the 10 steps with 256 tests.

The head of #8 that contains this section is newer than the one in the table. Its result is a comment on #8.
