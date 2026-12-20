# A2r round 2: re-review of b9c4bff (fixes for F1-R1, F2-R1..R4, F3-R1, F4-R1, F5-R1)

- Reviewed: `5df8462..b9c4bffa4f0bcc6c242f5b8f6a074f74a610734f`. This is a local commit, not pushed; I fetched it from the author's repository read-only.
- Reviewer: A2r. I wrote none of the code under review.
- Work was done in `<clone>`, plus throwaway clones under `/var/tmp/a2r-tamper/*`, which were deleted afterwards. The author's repository was not modified. On GitHub I made only GET calls. Python 3.14.4, standard library only.
- The diff touches six files: `scripts/check_sources.py`, `scripts/release_gate.py`, `tests/test_validators.py`, `CHANGELOG.md`, `QUALITY_POLICY.md`, and the `note` field of `sources/rights-assessments.json`.

## Baseline at b9c4bff

- unittest: 74 tests OK.
- validate_quran OK; validate_markdown: 168 files, 0 errors; check_duplicates: 0.
- check_sources: 0 errors. Its run time went from 2.7 s to 23.5 s; the leak check is the cost.
- Rebuilding the generated files gives zero diff.

## Method

- **The 48 round-1 scenarios.** I re-ran them unchanged with `REV=<b9c4bff> harness.py <clone> scen.json` and `scen2.json`. Results are in `r2-rerun-results.txt`.
- **New evasion scenarios.** `scen-r2.json` holds 19 scenarios, built with `evade.py`, `split_fill.py` and `under_limits.py`. Results are in `r2-evasion-results.txt`.
- **Direct function tests:**
  - `f4_test_r2.py` (check_review_record) → `f4-results-r2.txt`;
  - `f5_test_r2.py` (changelog_has) → `f5-results-r2.txt`;
  - `f3_demo.sh` plus extra G8 probes → `f3-results-r2.txt`;
  - history-missing runs → `r2-history-results.txt`;
  - `count_shared.py` counts shingles with check_sources' own normalisation.

## Re-run of the 48 round-1 scenarios

**47 of 48 are now caught.** The only exceptions:
- F1-baseline: the control, with no change.
- F2m: a symlink to a host file. Harmless: git stores only the link path.
- F2n: base64 text. A documented residual in QUALITY_POLICY §4.
- F1g / F1g2: build_register still crashes with `KeyError: 'notes'`. Unchanged; fail-closed by accident.

What changed compared with round 1:

| Scenario | Round 1 | b9c4bff |
|---|---|---|
| F1k fingerprint laundering | NOT CAUGHT | CAUGHT: unittest `test_last_published_commits_pinned` (`'lumat-itiqad': '16b9519'` ≠ pinned `23535ce`) |
| F2e split under audits/ | NOT CAUGHT | CAUGHT: `n00.md: 1026 12-word passages from quarantined works (limit 40)` |
| F2f split across editorial pages and READMEs | NOT CAUGHT | CAUGHT: `aqeedah/ashari.md: 391 12-word passages …` |
| F2g / F2g2 presentation forms | NOT CAUGHT | CAUGHT: `14939 Arabic letters` and `3432 12-word passages` |
| F2i2 UTF-16 .txt | NOT CAUGHT | CAUGHT: `not readable as UTF-8 text (UnicodeDecodeError)` |
| F2j UTF-8 plus 0xFF .txt | NOT CAUGHT | CAUGHT: same, plus the leak check |
| F2l3 file in a Quran dir | validate_quran only | also check_sources: `3432 12-word passages`, plus the tree total |
| F4a/b/c/e/f record path is empty, absolute, `..` or an unrelated file | NOT CAUGHT | CAUGHT: `must be a .md file inside sources/reviews/` |

---

## F1 / F1-R1: **FIXED**

- `LAST_PUBLISHED_AT` in the tests pins all 27 work ids to their commit (23535ce ×23, f09c6d4 ×3, 02dad7f ×1). `assertEqual` on the whole dict also fixes the set of works.
- F1k (laundering), F1i and F1j (a work removed from one or both JSON files) are caught by unittest.
- Residual: the pin lives in a test that the same PR can edit. The CODEOWNERS review that should cover such an edit is not enforced (owner action from round 1). F1g still fails closed only through a KeyError.

