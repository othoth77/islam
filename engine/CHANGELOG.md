# Engine changelog

## 0.1.0 — 2026-12-20 (P1, core)

- Derived SQLite FTS5 index built from Tanzil Uthmani v1.1 (sha256 pinned), verbatim ayah text with
  per-ayah sha256, tokens with spans into the verbatim text, normalised search column.
- Normalisation rules v1; search modes word, phrase, prefix, exact.
- Reproducible build with `content_sha256` and `index-lock.json`; `--check` mode used by CI.
- Tests: source integrity, counts, round trip, reference counts (22, 24), reproducibility, licence rules.
- MIT licence for `engine/`.
