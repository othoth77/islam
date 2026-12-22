# Review A7b: othoth77/islam PR #5 (`engine/p2-p3-quality-stats` @ f70cec5, on `engine/p1-core` 42b00c5)

Reviewer role: licensing, correctness, test validity. Review only: nothing was edited, committed, pushed
or posted. Experiments ran on copies under
`<scratch>/a7b/`.

## Verdict: APPROVE WITH NITS

I found no blocker or major issue. Every golden count and every statistic was re-derived by my own code,
which does not import `engine` or `tests` and parses the XML with `xml.dom.minidom`, a different parser
from both the engine and the test. All values match. Mutation testing shows that the quality and
statistics tests catch real regressions in the engine. The findings below are documentation accuracy,
over-claims of test coverage, and the precision of the definitions.

## Required commands (run in the checkout at f70cec5, Python 3.14.4)

| Command | Result |
|---|---|
| `python3 -m engine.build_index` | built, 114/6236, tokens 81812, words 77433, marks 4379, content_sha256 96a12b3c… |
| `python3 -m unittest discover -s tests` | `Ran 118 tests in 63.1s OK` |
| `python3 -m engine.build_index --check` | `0 difference(s)` |
| `scripts/check_sources.py` | 35 entries, 132 files, 0 error(s) |
| `scripts/validate_markdown.py` | 175 files, 0 error(s) |
| `scripts/check_duplicates.py` | 128 content files, 0 duplicate(s) |
| `python3 scripts/build_register.py && git status --porcelain` | empty |

File sizes: the largest new file is `engine/golden/search-golden.json`, 66,695 B, under 128 KiB.
`engine/README.md` (2,988 B) and the root `README.md` (5,189 B) are unchanged and under 8 KiB.
All new `.py` files carry `SPDX-License-Identifier: MIT` and use only the standard library.

## Verified findings

### Q1. Is the golden cross-check independent? Yes, and the values are correct (verified)

- `tests/test_engine_quality.py` `independent_refs()` uses no engine normaliser, token table or FTS. It
  parses the XML with a regex plus `html.unescape`, splits on spaces, and matches explicit per-word
  regexes built from the pattern, the shorthands and a code-point list.
- The only engine import used in the cross-check is `query_words`, and only to count words in
  `test_golden_file_is_well_formed`. This is documented in the docstring and in QUALITY.md:32.
- The test compares both the independent result and the engine with the stored JSON, so the JSON is not
  merely engine output.
- Third derivation (mine): `<scratch>/a7b/mycount.py`.
  - Method: minidom parse, my own normaliser that keeps only Unicode category `Lo` after hamza handling
    (no patterns, no code-point list), then whole-word, consecutive-phrase, prefix and NFD exact
    matching.
  - Result: `mismatches: 0 of 56`. Every count **and every ref list** is equal, including:
    - يعقلون 22, تعقلون 24, ماء 34, ما 918, إن 1351, ان 1352, الآخرة 69, شيئا 76, الله 1567;
    - phrase لقوم يعقلون 8;
    - exact G04 22, G21 24, G25 14, G26 15, G11 0;
    - mixed ماء السموت 4.
- Pattern ↔ query correspondence: `<scratch>/a7b/patcheck.py` removes the shorthands from every
  pattern (A→ا, Y→ي, W→و, Z→ء, H→∅) and compares the result with my normalised query. Result: all 56
  are consistent.

### Q2. Do the tests fail when the engine is broken? Yes (verified by mutation)

The mutants were applied to copies, with a hard check that each patch applied exactly once
(`<scratch>/a7b/mut.py`, `mutate.sh`). Result of `python3 -m unittest tests.test_engine_quality` (or
`tests.test_engine_stats`) for each:

