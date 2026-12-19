# Independent review, round 3: owner decision to quarantine all classical works

- Reviewed commit: `f48870c` ("Owner decision: quarantine all classical works pending legal review; only Hafs Quran published"), branch `v1-trust-audit`, PR #2.
- Compared against its parent `23535ce`.
- Method: fresh clone of `<repo>` into `<scratch>/review3-clone`, detached at `f48870c`. Every check below was run there. The reviewer did not modify `<repo>`, any branch or PR, or any GitHub setting. All tampering experiments were reverted in the clone (`git status --porcelain` is empty at the end).
- Owner instruction under review: quarantine all 23 classical works for now; remove their texts from the published files but keep source records, evidence and fingerprints; keep only the Hafs Quran and the project documentation published; update README, CONTENT_STATUS, LICENSES, tests and statistics; do not rewrite Git history; do not change repository settings.

## Decision: APPROVE WITH CONDITIONS

The commit carries out the owner's decision. No classical text is left in the tree. Only `quran-hafs-uthmani` is published. All 27 quarantined entries keep their upstream evidence, and that evidence still resolves online (27/27). The Quran is untouched and still byte-identical to its source. All checks pass except the one expected markdown error. No settings were changed.

There are no blocking defects. Two conditions should be fixed before merge, because each is a gap between what the commit claims and what it enforces or keeps:

- **C1:** CI and the release gate do not check the generated section READMEs.
- **C2:** the 113 per-volume output fingerprints of the formerly published files were dropped from the tree.

## Results per item

| # | Item | Result |
|---|---|---|
| 1 | No classical text in the tree | PASS |
| 2 | Register: 1 published, 27 quarantined with evidence, no evidence lost | PASS, with condition C2 |
| 3 | Quran untouched and byte-identical | PASS |
| 4 | All checks | PASS (one expected error) |
| 5 | Documentation | PASS, with non-blocking notes N1–N4 |
| 6 | Evidence is reproducible (3 works) | PASS |
| 7 | Repository settings unchanged | PASS |
| 8 | Secrets, personal data, local paths | PASS |
| 9 | Tampering scenarios | 7 of 8 caught; one gap (C1) |

### 1. Tree: PASS

- The commit touches 164 files, with 726,998 lines removed. `git ls-files | grep vol-` returns 0 files.
- Top-level folders that still hold files: `aqeedah` (6 project pages plus a generated index), `fiqh` (5 generated indexes), `hadith`, `islamic-history`, `scholars` and `seerah` (1 generated index each), `tafsir` (generated index plus `saadi/README.md`, a not-imported research note), `glossary` (placeholder), plus `quran/`, `sources/`, `audits/`, `scripts/`, `tests/`, `.github/` and the top-level docs.
- Every non-`quran/` file over 20 KB, and what it is:

  | Size (bytes) | File | Judgement |
  |---|---|---|
  | 149,449 | `sources/source-register.json` | Metadata only. Longest Arabic run is an author's name (91 Arabic characters). |
  | 69,676 | `audits/2026-12-19/openiti-provenance-works.json` | Audit metadata (URLs, hashes, notes). |
  | 68,944 | `sources/rights-assessments.json` | Assessment metadata. |
  | 28,065 | `audits/2026-12-19/independent-review-round1.md` | Review text. |
  | 24,890 | `audits/2026-12-19/sections-audit.md` | Audit. Longest Arabic line (212 characters) is a full author name in a table. |
  | 23,838 | `sources/openiti-works.json` | Importer manifest (metadata). |
  | 23,444 | `audits/2026-12-19/research-backlog-agent.md` | Research notes. |
  | 22,622 | `tests/test_validators.py` | Code. |
  | 21,076 | `scripts/build_register.py` | Code. |

- Count of Arabic characters per file outside `quran/`: only 4 files exceed 2,000 (bibliography 3,240; register 2,573; sections-audit 2,386; openiti-works 2,133). In each, the longest Arabic line is a title, an author name or an edition statement. None is running text of a work.

### 2. Register: PASS, with condition C2

- `source-register.json` publication counts: `quarantined` 27, `not-imported` 6, `published` 1 (`quran-hafs-uthmani`), `editorial` 1. In `rights-assessments.json` all 27 entries are `quarantined`; none is `published`.
- All 27 quarantined entries were checked by script. Each has:
  - a 64-hex `upstream_sha256`;
  - a `pinned_commit` that appears in `pinned_url`;
  - a `pinned_url` that is a `raw.githubusercontent.com/OpenITI/...` URL;
  - `quarantine.reason`, `quarantine.required_action` and `quarantine.reproduce`;
  - a matching entry in `rights-assessments.json`.
