# Review of data structure, sources and licences (2026-12-23)

Read-only review of commit `851d9b6` by an AI agent. It is not a legal or scholarly review, and it draws no legal
conclusion. Nothing listed here was fixed. Line numbers are those of that commit.

Severity: **high** = quarantined text or Quran text affected; **medium** = a rule or record cannot work as written, or a
licence statement contradicts another; **low** = wrong or stale detail; **info** = for the record.

## Findings

| # | Severity | Fact | Proposed fix | Owner? |
|---|---|---|---|---|
| D1 | high (known) | The texts of the quarantined works are absent from this tree but still in the tip of `main`: `f09c6d4` (local copy of `origin/main`) holds 166 `vol-NN.md` files. `LICENSES.md:46` names only commit `b76253b` on `main` and commits of `v1-trust-audit`. `audits/2026-12-23/README.md` already lists this as open | Merge #2 (removes them from the tip, not from history). Until then, `LICENSES.md:46` could also say that the current tip of `main` holds them | Yes: merge, wording |
| D2 | medium | A completed legal review cannot be recorded. `QUALITY_POLICY.md` and 23 of the 27 `required_action` entries (repeated in `CONTENT_STATUS.md`) ask for `legal_review: done` in the register; the other four ask for "a recorded legal review". But `scripts/build_register.py:115` writes `not-done` for every OpenITI work, as it does `human_comparison` and `scholarly_review`, and it never writes `review_records`, which `scripts/check_sources.py` requires. A hand edit of the register is overwritten by the next build | Let the builder read `legal_review`, the two review dimensions and `review_records` from `sources/rights-assessments.json`, defaulting to `not-done`; add a test with a synthetic review | No for the code; yes for any real review |
| D3 | medium | The licence of the Quran metadata is stated in three ways: `LICENSES.md:8` and `engine/DATA_SOURCES.md:8` say `cc-by`, no version stated (this matches the source file); `quran/metadata/surahs.json:6` (from `scripts/build_quran.py:153`) says CC BY 3.0 and links the *text* licence for a file built from text and metadata; the register entry `quran-hafs-uthmani` (`scripts/build_register.py:52`, `:61`) covers `quran/metadata` with "CC BY 3.0 — verbatim copies only" | Give text and metadata separate licence fields in `surahs.json` and in the register | Yes: wording, and `quran/` is a protected path |
| D4 | medium | `LICENSES.md` has no row for `sources/` (4 files, with bibliographic data and assessments). Already open in `audits/2026-12-23/README.md` | Add a row | Yes: which licence |
| D5 | low | `LICENSES.md:10` puts all of `audits/` under CC BY-SA 4.0, while `:11` puts scripts under MIT by path. `audits/` holds 33 `.py` and `.sh` files, so audit code falls under the text licence | Say explicitly which licence audit code has | Yes |
| D6 | low | `.gitignore` is in no row of `LICENSES.md`. There is no `LICENSE` file at the root (only `engine/LICENSE`), and the files in `scripts/` have no SPDX line | Name the file in a row; optionally add SPDX lines to `scripts/` | Yes: root file |
| D7 | low | The register says "see licence_evidence.concerns" for all 27 OpenITI works (`scripts/build_register.py:101`), but `concerns` is empty for 18 of them, so the pointer leads nowhere. The general limits are in `LICENSES.md` | Point to `LICENSES.md`, or fill `concerns` with the general limits | No |
| D8 | low | `SOURCES.md:10` says a secondary OpenITI version was used for the Muwatta. `sources/openiti-works.json` marks two works `sec`: `muwatta-malik` and `tafsir-qurtubi` (`:393`) | Name both | No |
| D9 | low | Hadith gradings: `hadith/README.md:5` (from `scripts/build_register.py:282`) says modern gradings cannot legally be republished, an unqualified legal statement; `SOURCES.md:39` says there is no licensed dataset. `RESEARCH_BACKLOG.md:17` says HadeethEnc permits use with credit under its own terms, to be confirmed | Replace by "no dataset with a confirmed licence has been imported" in the generator and in `SOURCES.md` | Yes: legal wording |
| D10 | low | `ROADMAP.md:25-26` calls the count of 6,214 ayat for Qalun and Warsh "to be confirmed from the source". `quran/riwayat/qalun/README.md:11`, `quran/riwayat/warsh/README.md:11` and `audits/2026-12-19/riwayat-research.md:12` say it was computed from the KFGQPC files | Say "computed from the files on 2026-12-19; to be checked again at import" | No |
| D11 | low | `CHANGELOG.md:49` gives an "83-case" test suite. `tests/test_validators.py` alone now has 107 test methods | Drop the number or date it | No |
| D12 | low | `tafsir/saadi/README.md:6` calls the OpenITI file "the only available digital copy". Nothing in the repository supports "only" | "the copy examined" | No |
| D13 | info | `source_url` of all 27 OpenITI works points to the moving branch `master`; the pinned address is `provenance_detail.pinned_url`. For `tafsir-tabari` they name different files, which its quarantine reason already records | Rename to `upstream_page`, or note that only `pinned_url` is evidence | No |
| D14 | info | The sha256 of the Quran XML is written in nine files under `engine/`, `quran/`, `sources/` and `tests/`, some of them by hand. They agree today. `engine/DATA_SOURCES.md:7` and `engine/OPERATIONS.md` are not compared by `engine/provenance.py` | Link to `source-lock.json` in documents instead of repeating the value | No |
| D15 | info | The QAC word-count comparison is stated twice: `engine/DATA_SOURCES.md:31` and `engine/MORPHOLOGY.md:22`. They agree | Keep one, link from the other | No |

