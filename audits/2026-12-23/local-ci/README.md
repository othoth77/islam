# Local CI for #8, 2026-12-23

Local CI is not GitHub CI. GitHub's `validate` has not run: the job is refused by the account's billing lock, so release
gate G8 is BLOCKED.

| Tested commit | Result | Log |
|---|---|---|
| `7780da4` | 14 steps PASS; release gate G1 to G7 PASS, G8 BLOCKED | [pr8-7780da4.log](pr8-7780da4.log) |

The commit that adds this folder is tested too. A log cannot be part of the commit it tests, so that result is a comment on #8.

In `7780da4`: 256 tests passed, 27 of 27 tamper cases were caught, 0 differences in the rebuilt index, 166 of 166
fingerprints match, and the digest of `quran/` and `sources/` was the same before and after. The line `FAILED (failures=1)`
in the log is the expected result of a tamper test (`c1_section_indexes`), not a failed suite.

The same 256 tests also passed directly (outside Local CI) on Python 3.12.14, the minor version that `validate.yml` uses.

## Two weaknesses of that run, and the corrected harness

1. The container set `PYTHONDONTWRITEBYTECODE=1`, which GitHub does not. That hid a defect in **#2** (`45d8a02`): it has no
   `.gitignore`, so the scripts leave `scripts/__pycache__/` behind and the `git status --porcelain` step of `validate.yml`
   fails. Earlier Local CI passes of #2 do not cover this. #3 to #8 have the ignore file; #8 passes the step without the
   variable. The ignore file of #3 is enough to fix #2. **#2 needs it before the merge.**
2. Six tamper cases were counted as caught without a printed reason. A crash would have looked the same. They were run again
   and each one is refused for the intended reason.

[harness/lci-engine3.sh](harness/lci-engine3.sh) no longer sets the variable, and
[harness/tamper_more.v2.sh](harness/tamper_more.v2.sh) prints every reason and does not count a crash as a catch. The other
scripts are the ones in [the earlier harness](../../2026-12-20/local-ci/README.md). Local paths are replaced by placeholders.
