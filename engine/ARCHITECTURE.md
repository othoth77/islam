# Architecture

## Principles

1. **The canonical text is never modified.** The engine reads the pinned XML, checks its sha256 against
   both the engine constant and [`quran/metadata/source-lock.json`](../quran/metadata/source-lock.json),
   and writes only to `build/` (git-ignored) or to a path outside the repository. A write to any other
   path inside the repository is refused.
2. **Derived data is separate and reversible.** Normalised forms live in their own tables. Each token
   stores `start`/`end` offsets into the verbatim ayah, so `text_original[start:end] == form_original`
   for every token, and the tokens joined by single spaces rebuild every ayah exactly (tested for all 6,236).
3. **Deterministic.** The same inputs give the same `content_sha256` (and, with the same SQLite
   version, the same file bytes). The expected value is pinned in [`index-lock.json`](index-lock.json).
4. **Local and dependency-free.** Python 3 standard library and the SQLite library it ships with
   (FTS5 required). No third-party packages. No outgoing network access; only the API opens a port, on loopback.
5. **Optional layers stay optional.** The affix mode, modern spelling, ranked search, family search, statistics, source evidence, the assistant and the API
   are separate modules that read the index, and so would be any later morphology or embeddings. The core build and lexical
   search never depend on them.

## Data flow

```
quran/metadata/source/tanzil-quran-uthmani-v1.1.xml ─┐  read only, sha256 == pinned == source-lock.json
quran/metadata/source/tanzil-quran-data-v1.0.xml ────┤  (surah names, ayah counts, Meccan/Medinan)
                                                     ▼
                                       engine/build_index.py
                       validate: 114 surahs, 6,236 ayat, contiguous numbering, counts == metadata
                                                     ▼
                       build/quran-index.sqlite  (+ quran-index.manifest.json)
                       ├── meta        versions, source sha256s, attribution notice
                       ├── surah       number, names, revelation type/order, ayah_count, bismillah_original
                       ├── ayah        id, surah, ayah, text_original (verbatim), text_sha256
                       ├── token       ayah_id, idx, start, end, form_original, form_strict, form_loose, kind
                       ├── ayah_norm   ayah_id, text_strict, text_loose (normalised words), text_marks (NFD, marks ordered)
                       └── ayah_fts    FTS5 over text_strict and text_loose (external content, rowid = ayah.id)
                                                     ▼
                                       engine/search.py  (read-only connection, verified on open)
                       word | prefix  -> FTS5 per query word: text_strict if the word has a hamza, else text_loose
                       phrase         -> FTS5 phrase in one column (text_strict if any word has a hamza)
                       exact          -> text_marks prefilter, then whole-letter match mapped to verbatim spans
                                                     ▼
                       result: ref, surah, ayah, text_original, text_sha256, matches[{start,end,form_original}]
```

## Modules

