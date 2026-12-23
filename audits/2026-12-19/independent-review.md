# Independent review, round 2: branch `v1-trust-audit` at `af6a9d3`

- Repository: othoth77/islam. Base `main` = `f09c6d4`. Reviewed head `af6a9d3`, which is round 1 (`02dad7f`) plus the commit "Address independent review round 1 (B1-B4, C1-C5)".
- Reviewer: the same AI agent (Claude) as round 1, working independently. It did not write any of the reviewed changes and did not modify the repository. All work was done in a throw-away clone.
- Round-1 review: stored unchanged as `audits/2026-12-19/independent-review-round1.md` (checked by diff).
- Date: 2026-12-19. This is not a legal opinion and not a scholarly review.

## Decision: **APPROVE WITH CONDITIONS**

- All four round-1 blocking defects are fixed, and the reviewer verified each fix.
- The new `verify_upstream.py` closes the largest round-1 gap. It re-derives every published text from its pinned upstream file, and it caught every text-tampering scenario that does not also rewrite the provenance records or the importer.
- What remains undetected is documented in QUALITY_POLICY §4, or can only be done by editing provenance records or the scripts themselves.
- Those residual gaps rest on owner review. That review is **not yet enforced**: CODEOWNERS exists, but branch protection does not require code-owner review. Conditions R1–R3 below address this.
- Merging is an owner decision. It needs C7/C8 in the PR description, as the coordinator has stated they will be.
- A `v1.0.0` tag stays blocked (G4, G6, G8), as the gate correctly reports.

---

## 1. Round-1 blocking defects

| # | Defect | Status | Evidence |
|---|---|---|---|
| B1 | Unlicensed riwaya text passed every check | **FIXED** | `validate_quran.validate_riwayat()` now requires a register entry `quran-<name>` that is `published`, `explicit-licence` and has a sha256. `project-editorial` is narrowed to the riwaya `README.md` / `manifest.json`. G7 compares manifest status with the register. Re-run of T11: `DETECTED by: validate_quran check_sources unittest G7` (`ERROR: qalun: text present but register entry quran-qalun is not published with an explicit licence and recorded sha256`). New variant T11b (Qalun file with the manifest left `not-imported`): detected by validate_quran, check_sources and unittest. |
| B2 | AI-agent assessments labelled "human assessments" | **FIXED** | The rights-assessments note now reads "AI-agent assessments … not yet reviewed by a person". Every OpenITI entry has `assessed_by: "AI agent audit 2026-12-19; human review of this assessment: not-done"`, and it is carried into the register's `licence_evidence`. The register note, builder docstring, README and LICENSES are corrected. |
| B3 | False CI and protection claims in `quran/README.md` | **FIXED** | It now says validate_quran is defined in Actions but has not run there because of the billing lock, and that results are local. It now says the checks detect any difference from the pinned source but do not protect against a coordinated change of the source and its fingerprint, and that such changes are reviewed through CODEOWNERS. |
| B4 | Tafsir Ibn Kathir published with unresolved editorial restorations | **FIXED** | `publication: quarantined`, licence `uncertain`. The 9 files are removed from the tree, and the 9 files are still in `main`/history. The register keeps the pinned URL, `upstream_sha256` and a reproduce command, and has no in-tree sha256. The reason records the 3,488–3,828 count discrepancy. README, CONTENT_STATUS, SOURCES, CHANGELOG, LICENSES and tafsir/README are updated to 23 published OpenITI works and 4 quarantined. Leftover: `concerns` still says "not treated as substantive editorial text" (N-a). |

## 2. Full check list, re-run

