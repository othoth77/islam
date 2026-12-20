# Re-review and final Local CI — 2026-12-20 (PR #2)

The owner asked for three things on `5df8462`, without bypassing G8:
- a final Local CI run on that commit itself (A1);
- an independent security re-review of the A2 fixes (A2);
- a source integrity recheck (A3).

The re-review found further bypasses. They were fixed in seven more commits, each one reviewed again by the same
independent reviewer, who wrote none of the fixes. **The final code head is `be6df8e`.** The commit that adds this
folder changes only `audits/`.

**Nothing here is a GitHub Actions result.** Every GitHub `validate` run on these commits failed before a runner
started, because the account is locked for billing ([../A6-github-actions-diagnosis.md](../A6-github-actions-diagnosis.md)).
So G8 fails, and the release gate says BLOCKED on every commit.

## A1 — Local CI

The harness (in [local-ci/harness/](local-ci/harness/)) uses the same isolation as the earlier runs:
- a fresh clone from GitHub, checked out at the SHA;
- the shared heavy-job lock and the memory and I/O gate;
- the rootless podman CI image, with no capabilities and no credentials;
- no network, except `verify_upstream` (pasta);
- the release gate run on the host (G8 needs the read-only `gh` API).

The repository is not registered in MLCI Direct, and its configuration was not changed.

Redactions in the logs: the host name, the CI image name and id, and local paths. The sha256 of each unredacted log is in
[local-ci/unredacted-sha256.txt](local-ci/unredacted-sha256.txt). Exit codes are as returned; none was set by hand.

| Commit | Log | Tests | Tamper cases | Every other check | Release gate | SHA before/after; trees |
|---|---|---|---|---|---|---|
| `5df8462` (the requested commit) | [run-5df8462.log](local-ci/run-5df8462.log) | 64 OK | C1 caught by both detectors; F1–F5: 7/7 caught | PASS | G1–G7 PASS, **G8 FAIL**, BLOCKED | unchanged; clean |
| `a972442` | [run-a972442.log](local-ci/run-a972442.log) | 79 OK | 18/18 | PASS | G8 FAIL, BLOCKED | unchanged; clean |
| `27cdfac` | [run-27cdfac.log](local-ci/run-27cdfac.log) | 80 OK | 19/19 | PASS | G8 FAIL, BLOCKED | unchanged; clean |
| `7f5ec81` (superseded) | [run-7f5ec81.log](local-ci/run-7f5ec81.log) | 81 OK | 21/21 | PASS | G8 FAIL, BLOCKED | unchanged; the local checkout had uncommitted edits at the end, and a harness case was added mid-run, so this run is not used as evidence |
| `a66c1b6` | [run-a66c1b6.log](local-ci/run-a66c1b6.log) | 81 OK | 21/21 | PASS | G8 FAIL, BLOCKED | unchanged; clean |
| `1ccb15c` (superseded) | [run-1ccb15c.log](local-ci/run-1ccb15c.log) | 82 OK | 22/22 | PASS | G8 FAIL, BLOCKED | unchanged; the local checkout had uncommitted edits at the end, so this run is not used as evidence |
| **`be6df8e` (final code)** | [run-be6df8e.log](local-ci/run-be6df8e.log) | **83 OK** | C1 caught by both detectors; **23/23** | **PASS** | G1–G7 PASS, **G8 FAIL**, BLOCKED | unchanged; clean |

"Every other check":
- validate_quran and validate_markdown;
- the build_quran and build_register rebuilds, with an empty `git diff` and `git status`;
- check_sources and check_duplicates;
- verify_upstream online: Tanzil and the 27/27 quarantined pins;
- C1: the 11 section indexes equal the generator;
- C2: 166 `last_published` fingerprints, 113 at 23535ce, 45 at f09c6d4 and 8 at 02dad7f, all equal to the git objects.

The `5df8462` run used the earlier harness (`../local-ci/harness/`). The later runs use the extended
`tamper_more.sh` in this folder: each re-review finding has a case there, run against the real tree.

`b9c4bff` had no Local CI run of its own. It was reviewed in round 2, and its successors were run.

## A2 — independent re-review

The reviewer did not take part in the fixes. It worked in its own clones and made no GitHub writes. It was told not to
accept a fix because a test exists, but to try to break it.

