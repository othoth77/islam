# Engine changelog

## Unreleased — improvement round (2026-12-30)

- Added: family search ([`family.py`](family.py), [`FAMILY.md`](FAMILY.md)), a derived ranked mode that also finds related forms of a word and
  modern spelling, with its own validator, in the API and on the page. On 36 public questions a relevant ayah is among the first
  ten for 78 % instead of 56 % in `ranked`. It joins some unrelated words, and no linguist has reviewed the rules.
- `modern` mode, rules version 2 ([`SPELLING.md`](SPELLING.md)): final yeh and waw the text leaves out, at listed places; "my" after a joined
  vocative; the alef read only in pause; hamzas without a seat; 13 more exceptions; and a label on matches whose final ى or ي is
  not the typed one. A second reference set, written before the rules were changed.
- Page: rewritten. Reading a surah and going to an ayah in it, an ayah in its context, copying with reference and credit, 20 results per page,
  Arabic error messages, other modes offered when nothing is found, dark and print styles. The state is in the URL fragment only and
  nothing is stored. The size limit in the test rose from 16 to 20 KiB.

## Unreleased — build round (2026-12-23)

- Added: source evidence ([`provenance.py`](provenance.py)).
- Added: modern-spelling mode ([`spelling.py`](spelling.py), [`SPELLING.md`](SPELLING.md)), derived and separate from `search.MODES`, with its own validator,
  `validate_spelling`. Attached particles are not removed; 101 keys join forms that word mode keeps apart; the rules were made
  by an AI agent and no linguist has reviewed them.
- Added: ranked any-word search ([`rank.py`](rank.py)) with its own validator, `validate_rank`. It is separate from `search.MODES`; a
  score is lexical closeness, not relevance. It finds nothing for a question that shares no word with the ayah, and it does not
  solve modern spelling.
- Added for the evaluation only: the comparison tool `engine/eval/compare.py` and the reference set
  `engine/golden/modern-spelling.json` (written by an AI agent, awaiting human review); the evaluation scripts are hardened (not
  yet run in this form).
- API: new routes `/surahs`, `/surah/{n}?from=&to=`, `/stats` and `/openapi.json` (OpenAPI 3.1, [`openapi.py`](openapi.py)); one table of all
  error codes.
- API and page: the search modes `modern` and `ranked`, each with its own closed validator, a note on what it is not, and the
  spelling rules shown with every ayah. Start-up takes about 1.6 s and 30 MiB more, because their word tables are built then.
- API: new error codes `no_searchable_word` (it was `bad_query`) and `too_many_words`; a match span given twice is refused; a first
  `/stats` request that waits no longer holds a search slot; a missing index says how to build it.
- API: browser requests from another local port (`same-site`) are refused like cross-site ones; the number of results must fit
  `total_ayat`, `limit` and `offset`, otherwise the answer is withheld; an unknown search mode is rejected, where the validator
  used to accept it as word search.
- Page: a surah or a range of it can be shown; ayat fall back to a general font when no Quran font is installed.
- Fixed: the hamza level is chosen per word also when a character other than a space separates the words. الأرض-ما now finds 91 ayat,
  before 81, because the hamza of the first word also set the level of the second.
- Fixed: a search mode without an implementation is refused instead of running as word search.
- Fixed: `affix` checks `limit` and `offset` like the other modes.
- `verify_upstream.py` retries transient network errors only (3 attempts per file, 10 retries per run), https only, 64 MB per file;
  the importer refuses to delete folders it did not write; `backup.py` accepts relative folders on Python 3.10 and 3.11.
- `stats --out` replaces a hard link instead of writing through it, keeps the file mode, and refuses devices, pipes and folders.
- Fixed: a finished connection left a reference cycle, so the API server kept 6 to 20 KB per
  request, depending on the Python version, until Python's collector ran.
- Documentation: Arabic [user guide](USER_GUIDE.ar.md), [developer guide](DEVELOPER_GUIDE.md), restore checklist and list of what is
  untested in [OPERATIONS.md](OPERATIONS.md), module and test tables completed.
- Heavy tests of this round: [results](../audits/2026-12-30/local-ci/README.md) and
  [what is still not run](../audits/2026-12-23/build-round/deferred-tests.md).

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