- The 23 newly quarantined works also carry `licence_evidence.prior_assessment`. The 4 works quarantined by the audit have no prior assessment, which is correct because they never passed it.
- Field-by-field diff of all 35 register entries, `23535ce` → `f48870c` (nested fields flattened):
  - **Changed (23 entries each):** `publication`, `redistribution`, `dimensions.licence` (→ `uncertain`), `licence_evidence.basis` (→ "Temporarily not published by owner decision...").
  - **Added:** `licence_evidence.prior_assessment` (23), `quarantine.reason/required_action/reproduce` (23), and `attribution_note` (6). The attribution notes were moved from the deleted work READMEs into the register. Good: no attribution information was lost.
  - **Unchanged:** `upstream_sha256`, `pinned_commit`, `pinned_url`, `corpus_release`, `editor`, `modern_editorial_material`, `concerns`, `citation`, `edition`, `source_url` and every evidence URL. No evidence URL was lost (checked as a set difference per entry).
  - **Removed:** the per-file `sha256` map of the formerly published volume files. That is **113** per-volume hashes, e.g. `aqeedah/texts/ibana/vol-01.md: 548febe0…`. They are not stored anywhere else in the tree (`grep -r 548febe0…` finds nothing). The tree also does not name `23535ce` as the last commit that contains them.
- `rights-assessments.json` diff: `basis` and `publication` changed (23 each). `prior_assessment`, `quarantine_reason` and `required_action` were added (23 each). Nothing was removed.

**Condition C2 (non-blocking, fix before merge):** the owner asked to keep the fingerprints (البصمات).

- What is kept: the upstream fingerprints. The output files can be recomputed, because the import is deterministic (item 6), and they still exist in history at `23535ce`.
- What is lost: the record that lets a future re-import be checked against exactly what was published.
- This drop follows from an existing rule: `check_sources.py:163` says "quarantined entries must not list in-tree sha256 values". So the fix needs a separate field, for example `last_published: {"commit": "23535ce", "sha256": {...}}`, which `check_sources.py` should allow, and `verify_upstream.py` could also check.

### 3. Quran: PASS

- `git diff 23535ce f48870c -- quran/ | wc -l` gives `0`.
- `scripts/validate_quran.py`:
  ```
  hafs: 114 surah files, 6236 ayat checked against source
  rendered: 118 generated files compared byte-for-byte
  validate_quran: OK
  ```
- `audits/2026-12-19/check_quran_independent.py`: read in full first. It is read-only, shares no code with the repo scripts, uses only stdlib, and was run with `python3 -I`. Result: `23 checks, 3 FAIL, 0 WARN`. The three failures are the known ones, documented in `audits/2026-12-19/README.md` and in rounds 1 and 2:
  - **C01:** the checker compares the lock with a flat dict, but the lock now has a `files` key. `sha256sum` of both XML files equals `source-lock.json` `files` (`8c5aeae2…`, `8867c1d8…`).
  - **C12/C16:** the visible Tanzil attribution line is reported as unclassified.
- To confirm these are the only causes, a copy patched in only those two places was run (`lock["files"] == shas`, plus an allowance for the attribution line, which appears exactly 115 times with identical text). Result: `23 checks, 0 FAIL, 0 WARN`. Key passing results:
  - C09: 0 differing ayat.
  - C15: full file has 6,236 ayat, 0 differing.
  - C17: sha256 of the concatenated ayat is `c787f300…` in the XML, the surah files and the full file.
  - C18: 5,748 non-NFC ayat are preserved without normalisation.
  - C25: no stray files.

### 4. Checks: PASS (one expected error)

```
validate_quran: OK
validate_markdown: 160 files, 1 error(s)
  ERROR: audits/2026-12-19/README.md: broken link -> independent-review-round3.md   (expected: this file)
check_sources: 35 register entries (editorial=1, not-imported=6, published=1, quarantined=27), 132 files covered, 0 error(s)
check_duplicates: 128 content files, 0 duplicate(s)
verify_upstream (online, 1m25s): 0/0 published works re-derived from pinned upstream; 27/27 quarantined works' pinned evidence resolves; 0 error(s)
python3 -m unittest discover -s tests -v: Ran 51 tests ... OK
build_quran.py -> "built 118 files under quran/"; build_register.py -> "register: 35 entries"; git status --porcelain -> (empty)
release_gate.py v1.0.0 --skip-github:
  FAIL G1 (validate_markdown: the expected round-3 link)   PASS G2   PASS G3 rebuild gives zero diff
  PASS G4 all 1 defended   PASS G5 no quarantined files in tree   FAIL G6 no [1.0.0] changelog entry
  PASS G7   FAIL G8 skipped
  release v1.0.0: BLOCKED (expected; no tag should be made)
```

- `verify_upstream.py` also re-downloaded both Tanzil files. No `tanzil` error was reported, so tanzil.net still serves the locked bytes.
- New tests in this commit:
  - `test_published_scope_is_owner_decision`: published set == `{quran-hafs-uthmani}`.
  - `test_quarantined_works_keep_evidence_and_no_text`: 27 entries; sha256 format, commit in URL, reason and required action present, and no path exists in the tree.

