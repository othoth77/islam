# Merge readiness of PRs #2–#7 with Local CI (2026-12-20)

The owner asked for Local CI on Haddad to be used for every verification step, instead of waiting for GitHub
Actions, which is blocked by the account billing lock. This file holds the evidence and the final state. **Nothing
was merged, tagged, released or deployed.** Local CI is not GitHub CI, and no GitHub CI result is claimed.

## Final state

| Order | PR | Branch ← base | Head tested | Tests | 12 checks | Release gate | Review |
|---|---|---|---|---|---|---|---|
| 1 | [#2](https://github.com/othoth77/islam/pull/2) | `v1-trust-audit` ← `main` | `45d8a02` | 96 | PASS | G1–G7 PASS, **G8 BLOCKED** | earlier history: eight re-review rounds by the #2 session, APPROVE on `be6df8e`; F1 fix (`a5846f6`, `0e40d73`, `bfb2fc0`): CHANGES REQUESTED, then APPROVE WITH NITS, then APPROVE ([f1-leak-check-fix.md](f1-leak-check-fix.md)); stack review: APPROVE WITH CONDITIONS (L1, L2); fixes (`df7fee8`, `45d8a02`): APPROVE |
| 2 | [#3](https://github.com/othoth77/islam/pull/3) | `engine/p1-core` ← `v1-trust-audit` | `d59dfb4` | 144 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE WITH NITS; restacks APPROVE (the third adds the F1 end-to-end test); stack review: APPROVE; fifth restack: APPROVE |
| 3 | [#5](https://github.com/othoth77/islam/pull/5) | `engine/p2-p3-quality-stats` ← `engine/p1-core` | `663028a` | 167 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE; restacks APPROVE; stack review: APPROVE; fifth restack: APPROVE |
| 4 | [#4](https://github.com/othoth77/islam/pull/4) | `engine/p5-api` ← `engine/p2-p3-quality-stats` | `5f02368` | 215 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE WITH NITS; restacks APPROVE; stack review: APPROVE; fifth restack and N1 fix: APPROVE |
| 5 | [#6](https://github.com/othoth77/islam/pull/6) | `engine/p4-semantic-eval` ← `engine/p5-api` | `91e73c9` | 216 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE; restacks APPROVE; stack review: APPROVE WITH CONDITIONS (L3); fifth restack, L3 and N1 fixes: APPROVE |
| 6 | [#7](https://github.com/othoth77/islam/pull/7) | `engine/implementation-report` ← `engine/p4-semantic-eval` | this update (see the PR comment) | see the PR comment | see the PR comment | see the PR comment | changes only `audits/`; review of `3374433`: APPROVE WITH CONDITIONS (record the current heads, done by this update) |

**Update of 2026-12-23:** the head of #2 is now `22f2a37`, one commit after the `45d8a02` tested here. The PASS
of `45d8a02` above did not cover a defect that would have failed GitHub's `validate`; `22f2a37` fixes it
([details](../2026-12-23/local-ci/README.md)). The current heads, and what the change means for the merges, are in the [release plan](../2026-12-23/release-plan.md).

All six PRs show `MERGEABLE` on GitHub. A head that contains its own Local CI log cannot exist, so #7's own run is
recorded in a PR comment rather than in this file.

**G8 is BLOCKED, not passed.** GitHub created a `validate` check run on every tested head (GitHub Actions app,
id 15368). Each run has conclusion `failure` and one annotation: "The job was not started because your account is
locked due to a billing issue." No job ran. The release gate itself still exits 1 and refuses release v1.0.0.

## Fifth restack: review findings fixed (`23e7b38` → `45d8a02`)

The owner answered "Fix all three" for L1, L2 and L3. The #2 session received that answer and fixed L1 and L2 on #2,
in `df7fee8` and `45d8a02` (reviewed: APPROVE). The engine branches were rebased onto `45d8a02` and pushed with
`--force-with-lease`. The old heads are kept as `refs/backup/pre-restack5-20261221/*`.

| PR | Before | After | What changed |
|---|---|---|---|
| #3 | `180a7f8` | `d59dfb4` | 13 commits. Conflict in `scripts/check_sources.py` in two of them, resolved by keeping #2's new content and size rules and #3's local-output skip and tracked-file check. Net change in every other file identical |
| #5 | `23cbe4d` | `663028a` | 5 commits, all `=` in `git range-diff` |
| #4 | `d9bc5c0` | `5f02368` | 8 commits, all `=`, plus the N1 fix |
| #6 | `c67a07e` | `91e73c9` | 1 commit, `=`, plus the L3 and N1 fixes |
| #7 | `f011281` | this update | 5 commits, all `=`, plus this update |

`quran/` and `sources/` are identical to `45d8a02` on every head. The review of the rebased heads (arranged by the
#2 session) gave APPROVE for #3, #5, #4 and #6.

| Finding | PR | What it is | State |
|---|---|---|---|
| L1 (low) | #2 | Quarantined text committed as UTF-16 and hidden behind a harmless working copy, or hidden by a local `git replace` ref, passed check_sources in that checkout | **fixed** in `df7fee8` and `45d8a02`: the encoding, control-character, letter and size rules apply to HEAD and index blobs, and replace refs are ignored |
| L2 (low) | #2 | File names were not scanned | **fixed** in `df7fee8`: tracked and addable paths may use only `A-Z a-z 0-9 . _ / -` |
| UTF-16 without a byte-order mark | #2 | Missed by the stack review and found while fixing L1: a whole volume saved this way passed in a plain commit, even in a fresh clone, because its bytes are also valid UTF-8 | **fixed** in `df7fee8`: control characters are refused |
| L3 (low) | #6 | The `LICENSES.md` row for `engine/` did not name the Tanzil quotes, nor the packages the evaluation container installs | **fixed** in `ea48be5`, completed by N1 |
| N1 (low) | #4, #6 | The 2:255 example in `engine/API.md` had the right letters in a normalised code-point order, not Tanzil's bytes. The first L3 wording did not name the isolated Quran words and short phrases in documentation, golden files and tests | **fixed** in `5f02368` (with a test that pins the bytes) and `91e73c9` |
| L4 (low) | #7 | This file and the engine report named superseded heads | fixed; the heads above are current |
| I1 (info) | #3 | `CODEOWNERS` does not cover `/engine/` | **open** at these heads; fixed on `integration/v1-completion` (2026-12-23) |
| I2 (info) | #2 | `export-subst` is not refused, so text in a commit message can appear in `git archive` output | **open** at these heads; fixed on `integration/v1-completion` (2026-12-23) |
| Documented limit | #2 | Changing, inserting or dropping a letter every 47 letters or fewer defeats the leak check. The change can be invisible when rendered, such as a letter in a link target | **open** at these heads, narrowed on `integration/v1-completion` (2026-12-23), recorded in `QUALITY_POLICY.md` section 4 |

## Fourth restack: onto #2's evidence commit (`bfb2fc0` → `23e7b38`, superseded)

The #2 session committed its own Local CI evidence for `bfb2fc0` as `23e7b38` (two files under `audits/2026-12-21/`,
nothing else). On the owner's instruction, the engine branches were rebased onto it with no conflict and pushed with
`--force-with-lease`. The old heads are kept as `refs/backup/pre-restack4-20261221/*`.

| PR | Before | After | Commits (`git range-diff`) |
|---|---|---|---|
| #3 | `2eac4aa` | `180a7f8` | 13, all `=` |
| #5 | `7748be7` | `23cbe4d` | 5, all `=` |
| #4 | `cf8b2b4` | `d9bc5c0` | 8, all `=` |
| #6 | `2a57e3f` | `c67a07e` | 1, `=` |
| #7 | `9ca9058` | `6216f5a`, then this update | 4, all `=` |

**Independent review of the whole stack** (2026-12-21, on `23e7b38`, `180a7f8`, `23cbe4d`, `d9bc5c0`, `c67a07e` and
`6216f5a`, arranged by the #2 session): **APPROVE WITH CONDITIONS**, with no critical, high or medium finding. #3, #5
and #4: APPROVE. #2, #6 and #7: APPROVE WITH CONDITIONS. The reviewer ran the validators, the tests and the release
gate on every head, and confirmed that `quran/` and `sources/` are identical on all six and that 166/166
`last_published` fingerprints match. It did not rerun the P4 model evaluation or scan the evaluation packages for
CVEs.

The states below are as of that review; the current ones are in the fifth-restack section.

| Finding | PR | What it is | State |
|---|---|---|---|
| L1 (low) | #2 | A quarantined text committed as UTF-16, then hidden with skip-worktree behind a harmless working copy, passes check_sources in that checkout: blobs are decoded as UTF-8, and the plain-UTF-8 and letter-budget rules read only working copies. A local `git replace` ref also hides a blob. A fresh clone, as in CI, catches both | open, owner's decision |
| L2 (low) | #2 | File names are not scanned, so a text split across file names passes, in a fresh clone too. Not listed in QUALITY_POLICY's known gaps | open, owner's decision |
| L3 (low) | #6 | The `LICENSES.md` row for `engine/` says "no third-party code or data", but `engine/eval/questions_public.json` holds 72 verbatim Tanzil quotes (labelled CC BY 3.0 inside that file) | open, owner's decision |
| L4 (low) | #7 | This file and the engine report named superseded heads | fixed by this update |
| I1 (info) | #3 | `CODEOWNERS` does not cover `/engine/` | fixed on `integration/v1-completion` (2026-12-23) |

## Third restack: the F1 fix on #2 (`100549a` → `bfb2fc0`, superseded)

The owner approved fixing F1 (below) in PR #2. The fix, its tests, the three review rounds and #2's Local CI runs
are in [f1-leak-check-fix.md](f1-leak-check-fix.md). In short:
- The leak check now reads what git stores or would add: HEAD and index blobs from the object store, working
  copies, and untracked files git does not ignore.
- Files that git ignores, such as the engine's `build/quran-index.sqlite`, are not read, so the false alarm is gone.
- The review also closed an older bypass, a `working-tree-encoding` attribute.

The engine branches were rebased onto `bfb2fc0` with `git rebase --onto` and pushed with `--force-with-lease`. The
old heads are kept as `refs/backup/pre-restack3-20261220/*`. #3 gained one commit: an end-to-end test that builds
the real index into the gitignored `build/` of a clone and runs check_sources (it passes, and fails once the index is
force-added).

| PR | Before | After | Commits |
|---|---|---|---|
| #3 | `cbedf03` (on `100549a`) | `2eac4aa` (on `bfb2fc0`) | 12 applied cleanly, plus the new test commit |
| #5 | `d5ca413` | `7748be7` | 5, applied cleanly |
| #4 | `6da3f3f` | `cf8b2b4` | 8, applied cleanly |
| #6 | `b911a91` | `2a57e3f` | 1, applied cleanly |
| #7 | `f1a662d` | `98065c3`, then this update | 3, applied cleanly |

**Independent review of the third restack: APPROVE.** It was done by an agent that did not perform the rebase, using
git and file reads only.
- `git range-diff`: every commit is `=`. The only addition is the new last commit on #3.
- Against the old heads, only #2's four files and `tests/test_engine.py` (the new commit, with the same patch-id on
  every branch) differ. Every other file keeps its blob.
- The chain is linear from `bfb2fc0`, with no merge commits. All 33 commits since `100549a` are by `othoth77` (noreply).
- `quran/` and `sources/`: no difference from `bfb2fc0` to any engine head, nor from `100549a` to `bfb2fc0`.
  `LICENSES.md` differs only by #3's own MIT entry for `engine/`, which was already in the stack.
- #3's IGNORED_LOCAL handling and #2's `leak_check_files` compose without semantic conflict. A force-added
  `build/` file is reported by both.
- Nit (low), left open: the second assertion of #3's new test could pin the leak check's own line for
  `build/quran-index.sqlite`. The test is sound as is, because the force-add is the only change between its two runs.

## Second restack onto #2's head `100549a` (superseded)

During the first round of runs (below), PR #2 kept moving. Its session closed re-review rounds 2–7 with code
commits `b9c4bff`, `a972442`, `27cdfac`, `7f5ec81`, `a66c1b6`, `1ccb15c` and `be6df8e`, then added evidence in
`100549a`, which it declared final. These commits change `scripts/check_sources.py` (a new leak check),
`scripts/release_gate.py` (G6, G8 evidence text; line format unchanged), `tests/test_validators.py`, `CHANGELOG.md`,
`QUALITY_POLICY.md` and one note string in `sources/rights-assessments.json`. No file under `quran/` changes, and the
pinned Tanzil file still hashes to `8c5aeae2…0417` at `100549a`.

The engine stack was rebased with `git rebase --onto`, each branch onto the new head of the one below, and pushed with
`--force-with-lease` against the old heads. The old heads are kept as local refs
`refs/backup/pre-restack2-20261220/*`.

| PR | Before | After | Commits |
|---|---|---|---|
| #3 | `53bb303` (on `5df8462`) | `cbedf03` (on `100549a`) | 12, applied cleanly |
| #5 | `0ee9243` | `d5ca413` | 5, applied cleanly |
| #4 | `5483ea1` | `6da3f3f` | 8, applied cleanly |
| #6 | `560c2d5` | `b911a91` | 1, applied cleanly |
| #7 | `a84b170` | `028e167`, then this update | 2; one conflict in `audits/2026-12-20/README.md` |

The README conflict was resolved by keeping both sections: #2's "Re-review and final Local CI" and #7's "Quran
Research Engine (PRs #3–#6)".

**Independent review of the second restack: APPROVE.** It was done by an agent that did not perform the rebase,
using git and file reads only.
- `git range-diff`: 12/12, 5/5, 8/8, 1/1 and 2/2 commits. Every patch is identical (`=`), except #7's two commits,
  where only the README hunk's context differs.
- For every branch, `git diff --name-status` and the `-U0` added/removed lines are identical between the old and the
  new range. Every file that #2 did not change keeps its exact blob (214, 225, 232, 249 and 265 files checked).
- The chain is linear: each branch's first parent is the new head below it, starting at `100549a`, with no merge
  commits.
- `git diff 100549a <head> -- quran sources` is empty for every engine head. Their `quran/`+`sources/` trees are
  identical to #2's.
- No conflict markers anywhere. All 36 commits from `5df8462` to `028e167` have author and committer `othoth77`
  with the noreply address.

**Findings**
- **F1 (low, not blocking; #2's code, not changed here).** `check_leaks` in #2's `check_sources.py` walks the whole
  working tree, gitignored files included. `python3 -m engine.build_index` writes the gitignored
  `build/quran-index.sqlite`. In a checkout holding that file, check_sources fails with "1119 letter passages from
  quarantined works". The matched passages are Quran verses (for example 41:5, 17:88, 58:22 and 5:6) quoted in
  `tafsir-ibn-kathir`, `tafsir-tabari`, `tafsir-qurtubi`, `bidaya-nihaya` and `sahih-bukhari`. The engine stores them
  in its normalised spelling (hamza and U+0670 handled differently), and the leak check discounts only the Uthmani
  form. This is a false positive. No tracked file is affected. Fresh clones (GitHub CI and Local CI) are unaffected,
  because `build/` does not exist there and check_sources runs before anything builds the index. A maintainer who
  builds the index locally and then runs check_sources or `release_gate.py` gets a spurious G1 failure. Possible
  fixes are the owner's choice: skip `build/` and `__pycache__/` in `check_leaks` (the size check already does; a
  gitignored file is never published), or also discount the engine's normalised Quran text. Reported to the #2
  session.
- **F2 (resolved).** #2's new leak check had never run on the tracked engine files. The runs below show
  check_sources PASS (0 errors) on every engine head.
- **F3 (fixed by that update).** This file still named `5df8462` as #2's head.

**F1 was fixed afterwards in PR #2 (third restack, above).**

## First restack for the requested merge order (on `5df8462`, superseded)

Before, #4, #6 and #7 were each based directly on #3. To merge in the order #2 → #3 → #5 → #4 → #6 → #7 without
conflicts, #4 was rebased onto #5, #6 onto #4 and #7 onto #6. The PR bases were changed to match. Pushes used
`--force-with-lease` against the old heads, which are kept as local backup refs.

| PR | Old head | New head | What changed |
|---|---|---|---|
| #5 | `0ee9243` | `0ee9243` | nothing |
| #4 | `1096da2` | `5483ea1` | 7 of 8 commits have an identical patch; the last one differs only in its context lines in three shared docs |
| #6 | `e3bcea0` | `560c2d5` | same patch, except the context lines of two shared docs |
| #7 | `721258b` | rebased, then evidence added | the old commit is unchanged; this file and the logs were added |

Conflicts arose only in `engine/CHANGELOG.md`, `engine/ARCHITECTURE.md` and `engine/README.md`. They were resolved
by keeping every line each branch added:
- the changelog runs newest first: P4, P5, P2/P3, 0.1.0;
- the status table has one row each: P3 implemented, P4 evaluated (no model added), P5 implemented (loopback only);
- the README lists the docs of both P2/P3 and P5.

**Independent review of the restack: APPROVE.** It was done by an agent that did not perform the rebase.
- `git range-diff` on all three moved branches.
- Every file each old branch touched has that branch's exact blob in the final tree. The only exceptions are the
  three shared docs, and every line added there is still present.
- The final tree removes only 4 lines, and each was removed by its own branch.
- There is no diff under `quran/` or `sources/` between `v1-trust-audit` and the final tree.
- In fresh clones, #4 runs 181 tests and #6 runs 182, all OK with no skips.

The reviewer's one nit predates the restack: the engine README does not mention P4/SEMANTIC.md. It is left
unchanged so that no PR's content changes.

## How each Local CI run worked

The harnesses are in [local-ci/harness/merge-readiness/](local-ci/harness/merge-readiness/), with local paths
replaced by placeholders:
- `lci-islam.sh` for #2: PR #2's own 12 checks, including `tamper_more`;
- `lci-engine.sh` for #3–#7: the same checks, with `engine_checks` in place of `tamper_more`;
- `g8_classify.sh`: the G8 state.

The unedited scripts' sha256 values are in each log's first line:
- `lci-islam.sh`: `abf74cd1…`
- `lci-engine.sh`: `c6cf67c3…`
- `g8_classify.sh`: `8b8ae807…`

`engine_checks.sh`, `c1_tamper.sh` and `tamper_more.sh` are byte-identical to the copies already in
[local-ci/harness/](local-ci/harness/).

For every run:
1. **SHA before.** The harness records the local checkout, the GitHub branch (`git ls-remote`) and the PR head. It
   makes a fresh clone from GitHub and checks out the requested SHA (an exit on mismatch). The tree must be clean.
2. **Resources.** It waits for the shared `/var/tmp/lci/heavy.lock` (flock) and a gate: I/O pressure avg60 ≤ 20
   and at least 4 GiB of free memory. Each check runs in rootless podman with 4 GiB memory, 4 CPUs, 512 pids, no
   capabilities, `no-new-privileges`, no credentials, and `--network=none`. The one exception is
   `verify_upstream`, which needs the network.
3. **The 12 checks.** It runs them, records their exit codes as returned, and releases the lock.
4. **Release gate.** On the host it runs `release_gate.py v1.0.0`, then `g8_classify`.
5. **SHA after.** It records the clone HEAD, the tree status, the local checkout and the GitHub branch again.
   `origin_sha_match` passes only if the GitHub branch equalled the tested SHA both before and after.

`g8_classify` changes no result. It gives **BLOCKED** only if all of the following hold:
- exactly one gate line each for G1–G8;
- G1–G7 all PASS;
- at least one GitHub Actions `validate` run on the commit;
- every such run has conclusion `failure`;
- every annotation on those runs equals the billing-lock message exactly.

Anything else is FAIL, including a commit with no run at all, or any other annotation. PASS needs G1–G8 to pass
with exit 0. The first version gave BLOCKED when no run existed. The independent review requested a change, and it
now gives FAIL. Re-review: APPROVE, after 15 stub cases.

The Local CI project registry, timer and settings were not touched. `mlci-direct status` (read-only, in each log)
shows `enabled: false`. The repository is not registered.

## Results per run

### Final runs (fifth restack, on `45d8a02`)

| PR | Commit (full) | Lock acquired (2026-12-22) | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Tests | Log |
|---|---|---|---|---|---|---|---|---|
| #2 | `45d8a02d076d8eca121e0094b964e508d7e9353b` | 00:15:16 | io 12.89, 19,270 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | 96 | [pr2-45d8a02.log](local-ci/merge-readiness/pr2-45d8a02.log) |
| #3 | `d59dfb4f6e71883bae1e635ab76e6c63bd334e12` | 04:58:01 | io 11.85, 16,751 MiB | yes | yes | `716f82fa…` before = after | 144 | [pr3-d59dfb4.log](local-ci/merge-readiness/pr3-d59dfb4.log) |
| #5 | `663028a6d75675449b8d1b2c27fa877560ad8eb1` | 05:35:03 | io 2.80, 16,911 MiB | yes | yes | `716f82fa…` before = after | 167 | [pr5-663028a.log](local-ci/merge-readiness/pr5-663028a.log) |
| #4 | `5f02368c6c3b396c8ce47c3e10c4595a03cb1669` | 06:07:27 | io 4.30, 16,501 MiB | yes | yes | `716f82fa…` before = after | 215 | [pr4-5f02368.log](local-ci/merge-readiness/pr4-5f02368.log) |
| #6 | `91e73c9ce2211ae8fb5028f3062704799307538a` | 06:34:30 | io 4.70, 16,857 MiB | yes | yes | `716f82fa…` before = after | 216 | [pr6-91e73c9.log](local-ci/merge-readiness/pr6-91e73c9.log) |

Every check returned exit 0 in these five runs. The release gate exits 1 with G1–G7 PASS and G8 BLOCKED. #2's run was
made by the #2 session with its own harness, whose summary prints `FAIL (exit 1)` for the gate; the only failing gate
is G8. Its log is stored unmodified (sha256 `eedbbe8269e386e8b0cfde63f1461c69077999fbf6a7c50610d2ed97ba95993a`).

**Harness change.** The first run on #3 held the shared heavy lock for about 20 minutes while it only waited for disk
pressure to drop, which blocked other jobs. It was stopped before any check started. The engine harness
([lci-engine2.sh](local-ci/harness/merge-readiness/lci-engine2.sh)) now waits without holding the lock, re-checks once it
has it, and gives up after 3 hours. The limits (io avg60 ≤ 20, 4,096 MiB free) and the checks are unchanged. The next attempt on #3 reached the
3-hour limit without running a check, and the one after it is the run above. None of the attempts that ran no check
counts as a result.

### Fourth-round runs (on `23e7b38`, superseded)

The harnesses are unchanged.

| PR | Commit (full) | Lock acquired (2026-12-21) | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Tests | Log |
|---|---|---|---|---|---|---|---|---|
| #2 | `23e7b38b7701ba057177f3850060982b6b889622` | 01:19:56 | io 1.74, 19,092 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | 91 | [pr2-23e7b38.log](local-ci/merge-readiness/pr2-23e7b38.log) |
| #3 | `180a7f88cbbc577e55d78c65a08819fdf2d1c87c` | 02:45:04 | io 17.47, 20,612 MiB free | yes | yes | `716f82fa…` before = after | 139 | [pr3-180a7f8.log](local-ci/merge-readiness/pr3-180a7f8.log) |
| #5 | `23cbe4d8dcf519e3b4c973611f9450d2f8d0af62` | 02:53:18 | io 1.75, 20,614 MiB | yes | yes | `716f82fa…` before = after | 162 | [pr5-23cbe4d.log](local-ci/merge-readiness/pr5-23cbe4d.log) |
| #4 | `d9bc5c024467107511bd0854bf80fd5134ae2841` | 03:02:58 | io 0.91, 20,630 MiB | yes | yes | `716f82fa…` before = after | 209 | [pr4-d9bc5c0.log](local-ci/merge-readiness/pr4-d9bc5c0.log) |
| #6 | `c67a07ee9d823944122375a1f9ffc22ca49e1e05` | 03:12:47 | io 1.44, 20,747 MiB | yes | yes | `716f82fa…` before = after | 210 | [pr6-c67a07e.log](local-ci/merge-readiness/pr6-c67a07e.log) |
| #7 | `6216f5a937f494d7bea9e9022003c2ebaeb91495` | 03:22:10 | io 0.87, 20,792 MiB | yes | yes | `716f82fa…` before = after | 210 | [pr7-6216f5a.log](local-ci/merge-readiness/pr7-6216f5a.log) |

Every check returned exit 0 in these six runs. The release gate exits 1 with G1–G7 PASS and G8 BLOCKED. #3's run
waited about an hour because other work kept the disk above the gate's I/O limit; the limit was not changed.

### Third-round runs (on `bfb2fc0`, superseded)

The harnesses are unchanged. For #2's runs (`a5846f6`, `0e40d73`, `bfb2fc0`), see
[f1-leak-check-fix.md](f1-leak-check-fix.md).

| PR | Commit (full) | Lock acquired | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Tests | Log |
|---|---|---|---|---|---|---|---|---|
| #2 | `bfb2fc0984484517fa596a5a8bcd71f2a797b4c8` | 23:31:35 | io 5.88, 19,798 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | 91 | [pr2-bfb2fc0.log](local-ci/merge-readiness/pr2-bfb2fc0.log) |
| #3 | `2eac4aa8328dea792fdbe96b5c8658e81c8c4ac2` | 23:51:20 (waited 8 min for the lock) | io 1.32, 19,085 MiB | yes | yes | `716f82fa…` before = after | 139 | [pr3-2eac4aa.log](local-ci/merge-readiness/pr3-2eac4aa.log) |
| #5 | `7748be7b79bb9eb4c828df154ca0748d15062f50` | 00:54:57 (2026-12-21) | io 1.54, 18,961 MiB | yes | yes | `716f82fa…` before = after | 162 | [pr5-7748be7.log](local-ci/merge-readiness/pr5-7748be7.log) |
| #4 | `cf8b2b4e0cee5a012edff152a7cfc1479f3e562e` | 00:16:51 | io 0.90, 19,248 MiB | yes | yes | `716f82fa…` before = after | 209 | [pr4-cf8b2b4.log](local-ci/merge-readiness/pr4-cf8b2b4.log) |
| #6 | `2a57e3fef097513e3f42afa81fab88a49892e8b2` | 00:39:06 (waited 10 min for the lock) | io 0.82, 19,060 MiB | yes | yes | `716f82fa…` before = after | 210 | [pr6-2a57e3f.log](local-ci/merge-readiness/pr6-2a57e3f.log) |

Every check returned exit 0 in these runs. The release gate exits 1 with G1–G7 PASS and G8 BLOCKED.

**Two runs that did not pass, kept unchanged and not counted:**
- #5's first run on `7748be7` (00:03:15 to 00:16). `verify_upstream_online` exited 1 with
  `sahih-bukhari (quarantined): download failed: [Errno 104] Connection reset by peer` (26/27). The rerun above passes.
  Log: [pr5-7748be7-run1-network-fail.log](local-ci/merge-readiness/pr5-7748be7-run1-network-fail.log).
- #2 on `0e40d73`: the release gate's host-side `verify_upstream` resolved 26/27, so G1 FAILED. That head was
  superseded by `bfb2fc0`. See [f1-leak-check-fix.md](f1-leak-check-fix.md).

### Second-round runs (on `100549a`, superseded)

Same harnesses as below, unchanged (sha256 values in each log's first line).

| PR | Commit (full) | Lock acquired | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Tests | Log |
|---|---|---|---|---|---|---|---|---|
| #2 | `100549a422a65543f25790bc86e9663b6b022eea` | 13:32:18 | io 1.69, 20,945 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | 83 | [pr2-100549a.log](local-ci/merge-readiness/pr2-100549a.log) |
| #3 | `cbedf03f756a89f952ee86a3ca55cc93d9edc1b0` | 13:39:34 | io 1.13, 21,170 MiB | yes | yes | `716f82fa…` before = after | 130 | [pr3-cbedf03.log](local-ci/merge-readiness/pr3-cbedf03.log) |
| #5 | `d5ca413783ba957db2a379f464830d3dd346612c` | 13:46:00 | io 0.97, 21,142 MiB | yes | yes | `716f82fa…` before = after | 153 | [pr5-d5ca413.log](local-ci/merge-readiness/pr5-d5ca413.log) |
| #4 | `6da3f3f8ef0076487c5af66ee3f3cd40a7c9bc48` | 13:53:26 | io 1.95, 21,020 MiB | yes | yes | `716f82fa…` before = after | 200 | [pr4-6da3f3f.log](local-ci/merge-readiness/pr4-6da3f3f.log) |
| #6 | `b911a916d09b96da2057012c507684373af9d59c` | 14:01:04 | io 0.98, 21,117 MiB | yes | yes | `716f82fa…` before = after | 201 | [pr6-b911a91.log](local-ci/merge-readiness/pr6-b911a91.log) |

Every check returned exit 0 in every run, as listed below. The release gate exits 1 with G1–G7 PASS and G8 BLOCKED.
On #2's head, GitHub check run 156227003300 (`validate`, app 15368) has conclusion `failure` with the billing-lock
annotation.

The digest differs from the first round's `c701d90b…` only because #2 changed one note string in
`sources/rights-assessments.json` (`git diff --stat 5df8462 100549a -- quran sources`: that one file, 1 line). The
pinned Tanzil file's sha256 is unchanged.

### First runs (first restack, on `5df8462`, superseded)

| PR | Commit (full) | Lock wait → acquired | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Log |
|---|---|---|---|---|---|---|---|
| #2 | `5df8462e1f121e3d9bba5e9012f2a3129b3a96fa` | 10:22:59 | io 0.86, 21,581 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | [pr2-5df8462.log](local-ci/merge-readiness/pr2-5df8462.log) |
| #3 | `53bb303f0f9fb3c54cc875c71dd7a752af734f6e` | 09:56:31 | io 1.89, 21,488 MiB | yes | yes | `c701d90b…` before = after | [pr3-53bb303.log](local-ci/merge-readiness/pr3-53bb303.log) |
| #5 | `0ee924303c3835dcc859efdbe3616e820166c5cf` | 10:01:56 | io 1.18, 21,620 MiB | yes | yes | `c701d90b…` before = after | [pr5-0ee9243.log](local-ci/merge-readiness/pr5-0ee9243.log) |
| #4 | `5483ea1b0c0846de68e4b97f24158c32a94046e3` | 10:08:33 | io 0.80, 21,601 MiB | yes | yes | `c701d90b…` before = after | [pr4-5483ea1.log](local-ci/merge-readiness/pr4-5483ea1.log) |
| #6 | `560c2d547ff8cec1a5e6059a63945e76124bb53d` | 10:16:00 | io 1.06, 21,606 MiB | yes | yes | `c701d90b…` before = after | [pr6-560c2d5.log](local-ci/merge-readiness/pr6-560c2d5.log) |

Every check in every run returned exit 0:
- validate_quran, validate_markdown;
- the build_quran and build_register rebuilds, with no diff;
- check_sources, check_duplicates, verify_upstream_online, unittest;
- engine_checks on #3–#6, or tamper_more on #2;
- c1_section_indexes, c2_last_published, and c2_hashes_vs_git (166/166);
- origin_sha_match.

The only non-zero exits in the logs are:
- the release gate (G8);
- the intended negative steps inside the tamper checks, whose expected failures are printed next to them.

A first run on #2 (09:15, same SHA, same result) used the harness from before the `origin_sha_match` summary row
was added. It was rerun so that every PR has the same summary, and only the rerun is stored.

## GitHub Actions (separate)

GitHub Actions has not run a job on any of these commits (billing lock). No GitHub result is claimed.

`main` is protected: it requires the status check `validate` from the GitHub Actions app (id 15368). So **#2 cannot
be merged into `main` through the normal path until GitHub Actions runs and passes.** Local CI cannot satisfy that
rule, and this work did not change or bypass it. Admin enforcement is off (`enforce_admins: false`), so an
administrator override is technically possible. Using it would bypass branch protection, which is the owner's
decision alone.

## Merge procedure for the owner (not executed)

**Corrected on 2026-12-23.** This section used to allow "Rebase and merge" as well. That was wrong.

1. Restore GitHub Actions (billing), and let `validate` run on #2's head `22f2a37`. A re-run of an old run reuses its
   old merge commit, so close and reopen the PR to get a fresh one. Then merge #2 into `main`.
2. Use **Create a merge commit** for every PR. **Never use Rebase and merge or Squash.** 24 of the 27 quarantined works
   cite `last_published` commits (`23535ce`, `02dad7f`) that are on #2's branch and not on `main`. Only a merge commit
   brings them into `main`'s history. After a rebase or a squash, `check_sources.py` fails on `main`: 145
   errors in a clone of `main` alone, 0 after a merge commit (simulated locally on 2026-12-23).
3. After each merge, change the next PR's base to `main`, because automatic branch deletion is off. Changing the base does
   not start `validate`: close and reopen the PR. Then let it pass and merge, in the order #3 → #5 → #4 → #6 → #7 → #8.
   Do not merge #3–#8 into their present base branches. GitHub allows it, because those branches are not protected, but it
   would change the head of an earlier PR without any check.
4. Tag or release v1.0.0 only when the release gate passes G1–G8 on the commit to be tagged. Today G8 is BLOCKED.
5. **Never revert the merge of #2.** It would publish the quarantined works again. See the
   [release plan](../2026-12-23/release-plan.md).
