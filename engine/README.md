# Quran Research Engine (`engine/`)

A local, read-only search engine over the canonical Hafs text of this repository (Tanzil Uthmani v1.1,
114 surahs, 6,236 ayat). Licence: [MIT](LICENSE). Python standard library only.

New here? Read the [user guide in Arabic](USER_GUIDE.ar.md). Changing the code? Read the [developer guide](DEVELOPER_GUIDE.md).

**What it does.** v0.1.0 is phase P1, the core. P2 (search quality), P3 (statistics) and P5 (local API) are in the
tree on top of it; P4 was an evaluation only. No version of the engine has been released, and it is not on
`main` until its pull requests are merged ([ROADMAP.md](../ROADMAP.md)).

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
- [`spelling.py`](spelling.py): optional derived modern-spelling mode, separate from `search.MODES`, also `mode=modern` of the API; see [`SPELLING.md`](SPELLING.md). Its rules were made
  by an AI agent and no linguist has reviewed them.
- [`rank.py`](rank.py): ranked any-word search, separate from `search.MODES`, also `mode=ranked` of the API; a score is lexical closeness, not relevance.
- [`family.py`](family.py): optional derived ranked search that also finds related forms of a word, `mode=family` of the API; see [`FAMILY.md`](FAMILY.md). Its rules
  were made by an AI agent and no linguist has reviewed them.
- [`provenance.py`](provenance.py): source evidence for an ayah, compared with the pinned XML.
- Local API routes for the surah list, a surah or a range of it, and checked counts, with an OpenAPI 3.1 description.
- P5: a read-only HTTP API on `127.0.0.1` with one static page, and a cite-only assistant that returns ayat and
  never writes about them. It is not meant for public exposure: see [API.md](API.md#security).

**What it does not do:** no roots or lemmas (see [ARCHITECTURE.md](ARCHITECTURE.md#not-in-p1-where-it-stands-now)),
no meaning or semantic search (evaluated in P4, no model added: [SEMANTIC.md](SEMANTIC.md)), no generated
interpretation, no outgoing network access.

```bash
python3 -m engine.build_index            # build build/quran-index.sqlite
python3 -m engine.search يعقلون          # 22 ayat
python3 -m engine.search "لقوم يعقلون" --mode phrase
python3 -m engine.search تعقلون --json   # 24 ayat, JSON with verbatim text and spans
python3 -m engine.search ماء            # hamza-preserving: 34 ayat (ما, without hamza: 918)
python3 -m engine.build_index --check    # rebuild in a temp dir and compare with engine/index-lock.json
python3 -m engine.stats --top 20         # statistics as JSON (P3)
python3 -m engine.affix رحمة             # HEURISTIC clitic mode (P2), not an exact count
python3 -m engine.spelling الصلاة       # modern spelling, derived: 55 ayat (word mode: 0)
python3 -m engine.rank "أصحاب الكهف"    # any of the words, closest first; not a measure of relevance
python3 -m engine.provenance 2:255       # source evidence; --all checks every ayah
python3 -m engine.api                    # local API and page: http://127.0.0.1:8723/ (P5)
python3 -m engine.assistant "البقرة 255"  # cite-only assistant, JSON (P5)
```

| Document | Content |
|---|---|
| [USER_GUIDE.ar.md](USER_GUIDE.ar.md) | For users, in Arabic: install, search, read a result, common mistakes |
| [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) | Repo and module map, adding a mode, route or golden query, checks, what may never change |
| [`SPELLING.md`](SPELLING.md) | Modern-spelling mode: contract, rules, measured over-matching, limits |
| [`PROVENANCE.md`](PROVENANCE.md) | Source evidence: where an ayah comes from and whether every copy agrees with the pinned XML |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, data flow, schema, interfaces, integration points |
| [DATA_SOURCES.md](DATA_SOURCES.md) | Every input, its licence, version and sha256; excluded sources |
| [BUILD.md](BUILD.md) | Building, reproducibility, the index lock |
| [TESTING.md](TESTING.md) | Tests and acceptance criteria |
| [SECURITY.md](SECURITY.md) | Threat model, supply chain, rules for later phases |
| [CHANGELOG.md](CHANGELOG.md) | Engine versions |
| [QUALITY.md](QUALITY.md) | Golden query set, expected misses, heuristic affix mode and its measured errors (P2), ranked search |
| [FAMILY.md](FAMILY.md) | Family search: rules, measured results, limits |
| [STATISTICS.md](STATISTICS.md) | Statistics definitions and measured values (P3) |
| [MORPHOLOGY.md](MORPHOLOGY.md) | Why roots/lemmas are not implemented; design of an optional separate layer |
| [SEMANTIC.md](SEMANTIC.md) | Semantic-search evaluation and why no model was added (P4); harness in [eval/](eval/README.md) |
| [OPERATIONS.md](OPERATIONS.md) | Running, upgrade, health check, logs, backup, recovery, conditions for any exposure |
| [API.md](API.md) | Local read-only API and cite-only assistant (P5): routes, schemas, security, measurements |

The Quran text inside the index, and in everything the engine prints or serves, is a verbatim copy of the Tanzil Quran Text (Uthmani, Version 1.1),
Copyright (C) 2007-2026 Tanzil Project, licensed under Creative Commons Attribution 3.0, verbatim copies
only, https://tanzil.net. The MIT licence covers the engine code and its documentation, not the Quran text.
