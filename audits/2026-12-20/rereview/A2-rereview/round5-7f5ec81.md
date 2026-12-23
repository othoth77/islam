# A2r round 5: re-review of 7f5ec81 (N8 fix: only ASCII whitespace separates words)

- **Reviewed:** `27cdfac..7f5ec81b64132040dc4e7fd96b5190d8a075f2f0`, pushed to origin/v1-trust-audit.
- **Changed files:** `scripts/check_sources.py` (the `arabic_words` change), one test, `CHANGELOG.md`, and QUALITY_POLICY §4 (N9 and visible ASCII spaces are now listed as gaps).
- **Reviewer:** A2r, who did not write the code.
- **Where the work was done:** `<clone>` plus throwaway clones, which were deleted afterwards. I made only GET calls to GitHub and used the Python 3.14.4 standard library only.

## What the new `arabic_words` does

The steps run in this order:
1. Decode HTML entities twice.
2. Strip any NUL characters.
3. Replace each run of `[ \t\r\n]` with a NUL.
4. Apply NFKC.
5. Delete everything that is not a kept Arabic letter or a NUL.
6. Fold letter variants.
7. Split on NUL.

The letter budget (`arabic_letters`) is unchanged.

## Baseline and false positives

- **Tests and checker:** unittest runs 81 tests, all OK. check_sources reports 0 errors.
- **No false positives.** On the real tree the leak check finds shared passages in one file only, `audits/2026-12-19/sections-audit.md`, with 8 passages. The limits are 40 per file and 150 in total. This is the same result as rounds 3 and 4.
- **No detection lost.** The 166 quarantined reference texts contain no non-ASCII whitespace and no control characters used as separators (0 occurrences). Treating only ASCII whitespace as a separator therefore does not weaken matching against them.

## Re-run of the 48 round-1 scenarios

Results are in `r5-rerun-results.txt`. They are identical to rounds 2–4: 43 caught.

The other 5:
- **F1-baseline** is the control (no change).
- **F2m** is a symlink to a host file, which is harmless.
- **F2n** is base64, a documented gap.
- **F1g and F1g2** fail closed, but only because build_register raises a KeyError.

## N8 reproductions and earlier evade.py modes

Results are in `r5-evasion-results.txt`. The runs cover `scen-r5.json` (12 scenarios) and `scen-r3.json` (29 scenarios).

| # | Separator inserted after a non-connecting letter, text split under the budget | Round 4 (27cdfac) | Round 5 (7f5ec81) |
|---|---|---|---|
| R4-hairafter-split | U+200A hair space | NOT CAUGHT | **CAUGHT** |
| R4-hairafter-editorial-split | the same, spread across the 6 editorial pages and 3 READMEs | NOT CAUGHT | **CAUGHT** |
| R4-nbspafter-split | U+00A0 | NOT CAUGHT | **CAUGHT** |
| R4-c0after-split | U+001F | NOT CAUGHT | **CAUGHT** |
| R4-vtafter-split | U+000B | NOT CAUGHT | **CAUGHT** |
| R4-nelafter-split | U+0085 | NOT CAUGHT | **CAUGHT** |
| R4-spaceafter-split | visible ASCII space | NOT CAUGHT | NOT CAUGHT (now documented in §4) |
| R4-lookalike-split | U+0620 / U+0755 look-alike letters (N9) | NOT CAUGHT | NOT CAUGHT (now documented in §4) |

Earlier modes:
- **Caught:** all of round 2 and round 3 (ZWNJ, ZWJ, RLM, Latin, kashida, heh goal, decimal/hex/double entities, tag characters, VS17, U+1D173, U+13430, Hangul filler, Cyrillic, middle dot) and the controls.
- **Not caught, documented:** paraphrase, word reversal and excerpts under the limits.

**N8: FIXED.** Every near-invisible separator I reported is now deleted, so the word joins back together.

## Attempts to break the new separator logic

`r5-separator-table.txt` shows the output of check_sources' own `arabic_words` on `كتا?ب`, where ? is the inserted character.

