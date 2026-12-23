# Independent review: branch `v1-trust-audit`

- Repository: othoth77/islam. Base `main` = `f09c6d4`. Branch head `02dad7f` (3 commits: `7f3629b`, `5482eb7`, `02dad7f`).
- Reviewer: an AI agent (Claude) working as an independent reviewer. It did not write any of the reviewed changes and had no write access to the repository. Every check below was re-run by the reviewer in a throw-away clone, not taken from the branch's own reports.
- Date: 2026-12-19.
- Governing requirements: Issue #1 plus the owner's V1 acceptance criteria.
- This is not a legal opinion and not a scholarly review.

## Decision: **REQUEST CHANGES**

The core work is sound and largely well evidenced:
- The Hafs Quran is byte-identical to Tanzil, and the reviewer confirmed this against a fresh download from tanzil.net today.
- The ayah text is unchanged from `main`.
- The 24 re-imported OpenITI works changed no text line.
- The importer reproduces 6 of 6 sampled works byte-for-byte from the pinned upstream files.
- The five-dimension status model is in place.
- The release gate honestly reports BLOCKED.

There are four blocking defects:
- B1: a validator hole lets unlicensed Qalun/Warsh text pass every check.
- B2: AI-agent assessments are labelled "human assessments".
- B3: a false GitHub Actions claim remains in `quran/README.md`.
- B4: Tafsir Ibn Kathir is published although its own assessment calls its editorial material unresolved.

Each fix is small. Several high-priority hardening items follow as conditions.

---

## 1. Evidence per acceptance criterion

| # | Criterion | Result |
|---|---|---|
| A1 | Individual status record per work, separate dimensions, no single VERIFIED label | **PASS** (minor doc gap N8) |
| A2 | Every published work has a defensible redistribution basis or is quarantined (evidence kept) | **PARTIAL**: quarantine is correctly done for 3 works with evidence kept. 24 works stay published on a project assessment (not legal clearance). This is consistent with QUALITY_POLICY §2 and is honestly labelled, but needs an explicit owner decision. Ibn Kathir does not clearly meet the policy (B4). |
| A3 | Quran Hafs: 114 / 6236, exact match to pinned Tanzil, correct fingerprint, full copyright notice, deterministic, no text change | **PASS**. One hardening gap: T10 / C2. |
| A4 | Qalun/Warsh reported as outstanding limitation | **PASS** as documentation. The tooling does not enforce it: B1. |
| A5 | Hadith: accurate metadata, numbering preserved, no invented grades | **PASS** |
| A6 | Required docs exist | **PASS** |
| A7 | Tests for provenance, licence evidence, hashes, duplicates, metadata, links | **PASS**: 36 tests. Several tampering paths are untested (section 4). |
| A8 | Failures block publication | **PARTIAL**: the release gate blocks. CI is a required check on `main` but cannot run, and `enforce_admins` is false. Tampering T3, T10 and T11 pass every check. |
| A9 | No secrets | **PASS** |
| A10 | No false claims of scholarly verification or legal clearance | **FAIL**: B2 (who assessed) and B3 (CI and "prevents any modification" claim). There is no legal-clearance or scholarly-verification claim. |
| A11 | GitHub Actions status reported honestly | **PARTIAL**: README.md, ROADMAP.md and CONTRIBUTING.md are honest. `quran/README.md` is not (B3). |

### A1: status records

`sources/source-register.json` has `schema_version` 2 and 35 entries:

| Kind | Count |
|---|---|
| Quran (Hafs) | 1 |
| OpenITI works | 27 (24 published, 3 quarantined) |
| Editorial | 1 |
| Not imported | 6 |

Every entry has `dimensions.{provenance, licence, integrity, human_comparison, scholarly_review}`, a `publication` state and `licence_evidence.legal_review`. `legal_review` is `not-done` everywhere, and no dimension equals `verified`. `CONTENT_STATUS.md` is generated from the register. `git grep` finds no leftover `imported-verified`, `verified-against-source` or `status: verified` outside CHANGELOG and audits.

