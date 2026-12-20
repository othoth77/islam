# Building the index

Requirements: Python 3.10+ whose `sqlite3` module has FTS5 (standard in CPython builds). No other software.

```bash
python3 -m engine.build_index                 # -> build/quran-index.sqlite + build/quran-index.manifest.json
python3 -m engine.build_index --out /tmp/x.sqlite
python3 -m engine.build_index --check         # build in a temp dir, compare with engine/index-lock.json; exit 1 on difference
```

## What the build checks before writing

1. sha256 of the Quran XML equals the pinned value **and** the entry in `quran/metadata/source-lock.json`;
   sha256 of the metadata XML equals its lock entry.
2. Surahs 1–114 in order, no duplicate; ayah numbers contiguous from 1; each surah's ayah count equals
   the metadata; 6,236 ayat in total; no empty ayah, no surrounding whitespace.
3. The output path is outside the repository or under `build/`.

The index is written to a temporary file in the target directory and moved into place only after it is
complete, so a failed build never leaves a partial index.

## Reproducibility

- `content_sha256` is a sha256 over a canonical JSON serialisation of every row of `meta`, `surah`,
  `ayah`, `token` and `ayah_norm`, in key order. It does not depend on SQLite's file layout.
- [`index-lock.json`](index-lock.json) pins the expected schema and normalisation versions, source
  hashes, counts and `content_sha256`. CI and `--check` rebuild and compare.
- With the same SQLite version, two builds give byte-identical files (tested). Across SQLite versions,
  the file bytes may differ; `content_sha256` must not.
- Change the lock (`--update-lock`) only together with a reviewed change to the engine or its rules.

Current lock (engine 0.1.0): 114 surahs, 6,236 ayat, 81,812 tokens (77,433 words, 4,379 marks),
`content_sha256 = c23dcddcf2e177bb6df80e2d145865129f31a6a0416dd269f771092899b294ad`.

## Measured cost (Haddad, Python 3.14.4, SQLite 3.46.1, 2026-12-20)

| Measure | Value |
|---|---|
| Build time (wall) | 1.4 s |
| Peak memory (max RSS) | 45.8 MB |
| Index size | 9.5 MB |
| Word query «يعقلون» (22 ayat, first 20 returned) | 1.2 ms |
| Word query «الله» (1,567 ayat) | 1.8 ms |
| Exact substring «يَعْقِلُونَ» | 6.4 ms |

Single-machine figures, averaged over 20 runs; they are indications, not benchmarks.