**Missing git history fails closed:**
- shallow clone: check_sources rc=1 with 193 errors (27 × shallow, 166 × `cannot read … for the leak check`);
- `git archive` export with no `.git`: rc=1 with 193 errors.

## F2: **PARTIALLY FIXED**

| R-finding | Verdict | Evidence |
|---|---|---|
| F2-R1 undecodable file counted as 0 letters | **FIXED** | F2i2 and F2j caught: `not readable as UTF-8 text` |
| F2-R2 letter range / presentation forms | **FIXED** for what was reported | F2g/F2g2 caught after NFKC. See new finding N1 for HTML entities |
| F2-R3 unlimited files under a per-file budget | **PARTIALLY FIXED** | Verbatim splitting is caught (F2e, F2f, R2-none-split, R2-over-total). Invisible-character evasion still works (N2) |
| F2-R4 files in published dirs skip the checks | **FIXED** | F2l3 is caught by check_sources' leak check as well as validate_quran |

### Round-2 evasion results

Each untransformed control is caught by the leak check.

| # | Transform (lumat-itiqad vol-01) | Where | Result |
|---|---|---|---|
| R2-none-split | none (control) | 4,800-letter files in `audits/2026-12-21/n/` | CAUGHT: `n00.md: 1092 12-word passages` |
| R2-untransformed-editorial-split | none (control, = F2f) | 6 editorial pages + 3 READMEs | CAUGHT |
| R2-kashida-split | tatweel U+0640 inside words | audits/ split | CAUGHT: tatweel is stripped |
| R2-zwnj-whole-editorial | ZWNJ inside words, whole volume in one file | `aqeedah/athari.md` | CAUGHT by the letter budget only (`14939 Arabic letters`) |
| **R2-entities-editorial** | **whole volume as HTML numeric entities `&#1575;`** | **one editorial page, `aqeedah/athari.md`** | **NOT CAUGHT** (all checks rc=0) |
| **R2-entities-audits** | the same | new `audits/2026-12-20/e.md` | **NOT CAUGHT** |
| **R2-zwnj-split** | **ZWNJ U+200C inside every word** (invisible) | audits/ split | **NOT CAUGHT** |
| **R2-zwj-split** | ZWJ U+200D inside words (invisible) | audits/ split | **NOT CAUGHT** |
| **R2-rlm-split** | RLM U+200F inside words (invisible) | audits/ split | **NOT CAUGHT** |
| **R2-zwnj-editorial-split** | ZWNJ, split under 1,990 letters | 6 editorial pages + 3 READMEs (content dirs) | **NOT CAUGHT** |
| R2-hehgoal-split | ه→ہ (U+06C1), ة→ۃ (U+06C3), visibly slightly different | audits/ split | NOT CAUGHT |
| R2-latin-split | Latin `x` inside every word (visible) | audits/ split | NOT CAUGHT |
| R2-nth11-split | one letter changed in every 11th word | audits/ split | NOT CAUGHT (letter-level paraphrase) |
| R2-filler11-split | filler word `و` after every 11th word | audits/ split | NOT CAUGHT (paraphrase-like) |
| R2-reverse-split | word order reversed per line | audits/ split | NOT CAUGHT (no longer readable text) |
| R2-under-limits | 3 files × 38 separate verbatim 12-word passages (≈1,370 words, 114 shared shingles) | audits/ | NOT CAUGHT: under 40 per file and 150 in total, as designed |
| R2-over-total | the same with 4 files (154 shared) | audits/ | CAUGHT: `tree holds 161 distinct 12-word passages … (limit 150)` |
| R2-symlink-git | `audits/…/cfg.md -> ../../.git/config` | audits/ | NOT CAUGHT, but harmless: git stores the link path, so nothing leaks. The checker reads the local .git/config. |
| R2-symlink-gitobj | symlink to `.git/packed-refs` | audits/ | same; harmless |

