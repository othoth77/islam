# A3: Quran and source validation of othoth77/islam @ 9f930b88e9740e4e6a40b7a1da97dc2f555283fa

Date: 2026-12-20. Validator: A3. I wrote my own checkers and did not reuse scripts/validate_quran.py. I read that script only after my checks were done, for comparison.
Scratch: <scratch>/A3/
(a3_check.py, a3_check6.py, a3_check6b.py, check1-4.out, check6.out, check6b.out)
Clone: <agent-clone> (HEAD 9f930b8, clean). Nothing was written to <repo> or to GitHub.

## Overall: PASS (6/6). No discrepancies in the Quran text. One cosmetic note on the copyright block (see 3c).

| # | Check | Result | Key numbers |
|---|---|---|---|
| 1 | Fresh Tanzil download vs lock and repo | PASS | both sha256 equal to the lock; `cmp` shows the downloads byte-identical to the repo files |
| 2 | Source XML parse | PASS | 114 suras, 6,236 ayat, 0 per-sura count mismatches vs quran-data.xml |
| 3 | Byte-for-byte ayah compare | PASS | 12,472 ayat compared (6,236 in surahs/*.md + 6,236 in quran-full.md); 0 mismatch, 0 missing, 0 duplicate, 0 extra lines |
| 4 | quran/metadata/*.json vs quran-data.xml | PASS | 114 surahs × 9 fields, structure 30/240/7/556/604/15: 0 discrepancies |
| 5 | Qalun/Warsh hold no Quran text | PASS | each holds only README.md and manifest.json (status not-imported) |
| 6 | 27 quarantined works | PASS | 27/27 sha256 match (164,638,803 bytes); 0 paths present; 0/135 snippet hits in the tree; positive control 135/135 |

## 1. Fresh download
```
D=<agent-clone> (fresh, empty)
curl -sS -L -o uthmani.xml 'https://tanzil.net/pub/download/index.php?marks=true&sajdah=true&alef=true&tatweel=true&quranType=uthmani&outType=xml&agree=true'   -> 200, 1,541,387 bytes
curl -sS -L -o data.xml 'https://tanzil.net/res/text/metadata/quran-data.xml'   -> 200, 77,234 bytes
sha256sum: uthmani.xml 8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417  (= lock)
           data.xml    8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a  (= lock)
cmp against quran/metadata/source/tanzil-quran-{uthmani-v1.1,data-v1.0}.xml -> IDENTICAL
```

## 2. Source parse
Command: `python3 -I a3_check.py <agent-clone>/uthmani.xml <agent-clone>/data.xml <agent-clone>`
- The parser is a regex over raw bytes, cross-checked with ElementTree. Both give 6,236 ayat and 0 text differences. The source has no `&` entities and no CR characters, so a raw comparison is valid.
- 114 suras, aya indices contiguous. Per-sura counts equal `ayas` in quran-data.xml (0 mismatches). The `start` offsets are consistent and sum to 6,236. All sura names match between the two XML files.
- 112 `bismillah` attributes, each on aya 1. Suras 1 and 9 have none. There are **2 distinct bismillah byte strings**: 110 suras use the common form, and **suras 95 and 97** use بِّسْمِ, with a shadda on the bā'. This is in the upstream source and is not an error.

## 3. Ayah comparison (raw bytes, no NFC)
- Every line after the front matter, outside the comment block and not blank, had to be one of these: an ayah line `<a id="ayah-S-A"></a>TEXT ﴿N﴾`, `<p class="basmala">…</p>`, a `#`/`##` heading `سورة NAME`, `<a id="surah-N"></a>`, the attribution line, or the Meccan/Medinan line with the ayah count. Any other line counted as "extra".
  - Each heading NAME was checked against the source name.
  - The Meccan/Medinan line (مكية/مدنية) was checked against `type`, and its count against `ayas`.
  - The 2 intro lines of quran-full.md (title, and the statement "114 suras / 6236 ayat") were whitelisted.
- Results over 115 files:
  - compared 12,472; mismatches 0; missing 0; duplicates 0; extra lines 0
  - ayah-number markers wrong: 0
  - canonical order: OK in every file
- (a) Ayah text: TEXT is byte-equal to the source `text` for every ayah.
- (b) Basmala handling, consistent with the source:
  - Sura 1: no basmala paragraph. The basmala is ayah 1:1, and its bytes equal the common bismillah.
  - Sura 9: no basmala paragraph. The source has no attribute.
  - The other 112 suras: exactly one `<p class="basmala">` directly before ayah 1. Its bytes equal that sura's own source attribute, including the shadda variant for 95 and 97.
  - Totals: 112 basmala paragraphs in the surah files and 112 in quran-full.md.
- (c) Copyright block: each of the 115 files has the Tanzil block exactly once.
  - It is byte-identical to the source XML comment except for one thing: the source has an empty line after `<!--` (`<!--\n\n# PLEASE…`) and the repo files do not (`<!--\n# PLEASE…`).
  - From "# PLEASE DO NOT REMOVE…" through the closing `\t\n-->`, the text is byte-identical.
  - Cosmetic only. The block's wording is unchanged. The repo validator accepts this on purpose, with `.strip("\n")`.
- (d) Attribution line: `المصدر: [Tanzil Quran Text](https://tanzil.net/) — Tanzil Project, CC BY 3.0، نسخ حرفي فقط ([الترخيص](https://tanzil.net/docs/text_license)).` is present exactly once in each of the 115 files. Each file also has front matter with source_url https://tanzil.net/.
- Front matter of the 114 surah files: surah, name_ar, name_translit, name_en, revelation, revelation_order and ayah_count all equal quran-data.xml (0 discrepancies).
- Comparison: the repo's `python3 -I scripts/validate_quran.py` also reports OK: "6236 ayat checked, 118 generated files compared byte-for-byte". Its approach differs from mine: it uses ElementTree, `read_text` and a generator comparison.

## 4. Metadata JSON
- quran/metadata/ contains: surahs.json, structure.json, source-lock.json, and source/ (the 2 XML files).
- surahs.json:
  - surah_count 114, ayah_count 6236, 114 entries.
  - For each entry, these fields match the data XML: name_ar = name, name_translit = tname, name_en = ename, revelation = type, revelation_order = order, ayah_count = ayas, rukus, start_offset = start.
  - file = quran/surahs/NNN.md, and ayah_count equals the count parsed from the uthmani text.
  - 0 discrepancies.
- structure.json: juzs 30, hizbs 240 (the XML `<quarter>` elements), manzils 7, rukus 556, pages 604, sajdas 15 (with type). Every entry equals the XML attributes, and every (sura, aya) reference exists in the text. 0 discrepancies.
- source-lock.json: the hashes equal the fresh downloads (check 1).

## 5. Riwayat
- `git ls-files quran/riwayat` lists hafs, qalun and warsh, each with exactly README.md and manifest.json.
- The qalun and warsh manifests say `"status": "not-imported"`, with blocked_by "no redistribution licence for the text from KFGQPC".
- The READMEs are status prose of about 1.9 KB each:
  - The longest Arabic run is 64 characters.
  - Only 5 diacritic marks per file, all in ordinary prose (for example نُشر, تُستورد).
  - No ayah text.
- No other qalun or warsh files exist in the tree.

## 6. Quarantined works
Commands:
- `python3 -I a3_check6b.py <agent-clone> <fresh dir> <control tree 23535ce> <control tree f09c6d4>`
- The control trees were made with `git archive <commit> | tar -x`. The clone was not modified.
- Downloads ran sequentially with curl, and each file was deleted right after hashing.

Results:
- The register has 27 works with publication=quarantined. All have pinned_url (raw.githubusercontent.com/OpenITI at a pinned commit) and upstream_sha256.
- **sha256: 27/27 match.** The 27 downloads total 164,638,803 bytes.
- **Paths:**
  - None of the 27 `paths` entries exist in the tree, for example aqeedah/texts/ibana, hadith/bukhari, tafsir/tabari.
  - None of the 166 `last_published.sha256` file paths exist.
- **Snippets:**
  - I took 5 random 200-character snippets from each file (seed 20261220): 135 in total, word-aligned. Matching was format-insensitive. Both sides were normalized to Arabic letters only:
    - removed: diacritics, digits, Latin, OpenITI markers (PageV..P.., ms, ~~, #) and `[ج N ص N]` page refs
    - whitespace collapsed to single spaces
  - I searched all 193 files of the tree: **0/135 hits.**
  - Positive control: the same snippets were searched against each work's files in its last_published commit (23535ce for 23 works, f09c6d4 for umdat-fiqh, tafsir-ibn-kathir, tafsir-qurtubi and tafsir-tabari). **135/135 found.** So the method does detect the text when it is present.
- Note: my first attempt (a3_check6.py, check6.out) used raw 200-character windows within single lines. Only 8 of 27 works yielded 5 candidate windows, because OpenITI wraps lines at about 70 characters. Its sha256 results were also 27/27, and it found 0 hits for 200- and 60-character snippets. I replaced it with the normalized method above.

## Discrepancies
- None that affect integrity.
- Informational:
  - (i) The Tanzil comment block in the repo files lacks the empty line that follows `<!--` in the source. The block's text is otherwise byte-identical.
  - (ii) Suras 95 and 97 carry a different upstream bismillah, with a shadda. The repo reproduces it correctly per sura.
