# Building the index

Requirements: Python 3.10+ whose `sqlite3` module has FTS5 (standard in CPython builds). No other software.

```bash
python3 -m engine.build_index                 # -> build/quran-index.sqlite + build/quran-index.manifest.json
python3 -m engine.build_index --out /tmp/x.sqlite
python3 -m engine.build_index --check         # build in a temp dir, compare with engine/index-lock.json; exit 1 on difference
```

## What the build checks before writing

0. Neither the index path nor the manifest path is a symbolic link, and neither resolves inside the
   repository outside `build/`.
1. sha256 of the Quran XML equals the pinned value **and** the entry in `quran/metadata/source-lock.json`;
   sha256 of the metadata XML equals its lock entry.
2. Surahs 1–114 in order, no duplicate; ayah numbers contiguous from 1; each surah's ayah count equals
   the metadata; 6,236 ayat in total; no empty ayah, no surrounding whitespace.
3. The output path is outside the repository or under `build/`.

The index and the manifest are written to new temporary files in the target directory and moved into
place only when complete, so a failed build leaves the previous index untouched (tested).

## Reproducibility

- `content_sha256` is a sha256 over every `CREATE` statement (FTS definition and tokenizer included)
  and a canonical JSON serialisation of every row of `meta`, `surah`, `ayah`, `token` and `ayah_norm`,
  in key order. It does not depend on SQLite's file layout.
- `ayah_text_sha256` is a sha256 over `"surah:ayah<TAB>text<LF>"` for the 6,236 ayat in mushaf order,
  so both texts and references are pinned. `search.open_index` checks it on every open.
- The same `content_sha256` was obtained with Python 3.14.4 / SQLite 3.46.1 and Python 3.12.14 /
  SQLite 3.53.1.
- [`index-lock.json`](index-lock.json) pins the expected schema and normalisation versions, source
  hashes, counts and `content_sha256`. CI and `--check` rebuild and compare.
- With the same SQLite version, two builds give byte-identical files (tested). Across SQLite versions,
  the file bytes may differ; `content_sha256` must not.
- Change the lock (`--update-lock`) only together with a reviewed change to the engine or its rules.

Current lock (engine 0.1.0, schema 2, normalisation 4): 114 surahs, 6,236 ayat, 81,812 tokens
(77,433 words, 4,379 marks), `ayah_text_sha256 = eecd1afc48473fedc7f6630604e214b286d72e5ba37fec5f5212afbf24d4aaf5`,
`content_sha256 = be4a1176f7323a5bfbf05651d649d56d69efbcde6812c7b0dc22ad79425b1934`.

## Measured cost (6-core desktop CPU of 2017, Python 3.14.4, SQLite 3.46.1, 2026-12-20)

| Measure | Value |
|---|---|
| Build time (wall) | 3.0 s |
| Peak memory (max RSS) | 50.8 MB |
| Index size | 14.4 MB |
| Open with default verification (all ayat hashed) | 53 ms |
| Open with `verify="full"` | 725 ms |
| Word query «يعقلون» (22 ayat, first 20 returned) | 1.4 ms |
| Word query «الله» (1,567 ayat) | 2.1 ms |
| Exact «يَعْقِلُونَ» | 14.5 ms |

Single-machine figures, averaged over 20 runs; they are indications, not benchmarks.
