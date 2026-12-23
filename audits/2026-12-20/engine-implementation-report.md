# Quran Research Engine (MIT edition): implementation report, 2026-12-20

Mission: build a tested search engine over the canonical text (Hafs ʿan ʿĀṣim, Tanzil Uthmani v1.1,
sha256 `8c5aeae2…0417`, 114 surahs, 6,236 ayat) and integrate it gradually, as reviewable PRs. The engine code
is MIT, with no GPL, no QAC data or morphology, and QRCD/AyaTEC used for local evaluation only. Nothing is merged,
tagged, released or deployed: those steps belong to the owner.

## Summary

| Phase | Status | Completion | Why not more |
|---|---|---|---|
| P0 audit | Done (ecosystem study 2026-12-20; audit of the repository and its rules at the start of this work) | 100 % | — |
| P1 core: index, search, integrity, reproducibility | Done, reviewed (APPROVE WITH NITS), Local CI PASS | 90 % | not merged (owner); no GitHub CI result (billing lock) |
| P2 search quality | Done: 57 golden queries cross-checked by an independent implementation, heuristic affix mode, reviewed (APPROVE) | 85 % | no human linguist review of the golden set or the affix labels; not merged |
| P3 morphology and statistics | Statistics done and independently tested; morphology (roots, lemmas, POS) not implemented | 55 % | no usable licence for a full morphology dataset (QAC licence contradiction, owner rule); not merged |
| P4 semantic | Local evaluation done, reviewed (two rounds, APPROVE); recommendation: add no model now | 80 % | question set agent-written (human review pending); int8 and larger sets not measured; not merged |
| P5 API and UI | Local read-only API, cite-only assistant, static page; reviewed (two rounds, APPROVE WITH NITS) | 80 % | loopback only by rule: no review for public exposure, no deployment; minimal UI; not merged |

The percentages measure the authorised work, verified. None reaches 100 %, because merge, GitHub CI and human
review are outside what this work could do or claim.

## Pull requests and commits

The PRs form one linear stack on #2 (the V1 trust audit, head `45d8a02` with the owner-approved F1, L1 and L2 fixes when this was
written; `22f2a37` since 2026-12-23, which adds only a two-line workflow fix), which is not merged:
#2 ← #3 ← #5 ← #4 ← #6 ← #7. Each PR's base is the previous PR's branch (restacked on 2026-12-20, then rebased onto
#2's head `45d8a02`; see [merge-readiness.md](merge-readiness.md)).