| Round | Commit reviewed | Verdict | Report |
|---|---|---|---|
| 1 | `5df8462` (fixes of `20b5c36`) | REQUEST CHANGES | [round1-5df8462.md](A2-rereview/round1-5df8462.md) |
| 2 | `b9c4bff` | APPROVE WITH CONDITIONS | [round2-b9c4bff.md](A2-rereview/round2-b9c4bff.md) |
| 3 | `a972442` | APPROVE WITH CONDITIONS | [round3-a972442.md](A2-rereview/round3-a972442.md) |
| 4 | `27cdfac` | APPROVE WITH CONDITIONS | [round4-27cdfac.md](A2-rereview/round4-27cdfac.md) |
| 5 | `7f5ec81` | APPROVE (see the `&nbsp;` correction in round 6) | [round5-7f5ec81.md](A2-rereview/round5-7f5ec81.md) |
| 6 | `a66c1b6` | APPROVE | [round6-8-….md](A2-rereview/round6-8-a66c1b6-1ccb15c-be6df8e.md) |
| 7 | `1ccb15c` | APPROVE WITH CONDITIONS (N13 regression) | same file, "Round 7" |
| 8 | **`be6df8e`** | **APPROVE**; nothing medium or above | same file, "Round 8" |

The reviewer's scripts and raw results are in [A2-rereview/scripts/](A2-rereview/scripts/) and
[A2-rereview/results/](A2-rereview/results/).

| Finding | Severity | Status at `be6df8e` | Fix |
|---|---|---|---|
| F1 fingerprints vs git objects | — | FIXED (round 1) | — |
| F1-R1 fingerprint record could be moved to a re-import | low | FIXED | the commit of each work is pinned in a test |
| F2-R1 undecodable files counted as 0 letters | medium | FIXED | non-UTF-8 files outside published works are errors |
| F2-R2 presentation forms not counted | medium | FIXED | letters counted after NFKC |
| F2-R3 text split across small files | medium | FIXED | leak check against the 166 quarantined files, per file and across the tree |
| F2-R4 text inside the Quran folder | low | FIXED | the leak check covers every file |
| F3-R1 G8 could be pointed at a fork | medium | FIXED | repository and host fixed; `GH_REPO`/`GH_HOST` dropped |
| F4-R1 any file accepted as a review record | medium | FIXED | `.md` files inside `sources/reviews/`, with front matter |
| F5-R1 G6 heading in a code block | low | FIXED | code blocks, `<pre>` and comments ignored |
| F6 Ibn Kathir commit, F7 legal review required | — | FIXED (round 1); F7 now tested | — |
| N1 HTML entities | medium | FIXED | entities decoded |
| N2 / N2b invisible characters, in any Unicode plane | medium | FIXED | only Arabic letters are kept |
| N3 letter variants, Latin inside words | low | FIXED | folding; non-letters removed |
| N4 G8 deadlock on a tag push | medium | FIXED | only completed runs count |
| N6 malformed review records | low | FIXED | closed front matter, unique keys, ISO date, no symlinks |
| N7 G6 in an indented fence or `<pre>` | low | FIXED | ignored |
| N8 hair spaces and control characters inside words | medium | FIXED | comparison on letter runs (separators ignored) |
| `&nbsp;` between words (found by the lead; it was in `7f5ec81`) | medium | FIXED | same |
| N10 / N11 markup inside words | low | FIXED | the markup-stripped run is indexed |
| N13 text wrapped in comments or tag attributes | medium | FIXED | each file indexed both raw and markup-stripped |
| N5 / N12 paraphrase and short excerpts | low | documented, with figures, in QUALITY_POLICY §4 | not detectable automatically |
| N9 look-alike letters | low | documented | visible to a reviewer |
| F8 host details in older logs | low | accepted (historical evidence, unchanged); new logs redacted | — |

Still informational, and not changed by the lead:
- the gate does not pin which workflow file the `validate` job comes from;
- a local `gh` and its configuration are trusted;
- flipping a quarantined work to not-imported is caught only by a crash in build_register.

Owner actions, unchanged:
- resolve the billing lock;
- enforce Code Owner review;
- add a tag ruleset.

## A3 — source integrity

[A3-source-integrity-recheck.md](A3-source-integrity-recheck.md): PASS on all six checks at `5df8462`:
- the fresh Tanzil download is byte-identical and matches the lock;
- 114 surahs and 6,236 ayat; 12,472 ayat compared, 0 differences;
- the metadata is consistent, and the riwayat folders hold no text;
- 27/27 quarantined pins match, and 0/135 snippets were found in the tree (135/135 found in the positive control).

The later commits do not touch `quran/`.
