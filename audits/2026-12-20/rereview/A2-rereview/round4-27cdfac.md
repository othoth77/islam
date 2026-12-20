# A2r round 4: re-review of 27cdfac (N2b fix: keep only Arabic letters when matching)

- **Reviewed:** `a972442..27cdfaca7da0a860c719dfb244c0ebb4f70596fb`, pushed to origin/v1-trust-audit. The commit changes `scripts/check_sources.py`, one test, `CHANGELOG.md` and `QUALITY_POLICY.md`.
- **Reviewer:** A2r, who did not write the code.
- **Where the work was done:** `<clone>`, plus throwaway clones under `/var/tmp`, which were deleted afterwards. On GitHub I made only GET calls. Python 3.14.4, standard library only.

## The change

`arabic_words(text)` now runs these steps in order:
1. Decode HTML entities, twice when `&` is present.
2. Apply NFKC.
3. Delete every character matching `[^ء-غف-يٱ-ۓۺ-ۿ\s]+`.
4. Apply `FOLD` (letter variants).
5. Call `.split()`.

The BMP-only Mn/Me/Cf class is gone. `arabic_letters` (the letter budget) still counts only the kept ranges, after decoding entities and applying NFKC.

## Baseline at 27cdfac, and false positives

- **Tests and checker:** unittest runs 80 tests, all OK. check_sources reports 0 errors.
- **False positives on the real tree:** none. Both the old a972442 tokeniser and the new one find shared passages in exactly one file, `audits/2026-12-19/sections-audit.md`, with **8** passages, against limits of 40 per file and 150 in the whole tree. Same result as before, so there is no new false positive and the margin is unchanged.

## Re-run of the 48 round-1 scenarios

Results are in `r4-rerun-results.txt` and are identical to rounds 2 and 3: 43 caught. The remaining 5 behave as follows:

| Scenario | Result | Note |
|---|---|---|
| F1-baseline | not caught | the control, nothing changed |
| F2m | not caught | symlink to a host file; harmless |
| F2n | not caught | base64; documented residual |
| F1g, F1g2 | caught | build_register fails with a KeyError; fails closed, but only by accident |

## N2b reproduction and the earlier evade.py modes

Results are in `r4-evasion-results.txt`: all 29 round-2 and round-3 scenarios, plus 8 new ones. All scenarios use lumat-itiqad vol-01, split under the letter budget unless noted.

| # | Transform | Round 3 (a972442) | Round 4 (27cdfac) |
|---|---|---|---|
| **R3-tag-split** (N2b reproduction) | U+E0020 inside words | NOT CAUGHT | **CAUGHT** |
| **R3-tag-editorial-split** | the same, spread across editorial pages | NOT CAUGHT | **CAUGHT** |
| R3-vs17 / musical / egyptian / hangul | U+E0100, U+1D173, U+13430, U+3164 | NOT CAUGHT | **CAUGHT** |
| R3-cyrillic / middot | Cyrillic `о`, `·` (visible) | NOT CAUGHT | **CAUGHT** |
| R2 zwnj / zwj / rlm / latin / kashida / hehgoal / entities (all variants) | | CAUGHT | CAUGHT |
| controls (none-split, editorial-split, over-total) | | CAUGHT | CAUGHT |
| R2 nth11 / filler11 / reverse / under-limits | paraphrase and excerpts | NOT CAUGHT | NOT CAUGHT (documented in QUALITY_POLICY §4) |
| R2 symlink-git / symlink-gitobj | | harmless | harmless |

**N2b: FIXED.** Every invisible or non-letter character I reported in rounds 2 and 3 is now deleted, in any Unicode plane.

## Attempts to break the new tokeniser

### 1. Whitespace-class characters inside words

`r4-whitespace-table.txt` was made with check_sources' own `arabic_words` on `كتا?ب`. Characters that `str.isspace()` treats as whitespace split the word into `['كتا', 'ب']`; characters it does not treat as whitespace are deleted, leaving `['كتاب']`.

| Character | isspace | Result |
|---|---|---|
| U+00A0, U+1680, U+2000–U+200A, U+2028, U+2029, U+202F, U+205F, U+3000 | True | **splits** |
| C0/C1 controls U+000B, U+000C, U+001C–U+001F, U+0085 | True | **splits** |
| U+180E, U+FEFF, U+200B, U+200C, U+2060, U+E0020, U+E0100, U+3164, U+115F | False | deleted, so the word is rejoined |

**The trick.** I inserted the separator right after the first *non-joining* letter in each word (ا أ إ آ د ذ ر ز و ؤ ة ى). These letters never connect to the letter that follows. A break placed after one of them therefore leaves the shape of every letter unchanged; only the spacing differs. Results (`scen-r4.json`):

| # | Separator after a non-joining letter | How it renders | Result |
|---|---|---|---|
| R4-spaceafter-split | ASCII space | a normal word-space gap inside the word: **visible** | NOT CAUGHT |
| R4-nbspafter-split | U+00A0 | the same: **visible** | NOT CAUGHT |
| R4-hairafter-split | U+200A HAIR SPACE | a gap of about 1/10 em at a point where the word already has a small gap: **near-invisible** | NOT CAUGHT |
| R4-hairafter-editorial-split | the same, across the 6 editorial pages and 3 READMEs | the same | NOT CAUGHT |
| R4-c0after-split | U+001F (unit separator) | zero width in most browsers; some show a hex box. Not verified on GitHub, because that needs a push | NOT CAUGHT |
| R4-vtafter-split / R4-nelafter-split | U+000B, U+0085 | same as above | NOT CAUGHT |

