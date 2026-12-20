# Engine changelog

## 0.1.0 — 2026-12-20 (P1, core)

- Derived SQLite FTS5 index built from Tanzil Uthmani v1.1 (sha256 pinned), verbatim ayah text with
  per-ayah sha256, tokens with spans into the verbatim text, normalised search column.
- Normalisation rules v2 with two levels: hamza-preserving (used when the query has a hamza) and
  hamza-insensitive; search modes word, phrase, prefix, exact (mark order ignored).
- Index verified on open (every ayah's sha256 and the pinned digest of all ayat); `verify="full"`
  also checks the derived tables.
- Independent review round 1 (A7) addressed: symlink-safe atomic writes of index and manifest, hamza
  merging («ماء»/«ما»), tamper detection, percent-encoded read-only URI, check_sources reports tracked
  files in `build/`/`__pycache__/`, full Tanzil notice, stronger tests.
- Reproducible build with `content_sha256` and `index-lock.json`; `--check` mode used by CI.
- Tests: source integrity, counts, round trip, reference counts (22, 24), reproducibility, licence rules.
- MIT licence for `engine/`.
