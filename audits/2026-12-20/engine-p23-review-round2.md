# Review A7b round 2: othoth77/islam PR #5, `engine/p2-p3-quality-stats` @ acefccc (on `engine/p1-core` a177eed)

Review only. Nothing was edited, committed, pushed or posted. The experiments ran on copies under
`<scratch>` (the per-commit trees are in `r2/`).

## Verdict: APPROVE WITH NITS (one minor, one-line fix; APPROVE once R2-1 is fixed)

Findings F1–F5 and nits N1–N4 from round 1 are all resolved. The statistics page still quotes the
index content_sha256 from before the rebase (R2-1). Everything else that remains is nit level.

## Commands at acefccc

| Command | Result |
|---|---|
| `python3 -m engine.build_index` | 114 surahs / 6,236 ayat, tokens 81,812, words 77,433, marks 4,379, content_sha256 **ecfdfc47…** |
| `python3 -m engine.build_index --check` | 0 difference(s) |
| check_sources / validate_markdown / check_duplicates | 0 errors (176 md files) / 0 errors / 0 duplicates |
| `build_register.py && git status --porcelain` | empty |

Each commit tested on its own: `git archive <c>` into a separate tree, then `python3 -m unittest discover -s tests`.

| Commit | Tests | Result |
|---|---|---|
| f32455a | Ran 111 | OK |
| 3be95e7 | Ran 119 | OK |
| 2c9ff03 | Ran 119 | OK |
| acefccc | Ran 122 | OK |

validate_markdown and check_sources also report 0 errors on f32455a, 3be95e7 and 2c9ff03.

## My own scripts, re-run against acefccc

My normaliser had the same blind spot as engine v3 before a177eed: its seat rule allowed only vowel
signs between the seat and the hamza sign. I widened it to allow any combining mark except the hamza
signs. That is the rule the engine fixed in a177eed.

- **`mycount.py`** (minidom parser, category-based normaliser, independent of engine and tests):
  `mismatches: 0 of 57`. Counts and full ref lists are equal, including the new G54 (exact عَلِم, 0).
- **`patcheck.py`**: all 57 patterns correspond to their queries.
- **`myfreq.py`**:
  - loose: 14,584 distinct forms, 8,516 occurring once;
  - **strict: 14,694 distinct forms, 8,613 occurring once**, as expected;
  - top forms unchanged: من 2763/2023, الله 2155/1567 (strict 2153/1566), ان 1605/1352 (strict ءن 1604/1351), في 1185/1005, ما 1048/918 (strict 1013/890).
- **`mystats.py`**:
  - 6,236 ayat, 77,433 words, 4,379 marks, 325,386 letters;
  - Meccan 86 surahs / 4,613 ayat / 47,440 words / 196,964 letters / 2,356 marks; Medinan 28 / 1,623 / 29,993 / 128,422 / 2,023;
  - al-Fatiha 29 words and 139 letters;
  - 773 hamza signs, 772 of them on tatweel; 325,386 + 773 = 326,159.
- Engine query: `امرئ` returns 6 ayat (19:28, 24:11, 52:21, 70:38, 74:52, 80:37), as QUALITY.md and STATISTICS.md state.

### Mutation testing (`mut.py`, base = acefccc, each patch applied exactly once)

| Mutant | Tests that catch it |
|---|---|
| loose level keeps ء | quality tests, 11 failures |
| ى not mapped | 9 failures |
| tatweel kept | 17 failures |
| ٱ not mapped | 21 failures |
| **seat rule reverted to before a177eed** | stats tests: `test_figures_quoted_in_statistics_md` and the lock test |
| strict level keeps the seat | G52 |
| level always loose | 10 failures |
| phrase compiled as AND | G30, G31 |
| exact mode without mark reordering | 3 failures |
| **exact end check removed** | now caught by G54 (round 1: only the P1 test caught it) |
| letter class + U+0670 | 116 failures |
| marks counted as words | 89 failures |
| affix suffix ا added | 6 failures |
| **affix row flag set to False** | caught by the new row check |

One mutant survives: removing the frequency tie-break. It behaves the same in practice, because
SQLite `GROUP BY` returns forms in order and Python's sort is stable. Information only.

## Round 1 findings

