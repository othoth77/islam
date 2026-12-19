# Independent audit: Quran (Hafs) in othoth77/islam

- Date: 2026-12-19
- Audited: local clone `<repo>`, HEAD `f09c6d4` (data under `quran/` has no uncommitted changes). The working tree also holds **uncommitted** edits by another session (`scripts/*.py`, `.github/workflows/validate.yml`, new `tests/`, `scripts/release_gate.py`, `scripts/check_duplicates.py`). Findings refer to HEAD unless marked "WIP".
- Nothing in the repository was edited. Every artefact is in this folder (`agentC/`).
- Independent checker: `check_quran_independent.py`. It was written from scratch and shares no code with `build_quran.py` or `validate_quran.py`. It parses the XML twice (pyexpat, then a raw byte regex; both parses must agree) and classifies every Markdown line. Full output: `run-output.txt`.
- Mutation harness: `mutation_tests.sh` (+ `mutators/`). Results: `mutation-results.txt` (HEAD scripts) and `mutation-results-wip-scripts.txt` (uncommitted WIP scripts overlaid).
- Downloaded evidence: `dl/` (Tanzil XML and licence page, KFGQPC zips, Quranpedia dumps).

## Summary

| # | Check | Result |
|---|---|---|
| 1 | 114 surahs, 6236 ayat, contiguous indices (XML and Markdown) | **PASS** |
| 2 | Every ayah byte-identical to the XML, in `surahs/*.md` and in `quran-full.md` | **PASS** |
| 3 | Nothing added or removed (every Markdown line accounted for; hash of the concatenated text identical) | **PASS** |
| 4 | No Unicode normalisation (5748 of the XML's ayat are not in NFC form; all kept as-is) | **PASS** |
| 5 | Ayah order canonical; end-marker number matches the ayah id | **PASS** |
| 6 | Basmala handling (faithful to the XML `bismillah` attribute; not a text change) | **PASS** |
| 7 | Sajda/juz/hizb/manzil/ruku/page metadata matches quran-data v1.0, and the sajdah sign in the text matches the 15 sajdas | **PASS** |
| 8 | Repo XML byte-identical to what tanzil.net serves today | **PASS** (once the right download options are known; see §4) |
| 9 | Tanzil notice in all 115 derived Markdown files, byte-identical to the XML header | **PASS** |
| 10 | Notice/attribution is *visible* to readers (source named + link to tanzil.net) | **WARN**: the notice sits inside an HTML comment, which GitHub does not render; `quran-full.md` has no visible link to tanzil.net |
| 11 | `surahs.json` carries attribution | **WARN**: it has no source or licence field (`structure.json` does) |
| 12 | The validator cannot be fooled | **FAIL** (HEAD): 6 of 10 tamperings pass `validate_quran.py`; 3 pass the whole CI (§6) |
| 13 | The download options that reproduce the source are documented | **FAIL**: they are not recorded anywhere in the repo (§4) |
| 14 | Validator has tests | **FAIL** at HEAD (none). WIP: an uncommitted `tests/test_validators.py` has 8 Quran tests, and all 8 pass locally |

The Quran **text itself is intact**: 6236/6236 ayat are byte-identical, there is no normalisation, and nothing was added or dropped. The failures are about the **guard rails**, not about the current content.

## 1. Structure and text (checker C03–C17)

- Parsing: the expat parse and the raw regex parse give identical results. The XML has no entities (`&` count 0), no CR and no BOM. `<aya>` carries no attributes other than `index`, `text` and `bismillah`.
- XML: 114 suras with indices 1..114, 6236 ayat, and every sura's aya indices run contiguously from 1..n.
- quran-data v1.0: per-sura `ayas` equals the count in the text XML for all 114 suras. Cumulative `start` offsets are consistent (total 6236). Sura names are identical in both files.
- `quran/surahs/001..114.md`: 6236 ayah lines in canonical order. None is missing, duplicated, extra, or placed in another surah's file. **0 texts differ** from the XML (raw UTF-8 bytes compared). Every end marker `﴿N﴾` equals the id, and front matter matches quran-data.
- `quran/quran-full.md`: 6236 ayat in canonical order and 0 differences.
- Every line was classified. There is **no** line other than front matter, the comment block, headings, surah anchors, the "مكية/مدنية — عدد آياتها" line, ayah lines and basmala lines.
- sha256 of the concatenated ayah texts is `c787f3002b99299f4481a0874912fb5c2da9ed17fa763da23a1acbdee1660f58`. It is the same for the XML, for `surahs/*.md` and for `quran-full.md`.
- Normalisation: 5748 ayat in the XML are not in NFC form, and every one is preserved un-normalised in the Markdown. Mutation T2 confirms that NFC-normalising one ayah is detected.
- Hygiene: no BOM, CR, ZWJ/ZWNJ/ZWSP, bidi controls or NBSP in any Markdown file. The only ASCII character in the ayah texts is the space, so Markdown has no metacharacters it could reinterpret.

## 2. Basmala (C06, C11, C16): PASS, not a text modification

- How the XML represents it: aya 1 of 112 suras (2–114 except 9) carries an attribute `bismillah="…"`. Sura 1 has no attribute, because its basmala **is** the counted ayah 1:1 (Kufi count). Sura 9 has none.
- There are **two variants** in the XML. 110 suras carry the same string as the text of 1:1. Suras **95 and 97** carry `بِّسْمِ …`, with a shadda on the bā' (U+0628 U+0651 U+0650 …).
- How the Markdown renders it: one line `<p class="basmala">…</p>` before ayah 1, in exactly those 112 suras. Each value is byte-identical to **that sura's own attribute**, including the 95/97 variant. It is unnumbered and not merged into ayah 1. No basmala was added to sura 9, and none was duplicated in sura 1. `quran-full.md` has exactly 112 such lines, also verbatim.
- Judgement against the Tanzil licence: the basmala string is part of the text data Tanzil distributes; it is in the XML as an attribute, and Tanzil's own viewer shows it the same way. Reproducing it verbatim, in a visibly separate unnumbered line, is reproduction of Tanzil-supplied content, not "changing" the text. The ayah texts themselves are untouched. One caution: a naive consumer reading the Markdown could take the basmala line as part of ayah 1. The README states the convention, so this is acceptable.

## 3. Metadata (C20–C23): PASS

- `structure.json` matches quran-data element for element: juz 30, quarter (hizb quarters) 240, manzil 7, ruku 556, page 604, sajda 15. Every marker points to an existing ayah, and the non-sajda lists are monotonic and start at 1:1.
- Cross-check of text against metadata: the sajdah sign U+06E9 occurs in exactly the 15 ayat listed in `<sajdas>`: 7:206, 13:15, 16:50, 17:109, 19:58, 22:18, 22:77, 25:60, 27:26, 32:15, 38:24, 41:38, 53:62, 84:21, 96:19. The XML defines two types, `recommended` and `obligatory`.
- `surahs.json` is consistent with quran-data, but has **no source/licence field** (WARN). quran-data is CC BY, so attribution should travel with the file.

## 4. Upstream identity (C02): PASS, but the download recipe is undocumented (FAIL)

| Request (GET `https://tanzil.net/pub/download/index.php?…`) | sha256 | Same as repo? |
|---|---|---|
| `quranType=uthmani&outType=xml&agree=true` (no options) | `203f0f1bf3158b1e5be4ab9f8f6870e570aab6d9a626fe6192a70b75d4afe0fd` | no (no tatweel before the superscript alef, no pause marks) |
| `…&marks=true&sajdah=true&alef=true` | `5ea5cbab9b4d031613a819a70822aff75e7c4500dea4946fc554b1bf84b7468a` | no |
| **`marks=true&sajdah=true&alef=true&tatweel=true&quranType=uthmani&outType=xml&agree=true`** (the download form's default ticks) | **`8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417`** | **yes**, byte-identical (1,541,387 bytes) |
| `https://tanzil.net/res/text/metadata/quran-data.xml` | `8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a` | **yes**, byte-identical |

- Both match `source-lock.json`. A POST with the same fields returned the no-options file, so the server reads the GET query only.
- **FAIL (documentation):** the repo does not record which Tanzil options produced the pinned file. Someone re-downloading with the "documented" URL (`…?quranType=uthmani&outType=xml&agree=true`) gets a **different** text: no pause marks, and plain superscript alef instead of tatweel + superscript alef. They would wrongly conclude that the repo had altered it. Record the exact URL above in `SOURCES.md` or `source-lock.json`.

## 5. Copyright notice (C19)

**Tanzil licence page** (https://tanzil.net/docs/text_license, fetched 2026-12-19, sha256 of the HTML `0de06966…`), quoted verbatim:

> The following copyright notice is applied to, and is included in all copies of Tanzil Quran text:
>
>     Tanzil Quran Text
>     Copyright (C) 2007-2021 Tanzil Project
>     License: Creative Commons Attribution 3.0
>
>     This copy of the Quran text is carefully produced, highly
>     verified and continuously monitored by a group of specialists
>     in Tanzil Project.
>
>     TERMS OF USE:
>
>     - Permission is granted to copy and distribute verbatim copies
>       of this text, but CHANGING IT IS NOT ALLOWED.
>
>     - This Quran text can be used in any website or application,
>       provided that its source (Tanzil Project) is clearly indicated,
>       and a link is made to tanzil.net to enable users to keep
>       track of changes.
>
>     - This copyright notice shall be included in all verbatim copies
>       of the text, and shall be reproduced appropriately in all files
>       derived from or containing substantial portion of this text.
>
>     Please check updates at: http://tanzil.net/updates/

**The XML header** is the authoritative copy shipped with the file. It differs from the web page in three places: the title reads "Tanzil Quran Text (Uthmani, Version 1.1)", the years read "2007-2026", and "**at** Tanzil Project" replaces "**in** Tanzil Project". It also begins with the line "# PLEASE DO NOT REMOVE OR CHANGE THIS COPYRIGHT BLOCK".

**Byte-for-byte comparison of the derived files with the XML comment:**
- All 114 surah files and `quran-full.md` contain the block, **byte-identical** to the XML comment body. That includes the trailing spaces on "highly ", "verified ", "copies " and the others, plus the final line holding a single TAB.
- The only difference is at the delimiters. The XML comment content starts with `\n\n#` and ends with `\n\t\n`, and the build drops the 2 leading newlines and 1 trailing newline (`strip("\n")`), which are whitespace adjacent to `<!--` and `-->`. sha256 of the XML comment body is `df30b239…`, and of the embedded text `97c11265…`. **No character of the notice text deviates.** Verdict: PASS. This satisfies "reproduced appropriately".
- The metadata JSON files contain no Quran text, so the text notice is not required there.

**WARN: visibility.** In every file the notice sits inside `<!-- … -->`, so it does **not render** on GitHub, which is where people read the repo. Tanzil's term 2 requires that the source be "clearly indicated" and a link be made to tanzil.net.
- Surah files: the YAML front matter (`source:`, `source_url: https://tanzil.net/`) is rendered by GitHub as a table, so these files are visibly compliant.
- `quran-full.md`: the visible text names "مشروع تنزيل (Tanzil)", but the only `tanzil.net` link is inside the hidden comment. `quran/README.md` names "Tanzil Uthmani v1.1" without a link.
- Recommendation: add one visible line with a link, such as "المصدر: Tanzil Project — https://tanzil.net/", to `quran-full.md` and `quran/README.md`. Optionally also render the notice visibly, for example in a `<details>` block, besides keeping the comment.

## 6. Review of `build_quran.py` and `validate_quran.py`

Mutation results (`mutation-results.txt`; HEAD scripts; each case runs on a fresh clone):

| Tampering | validate_quran.py | CI regen + `git diff` | independent checker | independent + fresh Tanzil XML |
|---|---|---|---|---|
| T0 control | pass | pass | pass | pass |
| T1 remove one diacritic in 2:255 | caught | caught | caught | caught |
| T2 NFC-normalise 1:2 | caught | caught | caught | caught |
| T3 add unanchored Arabic line to 112.md | **missed** | caught | caught | caught |
| T4 alter basmala in 002.md | **missed** | caught | caught | caught |
| T5 reword the notice terms (title line kept) | **missed** (WIP: caught) | caught | caught | caught |
| T6 edit the source XML, then re-run build (lock rewritten) | **missed** | **missed** | **missed** | caught |
| T7 add tampered copy `surahs/002-alt.md` | **missed** | **missed** | caught | caught |
| T8 move sajda 7:206 to 7:205 in structure.json | **missed** | caught | caught | caught |
| T9 add `riwayat/warsh/surahs/001.md` (manifest still "not-imported") | **missed** | **missed** | caught | caught |
| T10 take the notice out of its comment | missed | caught | caught | caught |

Weaknesses:

- **W1 (high): the lock is self-referential.** `build_quran.py` rewrites `source-lock.json` from whatever XML is on disk. Edit the XML, re-run the build, and commit: every CI step passes (T6). The lock then protects nothing against a deliberate or careless change.
  - Fix: hard-code the two expected sha256 values in the validator, or keep them in a CODEOWNERS-protected file the build never writes. Make the build *refuse* (not rewrite) when the hash changes.
  - Add a scheduled job that re-downloads with the exact URL in §4 and compares the bytes. That also catches upstream Tanzil corrections ("keep track of changes").
- **W2 (high): the validator inspects only lines that start with `<a id="ayah-`.** Added text, altered basmalas and rewritten notices (T3/T4/T5) pass `validate_quran.py`; they are caught only by the CI regenerate-and-diff step. Anyone running the validator locally, or a future workflow that drops the regen step, gets false assurance.
  - Fix: classify every line, as the independent checker does, and compare each basmala to its own `bismillah` attribute.
- **W3 (medium): no file inventory.** A tampered copy anywhere under `quran/` (T7), or riwaya text under a "not-imported" manifest (T9), passes everything. `git diff` only sees files the build regenerates, and `validate_riwayat` skips not-imported dirs without checking that they are empty.
  - Fix: an allow-list of files under `quran/`; a not-imported riwaya must contain only README + manifest. The WIP `scripts/check_duplicates.py` might catch T7. It is uncommitted and untested here.
- **W4 (medium): the notice check at HEAD is a substring** (`"Tanzil Quran Text (Uthmani, Version 1.1)"`). The uncommitted WIP validator compares the full block (T5 caught in `mutation-results-wip-scripts.txt`), but that change is not committed.
- **W5 (low): metadata JSON is unchecked by the validator** (T8). The regen-diff step covers it; nothing checks the text's U+06E9 signs against the sajda list.
- **W6 (low): same parser in build and validator.** Both use `xml.etree.ElementTree`, so a parser quirk would be invisible. An independent second parse (expat or regex) is cheap.
- **W7 (low): no tests at HEAD.** The WIP `tests/test_validators.py` adds 8 Quran tests: pristine, one-character change, diacritic change in the full file, missing ayah, duplicate ayah, altered copyright block, modified source, deterministic build. All 8 pass locally. It still lacks T3, T4, T6, T7, T8 and T9.
- **W8 (low): unverifiable claim.** `riwayat/qalun|warsh/README.md` say the KFGQPC zip "hash matches what the Complex published", but no hash is recorded. Hashes observed today: qalun-3.0.zip `db8b4aa65797431af98fed3cfb5ed9b402c2f6adef3dbf631dc277f9e7884bae`, warsh-3.0.zip `e5d46d18336b16eb8d8e3a2585ed5cb7fe9c91b9149a43d7b319069c43fb0777`.

Proposed test cases (each must make the validator exit 1):

1. Insert an unanchored Arabic line into a surah file (T3).
2. Change one character of a basmala; also delete the basmala of surah 2; also add a basmala to surah 9.
3. Swap two adjacent ayah lines (order).
4. Move an ayah line into another surah's file.
5. Change an end-marker digit (`﴿٢﴾` → `﴿٣﴾`).
6. Insert U+200D, U+200C, U+200F or U+00A0 inside an ayah. Replace U+0671 (alef wasla) with U+0627.
7. NFC-, NFD- and NFKC-normalise a whole surah file.
8. Convert a file to CRLF; prepend a BOM.
9. Reword any line of the notice (not just the title); delete the notice from `quran-full.md` only.
10. Edit the XML **and** re-run the build so the lock is rewritten (T6): must fail against a pinned constant.
11. Add `quran/surahs/002-alt.md` or any other unexpected file under `quran/` (T7).
12. Add text files under a riwaya whose manifest says `not-imported` (T9).
13. Change one juz, page or sajda entry in `structure.json` (T8); remove the sajdah sign from 96:19.
14. Truncate the XML (well-formed but 6235 ayat), with the lock updated.
15. A positive control: the pristine tree passes, and two consecutive builds are byte-identical.

## 7. Notes (no verdict)

- Tanzil's terms combine CC BY 3.0 with "CHANGING IT IS NOT ALLOWED". The repo's licence table states both correctly.
- `LICENSES.md` lists `quran/metadata/` under "verbatim copies only". The JSON files are re-structured from quran-data, which is CC BY with no verbatim clause, so that is allowed. Only the attribution should be explicit (see the C24 WARN).