| Mutant | Result |
|---|---|
| loose level keeps standalone ء | FAILED (11): G08, G10, G12b, affix الله/اله |
| strict level keeps the hamza seat | FAILED (1) |
| ى not mapped to ي | FAILED (9): G14, affix labels |
| ٱ not mapped to ا | FAILED (21) |
| tatweel not stripped | FAILED (15): G19, G23, G24 … |
| dagger alef not stripped | FAILED (setUpClass errors) |
| `level_of` always loose (hamza handling dropped) | FAILED (10) |
| phrase compiled as AND of words | FAILED (2) |
| exact form without mark reordering | FAILED (3) |
| exact whole-letter end check removed | **OK in quality tests**; caught by P1 `test_engine.test_exact_matches_whole_letters_only` (see nit N3) |
| exact start check removed | OK in the full suite. The mutant is **equivalent**: a needle that starts with a letter can never begin at a mark. Not a gap. |
| affix: add suffix ا | FAILED (6) |
| affix: drop the لل→الل reading | FAILED (3) |
| stats: letter class + U+0670 | FAILED (114) |
| stats: marks counted as words | FAILED (88) |
| stats: frequency tie-break removed | OK. Not detectable: ties in the top 100 happen to be ordered the same. Harmless. |

### Q3. Statistics are correct, deterministic and tied to content_sha256 (verified)

My own counting (`<scratch>/a7b/mystats.py`, `myfreq.py`: minidom, category-based) gives:

- 114 surahs, 6,236 ayat, 77,433 words, 4,379 marks, 325,386 letters;
- Meccan 86 / 4,613 / 47,440 words / 196,964 letters / 2,356 marks;
- Medinan 28 / 1,623 / 29,993 / 128,422 / 2,023;
- al-Fatiha 29 words and 139 letters;
- distinct forms 14,584 loose / 14,695 strict; hapax 8,516 / 8,614;
- top forms: من 2763/2023, الله 2155/1567 (strict 2153/1566), ان 1605/1352 (strict ءن 1604/1351),
  في 1185/1005, ما 1048/918 (strict 1013/890).

All equal STATISTICS.md and `python3 -m engine.stats`. In addition:

- Every category-`Lo` code point in the text lies inside the module's class: `Lo chars not in def: {}`.
- Two runs of `python3 -m engine.stats` are byte-identical (`cmp` silent).
- `index.content_sha256` = `96a12b3c…084c` = `engine/index-lock.json`.
- `content_digest` covers the `token` table, so the frequency figures are tied to the normalisation.

### Q4. The affix mode is separate (verified)

- `search.MODES` is unchanged, and this is tested.
- `grep affix|heuristic` over `search.py`, `build_index.py`, `stats.py` and `__init__.py` finds no hits,
  so nothing leaks into exact search or statistics.
- The JSON has `"heuristic": true`, `heuristic_notice` and `exact_word_total_ayat` under its own key.
- The CLI prints `HEURISTIC 858 ayat (affix: رب); exact word mode: 124 ayat`.
- The docs (affix.py docstring, QUALITY.md, MORPHOLOGY.md) say "heuristic", and say the labels are
  AI-made and not a linguistic review.
- The QUALITY.md:116–118 figures re-run identically: 34 distinct single-word queries; ان 1352→2347 and
  إن 1351→2209 (43 forms each); ما 918→1742; على 607→1193; يعقلون 22→22; شيئا 76→76.

### Q5. Licensing (verified)

- `git ls-files` contains no QAC, corpus, QRCD or AyaTEC files. The only hits are the word
  "morphology" in `engine/MORPHOLOGY.md`.
- The diff adds no GPL code: affix.py is its own implementation and no stemmer is imported.

## Findings

### F1 (minor) STATISTICS.md:3–5 over-claims test coverage

**Claim:** "every figure below is recomputed by tests/test_engine_stats.py … by an independent route".

**Not checked by any test:**
- distinct forms (14,584 / 14,695) and hapax counts (8,516 / 8,614): the table itself says "—" or
  "sum = 77,433", which is only a consistency check;
- the top-form counts من 2,763, ان 1,605, في 1,185, ما 1,048, ءن 1,604, strict ما 1,013 (890);
- the per-class Words, Letters and Marks values in the revelation table;
- al-Baqara 6,117 / 25,841 and al-Fatiha 139 letters.

**Evidence:**
`grep -n "14584\|14695\|8516\|8614\|2763\|1605\|1185\|1048\|1013\|1604\|47440\|196964\|25841\|6117" tests/test_engine_stats.py`
returns nothing.

**Failure scenario:** a later engine change shifts these numbers. The tests stay green and
STATISTICS.md silently goes stale.

The numbers are correct today: I verified them independently (Q3). Fix: pin them in the test (or
generate the doc table from `stats.compute`), or narrow the sentence.

