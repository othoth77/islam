# Engine changelog

## Unreleased — completion review (2026-12-23)

- A letter that FTS5 does not know no longer widens a query to unrelated ayat; malformed queries raise `SearchError`.
- An index whose tables differ from the engine's schema is refused, also by the default check.
- Plain-text output of `engine.search` and `engine.affix` ends with the source and licence line.
- API: requests in progress finish on SIGTERM and SIGINT; the log never holds the search text; malformed requests get
  400 instead of 500; `/surah/{n}` carries the full Tanzil block. Assistant: references such as `2:0` no longer fail,
  and a number after a numeric reference is no longer read as another ayah.
- [OPERATIONS.md](OPERATIONS.md) and an example systemd unit (not installed anywhere).

## Unreleased — P4 (evaluation only)

- P4: semantic-search evaluation (engine/eval/, SEMANTIC.md). Evaluation only; no model or dependency
  added to the engine runtime.

## Unreleased — P5 (local API and cite-only assistant)

- Read-only HTTP API (`python3 -m engine.api`, stdlib, `127.0.0.1` only by default) with `/search`,
  `/ayah`, `/surah`, `/assistant`, `/health` and a static page; cite-only assistant (explicit references
  and lexical retrieval, never generated interpretation).
- Value-level closed schemas for all routes; index file pinned by identity (503 if changed); exact-mode
  cost bounds; total connection deadline and connection limit; duplicate Host refused; cross-site browser
  requests refused. Independent review rounds 1–2 addressed.

## Unreleased — P2, P3

- Golden query set (`engine/golden/search-golden.json`, 57 queries) cross-checked by an independent
  matcher over the XML; expected misses recorded (`engine/QUALITY.md`).
- `engine/affix.py`: optional HEURISTIC clitic mode, separate from the search modes, every response and
  row marked `"heuristic": true`; over/under-matching measured on hand labels.
- `engine/stats.py` (`python3 -m engine.stats`): reproducible statistics with the index `content_sha256`
  (`engine/STATISTICS.md`); every quoted figure pinned by an independent test.
- `engine/MORPHOLOGY.md`: why roots/lemmas are not implemented; design of an optional separate layer.

## 0.1.0 — 2026-12-20 (P1, core)

- Derived SQLite FTS5 index built from Tanzil Uthmani v1.1 (sha256 pinned), verbatim ayah text with
  per-ayah sha256, tokens with spans into the verbatim text, normalised search column.
- Normalisation rules v4: NFD first; two levels, hamza-preserving (for query words with a hamza) and
  hamza-insensitive; search modes word, phrase, prefix, exact (composition and mark order ignored,
  whole letters only).
- Index verified on open (every ayah's sha256 and the pinned digest of all references and texts);
  `verify="full"` also checks the derived tables and the FTS5 index.
- Independent review round 1 (A7) addressed: symlink-safe atomic writes of index and manifest, hamza
  merging («ماء»/«ما»), tamper detection, percent-encoded read-only URI, check_sources reports tracked
  files in `build/`/`__pycache__/`, full Tanzil notice, stronger tests.
- Independent review round 2 addressed: NFC/NFD queries, references in the pinned digest, FTS integrity
  in full verification, whole-letter exact matching, symlink check before resolving, error not masked
  by temp cleanup, check_sources fails closed inside a checkout, hamza level per word, file modes.
- Seat rule fixed for marks that NFD orders between a seat letter and its hamza sign (small low meem in
  52:21 «ٱمْرِئٍۭ»; found by the P2/P3 independent statistics test); strict forms checked against an
  independent derivation. Normalisation version raised to 4, so an index built with the earlier v3
  rules is refused on open.
- Reproducible build with `content_sha256` and `index-lock.json`; `--check` mode used by CI.
- Tests: source integrity, counts, round trip, reference counts (22, 24), reproducibility, licence rules.
- MIT licence for `engine/`.