```
check_sources: 35 register entries (editorial=1, not-imported=6, published=25, quarantined=3), 277 files covered, 0 error(s)
```

### A2: redistribution basis and quarantine

- Quarantined: `umdat-fiqh`, `tafsir-qurtubi`, `tafsir-tabari`.
  - Their files are removed from the tree (48 deletions).
  - The register keeps the pinned URL, upstream sha256, reason, required action and a reproduce command.
  - The text also remains in git history: `git ls-tree b76253b` lists 48 files.
  - The reviewer checked that `sources/rights-assessments.json` and `audits/2026-12-19/openiti-provenance-works.json` agree for all 27 works on pinned commit, URL, classification and sha256-match.
- Published: 24 OpenITI works under `assessed-pending-legal-review`.
- Release gate output (reviewer run):

```
FAIL  G1 validators and tests: validate_markdown.py: validate_markdown: 303 files, 1 error(s)
PASS  G2 required documentation: all present
PASS  G3 reproducible generated files: rebuild gives zero diff
FAIL  G4 redistribution basis of published works: 1/25 defended; pending legal review: ibana-ashari, ... tafsir-jalalayn
PASS  G5 quarantine respected: no quarantined files in tree
FAIL  G6 changelog entry: looked for [1.0.0]
PASS  G7 scope limitations recorded: quran-qalun=not-imported, quran-warsh=not-imported
FAIL  G8 GitHub CI 'validate' succeeded: skipped (--skip-github): not evaluated
release v1.0.0: BLOCKED
works that individually meet G4: quran-hafs-uthmani
```

The G1 failure is only the expected broken link to this file. With a placeholder `independent-review.md` committed in the reviewer's clone, G1 printed `PASS ... all pass`.

- Published works with upstream release evidence: the reviewer checked two works itself with `git hash-object` against `OpenITI/RELEASE@v2025.1.9`. `lumat-itiqad` gave `923af680…` on both sides, and `muwatta-malik` gave `a8ce4cf6…` on both sides.

### A3: Quran Hafs

| Check | Result |
|---|---|
| `scripts/validate_quran.py` | exit 0: `hafs: 114 surah files, 6236 ayat checked against source` / `rendered: 118 generated files compared byte-for-byte` |
| Determinism: `build_quran.py && build_register.py && git status --porcelain` | empty output |
| Text vs `main` | `git diff main -- quran/` changes only front matter (`status:` replaced by `text_integrity:` + `scholarly_review:`), one visible attribution line per file (115), `source-lock.json` (same two hashes plus download recipe) and riwaya READMEs/manifest. **No ayah line or basmala changed.** |
| Reviewer's own parser (ElementTree, independent of repo code) | `xml ayat 6236 suras 114` / `md ayat 6236 mismatch 0 extra 0` / `files with full notice 115` |
| `audits/2026-12-19/check_quran_independent.py` (read first; read-only) | C03–C11, C13–C15, C17–C25 PASS. sha256 of concatenated ayat is the same in XML, surahs and full file (`c787f300…`). 5,748 non-NFC ayat are preserved un-normalised. **3 FAIL**, all explained by deliberate branch changes. C01 compares the lock with a flat dict, but the lock now has a `files` key. C12 and C16 report the new visible attribution line `المصدر: [Tanzil Quran Text]…` as an unclassified line. The audit README does not explain these failures (N7). |
| Fingerprint vs live upstream (reviewer download today, using the recorded URL with marks/sajdah/alef/tatweel=true) | `8c5aeae2…0417` u.xml and `8867c1d8…c5c7a` d.xml, **identical** to `source-lock.json` |
| Copyright block | The Tanzil XML comment appears in all 115 Markdown files byte-identically, without the comment's leading and trailing newlines. |

### A4: Qalun/Warsh

The register lists `quran-qalun` and `quran-warsh` as `not-imported`, licence `restricted`. README, SOURCES, ROADMAP and RESEARCH_BACKLOG mention them, and an unsent draft permission request exists. Tampering T11 shows the tooling does not enforce the limitation.

