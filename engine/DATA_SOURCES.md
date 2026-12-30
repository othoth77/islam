# Data sources

## Inputs used by the engine

| Input | Path | Version | sha256 | Licence | Use |
|---|---|---|---|---|---|
| Tanzil Quran Text, Uthmani, Hafs 'an 'Asim | `quran/metadata/source/tanzil-quran-uthmani-v1.1.xml` | 1.1 | `8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417` | CC BY 3.0, verbatim copies only (Tanzil terms) | Only source of Quran text; stored verbatim in `ayah.text_original` |
| Tanzil Quran metadata | `quran/metadata/source/tanzil-quran-data-v1.0.xml` | 1.0 | `8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a` | `cc-by` as stated in the file, no version given; (C) 2008-2009 Tanzil.info | Surah names, ayah counts (cross-check), Meccan/Medinan, revelation order |

Both are pinned in [`quran/metadata/source-lock.json`](../quran/metadata/source-lock.json); see
[SOURCES.md](../SOURCES.md) and [LICENSES.md](../LICENSES.md). The engine adds no new data source.

## Third-party code

None. The engine uses only the Python standard library (such as `sqlite3`, `xml.etree.ElementTree`,
`hashlib`, `json`, `re`, `argparse`, `tempfile` and, for the local API, `http.server`) and the SQLite library bundled with Python (FTS5 module).
A test fails if an engine module imports anything outside the standard library.

## Excluded, by owner decision (2026-12-20)

| Source | Reason |
|---|---|
| Quranic Arabic Corpus morphology (v0.4) | Header states "GNU General Public License" and also "CHANGING IT IS NOT ALLOWED"; built on Tanzil Uthmani 1.0.2, not 1.1. Not used until a reliable written clarification exists. A test rejects QAC/GPL markers in `engine/` |
| QRCD, AyaTEC (Qur'an QA shared tasks) | CC BY-NC-ND 4.0: local evaluation only, never committed |
| Miftah, PyArabic, Tashaphyne, any GPL code | `engine/` is MIT without GPL exceptions |
| Tafsir, hadith, translations, other qira'at (Warsh, Qalun) | Outside the production scope; each needs its own source, licence and approval review |
| The 27 quarantined classical works | Remain excluded; the engine reads only the Quran source |

## Known differences between QAC and the canonical text (for the record only)

Measured during the 2026-12-20 ecosystem study (not used by the engine): QAC v0.4 has 77,429 words,
the canonical text 77,433. Word counts agree in 6,232 of 6,236 ayat; the four exceptions are 2:181, 8:6
and 13:37 (QAC «بعدما» as one word, canonical «بعد ما») and 37:130 («إل ياسين»). QAC embeds a notice for
Tanzil Uthmani **1.0.2**; the repository's source is **1.1**. See [MORPHOLOGY.md](MORPHOLOGY.md).

## Quran quotes committed with the evaluation (P4)

[eval/questions_public.json](eval/questions_public.json) holds 72 short quotes copied verbatim from Tanzil Quran Text
(Uthmani, version 1.1), Tanzil Project, https://tanzil.net. They are CC BY 3.0 under the Tanzil terms, verbatim copies
only, and are not covered by the engine's MIT licence. The questions and annotations in the same file are MIT.

The engine's documentation, code comments, golden files and tests also hold isolated words and short phrases of the
same Quran text, under the same Tanzil terms. Some carry the vowel marks in another Unicode order: they illustrate or
test a rule and are not a source of the text.

`engine/golden/modern-spelling.json` and `modern-spelling-2.json` hold isolated verbatim words of the same Tanzil text (CC BY 3.0, Tanzil terms), so that a
reader can check each entry. Its queries, categories and reasons are MIT, written by an AI agent, and await human review.

## Evaluation-only inputs (P4, not used by the engine runtime)

| Input | Version | Licence | Where |
|---|---|---|---|
| intfloat/multilingual-e5-small, -base; BAAI/bge-m3 (ONNX) | commits and sha256 in [eval/models.json](eval/models.json) | MIT | scratch only, never committed |
| numpy, onnxruntime, tokenizers, flatbuffers, packaging, protobuf | [eval/requirements.lock](eval/requirements.lock) (hashed) | BSD-3 / MIT / Apache-2.0 / Apache-2.0 / Apache-2.0 or BSD-2 / BSD-3 | container venv only |
| Qur'an QA 2023 Task A (AyaTEC v1.2, Thematic QPC) | gitlab bigirqu/quran-qa-2023 @ 24bce063cd52087e62e42d0e5cb7abee26aa2845 | CC BY-NC-ND 4.0 | local only; only aggregate metrics committed |