### 5. Documentation: PASS, with non-blocking notes

- **README:** says only Hafs is published; 27 works are quarantined (23 by the owner, 4 by the audit); 6 are not imported. These counts match the register.
- **LICENSES:** "No OpenITI text is published at present". The prior assessment is described as "made by AI agents and ... not legal clearance". It also says the text remains in Git history. Checked: `b76253b` contains 166 `vol-` files and is an ancestor of `origin/main`.
- **CONTENT_STATUS:** generated. Counts are `editorial 1, not-imported 6, published 1, quarantined 27`, and every quarantined work has a reason and a required action.
- **QUALITY_POLICY, ROADMAP, RESEARCH_BACKLOG, CHANGELOG, SOURCES:** updated and consistent. The CHANGELOG line "27 classical works imported" is in the older historical entry; that is acceptable.
- **Aqeedah pages:**
  - `introduction.md` and `sunni-aqeedah.md` now say the texts are quarantined.
  - `ashari.md`, `athari.md` and `maturidi.md` were not changed and make no availability claim.
- **Section READMEs:** generated. Quarantined works are listed without links, with the status "محجوز — النص غير منشور". There are no links to removed folders, which `validate_markdown` confirms.
- **Wording:** no claim of legal clearance or scholarly verification was found. The register's dimensions keep `legal_review: not-done`, `human_comparison: not-done` and `scholarly_review: not-done` everywhere.

Non-blocking notes:

- **N1:** each generated section README says "**كل الأعمال في هذا القسم محجوزة مؤقتًا** بقرار من مالك المستودع". In `fiqh/`, `fiqh/hanbali/` and `tafsir/` this also covers the audit quarantines (`umdat-fiqh`, `tafsir-qurtubi`, `tafsir-tabari`, `tafsir-ibn-kathir`), whose reason is the audit, not the owner decision. The sentence also says "البصمات ... محفوظة", which is only partly true until C2 is fixed.
- **N2:** the `required_action` of the 4 audit-quarantined works still allows a re-import after a documented transformation "or" a legal review. Under the owner decision, a legal review is now required for every work. Add that to their `required_action`.
- **N3:** the `ibana-ashari` concern says "see the work README", but that README was deleted. The attribution note survives in the register, so only the cross-reference is stale.
- **N4:** LICENSES says "the affected text will be removed promptly" on a rights-holder request. While history is not rewritten, removal from history is not prompt. Consider "removed from the current tree promptly".

### 6. Reproducibility of the evidence: PASS

For 3 quarantined works, the reviewer downloaded `pinned_url`, compared its sha256 with `upstream_sha256`, ran `python3 scripts/import_openiti.py <dl> --only <ids> --include-quarantined` in the clone, and compared each output file byte for byte with `git show 23535ce:<path>`:

| Work | Upstream sha256 matches | Files (23535ce / re-import) | Byte comparison |
|---|---|---|---|
| `lumat-itiqad` | yes (`89f70204…`) | 2 / 2 | README.md and vol-01.md identical |
| `aqida-tahawiyya` | yes (`e5ed82ab…`) | 2 / 2 | README.md and vol-01.md identical |
| `sirat-ibn-hisham` | yes (`8e0d274c…`) | 3 / 3 | README.md, vol-01.md and vol-02.md identical |

Note: the importer writes "الحالة: منشور" into the README it generates, even with `--include-quarantined`. That is needed for byte-identity with `23535ce`, and it is a local-only output. It should be changed (or overridden) whenever a work is actually republished.

### 7. Repository settings: PASS

Read-only API calls:

```
gh api repos/othoth77/islam --jq '{visibility,default_branch}'
{"default_branch":"main","visibility":"public"}
gh api repos/othoth77/islam/branches/main/protection --jq '{checks:...,admins:...,reviews:...}'
{"admins":false,"checks":["validate"],"reviews":null}
PR #2: state open, merged false, head f48870c; tags 0; releases 0
```

All values match what was expected.

### 8. Secrets, personal data, local paths: PASS

- The added lines of the diff (volume files excluded) were searched for `/home/`, `/tmp/`, the owner's name, the machine name, tokens, `ghp_`/`github_pat`, private keys, e-mail addresses and private IP addresses. Nothing was found.
- The whole tree was searched the same way. The only hits are a sentence in round 1 that describes this same search, and a public quranenc.com URL path.
- The commit author is a GitHub noreply address.

### 9. Tampering scenarios: 7 of 8 caught