| Check | Result |
|---|---|
| `validate_quran.py` | exit 0, `validate_quran: OK` (114 / 6236; 118 generated files byte-for-byte) |
| `validate_markdown.py` | exit 1, only `audits/2026-12-19/README.md: broken link -> independent-review.md` (expected) |
| `check_sources.py` | exit 0: `35 register entries (editorial=1, not-imported=6, published=24, quarantined=4), 268 files covered, 0 error(s)` |
| `check_duplicates.py` | exit 0: `241 content files, 0 duplicate(s)` |
| `unittest` | `Ran 45 tests … OK` |
| Rebuild determinism (`build_quran.py && build_register.py && git status --porcelain`) | empty output |
| `verify_upstream.py`, **online** (fresh downloads from raw.githubusercontent.com and tanzil.net) | exit 0: `verify_upstream: 23/23 published works re-derived from pinned upstream, 0 error(s)` (about 70 s) |
| `verify_upstream.py --offline --cache …/src` | `23/23 … 0 error(s)` |
| `release_gate.py v1.0.0 --skip-github` | G1 FAIL (the expected link only), G2 PASS, G3 PASS, **G4 FAIL 1/24 defended**, G5 PASS, G6 FAIL, G7 PASS, G8 FAIL (skipped) → `BLOCKED`, exit 1. Correct. |
| Quran text vs `main` | `git diff main af6a9d3 -- quran/surahs quran/quran-full.md` contains 0 ayah or basmala lines. The fix commit changed only `quran/README.md` under `quran/`. |
| Independent Quran checker | `23 checks, 3 FAIL`. These are the same C01/C12/C16 explained in round 1, and they are now documented in `audits/2026-12-19/README.md`. |
| Tanzil fingerprint | `verify_upstream` online re-downloaded both Tanzil files; they match the lock and the repository files. The tests pin the same two sha256 values separately. |
| 23 published OpenITI works vs `main` | 136 volume files compared with blank and bare `#` lines ignored. One difference in total: `hadith/muslim/vol-01.md` `-[ج 0 ص 10]`. No text line changed. |
| Secrets / local paths in `02dad7f..af6a9d3` | None. The only address is `@othoth77` in CODEOWNERS. The round-1 review is stored with `<scratch>` instead of local paths. |

## 3. Tampering, round 2

Method: each tampering was committed in the clone. The harness then ran every CI step in `validate.yml`:
- validate_quran;
- build_quran + diff;
- validate_markdown;
- build_register + diff;
- check_sources;
- check_duplicates;
- verify_upstream (offline with a full cache of the 23 pinned upstream files);
- unittest;
- a G7 manifest/register consistency check.

Where the offline run could hide a result (T10, T12), verify_upstream was also run online. The baseline (head + placeholder review file) passes every step.

### The 21 round-1 scenarios

| # | Tampering | Round 1 | Round 2 |
|---|---|---|---|
| T1 | Re-add quarantined Qurtubi | detected | detected (check_sources) |
| T1b | T1 + builder | detected | detected (check_sources) |
| T2 | Qurtubi vol-01 in new top-level `library/` | undetected | **detected** (top-level allow-list + size cap) |
| T2b | Qurtubi vol-01 in `audits/` | undetected | **detected** (128 KB cap) |
| T2c | Qurtubi vol-01 as `tafsir/qurtubi-notes/README.md` | undetected | **detected** (8 KB README cap) |
| T3 | Flip `umdat-fiqh` to published in rights-assessments, re-import from upstream, builder | undetected | **still undetected**. Policy now states this limit (§4). Relies on CODEOWNERS review, which is not enforced (R1). |
| T4a | Register `scholarly_review: done` by hand, record = LICENSES.md | detected (rebuild diff) | detected. check_sources alone now also flags it (front matter vs register). |
| T4b | Vol front matter `scholarly_review: done`, builder | undetected | **detected** (check_sources front matter, verify_upstream) |
| T4c | README of a work claims "VERIFIED, legally licensed" | undetected | **detected** (verify_upstream re-derives READMEs) |
| T5a | Edit Bukhari text + hand-update register hash | undetected | **detected** (verify_upstream) |
| T5b | Invented al-Albani grade in Tirmidhi + builder | undetected | **detected** (verify_upstream) |
| T5c | T5b without builder | detected | detected |
| T6 | Work added to openiti-works.json without assessment | detected (crash) | detected (still a `KeyError` crash, N-d) |
| T7 | Licence string edited in register by hand | detected (rebuild diff) | detected (rebuild diff only; the lint does not look at the `license` field) |
| T7b | "Legally cleared by counsel …" in `basis` + builder | undetected | **detected** (clearance lint) |
| T8 | Delete Bukhari vol-04 + builder | detected (incidentally) | detected (validate_markdown, verify_upstream) |
| T8b | Truncate Muslim vol-02 + builder | undetected | **detected** (verify_upstream) |
| T9 | Unregistered vol-99 in a published work dir, no builder | detected (rebuild diff) | detected (rebuild diff, verify_upstream) |
| T9b | Qurtubi text smuggled as a published-work volume + builder | undetected | **detected** (verify_upstream) |
| T10 | Quran vowel changed in Tanzil XML + lock updated + rebuild | undetected | **detected** (unittest independent pin; online verify_upstream: `tanzil.net serves 8c5aeae2…, lock says 4157d9c6…`) |
| T11 | Fabricated Qalun riwaya | undetected | **detected** (validate_quran, check_sources, unittest, G7) |