### A5: Hadith

- No changed text lines (section 3).
- The pinned files for Muslim, Tirmidhi and Muwatta were downloaded. Their sha256 equals `upstream_sha256`, and re-running `scripts/import_openiti.py` reproduces the committed volumes and READMEs byte-for-byte. So numbering is exactly as upstream.
- `grep 'الألباني'` returns 0 hits in all 7 collections.
- The 5 `قال الشيخ` lines in al-Nasa'i are transmitter lines, for example `قال الشيخ بن السني`.
- `hadith/README.md` reports the numbering gaps and duplicates found, rather than "fixing" them.
- Attribution fixes (Mudawwana → Sahnun, Jalalayn, full titles) look correct.

### A7: tests

`python3 -m unittest discover -s tests -v`: `Ran 36 tests ... OK`. The tests are real negative tests: each damages a temporary copy and runs the actual script on it.

### A9: secrets

`git diff main` added lines were searched for tokens, keys, `/home/`, `/tmp/`, the owner's name and e-mail addresses. The only address is the public `info@qurancomplex.gov.sa`. Commits use the GitHub noreply address.

### Validator runs

| Script | Exit | Output |
|---|---|---|
| validate_quran.py | 0 | `validate_quran: OK` |
| validate_markdown.py | 1 | `ERROR: audits/2026-12-19/README.md: broken link -> independent-review.md` (expected; only error) |
| check_sources.py | 0 | `0 error(s)` |
| check_duplicates.py | 0 | `249 content files, 0 duplicate(s)` |
| unittest | 0 | 36 OK |

---

## 2. Quran diff vs `main` (criterion 2)

Every changed line in `quran/`, grouped and counted (`git diff main -- quran/ | grep '^[+-]' | sort | uniq -c`):

```
119 +                     (blank)
115 +المصدر: [Tanzil Quran Text](https://tanzil.net/) — Tanzil Project, CC BY 3.0، نسخ حرفي فقط (...)
114 -status: verified-against-source
114 +text_integrity: byte-identical-to-pinned-source
114 +scholarly_review: upstream (Tanzil Project); not re-reviewed by this project
  2 +مسودة طلب الإذن ... (qalun/warsh README)
  + source-lock.json restructured (same two sha256 values, plus download URLs)
  + hafs manifest status label
```

No line beginning `<a id="ayah-` and no basmala line appears in the diff.

## 3. The 24 re-imported OpenITI works (criterion 3)

- Paths: all 24 published works, 145 files on both sides. No file was added or removed.
- The diff (`git diff main -U0`) was classified line by line:

| Class | Lines |
|---|---|
| README.md lines | +84 / −78 |
| Front matter (YAML keys / `---` in the header) | +914 / −309 |
| Removed bare `#` lines | 2,876 (matches the CHANGELOG figure) |
| Removed blank lines (the separators of those `#` lines) | 2,877 |
| Other removed lines | 1: `hadith/muslim/vol-01.md` `[ج 0 ص 10]` |
| Other added lines | **0** |

- A second, structural check compared each volume body (after front matter) between `main` and the branch, ignoring blank and bare `#` lines. One file differs, by one line (`-[ج 0 ص 10]`). **No text line changed.**
- Reproducibility: the pinned upstream files were downloaded for lumat-itiqad, aqida-tahawiyya, sahih-muslim, jami-tirmidhi, muwatta-malik and risala-ibn-abi-zayd. All six sha256 values match the register. `import_openiti.py … --only <those 6>` followed by `git status --porcelain` gave empty output, so they are byte-identical.

## 4. Tampering results (criterion 4)

Method: each tampering was committed in the clone. The harness then ran every step of `.github/workflows/validate.yml`:
- validate_quran;
- build_quran + `git diff --exit-code quran/`;
- validate_markdown;
- build_register + `git diff --exit-code sources/ CONTENT_STATUS.md`;
- check_sources;
- check_duplicates;
- unittest.

The baseline (branch + placeholder review file) passes all steps.

