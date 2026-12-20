# Quran Research Engine (`engine/`)

A local, read-only search engine over the canonical Hafs text of this repository (Tanzil Uthmani v1.1,
114 surahs, 6,236 ayat). Licence: [MIT](LICENSE). Python standard library only.

**What it does (v0.1.0 = phase P1, the core; plus P2 search quality and P3 statistics, unreleased):**

- Builds a **derived** SQLite index (`build/quran-index.sqlite`, not committed) from the pinned source
  [`quran/metadata/source/tanzil-quran-uthmani-v1.1.xml`](../quran/metadata/source/tanzil-quran-uthmani-v1.1.xml).
  The source is only read. Its sha256 must equal the pinned value, or the build stops.
- Searches words, phrases and word prefixes in normalised form (diacritics and Quranic marks removed,
  alef and yeh variants unified). Each query word containing a hamza is matched hamza-preserving
  («ماء» ≠ «ما»); a word without hamza ignores hamza. Queries typed composed or decomposed (NFC/NFD)
  give the same results. Exact mode finds the query in the verbatim text at whole letters, ignoring only
  composition and the order of marks on a letter.
- Verifies the index on every open: each ayah against its sha256, and all references and texts against
  the digest pinned in [`index-lock.json`](index-lock.json); `verify="full"` also checks the derived
  tables and the full-text index.
- Every result returns `surah:ayah`, the **verbatim** ayah (`text_original`), its sha256, and the
  character spans of the matched words in the verbatim text. The normalised form is never shown as
  Quran text.

- P2/P3 (separate modules that only read the index): a golden query set cross-checked independently
  against the XML, an optional **heuristic** clitic mode (every response marked `"heuristic": true`), and
  reproducible statistics carrying the index `content_sha256`.

**What it does not do:** no roots or lemmas (see [ARCHITECTURE.md](ARCHITECTURE.md#not-in-p1)),
no meaning or semantic search, no generated interpretation, no network access, no server.

```bash
python3 -m engine.build_index            # build build/quran-index.sqlite
python3 -m engine.search يعقلون          # 22 ayat
python3 -m engine.search "لقوم يعقلون" --mode phrase
python3 -m engine.search تعقلون --json   # 24 ayat, JSON with verbatim text and spans
python3 -m engine.search ماء            # hamza-preserving: 34 ayat (ما, without hamza: 918)
python3 -m engine.build_index --check    # rebuild in a temp dir and compare with engine/index-lock.json
python3 -m engine.stats --top 20         # statistics as JSON (P3)
python3 -m engine.affix رحمة             # HEURISTIC clitic mode (P2), not an exact count
```

| Document | Content |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, data flow, schema, interfaces, integration points |
| [DATA_SOURCES.md](DATA_SOURCES.md) | Every input, its licence, version and sha256; excluded sources |
| [BUILD.md](BUILD.md) | Building, reproducibility, the index lock |
| [TESTING.md](TESTING.md) | Tests and acceptance criteria |
| [SECURITY.md](SECURITY.md) | Threat model, supply chain, rules for later phases |
| [CHANGELOG.md](CHANGELOG.md) | Engine versions |
| [QUALITY.md](QUALITY.md) | Golden query set, expected misses, heuristic affix mode and its measured errors (P2) |
| [STATISTICS.md](STATISTICS.md) | Statistics definitions and measured values (P3) |
| [MORPHOLOGY.md](MORPHOLOGY.md) | Why roots/lemmas are not implemented; design of an optional separate layer |
| [API.md](API.md) | Local read-only API and cite-only assistant (P5): routes, schemas, security, measurements |

The Quran text inside the index is a verbatim copy of the Tanzil Quran Text (Uthmani, Version 1.1),
Copyright (C) 2007-2026 Tanzil Project, licensed under Creative Commons Attribution 3.0, verbatim copies
only, https://tanzil.net. The MIT licence covers the engine code and its documentation, not the Quran text.