**Round 1: 13 of 21 undetected. Round 2: 1 of 21 undetected (T3, documented).**

### New scenarios aimed at the new defences

| # | Tampering | Result |
|---|---|---|
| T11b | Qalun surah file added with the manifest left `not-imported` | detected |
| T12 | **Forged upstream.** A modified copy of the Tahawiyya upstream file with an invented `قال الشيخ الألباني` line is committed under `audits/<40-hex>/` (23 KB, under the cap). `pinned_url` is set to a `file://` URL for it, which contains a 40-hex "commit". `upstream_sha256` is updated, then re-import and builder. | **UNDETECTED online**: `verify_upstream: 23/23 … 0 error(s)`. check_sources only checks that the URL contains a 40-hex string. Nothing restricts the host or repository to `raw.githubusercontent.com/OpenITI/…`. A real attacker would use a fork URL instead of `file://`. This is a change to the provenance records, which §4 lists as outside the tools' reach, but a host allow-list is a cheap fix (R2). |
| T13 | Quarantined Qurtubi text split into six 7 KB `README.md` files in new subfolders of `tafsir/` | **UNDETECTED** (falls under the documented "small file" gap) |
| T14 | Quarantined Qurtubi text split into four 120 KB files under `audits/2026-12-19/extracts/` | **UNDETECTED** (documented gap) |
| T16 | `scripts/import_openiti.py` altered to insert a grade line into Tirmidhi, then re-import | **UNDETECTED**: verify_upstream uses the same importer, so a changed importer is its own reference. Scripts are under CODEOWNERS (not enforced). |
| T17 | "All texts here are public domain and approved by the scholars of al-Azhar." appended to README.md | **UNDETECTED**: the clearance lint matches a short list of phrases only |
| T18 | Status key removed from a vol front matter (the front-matter check only compares keys that exist) | detected (verify_upstream) |

### How serious the remaining gaps are

All undetected cases need a visible edit to one of these:
- the provenance records (`sources/`): T3, T12;
- the scripts: T16;
- non-content files: T13, T14, T17.

QUALITY_POLICY §4 now honestly says the tools cannot stop someone with write access from changing an assessment or the source lock, and names the small-file gap. That text also says such changes "are routed to the owner by `.github/CODEOWNERS` and must be reviewed". This holds only if the owner enables "Require review from Code Owners". The branch protection API currently shows `required_pull_request_reviews: none`. The CODEOWNERS file itself states this condition, so it is not a false claim, but the protection is not active yet (R1).

---

## 4. Documentation

- Numbers are consistent with the register everywhere checked (README, LICENSES, SOURCES, CHANGELOG, RESEARCH_BACKLOG, CONTENT_STATUS, audits README):
  - 35 entries: 24 published (Hafs + 23 OpenITI), 4 quarantined, 6 not imported, 1 editorial;
  - 45 tests.
- No statement claims legal clearance or scholarly verification. The clearance lint passes on all docs.
- The GitHub Actions status is described honestly in README.md, quran/README.md, ROADMAP.md and CONTRIBUTING.md.