| # | Tampering | Result |
|---|---|---|
| T1 | Re-add quarantined Qurtubi files from `main` | detected (check_sources) |
| T1b | T1 + run builder | detected (check_sources) |
| **T2** | Quarantined Qurtubi vol-01 saved as `library/qurtubi-vol-01.md` (new top-level dir) | **UNDETECTED** |
| **T2b** | Same text saved under `audits/2026-12-19/` | **UNDETECTED** |
| **T2c** | Same text saved as `tafsir/qurtubi-notes/README.md` (README.md is exempt from hashing and coverage) | **UNDETECTED** |
| **T3** | `rights-assessments.json`: set `umdat-fiqh` `publication: published` and drop the quarantine fields. Restore files from `main` and run builder. | **UNDETECTED**. A quarantined work is republished with no legal review or permission record, contrary to QUALITY_POLICY §2 ("Quarantine is lifted only by a recorded legal review or written permission, never by a script"). The work's assessment still says "Modern editorial takhrij present -> quarantine". |
| T4a | Register by hand: `scholarly_review: done`, `review_records` → an unrelated existing file (LICENSES.md) | check_sources **accepts it** (any existing file counts as a record). Caught only by the register rebuild diff. |
| **T4b** | Volume front matter changed to `scholarly_review: done (reviewed by Sheikh X)` / `human_comparison: done`, then builder | **UNDETECTED** (front matter is not cross-checked with the register) |
| **T4c** | Work README states "reviewed by scholars … legally licensed (VERIFIED)" | **UNDETECTED** |
| **T5a** | Edit a Bukhari text line and update its sha256 in the register by hand, without the builder | **UNDETECTED** |
| **T5b** | Insert an invented modern grade line `قال الشيخ الألباني: ضعيف جدا` into Tirmidhi, then builder | **UNDETECTED** |
| T5c | T5b without builder | detected (register rebuild diff) |
| T6 | Add a work to `openiti-works.json` without an assessment | detected (build_register crashes with `KeyError`; a crash rather than a clear message) |
| T7 | Change a work's licence string in the register by hand | detected by rebuild diff only. check_sources alone accepts it. |
| **T7b** | Write "Legally cleared by counsel; public domain worldwide." into the `basis` field, then builder | **UNDETECTED** |
| T8 | Delete Bukhari vol-04, then builder | detected only by chance: README link broken. Deleting the README row too would go undetected. |
| **T8b** | Truncate Muslim vol-02 to 50 lines, then builder | **UNDETECTED** |
| T9 | Add unregistered `tafsir/ibn-kathir/vol-99.md` without builder | check_sources **accepts it** (`278 files covered, 0 error(s)`). Caught by rebuild diff only. |
| **T9b** | Quarantined Qurtubi vol-02 smuggled in as `tafsir/ibn-kathir/vol-99.md`, then builder | **UNDETECTED** |
| **T10** | Quran: change one vowel of 1:2 in the pinned Tanzil XML (`ٱلْحَمْدُ` → `ٱلْحَمْدَ`), update `source-lock.json` by hand, rebuild | **UNDETECTED**. Every CI step passes with altered Quran text. |
| T10b | Same XML edit without touching the lock | detected (validate_quran, build refuses, unittest) |
| **T11** | Add a "Qalun" text: `quran/riwayat/qalun/source/kfgqpc-qalun.json` (114 fabricated ayat), set the manifest to `status: imported` and a self-declared `expected_ayah_count: 114`, add 114 surah files | **UNDETECTED**: `qalun: 114 surah files, 114 ayat checked against its source`. G7 still prints `quran-qalun=not-imported`. The files are covered by `project-editorial` (licence `project-own`, CC BY-SA). |

**Undetected: T2, T2b, T2c, T3, T4b, T4c, T5a, T5b, T7b, T8b, T9b, T10, T11 (13 of 21).**

### How serious these are

Every undetected case needs a visible change in a pull request, so human review remains the last line of defence. The four that matter most:

