# A7 review: othoth77/islam PR #4 (`engine/p5-api` @ eaedd2f, stacked on `engine/p1-core` @ 42b00c5)

Review only: nothing edited, committed, pushed or posted. Attacks ran against one server I started on
`127.0.0.1:18723`, serving a scratch copy of the index (`python3 -m engine.api --port 18723 --index <copy>`).
I stopped it afterwards (verified with `ps`). Mutations ran on `git archive` copies under
`<scratch>/a7/p5/`.
Diff reviewed: `git diff engine/p1-core...engine/p5-api` (api.py, assistant.py, web/index.html, API.md,
tests/test_engine_api.py).

## Verdict: CHANGES REQUESTED

The HTTP surface is solid for a loopback tool:
- Request smuggling and pipelining are neutralised (one request per connection, then close).
- Malformed request lines and oversized headers get JSON errors.
- DNS rebinding is refused (421).
- The page uses no `innerHTML`, and its CSP is strict and hash-based.
- Errors do not leak internals.
- Stdlib only; no outbound network.

One major problem: the assistant's "closed schema" closes keys but not values. Every derived field,
plus `surah_name_ar` inside the `quran` part, accepts arbitrary free text and passes `validate_answer`.
API.md presents that validator as the enforcement of the cite-only rule. The remaining findings are minor.

## Baseline
```
python3 -m unittest discover -s tests          -> OK   (3.14.4)
python3.12 -m unittest tests.test_engine_api   -> OK   (uv 3.12.14)
python3 -m engine.build_index --check          -> content_sha256 96a12b3c..., 0 difference(s)
validate_quran OK | validate_markdown 173 files 0 errors | check_sources 0 errors (quarantined=27) | check_duplicates 0
build_register.py; git status --porcelain -> empty
git diff engine/p1-core...engine/p5-api --stat -- sources quran .github scripts -> empty
```
No secrets in added lines (the only hit is a test string, "secret /home/path detail", checked to
never be emitted). api.py and assistant.py contain no `urlopen`, `http.client` or socket clients.

---

## Findings (verified)

### P5-1 (major, cite-only rule): `validate_answer`'s closed schema does not constrain values
`engine/assistant.py:330-355` checks key sets and the three fixed texts, but never the types or contents
of the derived values. The docstring says "no field can carry free text". API.md says "Response parts
are separate and closed (any other field makes validation fail)". Both overstate it: it holds for added
keys, not for free text in existing fields. Probes on a real `answer(con, "يعقلون", 2)` payload, each
validated with `validate_answer(VerifiedText, payload)`:
```
free text in derived.retrieval_method ('معنى الآية: ...')         ACCEPTED
free text in ignored_words / matched_words_norm / retrieved_by     ACCEPTED
free text in word_levels[].word / references_not_found             ACCEPTED
returned as a string                                               ACCEPTED
surah_name_ar arbitrary inside the quran part ('سورة الرحمة — معناها ...')   ACCEPTED
question replaced ('الجواب: ...')                                  ACCEPTED
duplicate quran item + citation with the same ref                  ACCEPTED
surah as float, ref zero-padded ('002:...')                        ACCEPTED
controls: trailing space in text_original / extra key              refused / refused
```
Today `answer()` does not insert such text, so this is a guard that would not fire, not a live leak. But
the validator is the safety net for the owner's rule, including for any later change. Suggested closure:
- `retrieval_method` ∈ {None, `lexical_all_words`, `lexical_any_word`}, and `retrieved_by` ⊆ the same
  set plus `explicit_reference`.
- `returned` and `total_ayat_lexical` are int or None (not bool). `truncated` is bool.
- `references_*` match `^\d{1,3}:\d{1,3}$`.
- Every `*_words_norm` and `word_levels[].word` fully matches the normalised-word pattern and is derived
  from the question's tokens. `ignored_words` are tokens of the question.
- `question` equals the request's `q` (pass it in).
- `surah_name_ar` equals the index name for `surah`.
- `surah`/`ayah` are `int` and not `bool`. `ref` is canonical (no leading zeros). Refs are unique.

Mutation note: the existing test `test_assistant_never_adds_free_text` passes with all of the above
holes present.