### F2 (minor) The letter definition is precise by code point, but "Hamza ء counts" is only partly true

- **Where:** STATISTICS.md:21, stats.py:15–19 and `LETTER_RE` (stats.py:47).
- **Encoding:** Tanzil writes 773 hamzas as a combining sign U+0654/U+0655, and 772 of them follow a
  tatweel (e.g. شَيْـًٔا, ٱلْـَٔاخِرَةِ). These are **not counted**.
- **Comparison:** precomposed ء أ إ ؤ ئ (2,782 + 8,900 + 5,088 + 706 + 921) are counted, one code point
  each.
- **Evidence:** `mystats.py` prints `hamza combining signs total 773 after tatweel (within 2) 772`.
- **Effect:** the same phonological hamza counts or not depending on Tanzil's encoding. The count is
  deterministic and consistent with the stated code-point rule, but a reader of "Hamza ء counts" will
  assume all hamzas are included.
- **Fix:** add "hamza signs U+0654/U+0655 (773, almost all on tatweel) are not counted" to the
  exclusion list in both places.
- **Related nit:** "i.e. Unicode category Lo named ARABIC LETTER" is equivalent to the range only over
  the code points that occur in the text (U+063B–U+063F are also Lo ARABIC LETTER). The test checks
  exactly that scope, so the wording should say so.

### F3 (minor) The affix under-matching figures are lower bounds, but QUALITY.md presents them as measurements

- **Where:** QUALITY.md:101–114.
- `affix-labels.json` correctly defines missed_forms as "examples found by inspection, not exhaustive".
  QUALITY.md drops that caveat ("14 missed forms", column "Ayat only via missed forms").
- **Unlisted misses found:**
  - ينار = يَـٰنَارُ (21:69), core نار, vocative;
  - يقومنا = يَـٰقَوْمَنَآ (46:30, 46:31), core قوم.

  The نار row says the only miss is نَارًا.
- **Evidence:** a query of token forms containing each core that are neither matched nor listed as
  missed.
- **The test:** it pins matched forms == labelled forms (good: every match is classified). Missed forms
  are only checked to exist in the text.
- **Fix:** label the column "at least"/"examples", or make missed_forms exhaustive for the 8 cores.
- **Nit:** الربك (37:149 أَلِرَبِّكَ) is labelled a true form through a wrong reading (article ال + ربك
  instead of interrogative أ + ل + ربك). The core is right, but the decomposition reported in
  `matched_forms` is wrong. Worth one sentence in the note.

### F4 (minor) The new docs and modules are orphaned; the engine docs still describe P1 only

- **engine/README.md:6** still says "What it does (v0.1.0, phase P1)".
- **engine/README.md:23** says "no roots or lemmas (see ARCHITECTURE.md#not-in-p1)".
- The README document table does not list QUALITY.md, STATISTICS.md or MORPHOLOGY.md. Nothing outside
  those three files links to them (`grep -rln "QUALITY.md|STATISTICS.md|MORPHOLOGY.md|affix.py|stats.py"`
  finds only the three files themselves).
- TESTING.md does not list `tests/test_engine_quality.py` or `tests/test_engine_stats.py`.
- CHANGELOG.md has no P2/P3 entry.
- `__version__` is still `0.1.0`.
- **Failure scenario:** a reader of the engine README finds no mention of `engine.stats` or of the
  heuristic affix mode and its caveats.

### F5 (minor) MORPHOLOGY.md contradicts itself on "nothing derived from QAC"

- **Where:** MORPHOLOGY.md:10 says "nothing derived from it is in this repository".
- **Contradiction:** MORPHOLOGY.md:20–23 quotes QAC-derived figures (77,429 QAC words; 6,232/6,236
  equal ayat; the exceptions 2:181, 8:6, 13:37, 37:130).
- They are honestly marked "from the 2026-12-20 study, not re-measured here". They are summary facts,
  not QAC data, and not a licensing problem in my reading.
- **Fix:** rephrase to "no QAC data or morphology is included; only these summary figures from the
  study are quoted", so the owner rule "no QAC data used" cannot be read as violated.
- **Nit:** "The only complete, word-aligned morphological dataset for the Quran" (line 9) is an
  unsourced absolute claim. Suggest "the best-known".
