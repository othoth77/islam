# Architecture review of the whole repository (2026-12-23)

Reviewed at `851d9b6` (head of PR #8), by an AI agent that read the code and did not rely on `ARCHITECTURE.md` or on earlier
verdicts. No code was changed. Full test suite, release gate, upstream downloads and Local CI: **not run** (postponed by
the owner). "Measured" below means one short, low-priority probe on a shared desktop computer: read the figures as
sizes, not as benchmarks. "Estimate" means computed from the code and an existing log.

## Verdict

The base is sound: the text is pinned at three levels (source sha256, per-ayah sha256, digest in the lock), there is no
import cycle, the request handling does not depend on the HTTP server, and generated files are compared byte for byte.
A 35-second random probe of 9,818 `/search` and `/assistant` requests gave no 5xx answer.

The weak point is **adding to it**. A mode name is spread over seven places, an unknown one silently becomes a word
search, and the response contract of all routes lives in `assistant.py`, which several agents now need to edit. Fix the
fall-through (A1) and agree on one way to add modes (A2) before any new mode is integrated. The larger clean-ups wait
until the PR stack is merged.

## Findings

Effort: S under an hour, M under a day, L more. "Now" = safe on a branch above #8. "Wait" = after the stack is merged.

### High

**A1. A mode that nobody implemented is served as word search, and the validator accepts it.** Effort S. Now.
- Evidence: the last branch of `_plan` (`engine/search.py:162`), `_fts_query` (`:172`), `_row` (`:208`) and
  `assistant._span_matches` (`engine/assistant.py:365-367`) is "everything else is word". Measured: with only the name
  `ranked` added to `MODES`, a query returned the 22 word hits labelled `"mode": "ranked"`, and `validate_search`
  reported no problem.
- Consequence: an incomplete integration gives wrongly labelled results and looks valid. Today `MODES` stops this;
  a test pins that tuple (`tests/test_engine_quality.py:306`).
- Fix: name `word` explicitly in the four places and raise for anything else. Add one test with a made-up mode.

**A2. There is no defined way to add a search mode.** Effort M. Agree now, integrate in one place.
- Evidence: mode knowledge sits in `search.MODES` and three functions of `search.py`; `assistant._span_matches`,
  `_expected_level` and `validate_search`; `api._search` (`engine/api.py:346-363`); the page's `<select>`; `API.md`.
  `affix` avoids all of it and is therefore not available through the API.
  `validate_search` also requires mushaf order (`engine/assistant.py:516-518`), which a ranked list cannot meet.
- Consequence: `spelling`, `rank`, `provenance` and API work would all edit `assistant.py`, `api.py` and
  `test_engine_api.py`, and the easy way to make them pass is to loosen the shared validator.
- Fix: see "How to add modes" below.

**A3. A version bump changes the pinned index hash.** Effort S, but needs a decision. Wait, before any release.
- Evidence: `engine_version` is a row of `meta` (`engine/build_index.py:195`), and `content_digest` hashes every `meta`
  row (`:165-169`). Measured: building with `__version__ = "1.0.0"` gives another `content_sha256`, so `--check` and
  `verify="full"` fail against `engine/index-lock.json`; `ayah_text_sha256` stays equal.
- Consequence: the release commit must also change the lock and the pages and tests that quote the hash, although no
  text or token changed. This hides a real change behind a routine one. `/health` still says `0.1.0`, while the changelog
  lists four "Unreleased" sections after it.
- Fix: leave `engine_version` out of the digest, or out of `meta` (the manifest has it), in one reviewed change that updates the
  lock once. Until then nobody should touch `__version__`, `derived_notice` or the schema comments: all are hashed.

**A4. Every new layer makes the stack harder to land.** Effort S (process). Now.
- Evidence: seven dependent PRs, none merged; all wait for GitHub Actions. The rehearsal in
  `audits/2026-12-23/release-plan.md` fixes seven branch names, their heads and `ok = 7`. Seven more branches start at `851d9b6`.
- Consequence: a fix in #2 must be merged upward again; stacking the new branches one on another would give a
  14-step merge. Any new commit on #8 invalidates its recorded Local CI result.
- Fix: freeze #2 to #8. Bring the new branches together in **one** integration branch and one PR (#9) above #8, merged in
  the order given below, and extend the rehearsal to eight. Merge commits only.

### Medium

**A5. The response contract is several contracts, held in the wrong module.** Effort M. Wait.
- Evidence: seven result shapes: library search (no `limit`, `attribution`, `surah_name_ar`); API search; `/ayah` item;
  `/surah` item (no `surah_name_ar`); assistant; affix; stats. Only the API shapes are validated. The API adds fields to
  the search result at `engine/api.py:364-368`. Validators for all routes are in `engine/assistant.py:242-556`, over half
  the file. No response has a contract version.
- Consequence: `ARCHITECTURE.md` says every result includes `matches`; `/ayah` and `/surah` results do not.
  Users of the CLI and of the API parse different objects.
- Fix after the merge: move `VerifiedText` and the validators unchanged to `engine/contract.py`, import them back into
  `assistant.py` so tests keep working, and add a `contract_version`. New modes can live in their own files before that.

**A6. "Every route has a closed schema" is not true for `/health`, and no validator proves completeness.** Effort S. Now.
- Evidence: `/health` uses only `validate_citations` (`engine/api.py:281`); measured: a payload with an extra free-text field
  passes. The claim is in the docstring of `api.py` (lines 21-24) and in `API.md`. In `/search`, `total_ayat: 9999` and an answer
  with all hits removed and total 0 both pass; `truncated` is checked only as a boolean.
- Consequence: the validators prove that what is shown is verbatim and matches, not that nothing is missing. The code
  does not show a fault here; the documentation claims slightly more than is checked.
- Fix: a small `validate_health` with closed keys, and one sentence in `API.md` on what is not proved.

**A7. The hamza level leaks across a separator inside one typed word.** Effort S. Now (search owner).
- Evidence: `_plan` picks the level per whitespace-separated part (`engine/search.py:158-165`); `affix.py:127` repeats it.
  `engine/normalize.py:49-51` says "a-b" equals "a b". Measured: "al-ard" (with hamza) and "ma" give 81 ayat joined by a
  hyphen and 91 separated by a space.
- Consequence: code and its own comment disagree; pasted text with hyphens or an unspaced comma loses hits.
- Fix: split the part at separators first, keeping its marks, then choose the level; or document the rule.
  Give `affix` the same planner. The golden set must stay equal.

**A8. The leak check needs the quarantined text to stay in git history for ever.** Effort L. Wait; owner decision.
- Evidence: `check_leaks` reads each quarantined file with `git show` (`scripts/check_sources.py:469`), and
  `check_last_published` compares commit parents (`:524-528`).
- Consequence: squash, rebase, a shallow clone or a source archive breaks validation, and the history could not be cleaned
  later, for instance after a rights request, without rebuilding this check.
- Fix: no action now. If needed later, store one-way fingerprints of the letter windows in `sources/`, and prove on the
  existing tamper cases that they find the same leaks.

**A9. Checks run twice, and waiting costs more than testing.** Effort S. Wait (it touches CI and the gate).
- Evidence, from `audits/2026-12-23/local-ci/pr8-7780da4.log`: waiting for the shared lock 1 h 58 min; checks under the
  lock 14.5 min, of which unit tests 3 min 51 s (256 tests), the extra tamper script 8 min 08 s and upstream downloads
  1 min 39 s; then the release gate 4 min 36 s, which runs all validators, the downloads and the tests again
  (`scripts/release_gate.py:116-124`). `validate.yml` has the same repetition; its job limit is 30 min.
- Where the 231 s go (estimate): three runs of `check_sources` on a full clone (`tests/test_engine.py:586,590`,
  `tests/test_validators.py:847`), about 23 s each in that log; about 14 runs of `validate_quran` at up to 4 s; about a
  dozen index builds at 2 to 3 s. Six test classes in four files each build the same index in `setUpClass`.
- Fix: one shared, read-only test index per process saves about five builds, 10 to 15 s, no more. The real gain is the
  tamper script and the gate: let the gate accept results of the same run and commit. Keep the full gate for tags.

### Low

| # | Finding and evidence | Smallest good fix | Effort, when |
|---|---|---|---|
| A10 | `affix_search` does not check `limit` or `offset` as `search` does (`engine/affix.py:117,143`). Measured: `limit=-1` returns 106 of 107 hits, `offset=-3` returns none | Same check as `engine/search.py:228` | S, now, and before any API use |
| A11 | Private names used across modules: `assistant` imports `search._plan`; `affix` uses `search._row`. `_word_levels` and `_expected_level` repeat `search.py:254-259` | Make `plan`, `row`, `level_summary` public in `search.py` | S, with A2 |
| A12 | Because it calls the same `_plan`, the validator cannot find an error in the planner. The golden tests do (independent regex over the XML) | None. Do not call the validator independent on this point | - |
| A13 | Unused names: `normalize.canonical_marks`, `search.TOKEN_COLUMN`, `assistant.WORD_LEVELS`, `assistant.WORD_LEVEL_KEYS`, `build_quran.SURAH_DIR` | Delete; `affix._COLUMN` can use `TOKEN_COLUMN` | S, now |
| A14 | `ISLAM_ROOT` also moves the engine's root, so `search._lock` reads the pinned digests from there (`engine/__init__.py`, `search.py:62`), while the source sha256 is in the code. `build(root=...)` does not affect `_lock` | Document it; do not set the variable for the service | S, now |
| A15 | The comment "local import" at `engine/search.py:95` suggests a cycle. There is none: `build_index` imports only `normalize` | Import at the top, when the file is next edited | S, wait |
| A16 | `stats --out` writes directly, not through a temporary file (`engine/stats.py:156`), and accepts `build/quran-index.sqlite` as a target | Use one public atomic writer; refuse an `.sqlite` target | S, wait |
| A17 | `ARCHITECTURE.md`: the module table omits `api.py`, `assistant.py`, `eval/`, `web/` and `deploy/`; "nothing in the existing build scripts changes" is out of date | Docs agent | S, now |
| A18 | `.gitignore` has `build/` without a leading slash, so any folder named `build` is ignored at any depth: `git add` refuses it and `git status` does not list its files. This round's first report folder, `audits/2026-12-23/build/`, was affected | Done for this round: the folder is now `build-round/`. `/build/` in `.gitignore` would be cleaner, but `tests/test_engine.py:625` requires the exact text `build/` | S, folder done; the rule can wait |

## Duplicated logic

| Logic | Copies | Keep separate? |
|---|---|---|
| Normaliser: engine, `independent_norm` in two test files | 3 | Engine against tests: **yes**. The two test copies are the same code and could be one helper |
| Hamza, mark order and matching in `test_engine_quality.py` | 2 | **Yes**: it finds engine errors |
| `tanzil_notice()`: `build_index`, `build_quran`, `validate_quran` | 3 | **Yes**: builder and checker must not share it |
| Source sha256 and lock reading: engine, `build_quran`, `validate_quran`, `verify_upstream`, `backup`, tests | 6 | **Yes**: this is the trust anchor; one shared reader would be one point of failure |
| Leak-check letter folding and engine normalisation | 2 | **Yes**: different purposes |
| `CONTENT_DIRS` in `check_sources` and `check_duplicates` | 2 | No. A new folder can be forgotten in one. Import it after the merge |
| Attribution wording: `DERIVED_NOTICE`, `TANZIL_ATTRIBUTION`, `derived_notice`, page footer, Markdown header | 5 | Partly: the two API texts can share their credit part. `derived_notice` is hashed (A3) |
| Stop words: `assistant._STOP_LIST`, `eval/lexical.STOPWORDS` | 2 | **Yes**: different jobs, and the second list is part of published results. Never merge or tune it silently |
| Query planning: `search._plan`, `affix.py:127` | 2 | No (A7, A11) |
| Row building: `_row`, `_quran_item`, `/surah` in `api.py` | 3 | Acceptable; join them with A5 |
| CLI start-up lines, `ROOT = ...` in ten scripts | many | Acceptable: each script runs alone, without installation |
| Test set-up (index, temporary folders, git helper) | 6 | No. One `tests/_support.py`, after the merge |

## How to add modes without weakening the closed validation

1. Leave `search.MODES` and `validate_search` as they are. Strict modes stay strict.
2. Each new module holds its search function **and** its own `validate(src, payload, request)` with closed keys. It
   first calls `validate_citations` and `_check_items`, then recomputes from the request what can be recomputed.
3. `api.py` gets one table, mode name to (search function, validator, parameters). An unknown name is refused. Only the API
   branch edits this table, the page and `API.md`.
4. Every non-strict answer has `"heuristic": true`, its own fixed notice and the strict word count beside its own, as
   `affix` already does.

| Module | What its validator must check | Risk to avoid |
|---|---|---|
| `spelling.py` ("modern") | Recompute the variants from the query with the same pure function; every span equals a listed variant; each hit names the variant used | A free-text "corrected query" field; replacing the user's word without saying so |
| `rank.py` ("ranked") | Refs unique; order by score descending, then mushaf id; every hit has a span; `total` is the number of candidates | Raw floating-point scores in the contract: BM25 may differ in the last digits between SQLite builds. Send the rank, or a rounded score |
| `provenance.py` | Only values copied from the lock, the `meta` table or `VerifiedText`, compared for equality | Any sentence written about an ayah; a second source of the pinned hashes |

Traps in the existing tests and checks:
- A line in a docstring that starts with "from the ..." or "import ..." fails
  `test_engine_uses_standard_library_only`: its pattern reads text, not syntax (`tests/test_engine.py:636`).
- The words `engine.eval` with a dot, even in a comment, fail the test that keeps the evaluation apart. `rank.py` cannot
  import `eval/lexical.py`. The reverse direction is allowed, but the published runs came from the present file, so leave it.
- A file outside a published work may hold at most 5,000 Arabic letters and 128 KiB (`scripts/check_sources.py:119-120`).
  A large spelling table fails; derive variants by rule or from the index at run time.

## Scale, start-up, concurrency

Measured with the v4 index, in process, without HTTP.

| Item | Time |
|---|---|
| Index build | 3.3 s |
| `open_index`: `none` / `text` / `full` | 0.3-0.6 ms / 27-38 ms / 0.9-1.1 s |
| `App()` start-up (memory of the whole probe: 58 MB) | 1.0 s |
| `/search`, common word, `limit=100` | 12-18 ms |
| `affix_search`, one word / four words | 114-130 ms / 485-518 ms |

- The corpus is fixed at 6,236 ayat, so SQLite in one process is enough. Python runs one request at a time; the two
  slots, 32 connections and the deadline bound the damage. **Fine for loopback use.** A second text (another riwaya or a
  tafsir) would not fit: counts, source path and the `UNIQUE (surah, ayah)` key assume one text. Do not prepare for it now.
- `affix_search` scans all distinct word forms for each query word, over 100 ms per word while holding the interpreter.
  Before it is offered by the API, load the distinct forms once at start-up and limit the number of words. Any `modern`
  mode that scans forms has the same cost.
- Validation runs outside the two slots (`engine/api.py:370-371`). Its cost is bounded by `limit`; no change needed.

## Dependency map

```mermaid
graph TD
  XML[quran/metadata/source + source-lock.json] --> BI[build_index]
  INIT[engine/__init__: pins, ROOT] --> BI
  NORM[normalize] --> BI
  BI --> IDX[(build/quran-index.sqlite)]
  LOCK[engine/index-lock.json] --> SE
  NORM --> SE[search]
  BI -. schema and digests .-> SE
  IDX --> SE
  SE --> AF[affix]
  SE --> ST[stats]
  BI --> ST
  SE --> AS[assistant: answers + validators of all routes]
  NORM --> AS
  AS --> API[api]
  SE --> API
  WEB[web/index.html] --> API
  SE --> EV[eval: evaluation only]
  NORM --> EV
  XML --> BQ[scripts/build_quran] --> QMD[quran/*.md]
  BQ --> VQ[scripts/validate_quran]
  QMD --> VQ
  OI[sources: works + rights assessments] --> BR[scripts/build_register] --> REG[source-register.json, CONTENT_STATUS]
  REG --> CS[scripts/check_sources]
  HIST[(git history)] --> CS
  REG --> VU[scripts/verify_upstream] --> IMP[scripts/import_openiti]
  CS --> GATE[scripts/release_gate]
  VQ --> GATE
  VU --> GATE
  VQ --> BK[scripts/backup restore-test]
  CS --> BK
```

`engine/` and `scripts/` do not import each other. They share only the pinned source files, which is good.

## Ordered list

Now, above #8:
1. A4: freeze #2 to #8 and use one integration branch.
2. A1: explicit modes, with a test. Merge it first, because the other branches build on it.
3. A10, A7 and A13 with the search owner; A6 with the API owner; A14 and A17 with the docs owner.
4. Merge order for the new branches: security and search fixes, spelling, ranking, provenance, API (connects the
   modes), documentation last. Run the postponed full suite once on the result, not on each branch.

After the stack is merged:
5. A3, before a version number is chosen.
6. A5 with A11: `engine/contract.py`, moved without changes, in its own PR.
7. A9 and `tests/_support.py`; then A15, A16 and `CONTENT_DIRS`.
8. A8, only if the owner wants the history to be cleanable.

## Do not change

- **The repeated hash checks and the independent normaliser and matcher in the tests.** Their value is that they are separate.
- **Merge commits only, and the full git history.** `last_published` depends on both.
- **`search.MODES` as four strict modes.** Heuristic results must not share names or counts with them.
- **`verify="full"` at start-up and the pinned file identity.** One second at start is the price of trusting the index.
- **Standard library only, and `App.handle` separate from the server.** No framework is needed on loopback.
- **Validation before sending, with a 500 on failure.** Never replace it with a warning.
- **`eval/lexical.py` and its stop words.** Published figures depend on them.
- **Separate scripts with their own `ROOT` line.** `backup.py restore-test` runs them from a restored copy.
- **The leak check's limits.** Change the file, not the limit.

## Not covered

The code of `embed_onnx.py`, `import_openiti.py` and the Local CI harness was not reviewed.
The seven-merge rehearsal was not repeated. The branches of the other agents were empty when this was written, so
actual conflicts between them are not known.

## Status after the build round (added later the same day)

The review above describes `851d9b6` and is unchanged. State on the integration branch:

| State | Findings |
|---|---|
| Fixed or documented | A1, A2, A6, A7, A10, A14, A16 (`stats --out` also refuses to replace the index), A17 |
| Partly | A4 (one integration branch exists; the rehearsal with eight pull requests has not run), A13 (`canonical_marks`, `TOKEN_COLUMN` and `SURAH_DIR` are still unused), A18 (folder renamed; the ignore rule is unchanged) |
| Open, after the stack is merged | A5, A9, A11, A15 |
| Owner decision | A3, A8 |
| No action | A12 |

The current dependency map is in [engine/DEVELOPER_GUIDE.md](../../../engine/DEVELOPER_GUIDE.md#module-dependencies).
`engine/provenance.py` now loads `scripts/build_quran.py` by path, so `engine/` depends on that one script.
