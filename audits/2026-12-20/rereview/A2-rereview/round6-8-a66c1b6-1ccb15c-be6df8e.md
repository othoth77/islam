# A2r round 6 (final): re-review of a66c1b6 (leak check on letter runs)

- **Reviewed:** `7f5ec81..a66c1b6496184644f02ac4d8840af42cf8f81896`, pushed to origin/v1-trust-audit.
- **Files changed:** `scripts/check_sources.py` (`letter_run` and `check_leaks`), the tests, `CHANGELOG.md` and QUALITY_POLICY §4.
- **Reviewer:** A2r, who did not write the code.
- **Environment:** `<clone>` plus throwaway clones, which were deleted afterwards. I made only GET calls to GitHub and used the Python 3.14.4 standard library only.

## Correction to my round-5 report

In round 5 I wrote that `&nbsp;` and U+00A0 were "joined back correctly". That is true only for a no-break space *inside* a word, which is the only case I tested. I did not test a no-break space *between* words.

I have now checked 7f5ec81's own `arabic_words`:
- A 16-word sentence with ASCII spaces gives 16 tokens and 5 shingles.
- The same sentence with U+00A0, or `&nbsp;`, between the words gives **1 token and 0 shingles**.

So in 7f5ec81 the whole volume, written with no-break spaces (which render exactly like normal spaces), passed the leak check. That was a **MEDIUM** bypass, and my round-5 verdict of "nothing medium or above remains" was wrong for 7f5ec81. The author found it, and a66c1b6 fixes it: R6-nbspbetween below is CAUGHT.

## The change

`letter_run(text)` works in four steps:
1. Decode HTML entities twice.
2. Apply NFKC.
3. Delete every character that is not a kept Arabic letter, including all separators.
4. Fold letter variants.

The leak check then works like this:
- **Tree side:** every file's letter run is indexed at every position as a hash of each 48-letter window.
- **Exemption:** windows that also occur in any Hafs work file are dropped.
- **Quarantined side:** each of the 166 quarantined bodies is probed every 16 letters.
- **Limits:** at most 40 matched probes per file and 150 across the tree.

## Baseline and false positives

- **Tests and checker:** unittest runs 81 tests, all OK. check_sources reports **0 errors**.
- **Cost:** check_sources now takes 15.7 s and peaks at 117 MB, down from about 28 s.
- **False positives on the real tree:** none. With the limits set to 0, the only matches are 2 probes in `audits/2026-12-19/sections-audit.md`, against limits of 40 per file and 150 in total.

## Re-run of the 48 round-1 scenarios

Results are in `r6-rerun-results.txt`. They are the same as in rounds 2–5: **43 caught**. Examples:
- F2e: `n00.md: 293 letter passages from quarantined works (limit 40)`.
- F2f: `aqeedah/ashari.md: 102 letter passages`.

The other 5:
- F1-baseline is the control, with nothing changed.
- F2m is a symlink to a host file, which is harmless.
- F2n is base64, a documented gap.
- F1g and F1g2 fail closed only because build_register raises a KeyError.

## All evade.py and evade6.py modes

`r6-evasion-results.txt` covers `scen-r6.json` (21 scenarios) and `scen-r3.json` (29 scenarios). Every scenario uses lumat-itiqad vol-01, split under the letter budget unless noted.

| Group | Scenarios | Round 5 (7f5ec81) | Round 6 (a66c1b6) |
|---|---|---|---|
| Separators (N8) | hair space, NBSP, U+001F, U+000B, U+0085, also across editorial pages | CAUGHT | CAUGHT |
| **Visible ASCII space inside words** | R4-spaceafter | NOT CAUGHT (documented) | **CAUGHT** (311 passages) |
| **Entity separator** | R5-entspaceafter (`&#32;`) | NOT CAUGHT | **CAUGHT** |
| **Inline HTML (N10)** | R5-commentmid, R5-commentmid-editorial, R5-tagmid | NOT CAUGHT | **CAUGHT** |
| **NBSP between words** | R6-nbspbetween, R6-nbspbetween-editorial | (not tested; a bypass, see the correction above) | **CAUGHT** |
| Invisible and format characters | ZWNJ, ZWJ, RLM, tag characters, VS17, U+1D173, U+13430, Hangul filler | CAUGHT | CAUGHT |
| Other characters and entities | Latin, Cyrillic, `·`, kashida, heh goal, decimal/hex/double entities, presentation forms (F2g) | CAUGHT | CAUGHT |
| Controls | untransformed split, editorial split | CAUGHT | CAUGHT |
| Look-alike letters (N9) | U+0620, U+0755 | NOT CAUGHT (documented) | NOT CAUGHT (documented) |
| Paraphrase | nth11, filler11, reverse | NOT CAUGHT (documented) | NOT CAUGHT (documented) |
| Excerpts | R2-under-limits (114 separate 12-word passages) | NOT CAUGHT (documented) | NOT CAUGHT (documented) |
| **Excerpts** | **R2-over-total (152 separate 12-word passages, about 1,824 words)** | CAUGHT | **NOT CAUGHT** (see N12) |

