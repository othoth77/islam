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
   (FTS5 required). No network, no third-party packages in P1.
5. **Optional layers stay optional.** Morphology, statistics, embeddings and the API are separate
   modules that read the index; the core build and lexical search never depend on them.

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
                       ├── token       ayah_id, idx, start, end, form_original, form_norm, kind (word|mark)
                       ├── ayah_norm   ayah_id, text_norm (normalised words joined by spaces)
                       └── ayah_fts    FTS5 over ayah_norm (external content, rowid = ayah.id)
                                                     ▼
                                       engine/search.py  (read-only connection)
                       word | phrase | prefix  -> FTS5 over normalised text
                       exact                   -> substring of text_original (no normalisation)
                                                     ▼
                       result: ref, surah, ayah, text_original, text_sha256, matches[{start,end,form_original}]
```

## Modules

| Module | Role |
|---|---|
| [`__init__.py`](__init__.py) | Pinned paths, sha256, counts, versions |
| [`normalize.py`](normalize.py) | Normalisation rules (v1) and tokenisation; used for the index and for queries |
| [`build_index.py`](build_index.py) | Verify sources, parse, validate, build the index, write the manifest, compare with the lock |
| [`search.py`](search.py) | Open the index read-only (refuses an index built from another source or rule version), search, fetch an ayah |

## Normalisation (v1)

Defined in [`normalize.py`](normalize.py): remove harakat, tanwin, shadda, sukun, superscript alef,
Quranic annotation signs (U+06D6–U+06ED) and tatweel; map ٱ أ إ آ → ا, ى → ي, ؤ → و, ئ → ي; drop ء.
Teh marbuta and all other letters stay. Uthmani spellings are not rewritten into modern spelling, so a
modern-spelling query can miss a word whose Uthmani rasm differs (for example السموات vs. السمٰوٰت,
which normalises to السموت). This is a known limit, reported, not hidden: see [TESTING.md](TESTING.md).

Tokens consisting only of annotation signs (4,379 standalone pause/sajdah marks) are stored with
`kind = 'mark'` and are not indexed.

## Interfaces

- **CLI:** `python3 -m engine.build_index [--check|--out PATH|--update-lock]`,
  `python3 -m engine.search QUERY [--mode word|phrase|prefix|exact] [--json] [--limit N]`.
- **Python:** `engine.build_index.build(out, root)`, `engine.search.open_index(path)`,
  `engine.search.search(con, query, mode, limit, offset)`, `engine.search.get_ayah(con, surah, ayah)`.
- **Result contract:** every result includes `ref`, `surah`, `ayah`, `text_original`, `text_sha256`,
  `matches`; every response includes `notice`, which says what is Quran text and what is derived.

## Integration with the repository

| Point | Change |
|---|---|
| `scripts/check_sources.py` | `engine` added to allowed top-level entries; git-ignored `build/` and `__pycache__/` skipped |
| `.gitignore` (new) | `build/`, `__pycache__/`, `*.pyc` |
| `.github/workflows/validate.yml` | New step `python3 -m engine.build_index --check`; engine tests run in the existing unittest step |
| `tests/test_engine.py` | Engine tests, discovered by the existing `unittest discover -s tests` |
| `LICENSES.md` | `engine/` row: MIT |

Nothing under `quran/`, `sources/` or the existing build scripts changes.

## Not in P1

| Capability | Status | Reason |
|---|---|---|
| Roots, lemmas, POS | Not implemented | The only complete dataset (Quranic Arabic Corpus) has a contradictory licence and is built on Tanzil 1.0.2; owner decision: not before written clarification |
| Semantic search | Separate evaluation (P4) | Must be measured locally first; never required for lexical search |
| REST API | Separate phase (P5) | Read-only, local only until a security review |
| Statistics | Separate phase (P3) | Counts computed from the index, each with a test |