| Module | Role |
|---|---|
| [`__init__.py`](__init__.py) | Pinned paths, sha256, counts, versions |
| [`normalize.py`](normalize.py) | Normalisation rules (v4) and tokenisation; used for the index and for queries |
| [`build_index.py`](build_index.py) | Verify sources, parse, validate, build the index, write the manifest, compare with the lock |
| [`affix.py`](affix.py) | P2: optional HEURISTIC clitic mode over the index (separate from `search.MODES`; results marked `"heuristic": true`) |
| [`stats.py`](stats.py) | P3: reproducible statistics from the index, JSON with the index `content_sha256` |
| [`search.py`](search.py) | Open the index read-only and verify it (`verify_index`: source, versions, every ayah's sha256, the pinned digest of all references and texts; `full` adds `content_sha256` and the FTS5 integrity check), search, fetch an ayah |
| [`spelling.py`](spelling.py) | Optional derived modern-spelling mode, separate from `search.MODES`, served as `mode=modern`; see [`SPELLING.md`](SPELLING.md). Its keys exist in memory only: index, schema, lock and normalisation are unchanged |
| [`rank.py`](rank.py) | Ranked any-word search, separate from `search.MODES`, served as `mode=ranked`; a score is lexical closeness, not relevance. Has its own validator |
| [`family.py`](family.py) | Optional derived ranked search over words, stems and consonant skeletons, served as `mode=family`; see [`FAMILY.md`](FAMILY.md). Its tables exist in memory only |
| [`provenance.py`](provenance.py) | Source evidence for an ayah. Reads the XML, the index, the locks, the register and the Markdown files. Writes nothing in the repository; `--all` also builds a temporary index outside it and removes it |
| [`assistant.py`](assistant.py) | P5: cite-only assistant, and the validators that check the answers of the API routes |
| [`api.py`](api.py) | P5: read-only HTTP API on loopback. `App.handle` holds the request logic; `http.server` is a thin adapter around it |
| [`openapi.py`](openapi.py) | P5: the OpenAPI 3.1 description, built from the API's own route, mode and error tables. A difference from the validators' key sets stops the server from starting |
| [`web/index.html`](web/index.html) | P5: the one static page, served by the API |
| [`eval/`](eval/README.md) | P4: evaluation of semantic models. Never imported by the engine; only `eval/container/` uses third-party packages |
| [`deploy/`](deploy/quran-engine.service.example) | An example systemd unit. Not installed anywhere |

How the modules depend on each other: [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md#module-dependencies).

## Normalisation (v4)

Defined in [`normalize.py`](normalize.py). Input is first decomposed to NFD, so composed and decomposed
typing give the same result (Tanzil itself writes madd as letter + U+0653 and some hamzas on tatweel).
- **strict** (hamza-preserving): a hamza sign becomes ء; on alef, waw, yeh or alef maksura the seat is
  dropped (أ إ ؤ ئ → ء). «ماء» and «ما» stay distinct; modern «شيئا» meets Uthmani «شَيْـًٔا».
- **loose** (hamza-insensitive): hamza signs and ء removed (أ → ا, ؤ → و, ئ → ي). «ما» also finds «ماء».

Both remove harakat, tanwin, shadda, sukun, the maddah sign (a lengthening mark, not a hamza), superscript
alef, Quranic annotation signs (U+06D6–U+06ED) and tatweel, and map ٱ → ا, ى → ي. The search picks the
level per query word (per phrase in phrase mode) and reports it (`match_level`, `word_levels`). Teh
marbuta and all other letters stay. Uthmani spellings are not rewritten into modern spelling, so a
modern-spelling query can miss a word whose Uthmani rasm differs (for example السموات vs. السمٰوٰت,
which normalises to السموت). This is a known limit of the strict modes, reported, not hidden: see [TESTING.md](TESTING.md). For such
queries use the separate, derived mode `engine.spelling`.

Tokens consisting only of annotation signs (4,379 standalone pause/sajdah marks) are stored with
`kind = 'mark'` and are not indexed.

## Interfaces

- **CLI:** `python3 -m engine.build_index [--check|--out PATH|--update-lock]`,
  `python3 -m engine.search QUERY [--mode word|phrase|prefix|exact] [--json] [--limit N]`,
  `python3 -m engine.affix QUERY [--json] [--limit N] [--min-stem N]`,
  `python3 -m engine.spelling QUERY [--phrase] [--json] [--limit N]`,
  `python3 -m engine.rank QUERY [--json] [--limit N] [--offset N]`,
  `python3 -m engine.provenance REF|--all|--query TEXT [--json]`, `python3 -m engine.stats [--top N] [--out PATH]`,
  `python3 -m engine.assistant QUESTION [--limit N]`, `python3 -m engine.api [--port N] [--quiet]`. All except the build
  also take `--index PATH`.
- **Python:** `engine.build_index.build(out, root)`, `engine.search.open_index(path)`,
  `engine.search.search(con, query, mode, limit, offset)`, `engine.search.get_ayah(con, surah, ayah)`.
- **HTTP (GET only):** `/`, `/health`, `/search`, `/assistant`, `/ayah/{s}:{a}`, `/surahs`, `/surah/{n}?from=&to=`, `/stats`,
  `/openapi.json`. Fields: [API.md](API.md#routes).
- **Result contract:** every result includes `ref`, `surah`, `ayah`, `text_original` and `text_sha256`; search results also
  include `matches` (the API's `/ayah` and `/surah` do not). Every search response includes `notice`, which says what is Quran text and what is derived.

## Integration with the repository

| Point | Change |
|---|---|
| `scripts/check_sources.py` | `engine` added to allowed top-level entries; local outputs in `build/` and `__pycache__/` skipped by the size check, and any file git tracks there is reported as an error |
| `.gitignore` (new) | `build/`, `__pycache__/`, `*.pyc` |
| `.github/workflows/validate.yml` | New step `python3 -m engine.build_index --check`; engine tests run in the existing unittest step |
| `tests/test_engine.py` | Engine tests, discovered by the existing `unittest discover -s tests` |
| `LICENSES.md` | `engine/` row: MIT |

The engine changes nothing under `quran/` or `sources/`. The checking scripts have since been changed in their own right: see
[CHANGELOG.md](../CHANGELOG.md).

## Not in P1: where it stands now

| Capability | Status | Reason |
|---|---|---|
| Roots, lemmas, POS | Not implemented | The best-known complete dataset (Quranic Arabic Corpus) has a contradictory licence and is built on Tanzil 1.0.2; owner decision: not before written clarification |
| Semantic search | Evaluated in P4, see [SEMANTIC.md](SEMANTIC.md); not added | Must be measured locally first; never required for lexical search |
| REST API | Implemented in P5 ([API.md](API.md)), loopback only | Read-only, local only until a security review for exposure |
| Statistics | Implemented (P3) | [`stats.py`](stats.py), [STATISTICS.md](STATISTICS.md); each figure with an independent test |