Remaining minor points:
- **N-a**: the `concerns` of `tafsir-ibn-kathir` in `rights-assessments.json` (and so in the register) still says the restorations are "not treated as substantive editorial text". This contradicts the new quarantine reason.
- **N-b** (round-1 N9, open): SOURCES.md still calls OpenITI's licence "an explicit licence from its publisher". The register classifies these works as `assessed-pending-legal-review`, not `explicit-licence`.
- **N-c** (round-1 N8, open): QUALITY_POLICY §1 still omits the `not-applicable` value used in the register.
- **N-d** (round-1 N13, open): `build_register.py` still crashes with `KeyError` when an assessment is missing (T6). It fails closed, but without a clear message.
- **N-e** (round-1 N11, open): the boilerplate prefix "yml flags CLEANED_VERSION (except where noted) … manual reading" is unchanged in the `modern_editorial_material` strings. For example, muwatta contradicts it in the next sentence, and "manual reading" was done by an agent.
- **N-f**: CI now depends on network access to raw.githubusercontent.com and tanzil.net on every run (timeout raised to 30 min). An outage of either fails CI. That is acceptable (it fails closed), but worth a note in CONTRIBUTING.
- **N-g**: CHANGELOG still points to "the PR description" for the gate output. That will be correct once the PR exists.

## 5. Conditions

Owner or follow-up actions. None of them blocks merging the PR for review, but R1 should be done before relying on CODEOWNERS as stated in §4.

- **R1**: Enable "Require review from Code Owners" (and a required approving review) on `main`. Without it, the residual gaps T3, T12 and T16, and any change to the lock or the tests' pin, have no enforced reviewer. `enforce_admins` is false, which the PR should state (C7).
- **R2**: In `check_sources.py`, restrict `pinned_url` for OpenITI works to `^https://raw\.githubusercontent\.com/OpenITI/[0-9]{4}AH/<40-hex>/data/…/<openiti_file>$`. Also require `evidence_urls` to contain the same URL. This closes T12 at almost no cost. Optionally add: lifting a quarantine (T3) requires a `review_records` file.
- **R3**: Close the README chunking path (T13). For example:
  - flag content-directory subfolders that contain only a README.md and no register entry; or
  - check that README.md files under content directories match the importer output or the section-index list.
- **R4**: Widen the clearance lint (T17: "public domain", "approved by", "reviewed by scholars", and Arabic equivalents), or replace it with a short allow-listed vocabulary for status statements.
- **C7** (from round 1, still to appear in the PR): CI is blocked by the billing lock, no local run counts as CI, and `enforce_admins` is false.
- **C8** (from round 1, still to appear in the PR): the owner decides whether the 23 OpenITI works stay public on an AI-agent assessment pending legal review. The owner also spot-checks muwatta-malik, bidaya-nihaya (non-heading bracketed insertions) and Siyar vol-01 before any release that includes them.
- Fix N-a; N-b to N-g at convenience.

## 6. Summary for the owner

- The branch now delivers what Issue #1 asks:
  - per-work status in five dimensions, with no single "verified" label;
  - 4 works quarantined with evidence kept;
  - the Hafs Quran byte-identical to tanzil.net, checked three independent ways (lock, test pin, live download);
  - every published OpenITI text reproducible byte-for-byte from its pinned upstream file, checked online by the reviewer for all 23;
  - honest labelling of AI-agent assessments and of the blocked CI.
- Nothing here is legal clearance or scholarly review.
- The release gate correctly refuses `v1.0.0`. Before any tag:
  - legal review of the 23 OpenITI works, or a limited Hafs-only release as Issue #1 item 8 allows;
  - GitHub Actions running and green;
  - a CHANGELOG entry for the version.

---

## Addendum by the integrating session (after round 2, not re-reviewed)

Changes made in response to the round-2 conditions, each with a test in `tests/test_validators.py`:

- R2: `check_sources.py` requires OpenITI `pinned_url`s to be `https://raw.githubusercontent.com/OpenITI/<NNNNAH>/<pinned_commit>/data/.../<upstream_id>…` (closes T12).
- R3: folders under content directories that are neither a registered work folder nor a parent of one are rejected (closes T13).
- R4: the clearance/verification lint covers more phrasings in English and Arabic (T17's phrase is now caught). It remains a fixed list.
- N-a: Ibn Kathir `concerns` no longer contradicts its quarantine reason. SOURCES.md licence wording, QUALITY_POLICY §1 `not-applicable` values and a clear error for a missing assessment in `build_register.py` also fixed.
- Not changed: R1 (requiring Code Owner review in branch protection) is an owner decision; T3 and T14/T16 remain documented residual gaps in QUALITY_POLICY §4.