**Result: N8 and N10 are FIXED, and so are the visible-space and NBSP-between-words cases.** Every separator-based bypass is now caught.

## Attempts to break the letter-window approach

| # | Attack | Result |
|---|---|---|
| R6-noise0621-40 | ARABIC LETTER HAMZA inserted after every 40th letter (about one per 8 words, visible) | NOT CAUGHT |
| R6-noise0621-60 | the same, after every 60th letter | CAUGHT (55 and 66 passages per file) |
| R6-noise0674-40 | U+0674 HIGH HAMZA, a kept letter drawn as a small glyph above the line, after every 40th letter | NOT CAUGHT |
| **R6-noisecomment-40** | **`<!--ء-->`, an Arabic letter inside an HTML comment, after every 40th letter. GitHub renders nothing for it** | **NOT CAUGHT** |
| R6-drop-40 | every 40th letter deleted (a visible typo about every 8 words) | NOT CAUGHT |
| R6-drop-70 | every 70th letter deleted | CAUGHT (100 and 123 passages per file) |
| R6-revletters | the letters of each word reversed (unreadable) | NOT CAUGHT |

### Stride and grid alignment

Measured in `r6-aligned-drop.txt` with check_sources' own `letter_run` against vol-01's 898 probes:

| Transform | Letters kept | Probes matched (of 898) |
|---|---|---|
| verbatim | 100 % | 898 |
| drop every 40th letter | 97.5 % | 0 |
| drop every 64th letter, unaligned | 98.4 % | 233 (caught) |
| drop 2 letters per 64, aligned to the probe grid | 96.9 % | 22 (under both limits) |

Knowing the probe grid lets an attacker drop letters about half as densely (2 per 64 instead of 1 per 47). Either way the text carries a visible typo roughly every 8–12 words. The stride is a minor factor; the 48-letter window sets the basic limit.

### Hafs exemption

`r6-window-analysis.txt` shows that only **0.5 %** of all 4,214,750 quarantined probes are exempt because they occur in the Hafs text. tafsir-ibn-kathir, the work that quotes the Qur'an most, has 1.8 % exempt; lumat-itiqad has 0.3 %. An exempt window has to be Qur'an text letter for letter, so the exemption cannot hide a realistic non-Qur'an leak. **Not abusable.**

## New findings

### N11 (LOW): an Arabic letter inside an HTML comment breaks the 48-letter windows, and the rendered page shows nothing

This is the counterpart of N10 for the new approach:
- `letter_run` keeps the letters inside `<!-- … -->` and inside tag attributes, but GitHub does not render them.
- One such comment every ≤47 letters gives zero matches.
- The rendered page reads cleanly, but the comment is obvious in the source and the diff, and the letter budget still forces the text to be split across files.
- **Reproduce:** `evade6.py noisecomment 40 | evade.py none --split audits/2026-12-21/n --budget 4800`, commit, then run check_sources (rc=0).
- **Fix (one line):** in `letter_run`, delete `<!--.*?-->` and `<[^<>]*>` before NFKC, and add a test.

### N12 (LOW, a documentation fix): short excerpts are now a larger residual than QUALITY_POLICY suggests

- A passage shorter than 48 letters, about 9 words, can never match. A passage of 63 letters or more always contains a probe window.
- Separate 12-word passages match only about half the time. R2-over-total, with 152 passages and about 1,824 words, is no longer caught; under the word scheme it was.
- In general, dropping one letter or word about every 47 letters (R6-drop-40) or adding one (R6-noise*-40) defeats the check. This is the documented "words changed or inserted" paraphrase class, and it leaves visible typos.
- QUALITY_POLICY §4 now says "excerpted in short passages below the limits" with no size.
- **Fix:** state the figures in §4: passages of under about 9 words (47 letters) are never matched, and a word or letter changed every 9 words or so defeats the check.