Non-assistant routes (`/search`, `/ayah`, `/surah`) run only `validate_citations`. That function checks
`text_original`, `matches` and `bismillah_original` wherever they appear, but nothing else. Ayah text
under any other key (e.g. `"text"`) or extra keys such as `tafsir` pass:
```
search payload + {"explanation": ..., results[0].tafsir: ...}  ACCEPTED
altered ayah text under key "text"                             ACCEPTED
```
This is acceptable for search, which is not the assistant. Say so in API.md, or give these routes a
closed schema too.

### P5-2 (minor, integrity): an index swapped after start-up serves wrong hits with verbatim text
Per-request `open_index(verify="none")` (`engine/api.py:241-248`) checks metadata only. The citation
validator compares text and spans with the start-up copy. Empty `matches` and the *choice* of ayat are
not checked. Live server; `os.replace` of the served file with a copy where `ayah_norm.text_loose` of
ayah 1 = «يعقلون», FTS rebuilt:
```
/search?q=يعقلون      -> 200, total 23, results [('1:1', 0 matches), ('2:164', 1), ('2:170', 1)]
/assistant?q=يعقلون   -> 200, quran ['1:1', '2:164'], citations[0].matches = []   (al-Fatiha "found" for يعقلون)
text-tampered swap    -> 500 citation_validation_failed (correct);  file removed -> 500 internal_error
```
`/health` keeps reporting `verified_at_startup: "full"`. Fix options:
- Record `(st_dev, st_ino, st_size, st_mtime_ns)` at start-up and refuse with 503 when it changes.
- Or keep one verified file descriptor open and connect to `/proc/self/fd/N` / `file:...?immutable=1`.
- And in the validator: require lexical citations to have at least one match whose normalised form
  equals one of the query words.

### P5-3 (minor, resource exhaustion): exact mode is uncapped; any web page can trigger it
`/search?mode=exact&q=ا` costs 1.2 s CPU per request on this machine. The total is computed over all
candidates, whatever the `limit` (`engine/search.py`, exact branch). Eight concurrent requests took 11.4 s
wall (GIL-bound). The Host allowlist admits `127.0.0.1:<port>`, which is exactly what a browser sends for
a cross-site `fetch(..., {mode: "no-cors"})` or `<img src>`. Any visited page can therefore keep the CPU
busy; it cannot read the responses (no CORS). The 42b00c5 "exact-mode limits" change is documentation
only; I found no cap in code.
Fix: reject exact queries shorter than N letters (e.g. 3 base letters) or stop counting after a ceiling.
Optionally also refuse requests whose `Sec-Fetch-Site` is `cross-site`. Tests do not cover this.

### P5-4 (minor, slow clients): the 15 s timeout is per read, and threads are unbounded
`engine/api.py:316` sets a per-`recv` socket timeout. A client dripping one byte every 10 s kept a
connection open for 50 s and could continue indefinitely. `ThreadingHTTPServer` spawns a thread per
connection: 300 idle half-open connections gave 239 live threads, and the server still answered. API.md
says "15-second socket timeout per connection", which is inaccurate. Removing the timeout (`timeout =
None`) leaves every test green.
This is acceptable on loopback; it must be fixed before any `--allow-remote` use. Fix: a header-read
deadline and a bounded worker pool or connection semaphore.

### P5-5 (minor): a huge number after a surah name causes an internal 500
`engine/assistant.py:115-116,140`: the name path takes `\d+` unbounded, so
`/assistant?q=البقرة 99999999999999999999` raises sqlite `OverflowError`, which surfaces as
`500 internal_error`. There is no leak, but it should be 200 with `references_not_found` (or 400). Cap at 3
digits as `_NUM_REF` already does.

### P5-6 (minor): duplicate `Host` headers: the last one wins
`engine/api.py:332` passes `dict(self.headers.items())`, so `Host: evil.com` + `Host: localhost` → 200,
while the reverse order → 421. Browsers send one Host, so rebinding is not affected, but RFC 9112 requires
400 for duplicate Host. Use `self.headers.get_all("Host")` and refuse if it has more than one value.

### P5-7 (nit) other verified details
- `MAX_REFS` silently drops references 11 and later. With 12 refs, `references_requested` lists 10 and
  `truncated` is false. Report the dropped refs.
- HTTP/0.9 (`GET /health\r\n`) gets a bare JSON body with no status line or headers (no CSP or
  `Content-Type`). The custom `send_error` fixes 0.9 only for errors. On loopback the body is the 421
  error (no Host). With `--allow-remote` and no allowlist it would be a 200 body. Refuse 0.9 outright.