## Counts that were checked and agree

* Register: 35 entries = 1 published, 27 quarantined, 1 editorial, 6 not imported, as in `CONTENT_STATUS.md`, `README.md`,
  `SOURCES.md` and `LICENSES.md`.
* The same 27 ids are in the register, `sources/openiti-works.json` and `sources/rights-assessments.json`; the upstream
  sha256 values and destinations agree, and every `pinned_url` contains its `pinned_commit`.
* 23 works last published at `23535ce`, 3 at `f09c6d4`, 1 at `02dad7f`; 166 files in all.
* 26 works are recorded as matching OpenITI release v2025.1.9. The exception is `tafsir-tabari`, as its reason states.
* 72 quotes in 36 questions, as stated in `LICENSES.md` and `engine/DATA_SOURCES.md`; the six pinned evaluation packages match
  `engine/eval/requirements.lock`.
* 114 surahs and 6,236 ayat: text equal, byte for byte, in the XML, a freshly built index, `quran/surahs/` and
  `quran/quran-full.md` (`python3 -m engine.provenance --all`).
* Commit ids of 7, 8 or 40 characters written in backticks in Markdown files outside `quran/surahs/` resolve in this
  repository, except `b775434`, which is an OpenITI commit.

## Is quarantined text reachable?

* **In this tree: none found, by path.** None of the 166 `last_published` paths is tracked, and no destination folder of the
  27 works exists. A search of the `audits/` folders after 2026-12-19 for runs of Arabic words found only short phrases.
* **On `main`: yes**, see D1. **In the git history: yes**, as `LICENSES.md:46` says.
* The register keeps pinned upstream URLs, from which the texts can be fetched. This is intended (`QUALITY_POLICY.md` §2).

## Not checked

* The content-based leak check (`scripts/check_sources.py`) has no recorded result here: it was started once, the host was
  overloaded, and no verdict was captured. It belongs to the postponed tests.
* No URL was opened and nothing was downloaded, so licence pages and upstream files were not compared with today's web.
* Older audit reports (`audits/2026-12-19` to `audits/2026-12-21`) were not reviewed line by line; they are dated records.
* The licences recorded for evaluation packages and models were not checked against their publishers.

## Independent review of `engine/provenance.py` and of this file, and the responses

An independent AI agent reviewed `0f6af92` and asked for changes. Every finding was accepted.

| Finding | Severity | Response | Commit |
|---|---|---|---|
| M1. An altered ayah shown in a Markdown file was VERIFIED when the true line stood in a comment and the recorded file hash was changed to match; so were an added line without an anchor and an altered basmala | medium | The whole file is compared with a fresh rendering by `scripts/build_quran.py` (imported by path, not changed) from the pinned XML files; `--all` does this for every generated file | `2d1d6fa` |
| M2. An altered ayah stored in the `text_sha256` field was printed | medium | Expected, found and stored values are shown only if they are hashes, versions, numbers or fixed words. SQLite error messages, which can quote damaged text, are reduced to the error type | `0b51ccb` |
| L1. Tracebacks for a BLOB hash, a deleted ayah, BLOB text and a very long anchor number; an outdated index exited 2 | low | A `FAILED` record and exit code 1 | `2d1d6fa` (anchor), `0b51ccb` |
| L2. Altered derived index data, stored basmala or metadata XML were VERIFIED when all records were changed to match | low | Basmalas and the metadata XML (pinned in `engine/provenance.py`) are checked in every record. `--all` rebuilds the index and compares; for one ayah or a report this is too slow and is disclosed instead | `6322d84` |
| Info. Extra fields, `matches: []`, an altered query or mode and a total that is too high passed in a response | info | Unknown fields, empty matches, unknown modes and totals above 6,236 are refused. An altered query and a wrong total below that are not detected; they stand under `claims` and in `not_checked` | `ba9750f` |
| Info. Responses of the later modes `ranked` and `modern` | info | Reference, text, sha256 and spans are verified; the rest is named as not checked. Other modes are refused | `ba9750f` |
| Tests did not notice the removal of the metadata hash, licence or index notice checks; the test file was slow | info | One test per check; the untouched index's digest is computed once | `2d1d6fa`, `6322d84` |
| D2 above said "every" `required_action` | low | Corrected: 23 of 27 | this commit |

The reviewer confirmed the fixes of M1, M2, L1 and L2 and reported four more findings. All were accepted.

| Finding | Severity | Response | Commit |
|---|---|---|---|
| N1. Text placed in the register's source or licence fields, or in the Quran row of `LICENSES.md`, was printed with VERIFIED | medium | Both are compared with copies pinned in `engine/provenance.py`; only the pinned copies are printed. A reviewed change of those records now needs the same change there | `0c9ceec` |
| N2. `--all` gave a traceback for a malformed `source-lock.json` and for a full disk | low | Malformed lock: `FAILED`, and the rebuild is `NOT_RUN`. No room for the temporary index: exit code 2 with a message | `780897c` |
| N3. With `TMPDIR` inside the repository a correct tree was `FAILED` | low | Refused with a message, exit code 2 | `780897c` |
| N4. `rank_notice` and `spelling_notice` were not compared; `unmatchable_words` was not named as unchecked; an added `quran/surahs/115.md` passed `--all` | low | Both notices must equal the modules' constants; the unchecked fields of both modes are named; anything extra in `quran/surahs/` fails `--all` | `4874c84` |

`tests/test_engine_provenance.py` has 35 tests after this round. The answers to N1 to N4 have not been reviewed again yet.