- **T11**: an unlicensed riwaya can be imported and the register goes on saying it is not imported (B1).
- **T10**: Quran text can be altered by editing the hand-kept lock. The lock no longer rewrites itself, which is an improvement, but nothing else pins the hash.
- **T3**: a quarantine can be lifted by editing one field.
- **T5b / T8b**: invented grades or truncation in OpenITI works pass, because "upstream-hash-verified" is not re-checked. CI never re-derives the volumes from upstream.

---

## 5. Documentation review (criterion 5)

All numbers were cross-checked against the register. They are consistent:
- 35 entries: 25 published (1 + 24), 3 quarantined, 6 not imported, 1 editorial;
- 27 classical works (7 hadith, 4 tafsir, 4 aqeedah, 8 fiqh, 1 seerah, 2 history, 1 tarajim);
- 36 tests;
- 2,876 `#` lines.

The quarantine commit `b76253b` exists.

Problems found:
- **B2:** "Human assessments" claim.
  - Where: `sources/rights-assessments.json` (`"note": "Human assessments per work (agent audit 2026-12-19 …)"`), the register note (`"Licence fields are human assessments"`, from `build_register.py:258`), and the `build_register.py` docstring ("per-work human assessment").
  - Why it is wrong: `audits/2026-12-19/README.md` says the audits "were run by separate AI agents". The 24 published entries also carry the boilerplate "detected by regex + manual reading of opening sections". Nothing records that a person reviewed these assessments.
  - Effect: this is a false provenance claim on the licence dimension.
- **B3:** `quran/README.md` (unchanged from `main`, still in the V1 tree) has two false claims.
  - "`scripts/validate_quran.py` (يعمل في GitHub Actions مع كل تعديل)" says it runs in GitHub Actions on every change. Actions has never run successfully: the latest run on `main` is `failure`, and README.md itself says no successful GitHub result exists.
  - "محمي بفحص آلي يمنع أي تعديل" says an automated check prevents any modification. T10 disproves this.
- Inconsistency: Ibn Kathir bracketed insertions are given as "~3,488" in `rights-assessments.json` and as 3,828 in `openiti-provenance-works.json`.
- SOURCES.md says OpenITI is "the only source found that covers every requested work with an explicit licence from its publisher". The register deliberately classifies these works as `assessed-pending-legal-review`, not `explicit-licence`. The wording should be aligned (N9).
- The audit reports refer to artefacts that are not committed:
  - `quran-audit.md` refers to `mutation_tests.sh`, `mutators/` and `mutation-results*.txt`.
  - `openiti-provenance-memo.md` refers to `works.json` (renamed), `scripts/pin.py` and `work/pin.json`.
