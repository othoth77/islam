# Local CI on the release candidate `20b5c36` (2026-12-20)

**Commit checked:** `20b5c3605881a7cae26fa459a83b5d8048c63480`. The SHA was the same before and after the run in the
local checkout, on GitHub and in the fresh clone, and every tree was clean. **This is not GitHub CI.**

It ran on the owner's Local CI host with the same isolation as the 2026-12-19 runs:
- the shared heavy-job lock and the memory and I/O gate;
- the rootless podman CI image `mlci-py314-candidate:1222`, with no capabilities and no credentials;
- no network, except `verify_upstream` (pasta).

The repository is not registered in MLCI Direct, and its configuration was not changed. The host name and kernel
are redacted in this log (A2 F8). sha256 of the unredacted log: `2b0138ff…308497`.

| Check | Result |
|---|---|
| validate_quran | PASS |
| validate_markdown | PASS |
| build_quran rebuild, then `git diff` and `git status` | PASS: no change |
| build_register rebuild, then `git diff` and `git status` | PASS: no change |
| check_sources (with the new F1/F2/F4 rules) | PASS |
| check_duplicates | PASS |
| verify_upstream (online) | PASS: 27/27 quarantined pins resolve, Tanzil matches |
| unittest | PASS: 64 tests |
| C1 section indexes and committed hand edit | PASS: caught by the unit test and by the rebuild diff |
| Extra tamper cases ([harness/tamper_more.sh](harness/tamper_more.sh)) | PASS: every case was caught |
| C2: 166 `last_published` fingerprints | PASS: 113 at 23535ce, 45 at f09c6d4 and 8 at 02dad7f, all equal to the git objects |
| release_gate v1.0.0 | **BLOCKED**: G1–G7 pass. G8 fails, because the GitHub Actions `validate` check on this commit is `failure`: the job never started (billing lock, see [../A6-github-actions-diagnosis.md](../A6-github-actions-diagnosis.md)) |

The extra tamper cases:
- a zeroed fingerprint;
- a fingerprint moved to another commit;
- a quarantined volume appended to an editorial page (14,941 Arabic letters, against a limit of 2,000);
- a new first-level folder;
- a quarantined work flipped to published;
- G8 run with the GitHub Actions environment variables set;
- G6 without a heading.

In the "new first-level folder" case, the `git show` of the sample volume used a path that does not exist at
23535ce, so the folder held an empty README. It was still refused, by the folder rule; the text budget is exercised
by the editorial-page case.

The commit that adds this folder changes only `audits/`.

## Engine branches

The `run-engine-<sha>.log` files are the runs on the heads of PRs #3–#6, made with the harness in
[harness/engine/](harness/engine/) (the same isolation, plus an `engine_checks` step: `build_index --check`,
reference counts, a tamper test on a copy of the source, the `quran/` + `sources/` digest before and after, no
tracked `build/` files, no GPL/QAC in engine code). Local paths in the stored harness are replaced by
placeholders, so its sha256 differs from the one in the log header (`d84396bc…` for the unedited script). The host
name and kernel are redacted in the log.

## Merge readiness (final runs after the restack)

[merge-readiness/](merge-readiness/) holds one log per PR head, in five rounds.
- The final round is on #2's L1 and L2 fixes and the rebased engine heads: `pr2-45d8a02`, `pr3-d59dfb4`, `pr5-663028a`,
  `pr4-5f02368` and `pr6-91e73c9`. The engine runs use `lci-engine2.sh`, which waits without holding the shared lock.
- The fourth round is on #2's evidence commit and the rebased engine heads: `pr2-23e7b38`, `pr3-180a7f8`,
  `pr5-23cbe4d`, `pr4-d9bc5c0`, `pr6-c67a07e` and `pr7-6216f5a`.
- The third round is on #2's F1 fix and the rebased engine heads: `pr2-bfb2fc0`, `pr3-2eac4aa`, `pr5-7748be7`,
  `pr4-cf8b2b4` and `pr6-2a57e3f`.
- Two runs did not pass and are kept as they are: `pr5-7748be7-run1-network-fail` (a download reset) and
  `pr2-0e40d73` (the release gate's host-side `verify_upstream` resolved 26/27).
- `pr2-a5846f6` is the first F1 commit.
- The second round is `pr2-100549a`, `pr3-cbedf03`, `pr5-d5ca413`, `pr4-6da3f3f` and `pr6-b911a91`. The first round (`pr2-5df8462`, `pr3-53bb303`, `pr5-0ee9243`, `pr4-5483ea1` and `pr6-560c2d5`) was
made after the first restack into the merge order #2 → #3 → #5 → #4 → #6 → #7, and is kept as superseded evidence. The harness is in [harness/merge-readiness/](harness/merge-readiness/).
It is the same as before, plus an `origin_sha_match` row and a G8 classification (`g8_classify.sh`): G8 is BLOCKED
only when GitHub's own check run shows the billing-lock annotation, and FAIL otherwise. Results and SHA checks are
in [../merge-readiness.md](../merge-readiness.md).