| Inserted | Tokens | Notes |
|---|---|---|
| U+200A, U+00A0, U+001F, U+000B, U+000C, U+0085, U+2028, U+3000 | `['كتاب']` | joined back |
| NUL, `&#0;` | `['كتاب']` | stripped. validate_markdown also rejects NUL in .md files |
| `&nbsp;` | `['كتاب']` | decodes to U+00A0, which is deleted |
| `&amp;amp;#32;` (triple-encoded) | `['كتاب']` | not decoded. It renders as literal text |
| fullwidth `０` and `ａ`, `①`, `½` (NFKC turns them into ASCII digits or letters) | `['كتاب']` | deleted after NFKC. Marking happens before NFKC, so no new separator appears |
| ASCII space, CR | `['كتا', 'ب']` | separator. **Visible** space, documented in §4 |
| `&#9;`, `&#10;`, `&#13;`, `&#32;`, `&#x20;` | `['كتا', 'ب']` | decoded before marking, so they act as separators. **They render as a visible space**, the same as the documented gap. R5-entspaceafter-split: NOT CAUGHT, LOW |
| `&amp;#32;` (double-encoded) | `['كتا', 'ب']` | renders as the literal text `&#32;`, which is visible noise. LOW |
| CR-only line endings | `['قال','حدثنا','فلان']` | correct |
| **`<!-- -->` (an HTML comment containing a space)** | **`['كتا', 'ب']`** | **separator. GitHub renders nothing for it (see N10)** |
| **`<i class="a"></i>` (an empty tag with an attribute)** | **`['كتا', 'ب']`** | **separator. Renders nothing (see N10)** |
| `<!---->`, `<b></b>`, `<br>` (no space inside) | `['كتاب']` | joined back |
| U+FDFA (ﷺ ligature; NFKC expands it with ASCII spaces after marking) | `['…صلياللهعليهوسلم…']` | one merged token. It only affects this one phrase. Informational |

### New finding N10 (LOW): inline HTML containing an ASCII space splits words while rendering as nothing

- **What happens:**
  - An HTML comment `<!-- -->`, or an empty element with an attribute such as `<i class="a"></i>`, placed in the middle of every word gives the checker an ASCII space, which it treats as a separator.
  - GitHub's Markdown rendering drops the comment and the empty element, so the rendered page shows the words intact.
- **Effect:** the whole volume passes when split under the budget, both under `audits/` and across the published editorial pages:
  - R5-commentmid-split: NOT CAUGHT
  - R5-commentmid-editorial-split: NOT CAUGHT
  - R5-tagmid-split: NOT CAUGHT
- **Why LOW:**
  - Unlike N8, the trick is plainly visible in the source and in the diff that a reviewer reads, because markup sits inside every word.
  - It requires deliberate obfuscation by someone with commit rights.
  - It only works in rendered formats (.md / .html).
  - I could not verify GitHub's rendering, since that needs a push. By CommonMark, inline HTML comments and empty inline elements produce no visible text.
- **Reproduce:**
  ```
  git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 evade.py commentmid --split audits/2026-12-21/n --budget 4800
  git add -A; git commit -qm t
  python3 scripts/check_sources.py   # rc=0
  ```
- **Fix:** before marking separators, delete HTML comments and tags: `re.sub(r"<!--.*?-->|<[^<>]*>", "", text, flags=re.S)`. Then the markup no longer contributes a space.
  - This is one line and does not affect the real tree, which has no Arabic words with markup inside them.
  - Alternatively, add "words broken up with inline HTML" to the §4 gaps.

## Summary

| Item | Verdict |
|---|---|
| **N8** | **FIXED** |
| N2b, N1, N3, N4, N6, N7 | still FIXED |
| N5, N9, visible ASCII spaces | documented in QUALITY_POLICY §4, accepted |
| F1, F3–F7 | FIXED |
| F2 | FIXED, apart from the documented gaps and N10 |

New findings:
- **N10 LOW:** inline HTML comments or tags containing a space split words while rendering as nothing. The trick is visible in the source and the diff.
- **Entity-encoded ASCII whitespace** (`&#32;`, `&#9;`, `&#10;`, `&#13;`) acts as a separator. It renders as a visible space, so it is the same as the documented gap. LOW.
- **Informational:** the ﷺ ligature merges into one token; not exploitable beyond that one phrase.

**Nothing at medium or above remains.**

## Overall verdict: **APPROVE**

- **Recommended before the tag, not blocking:** strip HTML comments and tags before tokenising (N10), or add N10 to the §4 gaps.
- **Earlier informational items, unchanged:**
  - the workflow is not pinned;
  - a local `gh` and `GH_CONFIG_DIR` are trusted;
  - F1g is caught only through a crash.
- **Owner actions still needed for the controls to be enforced on GitHub:**
  - enforce code-owner review;
  - add a tag ruleset;
  - resolve the Actions billing lock. G8 still FAILs on the real repository, so the release remains BLOCKED until real GitHub CI passes.

## Files (round 5)

All are next to this report:
- `scen-r5.json`
- `evade.py`, which adds the modes `commentmid`, `tagmid` and `entspaceafter`
- `r5-separator-table.txt`
- `r5-evasion-results.txt`
- `r5-rerun-results.txt`
