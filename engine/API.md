# Read-only API and cite-only assistant (P5)

A local HTTP API over the derived index ([`api.py`](api.py)), a cite-only assistant
([`assistant.py`](assistant.py)) and one static page ([`web/index.html`](web/index.html)).
Python standard library only. Tests: [`tests/test_engine_api.py`](../tests/test_engine_api.py).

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

All routes are `GET`. Any other method (including `HEAD` and `OPTIONS`) gets `405` with `Allow: GET`.
Unknown query parameters, repeated parameters and a request body are refused with `400`.

| Route | Parameters | Returns |
|---|---|---|
| `/` | none | The static page |
| `/health` | none | `status`, `engine_version`, `read_only`, `index` (surah/ayah counts, source sha256, schema and normalisation versions, `verified_at_startup`), `tanzil_notice` (the full Tanzil copyright block stored in the index) |
| `/search` | `q` (required, at most 200 characters), `mode` = `word` (default), `phrase`, `prefix`, `exact`; `limit` 1–100 (default 20); `offset` 0–10000 | The `engine.search` result (including `match_level`: `hamza-preserving`, `hamza-insensitive`, `mixed` or `verbatim`, and `word_levels`), plus `surah_name_ar` per result and `limit`. In `exact` mode a span may be longer than the query (whole letters with their marks); it is always a verbatim slice, which the validator checks |
| `/ayah/{surah}:{ayah}` | none | `{"ayah": {ref, surah, ayah, surah_name_ar, text_original, text_sha256}}`; `404` if the ayah does not exist |
| `/surah/{n}` | none | `{"surah": {number, name_ar, name_translit, name_en, revelation, revelation_order, ayah_count, bismillah_original}, "ayat": [{ref, surah, ayah, text_original, text_sha256}, ...]}` |
| `/assistant` | `q` (required, at most 200 characters), `limit` 1–50 (default 10) | Cite-only answer, see below |

Every JSON response (errors included) is UTF-8 with `ensure_ascii=False` and carries:

- `notice`: `engine.search.DERIVED_NOTICE` (what is Quran text, what is derived);
- `attribution`: the Tanzil attribution (Tanzil Quran Text, Uthmani, Version 1.1, Copyright (C) 2007-2026
  Tanzil Project, CC BY 3.0, verbatim copies only, https://tanzil.net). The complete Tanzil copyright block
  is served once, in `/health` as `tanzil_notice`, rather than repeated in every response.

Errors: `{"error": {"status", "code", "message"}, "notice", "attribution"}`. Codes include `bad_query`,
`bad_parameter`, `unknown_parameter`, `duplicate_parameter`, `too_long`, `bad_character`, `empty`,
`bad_reference`, `not_found`, `method_not_allowed`, `bad_host`, `target_too_long`, `body_not_allowed`,
`citation_validation_failed`, `internal_error`. Messages never contain tracebacks, paths or exception text.

### Example

`GET /assistant?q=البقرة 255` (text shortened here; the API always returns the full ayah):

```json
{
 "question": "البقرة 255",
 "quran": [{"ref": "2:255", "surah": 2, "ayah": 255, "surah_name_ar": "البقرة",
            "text_original": "ٱللَّهُ لَآ إِلَـٰهَ إِلَّا هُوَ ...", "text_sha256": "f1f9b8cd...e3a"}],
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
   `آل عمران 18` (surah names as stored in the index, compared after normalisation). At most 10.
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

Response parts are separate and closed (any other field makes validation fail):

| Part | Fields | Content |
|---|---|---|
| `quran` | `ref`, `surah`, `ayah`, `surah_name_ar`, `text_original`, `text_sha256` | Verbatim ayat only |
| `derived` | `references_requested`, `references_not_found`, `query_words_norm`, `word_levels` (`[{word, level}]`), `ignored_words`, `retrieval_method`, `total_ayat_lexical` (ayat containing all words), `returned`, `truncated`, `citations` | Derived search data |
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

`assistant.validate_answer` adds the closed schema above and checks that the fixed texts are unchanged and that
citations correspond one-to-one with `quran` items. The API runs the validator on every response from
`/search`, `/ayah`, `/surah` and `/assistant` before sending it; on failure it sends `500
citation_validation_failed` and none of the payload. Tests tamper with payloads (changed diacritic, added
space, wrong hash, wrong ref, added field, shifted span) and check both the validator and the withheld response.

## Index connections and latency

`engine.search.open_index` verifies the index on every open (`text`: every ayah against its sha256 and the
pinned `ayah_text_sha256`; `full`: also `content_sha256` and an FTS5 integrity check on an in-memory copy).
The API does the `full` verification **once at start-up** and keeps the verified ayah texts in memory for
the citation validator. Each request then opens its own read-only connection with `verify="none"` (metadata
check only): `http.server` runs each request in its own thread and sqlite3 connections are not shared between
threads, so no connection, lock or `check_same_thread=False` is shared.

Measured on Haddad (Python 3.14, normalisation v3 index; 30 sequential requests over loopback, one connection
each), median / p90. Opening the index costs about 18 ms with `none`, 85 ms with `text` and 1.1 s with `full`,
so verifying on every request (`text`, opened twice for route and validation) would add about 170 ms per
request.

| Request | Latency |
|---|---|
| start-up (full verification + in-memory copy) | 0.85–1.3 s |
| `/health`, `/ayah/2:255` | 1.8 / 2.5 ms |
| `/search?q=يعقلون` (22 ayat) | 4.1 / 5.6 ms |
| `/assistant?q=يعقلون&limit=50` | 5.9 / 7.7 ms |
| `/surah/2` (286 ayat) | 6.9 / 8.3 ms |
| `/` | 0.7 / 1.1 ms |

## Security

| Control | Detail |
|---|---|
| Read-only | GET only; the index is opened `mode=ro` per request; nothing is written |
| Index integrity | Full verification at start-up; every emitted ayah is checked against the start-up copy |
| Loopback bind | Default `127.0.0.1`. A non-loopback host (`0.0.0.0`, LAN address, any name other than `localhost`) is refused unless `--allow-remote` is given. Host names are not resolved |
| Public exposure | **Not permitted before an independent security review.** `--allow-remote` exists only for that later step and prints a warning |
| DNS rebinding | When bound to loopback, the `Host` header must be `localhost`, `127.0.0.1` or `[::1]` (any port), else `421`; extra names only with `--allowed-host` |
| Input limits | `q` at most 200 characters; control, unassigned, private-use and bidirectional-override characters refused; strict UTF-8; `limit`/`offset` decimal and bounded; at most 8 query fields; request target at most 2048 characters; no body |
| Query injection | Unchanged from P1: bound SQL parameters and quoted FTS5 terms |
| Errors | JSON only, also for malformed request lines; no tracebacks or internal messages |
| Headers | `Content-Type` with charset, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cross-Origin-Resource-Policy: same-origin`; `Server` does not reveal the Python version |
| CSP | JSON: `default-src 'none'`. Page: `default-src 'none'`, inline script and style allowed only by their sha256 (computed at start-up), `connect-src 'self'`, no images, fonts, frames or forms |
| CORS | None: no `Access-Control-Allow-Origin` header is ever sent |
| Page | One file, vanilla JS, no external scripts, styles, fonts or CDNs; text is inserted with `textContent` only |
| Slow clients | 15-second socket timeout per connection; one request per connection |
| Supply chain | Standard library only (enforced by the existing test) |

Not provided, by design: authentication, TLS, rate limiting. They are not needed on loopback and must be part
of the security review before any remote exposure.