- The licence description of the QAC header (GPL plus "changing it is not allowed") matches my
  knowledge of that header. No licence over-claim for the engine.

## Nits

- **N1.** Nothing in the test asserts that each golden pattern corresponds to its query; only the word
  count is checked. All 56 are consistent today (patcheck.py). Two possible fixes:
  - assert that removing the shorthands from the pattern equals an independent normalisation of the
    query;
  - generate the patterns mechanically. Note that the shorthands are applied selectively, for example
    `H` only where a ء actually occurs (G47 `HAلله`, G49 `مAH`).
- **N2.** Rows in `affix_search()["results"]` carry no per-row `heuristic` flag. A consumer that
  extracts rows loses the label; only the envelope has it.
- **N3.** The golden set has no exact-mode entry that exercises the whole-letter boundary (e.g. exact
  `عَلِم` without the final vowel). The `ends_ok = True` mutant passes `test_engine_quality` and is
  caught only by the P1 test.
- **N4.** QUALITY.md:76 "890 ayat for strict ما": a query ما is never matched strict by the engine.
  This is the strict-form frequency from stats; say so.

## Suspicions (not verified)

- The provenance line says the golden values "were computed by independent_refs()". I cannot prove the
  order of work. It does not matter for correctness: three implementations agree (independent_refs,
  the engine, and my minidom/category-based script).
- The QAC header wording and the "Tanzil Uthmani 1.0.2" base were not checked against the QAC file:
  the rule is no QAC data, and I did not fetch it.

## Response (A4, 2026-12-20)

| Finding | Response |
|---|---|
| F1 | Fixed. `test_figures_quoted_in_statistics_md` recomputes every figure on STATISTICS.md with a second, category-based normaliser written in the test and pins it: distinct and hapax counts at both levels, the full frequency table at both levels (every form's occurrences and ayat), the top forms, Meccan/Medinan words, letters and marks, al-Fatiha and al-Baqara. The page now says so. The independent normaliser found one divergence from engine.normalize v3: in ٱمْرِئٍۭ (52:21) NFD puts U+06ED before the hamza sign and the strict seat rule keeps the yeh (امريء instead of امرء), so a strict query امرئ finds 5 ayat and misses 52:21. Recorded in the test (`KNOWN_DIVERGENCE`, asserted so a fix is noticed), in STATISTICS.md and QUALITY.md, and reported to the engine owner. |
| F2 | Documented, not counted: hamza written as a combining sign U+0654/U+0655 (773, 772 on tatweel) is not a letter under the code-point rule; counting it would give 326,159. Stated in stats.py, its JSON definitions and STATISTICS.md, with "over the code points that occur in the text" for the Unicode-property wording. Pinned by `test_hamza_signs_are_not_letters`. |
| F3 | Fixed. QUALITY.md says missed forms are examples and the missed figures are lower bounds ("at least"); ينار (21:69) and يقومنا (46:30–31) added to the labels (16 missed forms; قوم 38, نار 16 ayat only via missed forms); the الربك reading is explained in QUALITY.md and in the label note. |
| F4 | Fixed: rows added to engine/README.md (scope line, commands, document table), engine/TESTING.md (quality/stats section), engine/CHANGELOG.md ("Unreleased — P2, P3"), engine/ARCHITECTURE.md (Modules rows, Statistics row). `__version__` left at 0.1.0 (release is the coordinator's decision). |
| F5 | Fixed: "no QAC data or files are in this repository; the summary figures below were measured in the 2026-12-20 study and are quoted, not re-measured"; "only" → "best-known". |
| N1 | Fixed: `test_patterns_correspond_to_their_queries` (shorthands replaced by base letters == independent normalisation of each query word). |
| N2 | Fixed: every affix result row carries `"heuristic": true` (tested). |
| N3 | Fixed: golden G54, exact عَلِم = 0 (a plain substring would give 33). |
| N4 | Fixed: 890 labelled as the strict-level form frequency from STATISTICS.md. |

Note (coordinator, after rebase onto engine/p1-core a177eed): the engine bug the independent normaliser found (52:21, seat rule) was fixed in P1; the test's known-divergence entry was removed and the strict figures above became 14,694 distinct forms and 8,613 forms occurring once, recomputed by the test's independent normaliser.