| ID | Status | Evidence |
|---|---|---|
| F1 | Resolved | `test_figures_quoted_in_statistics_md` recomputes and pins, with its own normaliser and the XML: the distinct and hapax counts, the full frequency table at both levels, the top forms, the strict ما 1013/890, Meccan/Medinan words/letters/marks, and al-Fatiha/al-Baqara. My figures agree. STATISTICS.md:3–7 now describes this accurately, except for R2-1. |
| F2 | Resolved | stats.py docstring, the JSON `DEFINITIONS` and STATISTICS.md:23 state that the 773 hamza signs (772 on tatweel) are excluded, and give the alternative total 326,159. "Over the code points that occur in the text" qualifies the Unicode-property wording. Pinned by `test_hamza_signs_are_not_letters`. |
| F3 | Resolved | "at least" and "lower bounds" in QUALITY.md and in the JSON definition. ينار and يقومنا added, giving 16 missed forms; قوم now 38 and نار 16, recomputed by the test. The الربك reading is explained in QUALITY.md and in the label note. |
| F4 | Resolved | README scope line, commands and document table; TESTING.md section; CHANGELOG "Unreleased — P2, P3"; ARCHITECTURE module rows and statistics row. All accurate against the code: 57 queries, rows flagged heuristic, `engine.stats --top`, `engine.affix`. Keeping the version at 0.1.0 is acceptable: the release is the coordinator's decision. |
| F5 | Resolved | MORPHOLOGY.md:9–12: "best-known"; "no QAC data or files"; figures "quoted, not re-measured". |
| N1 | Resolved | `test_patterns_correspond_to_their_queries` uses a second normaliser (`independent_norm`) that does not use engine.normalize. |
| N2 | Resolved | affix.py:151 rows carry `"heuristic": True`; tested. |
| N3 | Resolved | G54. Its note "a plain substring would find 33" is plausible (exact عَلِم as a substring); not separately re-checked. |
| N4 | Resolved | QUALITY.md:76–77. |

## New findings

### R2-1 (minor) STATISTICS.md:39 cites the index digest from before the rebase

- **Where:** STATISTICS.md:39, the heading "Measured values (index content_sha256 `96a12b3c…084c`)".
- **Problem:** after the rebase onto a177eed, the index is `ecfdfc47…64d2`. That is the value in
  engine/index-lock.json:21, engine/BUILD.md:41, and the output of build and `--check`.
- **Evidence:** `grep -rn "96a12b3c" --include=*.md --include=*.json --include=*.py . | grep -v ^./audits`
  returns only `engine/STATISTICS.md:39`.
- **Failure scenario:** a reader traces the published figures to an index that the current engine no
  longer builds, and whose strict figures differ (14,695 / 8,614). This defeats the traceability the
  page exists for. No test pins this string.
- **Fix:** replace it with `ecfdfc47…64d2`, or have `test_figures_quoted_in_statistics_md` assert that
  the page contains the lock's digest prefix.

### Nits

- **R2-N1** tests/test_engine_stats.py:26: `from engine.normalize import normalize` is unused. It is
  left over from the removed KNOWN_DIVERGENCE block. It sits oddly with "not engine.normalize" in the
  docstring of the independent normaliser. CI runs no linter, so nothing breaks. Remove it.
- **R2-N2** ARCHITECTURE.md:98 still says "The only complete dataset (Quranic Arabic Corpus)". F5 fixed
  this wording in MORPHOLOGY.md but not here. ARCHITECTURE.md:49 still says "Normalisation rules (v1)";
  this predates the PR, and the rules are v3.
- **R2-N3** (P1 scope, not this PR) a177eed changed strict forms, and with them the index digest and the
  strict statistics, but kept `NORMALIZATION_VERSION = 3`. A stats JSON from before and after the fix
  reports the same normalization_version. Only content_sha256 tells them apart. Consider a v3.1/v4
  bump, or a CHANGELOG note that version 3 was revised.

## Summary

All round-1 findings are fixed, and the fixes are tested.

- Three independent derivations agree with the engine on all 57 golden queries and on every statistic.
  The strict figures are 14,694 / 8,613, as expected.
- Each of the 4 commits passes the suite on its own. The validators are clean and the register is
  unchanged.
- Only R2-1 (a stale digest on STATISTICS.md:39) is above nit level.

## Response (coordinator)

| Finding | Change | Test |
|---|---|---|
| R2-1 stale index hash in STATISTICS.md | Heading now names `be4a1176…1934` (normalisation 4) | `test_statistics_md_names_the_locked_index` compares it with `engine/index-lock.json` |
| Unused `normalize` import | Removed | suite |
| ARCHITECTURE.md "only complete dataset", "v1" | Fixed in engine/p1-core 3154983 ("best-known", "v4") | — |
| NORMALIZATION_VERSION kept at 3 after the seat fix | Raised to 4 in engine/p1-core 3154983; an index built with v3 is refused on open | existing version check in `verify_index` |