### Informational

- **U+0674 noise.** U+0674 is kept as a letter but does not occur in Arabic prose. Deleting letters that never appear in any of the 166 reference texts would stop such rare kept letters being used as noise. It does not help against U+0621 noise.
- **Hashing.** Python's `hash()` of 48-letter strings is consistent within one process. Collisions are negligible, at about 10¹² pairs against 2⁶⁴.
- **Reversed letters** are unreadable and do not count as a leak.

## Summary

| Item | Verdict |
|---|---|
| N8 (separators) | **FIXED**, now independent of what the separator is |
| N10 (inline HTML containing a space) | **FIXED** |
| NBSP between words (missed in my round 5; MEDIUM in 7f5ec81) | **FIXED** |
| N2b, N1, N3, N4, N6, N7 | FIXED |
| N5, N9 and paraphrase | documented, accepted |
| F1, F3–F7 | FIXED |
| F2 | FIXED, apart from the documented residuals and N11 |

**New findings:** N11 LOW and N12 LOW (documentation). **No medium or higher finding remains at a66c1b6.**

## Overall verdict: **APPROVE**

Recommended, not blocking:
- strip HTML comments and tags in `letter_run` (N11);
- give the excerpt and paraphrase figures in QUALITY_POLICY §4 (N12).

Informational items still open from earlier rounds:
- the workflow file for `validate` is not pinned;
- a local `gh` and `GH_CONFIG_DIR` are trusted;
- F1g is caught only through a crash.

**Release status:** the release stays **BLOCKED** on G8 until GitHub Actions really runs and passes on othoth77/islam. These owner actions are still needed:
- enforce code-owner review on GitHub;
- add a tag ruleset;
- resolve the Actions billing lock.

## Files (round 6)

- `evade6.py`: modes noise0621, noise0674, noisecomment, drop, revletters and nbspbetween.
- `scen-r6.json`: 21 scenarios.
- Results:
  - `r6-evasion-results.txt`
  - `r6-rerun-results.txt`
  - `r6-window-analysis.txt`: false positives, Hafs exemption share and stride limits.
  - `r6-aligned-drop.txt`

---

## Round 7 (1ccb15c): confirmation of the N11/N12 fixes

The change adds `HIDDEN_MARKUP = <!--.*?(?:-->|\Z)|</?[A-Za-z][^<>\n]*>` (re.S). `letter_run` strips it after `unescape` and before NFKC. QUALITY_POLICY §4 now gives the N12 figures.

**Baseline.**
- unittest: 82 tests, OK.
- check_sources on the real tree: 0 errors.
- On the quarantined side, HIDDEN_MARKUP removes 805 of 67,442,650 letters, in 34 files. They are all `<!-- PARATEXT (…) -->` editorial notes, so the probes are not affected.

**Quick pass over earlier modes** (`scen-r7.json`, results in `r7-results.txt`):
- R6-noisecomment-40 is now **CAUGHT**, so N11 is FIXED as reported.
- All the R4, R5 and R6 cases have the same result as in round 6.
- `<` before every word (`<كتاب` is not a tag) is CAUGHT with 311 passages, so the ASCII-name rule works.

### N13 (MEDIUM): stripping markup lets a whole verbatim volume through when it is wrapped in markup

`wrapsplit.py` takes vol-01 split under the letter budget (`evade.py none --split`, which a66c1b6 caught) and wraps it in markup:

| Scenario | What the file contains | Rendered on GitHub | Result |
|---|---|---|---|
| R7-wrap-comment | each file is one `<!-- … -->` holding the verbatim text | hidden | **NOT CAUGHT** |
| R7-wrap-unclosed | `<!--` at the top, never closed | hidden | **NOT CAUGHT** |
| R7-wrap-tagline | each line in `<span title="…">` | hidden (attribute) | **NOT CAUGHT** |
| R7-wrap-enttag | each line written as `&lt;b …&gt;` | **visible**, shown as the text `<b …>` | **NOT CAUGHT** |