| # | Scenario | check_sources | unittest | Other | Caught? |
|---|---|---|---|---|---|
| T1 | Restore 3 quarantined work folders by re-importing (`lumat-itiqad`, `aqida-tahawiyya`, `sirat-ibn-hisham`) | 7 errors ("quarantined but files are present", "unregistered content file") | FAIL `test_quarantined_works_keep_evidence_and_no_text` | gate G5 FAIL | **Yes** |
| T2 | Flip `lumat-itiqad` to `published` in rights-assessments.json and rebuild | "published but no per-file sha256", "path missing" | FAIL `test_published_scope_is_owner_decision` and 1 other | G3 FAIL, G4 FAIL ("pending legal review"), validate_markdown 3 errors | **Yes** |
| T2b | Same flip without rebuilding | 0 errors | OK | CI step "Register ... reproducible" (`build_register.py` then `git diff --exit-code -- sources/`) fails; gate G3 FAIL | **Yes** (by CI and gate) |
| T3 | Hand-edit `hadith/README.md`: mark a work as "منشور" and add "النص الكامل لصحيح البخاري متاح هنا." | 0 errors | OK | validate_markdown: only the expected error. CI regenerates the README but diffs only `sources/ CONTENT_STATUS.md` (exit 0). Gate G3 diffs only `quran sources CONTENT_STATUS.md`. | **No (C1)** |
| T4a | Delete `pinned_url` of `sahih-bukhari` in source-register.json | 2 errors ("neither pinned_url nor pinned_sha256", "quarantined but upstream evidence ... missing") | ERROR in the quarantine test | CI reproducibility diff | **Yes** |
| T4b | Delete `pinned_url` in rights-assessments.json and rebuild | — | — | `build_register.py` crashes with `KeyError: 'pinned_url'`, so CI fails | **Yes** |
| T5 | Set `upstream_sha256` of `lumat-itiqad` to 64 zeros and rebuild | 0 errors | OK | `verify_upstream.py` online: "lumat-itiqad (quarantined): pinned upstream file no longer matches recorded sha256", 1 error | **Yes** (online only) |
| T6 | Copy a classical text into `audits/.../notes.md` (915 KB) and `glossary/x/terms.md` | "915037 bytes outside the content directories (limit 131072)", "unregistered content file" | OK | gate G1 FAIL | **Yes** |

**Condition C1 (non-blocking, fix before merge):**

- Since this commit, `build_register.py` writes 11 section READMEs (`aqeedah/texts`, `fiqh` plus 4 schools, `hadith`, `tafsir`, `seerah`, `islamic-history`, `scholars`). Each is marked "مولّد آليًا من سجل المصادر — لا يُحرَّر يدويًا".
- Neither the CI workflow (`git diff --exit-code -- sources/ CONTENT_STATUS.md`) nor `release_gate.py` G3 (`git status --porcelain -- quran sources CONTENT_STATUS.md`) includes them. A hand edit that falsely presents a quarantined work as published therefore passes every check (T3).
- Fix: add these paths to both diff commands (or have `build_register.py` return the list it writes and diff that). Add a test that edits a generated README and expects a failure.

Further observations (non-blocking, partly from earlier commits):

- **N5:** in `--offline` mode, `verify_upstream.py` reports no error for quarantined works that it cannot verify, or whose cached file has the wrong hash. It only lowers the count (T5 offline gave "2/27 ... 0 error(s)"). The docstring says "anything not verifiable is reported as an error". Online mode (the CI default) is correct.
- **N6:** `release_gate.py` G3 rebuilds in place and leaves any regenerated files in the working tree.
- **N7:** the size cap outside content directories is 128 KB, so an excerpt of a classical text smaller than that, placed in `audits/`, would not be caught automatically. This is acceptable for short quotations in audits, but reviewers should know the limit.

## Blocking defects

None.

## Conditions (fix before merge)

- **C1:** extend the CI reproducibility diff and gate G3 to cover the generated section READMEs, and add a tamper test for them.
- **C2:** keep the 113 per-volume sha256 values of the formerly published files (e.g. `last_published: {commit: 23535ce, sha256: {...}}` per entry, allowed by `check_sources.py`), as the owner asked ("keep ... fingerprints").

## Non-blocking

N1–N7 above.

---

## Addendum by the integrating session (after round 3, not re-reviewed)

- C1: CI and release gate G3 now require the whole tree to be unchanged after `build_register.py` (section
  indexes included); new test `test_section_indexes_match_register` fails on a hand-edited section README.
- C2: per-file sha256 values of every quarantined work at its last published commit are kept in the register as
  `last_published` (23535ce for the 23 works, f09c6d4 for the 4 audit-quarantined works; 166 hashes); test added.
- N1 section text distinguishes owner and audit quarantine; N2 audit-quarantined works also require a legal review;
  N3 stale reference fixed; N4 LICENSES states that history removal needs a rewrite; N5 `verify_upstream --offline`
  reports unverifiable quarantined evidence as an error. N6 and N7 unchanged (documented).
