# Read-only API and cite-only assistant (P5)

A local HTTP API over the derived index ([`api.py`](api.py)), a cite-only assistant
([`assistant.py`](assistant.py)) and one static page ([`web/index.html`](web/index.html)).
[`openapi.py`](openapi.py) describes the API in OpenAPI 3.1. Python standard library only. Tests: [`tests/test_engine_api.py`](../tests/test_engine_api.py).

```bash
python3 -m engine.build_index                 # once: build build/quran-index.sqlite
python3 -m engine.api                         # http://127.0.0.1:8723/  (loopback only, Ctrl-C to stop)
python3 -m engine.api --port 0 --quiet        # any free port, no request log
python3 -m engine.assistant "البقرة 255"       # the assistant without the server (JSON on stdout)
```

## Decision: no FastAPI for now

FastAPI is **not** added in this phase. `engine/` is standard-library only and a test enforces it
(`test_engine_uses_standard_library_only`). FastAPI would bring FastAPI, pydantic (with its compiled core),
starlette and uvicorn, and their transitive dependencies: none of them has been reviewed, pinned with hashes
or recorded in [DATA_SOURCES.md](DATA_SOURCES.md). The API therefore uses `http.server`.

The request logic lives in `App.handle(method, target, headers) -> (status, headers, body)`, which knows
nothing about the HTTP server. `_Handler` is a thin `http.server` adapter around it. A FastAPI (or other
ASGI/WSGI) adapter can call `App.handle` in the same way once its dependencies have passed a review; the
routes, validation and citation checks would not change.

## Routes

All routes are `GET`. Any other method (including `HEAD` and `OPTIONS`) gets `405` with `Allow: GET` (no body
for `HEAD`). Unknown query parameters, repeated parameters, a request body (`Content-Length` above 0 or any
`Transfer-Encoding`), a malformed or blank request line, duplicate `Host` or
`Content-Length` headers and HTTP/0.9 request lines are refused with `400`. Numbers in paths and parameters
are ASCII digits only.