The quarantine is about what the repository *distributes*, and raw files, clones, archives and releases carry the text in full. So hiding it on the rendered page does not stop the leak. This is a regression from a66c1b6: every passage that was caught in a66c1b6 passes again once a `<!--` is added before it and a `-->` after it, in plain sight.

The enttag case is worse. Because `unescape` runs *before* the strip, `&lt;b …&gt;` turns into a tag and is deleted, even though GitHub shows the Arabic text in full. The letter budget, which `arabic_letters` counts without stripping, still forces the text to be split across files, as it did before.

The severity is MEDIUM rather than higher because the wrapping is obvious in any diff, as the N11 comments were. Even so, a whole volume gets past the automated check, which is what the check exists to stop.

**Suggested fix (small).**
1. Index the tree with *both* letter runs, the raw one (a66c1b6) and the stripped one, and count a probe as matched if it appears in either. The stripped run catches noise placed inside comments (N11); the raw run catches text wrapped in markup (N13). This roughly doubles the indexing cost of a check that takes 15 s.
2. Strip markup *before* `unescape`, so entity-encoded `&lt;…&gt;` stays as visible text.
3. Add tests for the comment-wrapped and entity-wrapped cases.

### Verdict for round 7

N11 and N12 are FIXED. N13 is a new MEDIUM regression introduced by the fix. My overall verdict drops from APPROVE to **APPROVE WITH CONDITIONS**: close N13 using the dual-run suggestion above, or an equivalent.

**New files:** `wrapsplit.py`, `scen-r7.json` and `r7-results.txt`.

---

## Round 8 (be6df8e): confirmation of the N13 fix

`windows()` now indexes every tree file twice: once as written, with `letter_run(text)`, and once with markup stripped, with `letter_run(text, strip_markup=True)`. In the stripped pass, markup is removed *before* `unescape`. A probe counts if either index matches, and the quarantined side is unchanged.

**Baseline.**
- unittest: 83 tests, OK.
- check_sources on the real tree: 0 errors.

**Re-runs** (`scen-r8.json`, results in `r8-results.txt`):

| Scenario | Result |
|---|---|
| R7-wrap-comment, -unclosed, -tagline (span title), -enttag (`&lt;b …&gt;`) | all **CAUGHT**, 311 passages per file; **N13 FIXED** |
| R6-noisecomment-40 | CAUGHT |
| R8-noisecomment-everyword (`<!--ء-->` every 4 letters) | CAUGHT, 241 passages |
| R7-lt-arabic, plus all the R4/R5/R6 separator, entity and inline-HTML cases | CAUGHT, as before |
| look-alike letters, visible noise or drops every 40 letters, reversed letters | NOT CAUGHT, as before (the documented paraphrase and look-alike classes) |

### Can the dual index be broken on both runs at once? Yes, but only with visible noise (informational)

`evade8.py dual N` breaks each run with a different device:
- **Raw run:** every N words, a `<!--ء-->` is added. Its hamza appears only in the raw run.
- **Stripped run:** every N words, offset by N/2 from the comments, one word is written as the code span `` `<i WORD>` ``. The regex treats it as a tag, so the stripped run loses that word, while the raw run keeps it.

Measured on vol-01: the raw run matches 2 of 898 probes, the stripped run 0 and the union 2. With the volume split under the letter budget, R8-dual-8 and R8-dual-6 are **NOT CAUGHT**.

This is not a new class. On GitHub, every 6–8 words shows a visible code-font fragment such as `<i بكل>`, and the raw file is cluttered with comments. That is no harder to see than the visible hamza every 40 letters (R6-noise0621-40), which already passes and is documented under paraphrase ("words inserted"). The dual index therefore adds nothing new that gets past it. An attacker who wants to evade only has to add one visible change about every 9 words, as QUALITY_POLICY §4 now says.

The code-span part works only because HIDDEN_MARKUP does not know Markdown code spans. Ignoring markup inside backticks would close that variant. That is optional, because plain visible noise has the same effect.

One side note. The Hafs exemption now also takes windows from both runs of the Hafs files. Those files are hash-locked, so this is harmless.

### Verdict for round 8

N13 is FIXED and no new finding of medium or higher severity was found. The overall verdict returns to **APPROVE**. The release is still blocked on G8 and the owner actions listed in round 6.

**New files:** `evade8.py`, `scen-r8.json` and `r8-results.txt`.