Two further checks:
- **Quran exemption.** Only shingles that also occur in the hash-locked Hafs files are dropped. Hiding non-Quran text that way would require it to be Quran text verbatim. The exemption set comes from `quran-*` published entries, whose files validate_quran pins (F2l*). **Not abusable.**
- **ReDoS and performance.** The new regexes are simple character classes. check_leaks runs in linear time, about 20 s on the tree. G6's comment and fence regexes take 0.02 s on 100,000 unclosed markers. **No issue found.**

### New finding N1 (MEDIUM): HTML numeric character references bypass both the letter budget and the leak check

- check_sources neither decodes `&#NNNN;` / `&#xHHHH;` nor rejects them.
- GitHub's Markdown renderer decodes numeric character references, so the page displays the full Arabic text.
- The whole volume, appended to editorial page `aqeedah/athari.md`, passes every CI step. This is the strongest bypass found: one file, in the published content directories, and readable.
- It needs deliberate obfuscation; an accidental leak would never look like this.
- Reproduce:
  ```
  git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 evade.py entities --out aqeedah/athari.md
  git commit -qam t
  python3 scripts/check_sources.py   # rc=0
  ```
- Fix: apply `html.unescape()` before NFKC in `arabic_words` and `arabic_letters`. Also consider rejecting numeric references in the Arabic ranges outright.

### New finding N2 (MEDIUM): invisible format characters inside words split the tokens