- `--allow-remote` without `--allowed-host` disables the Host check (`allowed = None`,
  `engine/api.py:371-375`). Rebinding against a LAN-exposed server then works. That is read-only public
  text, but document it or require `--allowed-host` with `--allow-remote`.
- `/ayah/٢:٢٥٥`, `limit=٥` and similar are accepted, because Python `\d` matches Unicode digits.
  API.md says "decimal numbers". This is harmless; use `[0-9]` or `re.ASCII` if strictness is wanted.
- `Server: quran-engine-api ` has a trailing space (`sys_version = ""`).
- HEAD returns 405 *with* a body; HTTP forbids a body on HEAD. The `if self.command != "HEAD"`
  branch is untested: the mutation that writes the body survives.

## What held (verified)
- **Smuggling and pipelining:** CL+TE with a smuggled `GET /surah/2`, TE-only bodies and pipelined
  requests all get exactly one response, then the connection closes.
- **Malformed input:** a TLS ClientHello gets JSON 400; `HTTP/9.9` gets JSON 505; a 70 KB header and
  101 headers get JSON 431. Bad UTF-8 is 400. `%0d%0a` in `q` is 400 `bad_character`. Traversal
  (`/../`, `%2e%2e`) is 404. Nine fields are refused. Non-numeric or negative Content-Length is 400.
  OPTIONS, `G%T` and `__INIT__` methods get 405.
- **Host:** `evil.com`, a missing Host, `localhost.`, `evil.com@localhost` and `127.1` all get 421;
  `127.0.0.1` without a port is accepted. The bind check refuses 0.0.0.0 without `--allow-remote`
  (test caught the mutation).
- **Headers and CSP:** the page CSP is `default-src 'none'` with sha256 for the one inline script and
  style; JSON responses carry `default-src 'none'`, plus nosniff, no-store, DENY and CORP same-origin.
  No CORS header.
- **Page:** the page uses only `textContent` and `append(string)`; there is no `innerHTML`. Spans are
  sliced by code points (`Array.from`), consistent with Python offsets.
- **Error leakage:** internal exceptions return a generic 500 (test covers it).
- **Startup verification:** the index is opened with `verify="full"` at start-up. A text-tampered index
  swapped in later is withheld with 500. A tampered payload is never sent (test caught the `_emit`
  mutation).
- **Assistant parsing:**
  - `2:999`, `115:1`, `1:0` and `0:1` go to `references_not_found`.
  - `٢:٢٥٥`, `۲:۲۵۵`, `البقرة ٢٥٥`, `2 : 255`, `2：255`, `سورة البقرة آية 255`, `آل عمران 18`, `ال عمران 18`,
    `يس 1`, `ق 1`, `ص 1` and `طه 1` all resolve.
  - «ماء» stays strict and is not taken as the stopword «ما».
- **Limits:** `q` over 200 characters, `limit=0` and `offset=10001` are refused.

### Mutations (`python3 -m unittest tests.test_engine_api`, fresh copy each)
Caught: validate_answer key check, `_emit` withholding, Host allowlist, bind refusal, body check, bidi
filter, JSON `send_error`, attribution setdefault, CSP hashes→`unsafe-inline`, duplicate-param check,
`MAX_LIMIT` raised, `is_loopback` accepting everything, stopword removal, and VerifiedText replaced by a
per-request connection.

Survived:
- Socket timeout removed (P5-4).
- HEAD body suppression removed (P5-7).
- Byte-equality text check removed. This is information only: the sha256 equality still forces equal text.
- Arabic-Indic digit translation removed. This is information only: Python `\d` and `int()` already
  accept those digits.

## Owner rules
- **Read-only:** GET only, `mode=ro`, nothing written.
- **No public exposure:** loopback by default; `--allow-remote` is explicit and prints a warning.
- **Cite-only:** the assistant itself generates no prose, shows `surah:ayah` and the verbatim text, and
  separates `quran` from `derived`. Its validator does not enforce the "no free text" claim (P5-1).
- **Stdlib only and no external services:** confirmed.

## Response (A6, 2026-12-20)

All findings are addressed in one commit on top of the four P5 commits ("engine: address P5 review round 1").
Every commit passes the suite on its own (Python 3.14 and 3.12).