| PR | Branch | Head | Commits | Content |
|---|---|---|---|---|
| [#3](https://github.com/othoth77/islam/pull/3) | `engine/p1-core` | `d59dfb4` (was `180a7f8`, `2eac4aa`, `cbedf03`, `53bb303`) | 13 | P1: index, normalisation, search, integrity, lock, docs, MIT licence |
| [#5](https://github.com/othoth77/islam/pull/5) | `engine/p2-p3-quality-stats` | `663028a` (was `23cbe4d`, `7748be7`, `d5ca413`, `0ee9243`) | 5 | P2 and P3: golden queries, affix heuristic, statistics |
| [#4](https://github.com/othoth77/islam/pull/4) | `engine/p5-api` | `5f02368` (was `d9bc5c0`, `cf8b2b4`, `6da3f3f`, `5483ea1`, `1096da2`) | 9 | P5: local API, cite-only assistant, page |
| [#6](https://github.com/othoth77/islam/pull/6) | `engine/p4-semantic-eval` | `91e73c9` (was `c67a07e`, `2a57e3f`, `b911a91`, `560c2d5`, `e3bcea0`) | 3 (P4 itself squashed into one, see Risks) | P4: semantic evaluation (no model added) |
| [#7](https://github.com/othoth77/islam/pull/7) | `engine/implementation-report` | see PR | 6 | this file, the Local CI logs and harness, merge-readiness evidence |

Merge order, if the owner approves: #2 → #3 → #5 → #4 → #6 → #7, then #8 (added on 2026-12-23). The stack was rebased into that order so that
each merge applies without conflict; the shared lines in `engine/CHANGELOG.md`, `engine/ARCHITECTURE.md` and
`engine/README.md` were resolved by keeping every line of every branch (independently reviewed:
[merge-readiness.md](merge-readiness.md)).

Every commit of #3, #4 and #5 passed the test suite on its own (checked before the restack). One exception for the validators: #3's first
commit adds `engine/` before its second commit allows the new top-level folder, so `check_sources` reports
3 errors at that commit alone. The two commits belong together.

## Acceptance criteria

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Source integrity (sha256) | PASS | `read_sources` checks the pinned sha256 against both the constant and `source-lock.json`; a tampered copy is refused and no index is written (test, and Local CI `engine_checks`) |
| 2 | 114 surahs, 6,236 ayat | PASS | build validation; `test_counts`; Local CI |
| 3 | Index equals the original text | PASS | every ayah's text compared with an independent regex parser of the XML; round trip of the tokens rebuilds every ayah; per-ayah sha256 and a digest of all references and texts are checked on every open |
| 4 | Reference counts يعقلون 22, تعقلون 24 | PASS | tests; Local CI `engine_checks`; three independent implementations agree (engine, P2 regex cross-check, reviewer's own script) |
| 5 | Reproducible rebuild | PASS | `build_index --check` against `engine/index-lock.json` (content_sha256 `be4a1176…1934`); identical on Python 3.14.4 / SQLite 3.46.1 and Python 3.12.14 / SQLite 3.53.1 |
| 6 | Source files unchanged | PASS | digest of `quran/` and `sources/` identical before and after every Local CI run; no diff under `quran/` or `sources/` in any PR |
| 7 | No unauthorised GPL | PASS | stdlib only (test); tests scan code and data for GPL licence texts and SPDX lines; reviewers found none |
| 8 | No QAC | PASS | no QAC file or data; MORPHOLOGY.md only quotes figures from the 2026-12-20 study, labelled as such; test scans code and data |
| 9 | Unit and integration tests pass | PASS locally; GitHub BLOCKED | on the final heads: #3 144, #5 167, #4 215, #6 216 tests (before the fifth restack: 139, 162, 209, 210; on #2's head `100549a`: 130, 153, 200, 201; on `5df8462`: 111, 134, 181, 182; before the first restack: P5 158, P4 112), all OK on Python 3.14 (P1 and P5 also on 3.12); Local CI in a network-less container. GitHub Actions does not start (billing lock) |
| 10 | No secrets, no critical vulnerabilities | PASS, with one limit | engine runtime has no third-party dependency; reviewers' secret scans found nothing; logs redacted. The P4 evaluation-only wheels are pinned with hashes, but no CVE scan was run on them (they never enter the engine runtime) |
| 11 | Components documented | PASS | `engine/README.md`, `LICENSE`, `ARCHITECTURE.md`, `DATA_SOURCES.md`, `SECURITY.md`, `BUILD.md`, `TESTING.md`, `CHANGELOG.md`, plus `QUALITY.md`, `STATISTICS.md`, `MORPHOLOGY.md`, `API.md`, `SEMANTIC.md`; root `LICENSES.md` updated |
| 12 | Independent review before merge | PASS | #3, #4, #5, #6 all approved (with nits) after their findings were fixed; reviews and responses in this folder and in each PR |

## What was built

**P1 (`engine/`, stdlib only).** `build_index.py` verifies the pinned sources, parses and validates them, and
builds `build/quran-index.sqlite` (git-ignored). The index holds each ayah's verbatim text with its sha256, tokens
with character spans into the verbatim text, and normalised columns in an FTS5 table. Writes are atomic and refuse
symlinks and paths outside `build/`. `normalize.py` (rules v4) works on NFD text and has two levels:
hamza-preserving (chosen for a query word that contains a hamza) and hamza-insensitive. The level is chosen per
query word. `search.py` opens the index read-only and verifies it on open. It offers word, phrase, prefix and exact
modes; exact mode ignores composition and mark order and matches whole letters only. Every result returns the
verbatim ayah, `surah:ayah`, match spans, the level used, and a notice that separates Quran text from derived data
(with the Tanzil credit line).

**P2.** `engine/golden/search-golden.json` has 57 queries with expected references. A separate regex
implementation in the tests re-derives each of them from the raw XML without using the engine, and the reviewer
re-derived all 57 with a third implementation, with 0 mismatches. `affix.py` is a heuristic clitic-stripping mode.
It is labelled heuristic on every row and in the docs, is never used by search or the statistics, and its measured
error figures are lower bounds.

**P3.** `stats.py` computes reproducible statistics tied to the index's content_sha256: 77,433 words, 4,379
standalone marks, 325,386 letters, the Meccan/Medinan split, and form frequencies. Every figure in `STATISTICS.md`
is pinned by a test with its own normaliser. That independent normaliser found a real engine bug (52:21, see Risks
and changes), which was fixed in P1. Morphology was not implemented (see "Not done").

**P4.** See `engine/SEMANTIC.md`. The public question set has 36 questions: six agent-written questions were
removed because they were too close to Qur'an QA questions, and a local overlap check (`eval/check_qqa_overlap.py`,
reads the Qur'an QA files from outside the repository and prints only pass/fail and counts) now guards against a
repeat. On Qur'an QA 2023 test (44 questions, selection on train+dev only), bge-m3 over
the normalised text raises Hit@10 from .295 (lexical) to .591, and an RRF hybrid to .636 (paired bootstrap 95 %
+.34 [+.16, +.52]). nDCG@10 and MAP@10 changes are not significant. Embedding the verbatim Uthmani text performs far
worse, because the tokenisers split it into about four times as many tokens. Recommendation: add no model now.

**P5.** `engine/api.py` (stdlib `http.server`, GET only, `127.0.0.1` by default, Host allow-list, CSP) serves
`/search`, `/ayah`, `/surah`, `/assistant`, `/health` and a static page. `assistant.py` is cite-only. It answers
with explicit references and lexical hits, and never generates interpretation or meaning. Every response passes a
closed, value-level validator that rejects free text in any field and text that differs from the text verified at
start-up. The served file is pinned by identity, and exact mode, connections and cross-site browser requests are
bounded. FastAPI was not added, so the stdlib-only rule holds (decision recorded in `API.md`).

## Independent reviews

| Scope | Rounds | Verdict | Report |
|---|---|---|---|
| P1 #3 | 3 + 2 deltas | round 1 CHANGES REQUESTED (8 findings), round 2 CHANGES REQUESTED (8), round 3 APPROVE WITH NITS; seat fix and v4 bump APPROVE WITH NITS | [round 1](engine-p1-review-round1.md), [2](engine-p1-review-round2.md), [3](engine-p1-review-round3.md); deltas in `engine-p5-review-round2.md` (in #4) |
| P5 #4 | 2 | round 1 CHANGES REQUESTED (major P5-1: the closed schema checked only field names), round 2 APPROVE WITH NITS; both remaining minors fixed afterwards | `engine-p5-review-round1.md`, `engine-p5-review-round2.md` (in #4) |
| P2/P3 #5 | 2 | round 1 APPROVE WITH NITS, round 2 APPROVE WITH NITS → APPROVE after one doc line, which was fixed | `engine-p23-review-round1.md`, `engine-p23-review-round2.md` (in #5) |
| P4 #6 | 2 + final | round 1 CHANGES REQUESTED (major P4-1: four public questions nearly duplicated Qur'an QA questions); round 2 CHANGES REQUESTED (major R2-1: the stored round-1 review named Qur'an QA ids); final head APPROVE | `engine-p4-review-round1.md`, `engine-p4-review-round2.md` (in #6) |

Each review was done by an agent that did not write the code under review, on copies, with mutation tests. Every
finding has a response row (change and test) in the stored review.

## Local CI and GitHub Actions (separate)

**Local CI** (the owner's host, MLCI Direct primitives: shared heavy lock, rootless podman, `--network=none`
except the upstream check; the project is **not registered** and nothing was changed in its configuration):

Final runs, after the fifth restack, on the head of every PR (2026-12-22; evidence and SHA checks in
[merge-readiness.md](merge-readiness.md)): all 12 checks PASS on #2 `45d8a02`, #3 `d59dfb4`, #5 `663028a`,
#4 `5f02368` and #6 `91e73c9` (96, 144, 167, 215 and 216 tests); release gate G1–G7 PASS and **G8 BLOCKED** (GitHub Actions did not start: billing
lock), so the release stays refused. #7's own head is covered in its PR comment.

Earlier runs, before the restacks (superseded heads):

| Head | Result | Log |
|---|---|---|
| #3 `53bb303` | all 12 checks PASS (111 tests); release gate G1–G7 PASS, G8 not met (no GitHub CI run) | [local-ci/run-engine-53bb303.log](local-ci/run-engine-53bb303.log) |
| #5 `0ee9243` | all 12 checks PASS (134 tests); release gate G1–G7 PASS, G8 not met | [local-ci/run-engine-0ee9243.log](local-ci/run-engine-0ee9243.log) |
| #4 `1096da2` | all 12 checks PASS (158 tests); release gate G1–G7 PASS, G8 not met | [local-ci/run-engine-1096da2.log](local-ci/run-engine-1096da2.log) |
| #6 `e3bcea0` | all 12 checks PASS (112 tests); release gate G1–G7 PASS, G8 not met | [local-ci/run-engine-e3bcea0.log](local-ci/run-engine-e3bcea0.log) |

Earlier runs on superseded P1 heads (`299a65f`, `3610075`) are summarised in the PR comments. Their only failures
came from the harness's own text scan, which was then fixed, and from G8. The harness is in
[local-ci/harness/engine/](local-ci/harness/engine/), with local paths replaced. The log's header records the
sha256 of the unedited harness.

**GitHub Actions:** no run has started on any engine branch. Every `validate` run fails before a runner is
assigned: "The job was not started because your account is locked due to a billing issue" (see
[A6-github-actions-diagnosis.md](A6-github-actions-diagnosis.md)). **No GitHub CI result is claimed.**

## Licences

| Component | Licence | Basis |
|---|---|---|
| `engine/` code | MIT (`engine/LICENSE`, SPDX headers) | owner decision |
| Quran text inside the index | Tanzil terms: verbatim copy, credit and link kept (`meta.tanzil_notice`, every result's notice) | `quran/metadata/source/` notice |
| P4 models (evaluation only, never committed) | MIT (multilingual-e5-small, -base, bge-m3) | model cards, pinned by commit |
| P4 wheels (evaluation only, container venv) | BSD-3 / MIT / Apache-2.0 / BSD-2 | `engine/eval/requirements.lock`, hashed |
| Qur'an QA 2023 / AyaTEC | CC BY-NC-ND 4.0, local only; only aggregate metrics committed | owner rule |
| QAC | not used | licence contradiction unresolved (owner rule) |

No legal conclusion is drawn beyond these recorded facts.

## Dependencies and performance

The engine runtime has no third-party dependency: Python standard library and SQLite FTS5 only.

| Measure | Value |
|---|---|
| Build | 3.0 s, 50.8 MB RSS, index 14.4 MB |
| Open with verification `text` / `full` | 53 ms / 725 ms |
| Word query / exact «يَعْقِلُونَ» | about 1.4 ms / 14.5 ms |
| API `/search` / `/ayah/2:255` / `/surah/2` (loopback, median, validators included) | 4.6 / 1.5 / 7.3 ms |
| P4 bge-m3 (if ever added) | 2.3 GB disk, 2.6 GiB RSS, 73 ms per query on CPU |

These figures come from one shared host (Ryzen 5 1600, HDD) and are indicative.

## Risks and changes found during the work

- **52:21 seat bug (fixed).** NFD orders the small low meem before the hamza sign, so «امرئ» at the strict level
  missed 52:21. The P3 independent normaliser found it. It was fixed in P1 and the normalisation version raised to 4,
  so indexes built with the old rules are refused.
- **Qur'an QA material in superseded P4 commits.** Before the review caught them, two pushed P4 commits carried
  six public questions that nearly duplicated Qur'an QA questions, and a stored review copy that named four Qur'an
  QA question ids. The branch was squashed into one commit and force-pushed, so its history no longer holds them.
  GitHub may still serve the superseded commits by SHA (and lists them in the PR's force-push history) until it
  garbage-collects them; removing them sooner needs a request to GitHub Support (owner).
- **Golden set and affix labels are AI-made.** They were cross-checked by independent code, not by a human
  linguist.
- **Seat-equivalence and exact-mode limits** are documented in `engine/TESTING.md` (known limits).
- **P5 accepted nits:** some correct defences have no test that fails when they are removed (listed in the round-2
  review). Tatweel counts toward the exact-mode minimum length. `/health` has no closed schema.
- **One review check not run.** The command-line refusal of `--host 0.0.0.0` was confirmed by reading the code and
  by an existing test, not by running it (the reviewer's environment blocked that command).

## Not done, and why

- Merge, tag, release, deployment, public API: owner decisions and gates (G8 is BLOCKED until GitHub CI runs).
- Morphology (roots, lemmas, POS): the only full dataset is QAC, whose licence contradiction is unresolved; no other
  source with a proven licence was found in the 2026-12-20 study.
- Semantic search in the engine: the measurements do not justify it now (see P4).
- Human review of the golden set, affix labels and P4 question set: needs people, not agents.
- CVE scan of the P4 evaluation wheels: not run; they never enter the engine runtime.

## Remaining blockers (owner)

1. GitHub Actions billing lock: no CI result; release gate G8 is BLOCKED and no release is allowed.
2. Review and merge in order: #2 → #3 → #5 → #4 → #6 → #7 → #8.
3. Written clarification of the QAC licence before any morphology work.
4. Human review of the evaluation and golden data, if they are to be relied on.
5. A separate security review before any exposure of the API beyond loopback.
6. Optional: ask GitHub Support to purge the superseded P4 commits (see Risks).

Production and deployment status: **nothing is deployed.** No deployment target exists for this repository. The API
runs only when started by hand on loopback.