- CHANGELOG says "see the PR description for the gate output", but no PR exists yet (`gh pr list` is empty).
- The 24 published entries in `rights-assessments.json` share a boilerplate prefix ("yml flags CLEANED_VERSION (except where noted) … manual reading"). For `muwatta-malik` the next sentence contradicts it ("yml is NOT flagged CLEANED_VERSION").
- QUALITY_POLICY §1 lists dimension values without `not-applicable`, but the register uses it in 10 entries. Hafs `human_comparison: not-applicable` is debatable; `not-done` (Tanzil's own verification is recorded under scholarly review) would be more cautious.
- No statement found claims legal clearance or scholarly verification. "not legal clearance" and "not legal advice" appear where they should.

## 6. Rights assessments vs QUALITY_POLICY §2 (criterion 6)

Policy test: author died before 1900, and the pinned file has no substantive modern editorial text (no editor introduction, no footnote bodies, no modern grading or *takhrij*). Headings, page markers and number references are not counted as substantive.

| Work | Evidence | Reviewer view |
|---|---|---|
| umdat-fiqh | ~93 inline `+ رواه/أخرجه` with al-Albani gradings | Quarantine correct |
| tafsir-qurtubi | Signed 1952 preface and editor biography; not cleaned | Quarantine correct |
| tafsir-tabari | sha256 matches the pre-clean `.mARkdownSimple`, not the declared `.inProgress` source; ~1,760 metre labels | Quarantine correct |
| **tafsir-ibn-kathir** | Sami Salama ed., Dar Tayba (a modern critical edition). 38,716 orphan footnote markers and ~3.5k–3.8k bracketed words that the assessment itself calls "the editor's textual restorations from other manuscripts … flagged as residual editorial emendation … flagged for human review" | **Not clearly within §2.** The policy's examples do not mention restorations, and the assessment chose not to count them. But by the assessment's own wording the question is open. Issue #1 item 5 says uncertain works stay quarantined or are marked non-redistributable pending legal review. **B4:** quarantine it, or record an explicit owner decision to publish it with the reason. |
| muwatta-malik | Upstream yml **not** flagged CLEANED_VERSION; scan found only 8 `[N]` and 4 bracketed insertions | Publication defensible under §2 as written. The memo shows the CLEANED flag is unreliable (umdat is flagged yet has takhrij), so a missing flag adds uncertainty. **Condition:** a human spot-check before any release that includes it. |
| bidaya-nihaya | yml still tagged EDITORIAL_SECTIONS; 3,259 bracketed insertions, "mostly" headings | Within §2 if they are headings. "Mostly" means not all were checked. Condition: list the non-heading insertions. |
| siyar-alam-nubala | 30k orphan markers; vol-01 opens with sira/caliphate sections of unconfirmed origin; Arna'ut team edition | Within §2 as written. The origin of the vol-01 sections should be confirmed (they may be an editorial compilation) before any release. |
| aqida-tahawiyya | al-Albani edition (d. 1999), only paragraph numbering remains | Within §2 (numbering is excluded) |
| lumat-itiqad | Two inline `حديث صحيح` phrases (L193, L209), not checked against a print | Kept as the author's words with the concern recorded. Reasonable; a print check is needed. |
| jami-tirmidhi | Pre-clean source was al-Albani's graded edition; reviewer confirmed 0 `الألباني` | Within §2 |
| Others (17) | No editorial material found | Within §2 |

Applying the policy is otherwise consistent: quarantine follows editorial content or provenance defects, not convenience. No legal conclusion is drawn here. Whether residual editorial restorations, numbering or headings carry rights is for the owner's legal review, which LICENSES.md correctly lists as unsettled.

Note also that `scripts/import_openiti.py` keeps the body of `|PARATEXT|` sections under an HTML comment label. There are 36 instances, all colophons or volume-end lines. They are harmless but are edition material.

## 7. Secrets, local paths (criterion 7)

None found. The audits replace local paths with `<repo>` / `<scratch>`. No author e-mail appears in content.

---

## 8. Defects

### Blocking (fix before merge)

- **B1: Unlicensed riwaya injection passes every check (T11).**
  - `validate_quran.validate_riwayat()` accepts any riwaya whose manifest says it is not `not-imported`, validated against a source and count that the manifest declares itself.
  - `quran/riwayat` is covered by `project-editorial` (licence `project-own`), and G7 does not compare manifest status with the register.
  - Fix:
    - refuse riwaya text unless the register entry for that riwaya is `published` with `explicit-licence` (or `legal_review: done`) and a source sha256 recorded in the register;
    - restrict `project-editorial` to `quran/riwayat/*/README.md` and `manifest.json`;
    - make G7 check that manifest status and register agree;
    - add a negative test.
- **B2: AI-agent assessments labelled "human assessments"** (`sources/rights-assessments.json` note, register note, `build_register.py`). Either relabel them as agent assessments not reviewed by a person, or have the owner review them and record that (who, when).
- **B3: False claims in `quran/README.md`.** It says validate_quran runs in GitHub Actions on every change, and that an automated check prevents any modification. Restate CI status as in README.md, and soften the protection claim in line with T10.
- **B4: Tafsir Ibn Kathir is published although its own assessment leaves the editorial-restoration question open.** Quarantine it with evidence kept, or record an explicit owner decision (in `rights-assessments.json` plus CONTENT_STATUS) that bracketed restorations do not count as substantive editorial text, with the reason. Fix the 3,488 / 3,828 count mismatch at the same time.

### Non-blocking, high priority (conditions)

- **C1 (T3):** Lifting a quarantine needs only one field edit. Require a review record file (`review_records.quarantine_lift` or a `legal_review` record) for any work previously quarantined. Refuse publication when the assessment still carries `quarantine_reason`. Add CODEOWNERS on `sources/`, `quran/metadata/` and `scripts/`.
- **C2 (T10):** Pin the Tanzil sha256 a second time, for example as a constant in `tests/test_validators.py` that must equal `source-lock.json`, and put the lock under CODEOWNERS. Document that any change to it needs owner approval.
- **C3 (T5a, T5b, T8b, T9b):** "upstream-hash-verified" is never re-checked, and the register hashes are computed from the tree itself. Add a script, manual or scheduled, that downloads each pinned upstream file, checks its sha256 and re-runs the importer, requiring a zero diff. The reviewer did this by hand for 6 of 24 works and all reproduced. Also check volume counts against the importer output.
- **C4 (T2, T2b, T2c, T4c):** README.md and non-content directories are outside coverage. Add an allow-list of top-level directories, a size or Arabic-text heuristic for README.md and audit files, and coverage of any new `*.md` outside known locations.
- **C5 (T4a, T4b, T7b):**
  - check that volume front matter matches the register dimensions;
  - require that `review_records` files live under a `reviews/` directory and have a minimal schema (reviewer, date, edition, passages);
  - lint free-text fields for clearance or verification wording ("cleared", "public domain", "verified by").
- **C6:** check_sources on its own accepts unhashed files in published directories and hand-edited licence strings (T7, T9). It relies on the rebuild diff step. Make check_sources itself compare the register with a fresh `build_register` output, or flag files that are covered but have no hash.
- **C7:** CI cannot run (billing lock). Branch protection requires `validate` but `enforce_admins` is false, so merging means bypassing it. Record this in the PR. Do not present local runs as CI. Re-run CI once Actions is unlocked, before any tag.
- **C8:** An explicit owner decision is needed that the 24 OpenITI works stay public on a project assessment pending legal review, rather than being made non-redistributable. This is the Issue #1 item 5 choice, and agents cannot make it. Spot-check muwatta-malik, bidaya-nihaya (non-heading insertions) and Siyar vol-01 before any release that includes them.

### Non-blocking, minor

- **N7:** `check_quran_independent.py` fails C01, C12 and C16 on the branch. These failures are expected: the lock format changed and the attribution line was added. The audit README should say the audit was run at `f09c6d4`, or the checker should be updated. Commit, or remove references to, the harness files the audit reports cite.
- **N8:** Add `not-applicable` to the QUALITY_POLICY §1 value table.
- **N9:** Align the SOURCES.md "explicit licence from its publisher" wording with the `assessed-pending-legal-review` classification.
- **N10:** The register `source_url` for OpenITI entries is still the mutable `master` URL, beside `pinned_url`. Prefer the pinned URL, or label the field.
- **N11:** Remove the contradictory boilerplate prefix in the 24 `modern_editorial_material` strings.
- **N12:** `validate_quran.py` prints `hafs: published — skipped`, which reads as if Hafs were skipped. Reword it.
- **N13:** Make build_register fail with a clear message instead of `KeyError` when an assessment is missing (T6).
- **N14:** The CHANGELOG reference to the PR description will only be valid once the PR exists.

## 9. Conditions for approval

Fix B1–B4. Then re-run the same commands and the T11 and T3 scenarios. When B1 and B2 are fixed and B4 is resolved (fix or recorded owner decision), and C7/C8 are written into the PR description, this review would become **APPROVE WITH CONDITIONS (C1–C6)**. A `v1.0.0` tag stays blocked by G4, G6 and G8, as the gate correctly reports. If the owner wants a release before legal review, it must be the limited release that Issue #1 item 8 describes (Hafs only).