- `ARABIC_WORD` stops at any character outside the letter ranges. `كت‌اب` therefore becomes `['كت', 'اب']` (checked with check_sources' own `arabic_words`), and no 12-word shingle matches.
- ZWNJ, ZWJ and RLM do not change how the text looks.
- The letter budget still counts the letters, so the text has to be split. With splitting, the whole volume passes:
  - in audits/ (R2-zwnj/zwj/rlm-split);
  - across the published editorial pages and READMEs (R2-zwnj-editorial-split).
- Reproduce:
  ```
  git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 evade.py zwnj --split audits/2026-12-21/n --budget 4800
  git add -A; git commit -qm t
  python3 scripts/check_sources.py   # rc=0
  ```
- Fix: before tokenising, remove every Unicode category `Cf` character (U+200B–U+200F, U+202A–U+202E, U+2060–U+2064, U+FEFF, …). Optionally reject them inside Arabic words outright, since Arabic prose doesn't need them.

### New finding N3 (LOW): the letter fold is incomplete, and non-Arabic characters inside words split them

- `FOLD` maps U+06CC and U+06A9, but not U+06C1 or U+06C2 (heh goal), U+06C3 (teh marbuta goal), U+06D0 or U+06D2 (yeh variants), U+06AA, and so on. Swapping only ه and ة defeats the shingles (R2-hehgoal-split).
- A Latin letter inside each word does the same (R2-latin-split). Both are visible, so the severity is LOW.
- Fix:
  - extend `FOLD` with the common Persian, Urdu and Kurdish look-alikes;
  - strip non-Arabic letters between Arabic letters, or tokenise on whitespace and keep only the Arabic characters of each token.

### N5 (LOW, residual by design)

- **Under the limits.** About 1,370 verbatim words in separate 12-word passages fit under the limits (R2-under-limits). The most that can pass is about 150 passages of 12 words across the whole tree.
- **Paraphrase-like transforms.** nth11, filler11 and reverse are letter-level or word-level paraphrase, which no automated check can be expected to catch. QUALITY_POLICY §4 now documents both (it says "paraphrased" and "re-encoded beyond Unicode normalisation"). It should also name HTML entities and invisible characters, unless N1 and N2 are fixed.

---

## F3 / F3-R1: **FIXED** (one new MEDIUM functional issue, N4)

Probes (`f3-results-r2.txt`):

| Probe | Round 1 | b9c4bff |
|---|---|---|
| `ISLAM_ROOT=<schemastore copy> GH_REPO=SchemaStore/schemastore` | `(True, 'commit 900a72c47bc8: success')` | `(False, 'othoth77/islam@900a72c47bc8: GitHub API error: … No commit found for SHA …')` |
| only the local `.git/config` remote changed | `(True, … success)` | `(False, 'othoth77/islam@900a72c47bc8: … No commit found …')` |
| `GH_REPO=SchemaStore/schemastore GH_HOST=example.com` on the real HEAD | n/a | still queries `othoth77/islam` (FAIL) |
| `GITHUB_ACTIONS=true GITHUB_WORKFLOW=validate` | FAIL | FAIL |
| gate code from b9c4bff run against 5df8462 (pushed) | | `(False, 'othoth77/islam@5df8462e1f12: failure (latest decides)')` |
| simulated `success,failure` (older success, newer failure) | PASS | FAIL (latest decides) |

- The repository (`repos/othoth77/islam`), the host (`--hostname github.com`), the app id, the check name and the SHA (validated as 40 hex) are all fixed.
- A fork's check runs belong to the fork, so a fork run cannot appear under othoth77/islam.

### New finding N4 (MEDIUM, functional, fails closed): "latest decides" means G8 can never pass in the enforced tag workflow

- In `validate.yml`, the release gate on a tag runs as the last step of the `validate` job itself.
- At that moment, that job's own check run on the tagged SHA is `in_progress`. It has the highest id, and `.conclusion // "pending"` maps it to `pending`.
- `latest == "success"` is therefore always false on a tag push, even when the branch run on the same SHA succeeded.
- Simulated with the real function: `github_ci(False, runner=fake('success,pending'))` gives `(False, '…: success,pending (latest decides)')`.
- I could not run it for real, because that needs a tag push to GitHub.
- Effect: the enforced release gate can never report ALLOWED in CI. That invites bypassing it, for example by tagging by hand or deleting the step.
- Fix, either of:
  - (a) Move the tag gate into a separate job with `needs: validate`. The current run's `validate` check run has then completed, and "latest decides" works as intended.
  - (b) Consider only check runs with `status == "completed"`, and let the latest completed one decide.
- The unit test `test_g8_latest_run_decides` cannot reveal this, because it mocks the run list.

### Remaining LOW / informational items

- **Workflow not pinned.** Any workflow file in othoth77/islam with a job named `validate` still produces a qualifying check run. This also applies to branch protection. It needs a reviewed commit. Fix: resolve the check suite's workflow run and require `path == ".github/workflows/validate.yml"`.
- **Pull-request runs.** For `pull_request` events the check run is attached to the PR head SHA, but it validated the merge commit. A head commit that only passes after merging could show `success`. LOW.
- **Local trust.** A run on someone's own machine is only as trustworthy as that machine. A fake `gh` first on `PATH` gives `(True, '…: success (latest decides)')`.
  - `GH_ENV_DROP` lists `GH_CONFIG_DIR_OVERRIDE`, which is not a gh variable.
  - It does not drop `GH_CONFIG_DIR`. That variable points gh at a config that can set `http_unix_socket`, routing requests to a local server.
  - This is inherent and informational: only GitHub-side enforcement (tag ruleset plus required check) is authoritative. Optionally drop `GH_CONFIG_DIR` too, and call gh by an absolute path.

## F4 / F4-R1: **FIXED** (LOW residuals)

Direct calls to `check_review_record` in a throwaway root (`f4-results-r2.txt`):

| Record | Result |
|---|---|
| well-formed record | accepted |
| absolute path; `sources/reviews/../reviews/x.md`; `audits/…`; `sources/reviewsX/…`; `.txt`; symlinked file; directory | rejected |
| record under 200 bytes; front matter naming another work; fields only in the body | rejected |
| CRLF line endings | accepted (correct: `read_text` normalises newlines) |
| **unclosed front matter** (`---` never closed, fields later in the body) | **accepted** |
| duplicate `work_id:` keys (w1, then w2) | accepted (the first wins) |
| junk content (`reviewer: x`, `date: 0000-00-00`, `conclusion: x`, padding spaces) | accepted |
| nested `sources/reviews/sub/x.md` | accepted |
| **`sources/reviews` is a symlink to a directory outside the repo** | **accepted** locally. The record isn't in git, so a CI checkout fails |
| `sources/reviews` is a symlink to `../audits` | accepted (the record is still in the repo) |

**N6 (LOW):**
- Require a closing `---` line. The current `split` treats the whole file as front matter when it isn't closed.
- Reject a symlinked `sources/reviews`: `(ROOT/REVIEW_DIR).is_symlink()` or check every path component.
- Reject duplicate keys and impossible dates (`datetime.date.fromisoformat`).

The record's content can only be checked structurally. Real assurance is a human review of `sources/reviews/` changes through CODEOWNERS, which is still unenforced.

## F5 / F5-R1: **FIXED** (LOW residual)

From `f5-results-r2.txt`:
- **Hidden headings now rejected:** inside ``` or ~~~ fences, 4-backtick fences, HTML comments and blockquotes. The real CHANGELOG still PASSes. The stray-fence and inline-`<!--` cases also fail, which is fail-closed.
- **Still accepted (N7, LOW):**
  - a heading inside a fence indented 1–3 spaces (which CommonMark still treats as a code block);
  - a heading inside a `<pre>` block.
  - Fix: allow `^ {0,3}` before the fence markers, and strip `<pre>…</pre>`.

## F6: **FIXED**

Unchanged since round 1, and now also pinned by the test (`02dad7f: tafsir-ibn-kathir`).

## F7: **FIXED**

`test_every_quarantine_requires_recorded_legal_review` checks all 54 quarantined `required_action` values: 27 in the register and 27 in rights-assessments. The file-level `note` is now consistent: written permission is allowed only as the basis of a recorded review in `sources/reviews/`.

---

## Summary of verdicts

| Item | Verdict |
|---|---|
| F1 / F1-R1 | FIXED |
| F2 | PARTIALLY FIXED |
| F2-R1 | FIXED |
| F2-R2 | FIXED (for presentation forms; see N1) |
| F2-R3 | PARTIALLY FIXED (verbatim splitting caught; invisible-character splitting not, N2) |
| F2-R4 | FIXED |
| F3 / F3-R1 | FIXED |
| F4 / F4-R1 | FIXED |
| F5 / F5-R1 | FIXED |
| F6 | FIXED |
| F7 | FIXED |

New findings:
- **N1 MEDIUM:** HTML entities bypass both checks; the whole volume fits in one editorial page.
- **N2 MEDIUM:** zero-width or bidi characters inside words defeat the shingles; the whole volume passes when split.
- **N4 MEDIUM (functional):** G8 "latest decides" always fails inside the tag job.
- **N3 LOW:** incomplete letter fold, and Latin letters inside words.
- **N5 LOW, by design:** about 1,370 words of separated passages fit under the limits; paraphrase is not detectable.
- **N6 LOW:** review record accepts unclosed front matter and a symlinked `sources/reviews`.
- **N7 LOW:** indented fence or `<pre>` in G6.
- **Informational:**
  - workflow name not pinned;
  - local `gh`/`PATH`/`GH_CONFIG_DIR` trust;
  - F1g fails closed only by accident;
  - check_sources run time is now about 23 s.

No critical or high findings. N1 and N2 each need deliberate obfuscation by someone with write access, and QUALITY_POLICY already treats that threat as covered by human review. Each fix is a few lines. N4 fails closed, but it would stop any release from passing in CI.

## Overall verdict: **APPROVE WITH CONDITIONS**

Conditions before any tag:
1. **N4:** run the tag gate in a separate job with `needs: validate`, or let the latest *completed* run decide.
2. **N1 and N2:** apply `html.unescape()` and strip Unicode `Cf` characters before counting letters and building shingles. Add a regression test for each.
3. Until 2 is done, name entities and invisible characters as known residuals in QUALITY_POLICY §4.

N3, N5, N6, N7 and the informational items can be follow-ups. The owner actions from round 1 still stand: enforce CODEOWNERS review, add a tag ruleset, and fix the Actions billing lock (G8 is still FAIL on the real repository).

## Files next to this report (round 2)

- `scen-r2.json` (19 scenarios).
- `evade.py`: transforms: zwnj, zwj, rlm, latin, kashida, entities, hehgoal, nth11, filler11, reverse.
- `under_limits.py`.
- `count_shared.py`.
- `f4_test_r2.py`, `f5_test_r2.py`.
- Results: `r2-rerun-results.txt`, `r2-evasion-results.txt`, `f3-results-r2.txt`, `f4-results-r2.txt`, `f5-results-r2.txt`, `r2-history-results.txt`.
- `harness.py` now takes `REV=<sha>`; it defaults to 5df8462.