| Route | Parameters | Returns |
|---|---|---|
| `/` (also `/index.html`) | none | The static page |
| `/health` | none | `status`, `engine_version`, `read_only`, `index` (surah/ayah counts, source sha256, schema and normalisation versions, `verified_at_startup`), `tanzil_notice` (the full Tanzil copyright block stored in the index) |
| `/search` | `q` (required, at most 200 characters), `mode` = `word` (default), `phrase`, `prefix`, `exact`, `ranked`, `family`, `modern` (see [Optional modes](#optional-modes)); `limit` 1–100 (default 20); `offset` 0–10000. `exact` needs at least 2 letters (marks not counted) and is refused when the substring occurs in more than 1,000 ayat | The `engine.search` result (including `match_level`: `hamza-preserving`, `hamza-insensitive`, `mixed` or `verbatim`, and `word_levels`), plus `surah_name_ar` per result and `limit`. In `exact` mode a span may be longer than the query (whole letters with their marks); it is always a verbatim slice, which the validator checks |
| `/ayah/{surah}:{ayah}` | none | `{"ayah": {ref, surah, ayah, surah_name_ar, text_original, text_sha256}}`; `404` if the ayah does not exist |
| `/surahs` | none | `{"surahs": [{number, name_ar, name_translit, name_en, revelation, revelation_order, ayah_count}, ...], "metadata_source"}`: all 114, no Quran text (the basmala is left out too). `metadata_source` credits Tanzil Quran Metadata |
| `/surah/{surah}` | `from`, `to` (both optional) | `{"surah": {number, name_ar, name_translit, name_en, revelation, revelation_order, ayah_count, bismillah_original}, "ayat": [{ref, surah, ayah, text_original, text_sha256}, ...], "tanzil_notice"}`: the full Tanzil copyright block comes with it. With `from` or `to`, only those ayat and `"range": {"from", "to"}`; an open end is the first or last ayah. Both are 1-286 without leading zeros (`bad_parameter`) and must satisfy `from <= to <= ayah_count` (`bad_range`); nothing is clipped silently |
| `/stats` | none | `stats_version`, `engine_version`, `index` (sha256 values and versions), `definitions`, `totals` (surahs, ayat, words, marks, tokens, letters), `revelation`, `surahs` (114 rows); see [Statistics](#statistics) |
| `/assistant` | `q` (required, at most 200 characters), `limit` 1–50 (default 10) | Cite-only answer, see below |
| `/openapi.json` | none | OpenAPI 3.1 description of all of this; see [OpenAPI](#openapi) |

Every JSON response (errors included) is UTF-8 with `ensure_ascii=False` and, except `/openapi.json` (which has
them as `info.x-notice` and `info.x-attribution`), carries:

- `notice`: `engine.search.DERIVED_NOTICE` (what is Quran text, what is derived);
- `attribution`: the Tanzil attribution (Tanzil Quran Text, Uthmani, Version 1.1, Copyright (C) 2007-2026
  Tanzil Project, CC BY 3.0, verbatim copies only, https://tanzil.net). The complete Tanzil copyright block
  is served as `tanzil_notice` by `/surah/{n}` and `/health`; the other responses carry the attribution only.

### Errors

Every error has the same shape: `{"error": {"status", "code", "message"}, "notice", "attribution"}`. Branch on
`code`; `message` is for people and may change. Messages never contain tracebacks, paths or exception text. This is
the complete list (`api.ERRORS`; the server cannot raise a code that is not in it):

| Code | Status | Meaning |
|---|---|---|
| `bad_request` | 400, 414, 431, 505 | Malformed HTTP: request line, headers or version |
| `bad_target` | 400 | The request target cannot be parsed |
| `bad_encoding` | 400 | The path is not valid UTF-8 |
| `bad_query` | 400 | The query string is malformed, or the engine cannot search the text |
| `bad_character` | 400 | A control, unassigned, private-use or bidirectional-override character |
| `body_not_allowed` | 400 | A GET request with a body |
| `duplicate_header` | 400 | Host or Content-Length given more than once |
| `unknown_parameter` | 400 | A parameter this route does not have |
| `duplicate_parameter` | 400 | A parameter given twice |
| `bad_parameter` | 400 | A parameter value outside its allowed values |
| `bad_range` | 400 | From/to are not a range inside the surah |
| `bad_reference` | 400 | The path is not a surah or ayah reference in ASCII digits |
| `empty` | 400 | Q is missing or blank |
| `too_long` | 400 | Q is longer than allowed |
| `query_too_short` | 400 | Exact mode: too few letters |
| `no_searchable_word` | 400 | Q has no word left after normalisation, in any mode but exact |
| `too_many_words` | 400 | Ranked, family or modern mode: more words than the mode accepts |
| `query_too_common` | 400 | Exact mode: the text occurs in too many ayat |
| `cross_site` | 403 | A browser request from another site, or from another origin (port) of this one |
| `not_found` | 404 | No such route, surah or ayah |
| `method_not_allowed` | 405 | A method other than GET |
| `target_too_long` | 414 | The request target is longer than allowed |
| `bad_host` | 421 | The Host header is not allowed |
| `internal_error` | 500 | Unexpected failure; no detail is given |
| `citation_validation_failed` | 500 | The response failed validation and was withheld |
| `busy` | 503 | Too many connections or concurrent searches; retry |
| `index_changed` | 503 | The index file changed since start-up; restart the server |

### Statistics

`/stats` serves the counts of [`stats.py`](stats.py), with the definitions of [STATISTICS.md](STATISTICS.md). They are
computed by the first request (about a second; it uses one of the two search slots; concurrent first requests wait
without a slot for the same computation, at most 5 s, then `busy`) and kept until the server stops. Before each response, every figure is compared with a
second count made from the start-up copy of the verbatim text instead of the token table. The word-form frequencies
and the numbers of distinct forms are **not** served, because checking them the same way would need the whole text to be
normalised again; `python3 -m engine.stats` prints them.

### OpenAPI

`/openapi.json` is built at start-up from the tables the handlers themselves use: `api.ROUTES` (paths, parameters,
limits, defaults), `api.SEARCH_MODES` and `api.ERRORS`. The response schemas are in [`openapi.py`](openapi.py); each names the closed
key set its validator checks, and any difference stops the server from starting. Tests check real responses and refusals
of every route against it, and try each parameter at and just beyond its described limits.

### Optional modes

They are separate from the four strict modes and never share their counts. All accept the parameters of `/search`, use
the same two slots, and return the usual fields plus their own:

| Mode | What it does | Extra fields |
|---|---|---|
| `ranked` ([`rank.py`](rank.py)) | Ayat with **any** of the words, by lexical closeness (BM25). A score is not relevance, authority or meaning, and scores compare within one answer only. Question and function words are left out | `ranked`, `rank_version`, `ignored_words`, `only_stopwords`, `unmatchable_words`, `rank_notice`; per result `rank`, `score`, `matched_words_norm`. `query_norm` and `match_level` are null when no word can occur in the text |
| `family` ([`family.py`](family.py), [FAMILY.md](FAMILY.md)) | Like `ranked`, and also finds related forms and modern spelling («صبر» finds «الصابرين»). **Derived:** rules by an AI agent, not reviewed by a linguist; they also join unrelated words. `total_ayat` is not a word count | `ranked`, `derived`, `family_version`, `ignored_words`, `only_stopwords`, `unmatchable_words`, `family_notice`; per result `rank`, `score`, `matched_words_norm`, `derived`; per match `how` (`word`, `stem`, `skeleton`) |
| `modern` ([`spelling.py`](spelling.py), [SPELLING.md](SPELLING.md)) | Every word, also in modern spelling («الصلاة»: 55 ayat, 0 in word mode). **Derived:** the rules were written by an AI agent and no linguist has reviewed them. `total_ayat` is not an exact-word count | `phrase` (always false here), `derived`, `spelling_version`, `exact_word_total_ayat`, `matched_forms`, `spelling_notice`; per result `rules`, `derived`; per match `rules` |

Refusals: `empty`, `too_long`, `no_searchable_word`, and `too_many_words` (more than 100 different words in `ranked` or `family`, 200
words in `modern`; 200 characters cannot hold that many, so this is a second line). The phrase form of modern
spelling is available on the command line only.

Their word tables are built and checked once at start-up, before the first request, because the first call would
otherwise take that time while holding a slot. See [Performance](#performance) for the cost.

### Adding a search mode

`engine.search.MODES` and `validate_search` stay as they are: four strict modes. An optional mode is a module of its own
and one entry in `api.SEARCH_MODES`; the parameter check, the search slots, the logging rules and the OpenAPI description
follow from the entry. It has:

- `run(con, query, limit, offset)`: returns the shape of `engine.search.search`, with `mode` set to the new name.
- `validate(src, payload, query, limit, offset)`: the module's own closed validator. It gets the response exactly as `run`
  returned it. The API itself checks what it adds (`limit`, `attribution`, `surah_name_ar`), the mode label, and all
  verbatim text, the closed key sets, the request's values, the fixed texts, unique references and the counts
  (`assistant.validate_optional_mode`). So a validator that checks too little still cannot let a new field through.
- `schema`, `result_schema`, `match_schema`: a JSON schema for each field the mode adds or changes.
- `check(query)` (optional): refuses a query before it takes a search slot.
- `prepare(con, src)` (optional): builds at start-up what the first call would otherwise build.

A mode outside `engine.search` without a validator of its own stops the server from starting. A test
checks real responses of every entry against `/openapi.json` and drops each described field once; another one requires a
line in the page's `MODES` table (`mode: "name|explanation"`), from which the page builds its list.

### Example

`GET /assistant?q=البقرة 255` (text shortened here; the API always returns the full ayah):

```json
{
 "question": "البقرة 255",
 "quran": [{"ref": "2:255", "surah": 2, "ayah": 255, "surah_name_ar": "البقرة",
            "text_original": "ٱللَّهُ لَآ إِلَـٰهَ إِلَّا هُوَ ...", "text_sha256": "f1f9b8cd...e3a"}],
 "derived": {"references_requested": ["2:255"], "references_not_found": [], "query_words_norm": [],
             "word_levels": [], "ignored_words": [], "retrieval_method": null, "total_ayat_lexical": null, "returned": 1,
             "truncated": false,
             "citations": [{"ref": "2:255", "retrieved_by": ["explicit_reference"], "matched_words_norm": [],
                            "matches": []}]},
 "notice": "...", "attribution": "...", "policy": "..."
}
```

## The cite-only assistant

The assistant returns **only ayat**. It never writes a sentence of its own about an ayah: no interpretation,
no tafsir, no translation, no paraphrase, no summary, and it attributes no meaning to the Quran. It uses no
language model and no network.

1. **Explicit references** are read from the question: `2:255`, `٢:٢٥٥`, `البقرة 255`, `سورة البقرة آية 255`,
   `آل عمران 18` (surah names as stored in the index, compared after normalisation). At most 10. A number that is
   not a valid ayah (`2:0`, `2:999`) is reported in `references_not_found`. **Ranges are not expanded**: `2:255-257`
   gives 2:255 only, and `257` is listed in `ignored_words`. A surah name takes the number after it even across
   punctuation, but not across a numeric reference («البقرة 2:255 3» is 2:255 only).
2. **Arabic words** of the question are normalised (rules of [`normalize.py`](normalize.py)); a short, fixed list
   of question and function words (ما، من، في، معنى، تفسير، سورة، آية ...) is dropped and reported back in
   `derived.ignored_words`, as are Latin words. At most 8 words are used.
3. **Lexical retrieval** with `engine.search` in `word` mode. Words are passed as typed, so the engine's own
   per-word hamza rule (`normalize.level_of`) applies: a word written with hamza is matched hamza-preserving
   («ماء» is not «ما»), otherwise hamza-insensitive (maddah alone, as in «آ», is not a hamza). Stopwords are
   compared with the same per-word rule, so «ماء» is not dropped as «ما». `derived.word_levels` passes the
   engine's `[{word, level}]` through.
   First, ayat containing all the words (`lexical_all_words`). If none does and there are several words, each word is searched on its own and the
   results are merged in mushaf order (`lexical_any_word`).

Response parts are separate and closed: any other field, and any value not described here, makes validation
fail (see the validator below):

| Part | Fields | Content |
|---|---|---|
| `quran` | `ref`, `surah`, `ayah`, `surah_name_ar`, `text_original`, `text_sha256` | Verbatim ayat only |
| `derived` | `references_requested`, `references_not_found`, `references_truncated` (references after the 10th, not looked up), `query_words_norm`, `word_levels` (`[{word, level}]`), `ignored_words`, `retrieval_method`, `total_ayat_lexical` (ayat containing all words), `returned`, `truncated`, `citations` | Derived search data |
| `derived.citations[i]` | `ref`, `retrieved_by`, `matched_words_norm`, `matches` (`start`, `end`, `form_original`) | How `quran[i]` was found; spans are code-point offsets into its `text_original` |
| `question`, `notice`, `attribution`, `policy` | strings | The question as received and three fixed texts |

A lexical match does not mean that an ayah answers the question; the fixed `policy` text says so.

### Citation validator

`assistant.validate_citations(con, payload)` walks any response and, for every object with ayah text or
spans, checks against the index:

- `ref` exists; `text_original` is byte-identical (UTF-8) to the index text, so a Unicode-normalised or
  otherwise "equivalent-looking" copy is refused;
- `text_sha256` equals sha256 of the text and the index value; `surah`/`ayah` agree with `ref`;
- every match lies inside the ayah and `form_original == text_original[start:end]`;
- `bismillah_original` equals the index value for its surah.

The API validates against `assistant.VerifiedText`: an in-memory copy of all 6,236 ayat (and the bismillah
values) taken at start-up from an index opened with `verify="full"`. A change to the index file after start-up
therefore cannot get altered ayah text through; such a response is withheld (tested), and a restart refuses
the changed index.

Every route also has a closed schema with checked **values**, so no field can carry free text:

- **`validate_answer(src, payload, question)`** (assistant):
  - `question` must equal the request's `q`.
  - `references_requested`, `references_truncated`, `references_not_found`, `ignored_words` and
    `query_words_norm` are recomputed from the question with the same parser and must be equal.
  - `word_levels` must be the engine's `[{word, level}]` for those words, with `level` limited to
    `hamza-preserving` / `hamza-insensitive`.
  - `retrieval_method` ∈ {null, `lexical_all_words`, `lexical_any_word`} (null exactly when there is no
    searchable word); `retrieved_by` is a non-empty set from those methods plus `explicit_reference` (the latter
    only for a ref the question contains).
  - `total_ayat_lexical` and `returned` are ints (not bool), `returned == len(quran)`, `truncated` is a bool.
  - Refs match `^[1-9][0-9]{0,2}:[1-9][0-9]{0,2}$` (no zero padding), exist, and are unique; `surah`/`ayah` are
    ints equal to the ref; `surah_name_ar` equals the index name.
  - A lexical citation has at least one span and at least one matched word; every matched word comes from the
    question's words, every span matches one of them at its level, and every matched word has a span. An
    explicit-only citation has no words and no spans.
- **`validate_search`**: closed keys; `query`, `mode`, `limit`, `offset` equal to the request; `query_norm`,
  `word_levels` and `match_level` equal to what the engine's planner produces for the query; results with
  closed keys, canonical unique refs in mushaf order, index surah names; **every hit carries at least one span,
  and every span matches a query word** (or, in exact mode, contains the query's exact form).
- **`validate_ayah`** / **`validate_surah`**: closed keys; the requested ref; for `/surah`, the surah record
  equals the index row and `ayat` are exactly the surah's ayat (or the requested range) in order.
- **`validate_surahs`**, **`validate_stats`**, **`validate_health`**: equal, value by value, to what the start-up copy
  gives.

#### What validation does not prove

The validators show that what is sent is verbatim, matches the query and is labelled correctly. Those of `ranked`, `family` and
`modern` also recompute the whole answer from the start-up copy, so a missing hit or a wrong total is refused; they share
the search's rules, so an error in a rule is not found. The validators of the other modes do not search again, so they do
not prove that nothing is missing:

- `total_ayat` must be a possible count (0 to 6,236) and the number of results must be exactly what `total_ayat`, `limit`
  and `offset` imply. A wrong total that still fits a full page passes, and so does a consistent answer that leaves out
  a hit and lowers the total (down to an empty answer with total 0).
- In `/assistant`, the ayat asked for by reference must come first and be complete, and `lexical_all_words` hits must
  equal `total_ayat_lexical` unless `truncated` is true. For `lexical_any_word` a missing hit is not detected.
- `query_norm`, `word_levels` and the query words come from the same planner and parser as the search, so an error in
  those is not found here.
- A match can lack one of its spans.

Completeness rests on the index verification at start-up and on the golden and quality tests, which compare the engine
with an independent reading of the XML.

The API runs the route's validator on every response before sending it (the page and `/openapi.json` are fixed at
start-up and hold no ayah); on failure it sends `500
citation_validation_failed` and none of the payload. Tests inject free text into every field of an answer and of
the other payloads and expect rejection, and check the withheld responses.

## Index connections and latency

`engine.search.open_index` verifies the index on every open (`text`: every ayah against its sha256 and the
pinned `ayah_text_sha256`; `full`: also `content_sha256` and an FTS5 integrity check on an in-memory copy).
The API does the `full` verification **once at start-up** and keeps the verified ayah texts and surah table in
memory for the validators. The served file is **pinned** by `(st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns)` (the change time cannot be set back with `os.utime`): it is
checked before and after every request, and any replacement or modification (even byte-identical) gives `503
index_changed` until the server is restarted, which re-verifies it. Derived data (tokens, FTS) therefore cannot
be swapped under the verified copy; as a second line, hits without spans or with spans that do not match the
query are refused by the validators. Each request then opens its own read-only connection with `verify="none"` (metadata
check only): `http.server` runs each request in its own thread and sqlite3 connections are not shared between
threads, so no connection, lock or `check_same_thread=False` is shared.

Verifying on every request (`text`, opened twice for route and validation) would add about 45 ms per request; see
the costs below.

## Performance

`/surahs`, `/surah/{n}` with a range, `/stats` and `/openapi.json` were added after these measurements and have not been
benchmarked.

Measured on 2026-12-23 with the normalisation v4 index, Python 3.14.4, on a 6-core/12-thread desktop CPU of 2017
(AMD Ryzen 5 1600), 30 GiB RAM. The machine was **heavily loaded by other work** (load average 32-50), and server and client ran
at `nice 10`, so these are pessimistic figures, not a best case. Client on loopback, one new connection per request
(the server closes each), all validators and the file-identity check included. n = 100 sequential requests per row,
15 for the two rows marked *.

| Request | p50 | p95 | p99 | max (ms) |
|---|---|---|---|---|
| `/` | 0.7 | 1.2 | 1.8 | 4.9 |
| `/health` | 1.2 | 1.6 | 2.1 | 3.5 |
| `/ayah/2:255` | 1.3 | 2.1 | 2.4 | 2.6 |
| `/surah/2` (286 ayat, 144 KiB) | 13.5 | 15.9 | 17.1 | 17.1 |
| `/search` word, 22 ayat | 4.3 | 8.9 | 9.9 | 11.1 |
| `/search` word, very common word, `limit=100` | 29.2 | 36.0 | 38.5 | 38.7 |
| `/search` phrase | 5.5 | 6.2 | 6.6 | 32.6 |
| `/search` prefix, `limit=100` | 33.8 | 41.0 | 46.2 | 48.0 |
| `/search` exact, 22 ayat | 47.6 | 54.1 | 54.6 | 55.0 |
| `/search` exact, common word, `limit=100` * | 249 | 269 | - | 269 |
| `/search` prefix, one letter repeated 100 times (slowest query found; before repeated words were searched once) * | 437 | 471 | - | 471 |
| `/assistant` one reference | 2.1 | 4.6 | 5.0 | 5.2 |
| `/assistant` word, `limit=50` | 5.9 | 12.7 | 13.1 | 30.1 |
| `/assistant` 8 words, any-word fallback, `limit=50` | 60.2 | 65.7 | 68.6 | 70.8 |

- Throughput, random mix of the rows above without the slowest query: 52 requests/s with 4 clients for 18 s (938
  requests, all 200, every body identical to its reference; p50 39 ms, p95 302 ms, max 573 ms), 61 requests/s with
  one client (that run also left out the common exact query). Python runs one request at a time (GIL), so more clients add waiting, not throughput.
- Start-up (full verification, in-memory copy): 0.85-1.1 s. Opening the index: 0.2 ms with `none`, 22 ms with
  `text`, 0.7 s with `full` (medians).
- **With the optional modes** (added later; one light run each on 2026-12-23, not a benchmark): start-up 2.6 s instead of
  1.0 s, about 1.6 s of it for the word tables, and about 70 MiB RSS (peak 85 MiB) instead of 40 MiB. After that, a `modern` query took
  4-42 ms and a `ranked` one 1-58 ms with `limit=100`. The tables are never built during a request.
- **With `family` as well** (2026-12-30, busy machine, both versions side by side, three starts each): start-up 4.9-5.0 s instead of
  2.7-4.3 s, 120 MiB RSS instead of 85 MiB, and 25-30 ms (median) for a `family` query with `limit=100`.
- Memory (RSS) before that: 34 MiB after start-up, 45 MiB after about 2,700 requests, peak 48 MiB. Threads and file descriptors
  returned to their start values (1 and 4). Two-hour soak on
  2026-12-30, four clients, all routes: 270,190 answers, all as expected; memory 104.7 MiB after one minute, 110.1 MiB at the end;
  threads and open files unchanged ([log](../audits/2026-12-30/local-ci/soak-864ae28.log)). Slower growth over days is not excluded.

## Running and stopping

- The `serving read-only on http://...` line on stderr appears after the full verification; the port is open just
  before it. Exit codes: 0 stopped by a signal, 2 start-up refused (bind, port, index), 130 interrupted by Ctrl-C while verifying.
- `SIGTERM` and `SIGINT`: accepting stops within 0.5 s, accepted requests are finished (at most 10 s, the connection
  deadline), exit code 0. A second signal ends the process at once. A connection still in the listen queue is reset.
- `/health` gives 200 only when the index file is still the verified one; `503 index_changed` needs a restart, `503
  busy` means that 32 connections are open. `/` does not check the index. Anything that changes the index file's
  inode or change time triggers `index_changed`: rebuilding it, `chmod`, `chown`, and also a **hard link** to it
  (so no hard-link backups of the served file). Reading or copying it does not.
- Log (stderr): one line per request with the client address, method, path and status. The query string is never
  logged (`?[query not logged]`), a request line that is not exactly one of the routes is not quoted at all, and control characters are escaped. `--quiet` turns these lines off. Server
  failures are always logged, by kind only: `ERROR: internal error: <exception type>`, `ERROR: citation validation
  failed: response withheld`, `ERROR: connection handler: <exception type>`.
- The page uses fonts installed on the reader's device; without one that has the Quranic letters and signs, the
  browser draws boxes. The text sent is complete either way. [Amiri Quran](https://github.com/aliftype/amiri) (SIL OFL 1.1,
  not part of this repository) 1.003 has all characters of the text; on Debian and Ubuntu it is in the package `fonts-hosny-amiri`.

- The page searches (20 results at a time), and shows a surah, an ayah in its surah, or a range. Each ayah is shown with
  its reference; its source, its sha256 and the derived data are under «التفاصيل». The copy button copies the API's text
  unchanged, the reference and the API's `attribution`. Every control has a label and works from the keyboard; results
  are announced through a status region.
- The page keeps its state in the URL fragment only (`#q=&m=&p=` or `#s=&a=&b=`), which a browser does not send to the
  server. The search itself is still a request to `/search?q=` or `/assistant?q=`, whose query string is not logged.
  A shared or bookmarked address, and the browser's history, do contain the search text.

## Security

| Control | Detail |
|---|---|
| Read-only | GET only; the index is opened `mode=ro` per request; nothing is written |
| Index integrity | Full verification at start-up; file pinned by identity (503 if it changes); every emitted ayah and span is checked against the start-up copy |
| Expensive requests | Exact mode needs 2 letters and at most 1,000 candidate ayat (counted first, a few ms); `/search` and `/assistant` share 2 slots, a third waits up to 2 s, then `503 busy` |
| Loopback bind | Default `127.0.0.1`. A non-loopback host (`0.0.0.0`, LAN address, any name other than `localhost`) is refused unless `--allow-remote` is given. Host names are not resolved |
| Public exposure | **Not permitted before an independent security review.** `--allow-remote` exists only for that later step, requires at least one `--allowed-host` (the Host check is never off) and prints a warning |
| DNS rebinding | When bound to loopback, the `Host` header must be `localhost`, `127.0.0.1` or `[::1]` (any port), else `421`; extra names only with `--allowed-host`; two `Host` headers give `400` |
| Cross-site pages | A browser request marked `Sec-Fetch-Site: cross-site` or `same-site` gets `403 cross_site`, so neither a page on another site nor one served from another local port can use the two search slots. The page itself (`same-origin`), a typed address or bookmark (`none`) and requests without the header, such as curl, are unaffected; a link on another site or port that leads here is refused too |
| Input limits | `q` at most 200 characters; control, unassigned, private-use and bidirectional-override characters refused; strict UTF-8; `limit`, `offset`, `from` and `to` decimal and bounded; at most 8 query fields; request target at most 2048 characters; no body |
| Query injection | Unchanged from P1: bound SQL parameters and quoted FTS5 terms |
| Errors | JSON only, also for malformed request lines; no tracebacks or internal messages |
| Headers | `Content-Type` with charset, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cross-Origin-Resource-Policy: same-origin`; `Server: quran-engine-api` (no Python version) |
| CSP | JSON: `default-src 'none'`. Page: `default-src 'none'`, inline script and style allowed only by their sha256 (computed at start-up), `connect-src 'self'`, no images, fonts, frames or forms |
| CORS | None: no `Access-Control-Allow-Origin` header is ever sent |
| Page | One file, vanilla JS, no external scripts, styles, fonts or CDNs; text is inserted with `textContent` only |
| Slow clients | A total deadline of 10 s per connection (the socket is shut down when it expires, whatever the client sends), plus a 5 s timeout per read; one request per connection; at most 32 concurrent connections (handler threads), beyond that `503 busy` at once |
| Supply chain | Standard library only (enforced by the existing test) |

Not provided, by design: authentication, TLS, per-client rate limiting. They are not needed on loopback and must be part
of the security review before any remote exposure.