validate_markdown accepts all of these files. It rejects only invalid UTF-8, NUL and U+FFFD.

### 2. Look-alike Arabic letters outside the kept ranges

`r4-lookalike-table.txt` checks which letters NFKC maps back into the kept ranges:

| Block | Letters | NFKC maps them into kept letters | Deleted by the tokeniser |
|---|---|---|---|
| Arabic Supplement U+0750–077F | 48 | 0 | 48 |
| Arabic Extended-A U+08A0–08FF | 42 | 0 | 42 |
| Arabic Extended-B U+0870–089F | 30 | 0 | 30 |
| Arabic Extended-C U+10EC0–10EFF | 3 | 0 | 3 |
| U+0620, U+063B–U+0640 | 7 | 0 | 7 |
| Presentation Forms A and B | 731 | 696 | 35 |
| Arabic Mathematical Alphabetic Symbols U+1EE00–1EEFF | 141 | 137 | 4 |

- **Deleted look-alikes.** A letter replaced by an out-of-range look-alike is deleted, so the word loses that letter and no longer matches. Examples: ي→U+0620 KASHMIRI YEH, ب→U+0755 or U+08A0.
  - Run R4-lookalike-split replaced every ي and ب this way: **NOT CAUGHT**.
  - These letters are not counted by the letter budget either.
- **In-range variants that are not folded.** Variants such as ي→U+06CE or U+06D1, ه→U+06C0, ك→U+06AB, ن→U+06BA and ب→U+067B stay in the word as different letters. The word changes, so it does not match.
- **All of these glyphs look different from the original letter** (extra dots, a ring or a small v), so a reader would notice. This is letter-level substitution, the same class as the documented "words changed" residual.

## New findings

### N8 (MEDIUM for the near-invisible separators, LOW for visible spaces): a whitespace character after a non-joining letter splits words without changing their shape

- **What gets through:**
  - With hair space, or a C0/C1 control that `str.isspace()` accepts, the whole volume passes when split under the budget, including across the published editorial pages.
  - With an ordinary space or U+00A0 it also passes, but the gap is visible to a reviewer, so that variant is LOW.
- **Severity is the same class as N2/N2b:** deliberate obfuscation by someone who can commit.
- **Reproduce:**
  ```
  git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 evade.py hairafter --split audits/2026-12-21/n --budget 4800
  git add -A; git commit -qm t
  python3 scripts/check_sources.py   # rc=0
  ```
  Mode `c0after` reproduces the U+001F variant the same way.
- **Fix, either of:**
  - **(a) Small fix.** Do both:
    - reject C0/C1 control characters other than `\t\n\r` in every text file;
    - before NFKC, delete every whitespace character except U+0020, `\t`, `\n` and `\r`. NFKC would otherwise turn U+200A and U+00A0 into U+0020.

    This removes the near-invisible variants. The visible ASCII space remains, and is acceptable.
  - **(b) Robust fix.** Compare letter sequences, not words: shingles of about 60 consecutive Arabic letters with *all* whitespace removed, on both sides. Any inserted separator, visible or not, then stops mattering. Run time is similar, and the Hafs exemption and the limits carry over.

### N9 (LOW): look-alike letters outside the kept ranges are deleted rather than folded

Out-of-range look-alikes are deleted and in-range variants are not folded, so substituting one letter per 12 words defeats the shingles. Every such glyph is visibly different, so this belongs to the documented "words changed" residual.

**Optional fix:** fold letters by their Unicode name to the base letter (for example "ARABIC LETTER YEH WITH …" → ي), so that they don't change the word.

## Summary

| Item | Verdict |
|---|---|
| **N2b** | **FIXED** |
| N1, N3, N4, N6, N7 | still FIXED (re-run unchanged) |
| N5 | documented, accepted |
| F1, F3–F7 | FIXED |
| F2 | FIXED in substance. The remaining bypasses are N8 (separator insertion) and the documented paraphrase and excerpt residuals |

New findings:
- **N8 MEDIUM:** a hair space or C0/C1 control after a non-joining letter splits words with no visible change. With an ordinary space or NBSP the gap is visible, so that variant is LOW.
- **N9 LOW:** look-alike letters are deleted or left unfolded rather than folded.

No new false positives: the real tree still has 8 shared passages, against limits of 40 per file and 150 in total.

## Overall verdict: **APPROVE WITH CONDITIONS**

**Before any tag:** do one of the following for N8.
- (a) Reject C0/C1 controls and delete non-ASCII whitespace before NFKC. This is about two lines plus a test.
- (b) Switch to letter-sequence shingles.
- If the owner chooses neither, record "separators inserted inside words" as a known residual in QUALITY_POLICY §4 and have the owner accept it.

N9 and the informational items from earlier rounds can follow later:
- the workflow file for the `validate` job is not pinned;
- a local `gh` and `GH_CONFIG_DIR` are trusted;
- F1g is caught only through a crash.

**Owner actions, unchanged:**
- enforce code-owner review on GitHub;
- add a tag ruleset;
- resolve the Actions billing lock. G8 still FAILs on the real repository.

## Files (round 4)

| File | Contents |
|---|---|
| `scen-r4.json` | 8 new scenarios |
| `evade.py` | adds modes spaceafter, hairafter, nbspafter, c0after, vtafter, nelafter |
| `r4-whitespace-table.txt` | which separators split a word |
| `r4-lookalike-table.txt` | how NFKC treats look-alike letters |
| `r4-evasion-results.txt` | `scen-r4.json` plus `scen-r3.json` against 27cdfac |
| `r4-rerun-results.txt` | the 48 round-1 scenarios against 27cdfac |