| Finding | Change | Test (`tests/test_engine_api.py`) |
|---|---|---|
| P5-1 values not constrained (assistant) | `validate_answer(src, payload, question)`: `question` must equal the request's `q`; `references_*`, `ignored_words` and `query_words_norm` are recomputed from the question with the same parser and must be equal; `word_levels` must equal the engine planner's `[{word, level}]` (levels limited to the two names); enums for `retrieval_method` and `retrieved_by` (`explicit_reference` only for refs in the question); ints (not bool) for `surah`, `ayah`, `returned`, `total_ayat_lexical`; bool `truncated`; refs `^[1-9][0-9]{0,2}:[1-9][0-9]{0,2}$`, existing, unique; `surah_name_ar` equal to the index; lexical citations need spans and words from the question, each span matching a word and each word a span; explicit-only citations carry neither | `test_assistant_never_adds_free_text` (now injects free text, padded refs, floats, bools, duplicates, wrong enums, empty spans into 24 fields/variants and expects rejection), `test_answer_strings_are_verbatim_or_derived_tokens` |
| P5-1 non-assistant routes | Closed schemas with checked values: `validate_search` (request parameters echoed exactly, planner-derived `query_norm`/`word_levels`/`match_level`, closed result keys, canonical unique refs in mushaf order, index surah names, every hit has a span and every span matches the query), `validate_ayah`, `validate_surah` (surah record equals the index row, exactly the surah's ayat in order) | `test_search_ayah_surah_payloads_are_closed`, `test_api_withholds_search_hits_without_spans` |
| P5-2 index swapped after start-up | File pinned by `(st_dev, st_ino, st_size, st_mtime_ns)` at start-up (and checked unchanged across the full verification); checked before and after every request; any change gives `503 index_changed` until restart. Validators also refuse hits without spans or with spans that do not match the query | `test_replaced_index_file_is_refused` (byte-identical replacement → 503 on every route), `test_tampered_index_after_startup_is_withheld` (503; with the pin bypassed, 500 from the validator), `test_api_withholds_search_hits_without_spans` |
| P5-3 exact mode uncapped | Exact mode needs ≥ 2 letters (marks not counted) and is refused when the substring occurs in more than 1,000 ayat (counted first, a few ms); `/search` and `/assistant` share 2 slots (BoundedSemaphore), a third waits up to 2 s then `503 busy` | `test_exact_mode_cost_bounds`, `test_expensive_requests_are_bounded` |
| P5-4 per-read timeout, unbounded threads | Total deadline per connection (10 s; a timer shuts the socket down) plus a 5 s per-read timeout; at most 32 concurrent connections (BoundedSemaphore in `process_request`), beyond that an immediate JSON `503 busy` | `test_connection_deadline_is_total` (fails when the deadline is removed: checked), `test_connection_limit` (also checks slots are released) |
| P5-5 number overflow | The number after a surah name is bounded to 3 digits; longer numbers are not references and are reported in `ignored_words` (stray digits are now always reported there) | `test_number_overflow_and_reference_limits` |
| P5-6 duplicate Host | Headers reach `App.handle` as a list; two `Host` (or `Content-Length`) headers give `400 duplicate_header` | `test_duplicate_host_header` (both orders and identical values) |
| P5-7 refs beyond the 10th | New `derived.references_truncated` (validated against the parser) | `test_number_overflow_and_reference_limits` |
| P5-7 HTTP/0.9 | `parse_request` refuses 0.9 with a JSON 400 and a status line | `test_http09_refused_with_status_line` |
| P5-7 `--allow-remote` without `--allowed-host` | Refused (`BindRefused`); the Host check is never disabled | `test_remote_bind_refused_without_flag` |
| P5-7 Unicode digits | ASCII `[0-9]` in path, parameter and reference patterns | `test_ascii_digits_only` |
| P5-7 trailing space in `Server` | `version_string()` returns `quran-engine-api` | `test_server_header_exact` |
| P5-7 HEAD 405 body | Unchanged behaviour (no body), now tested; the mutation that writes the body is caught | `test_head_405_has_no_body` |
| Mutation: byte-equality check | Kept (sha256 would also catch it); informational | — |
| Mutation: Arabic-Indic digit translation | Kept: with ASCII-only patterns the translation is now required for `٢:٢٥٥` | `test_assistant_explicit_references` |

API.md updated: routes and error codes, the value-level schemas, file pinning, cost bounds, deadline and
connection limit, `--allow-remote` rule, re-measured latency.

