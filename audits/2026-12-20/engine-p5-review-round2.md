# A7 review, round 2: PR #4 (`engine/p5-api` @ 084755d, rebased on `engine/p1-core` @ a177eed) + P1 delta

Review only: nothing edited, committed, pushed or posted. I ran one server on `127.0.0.1:18724`
(scratch index copy) and stopped it afterwards; `pgrep` shows no server running. Mutations ran on
`git archive` copies under `<scratch>`.
One check was not run: auto mode blocked a CLI run with `--host 0.0.0.0`. It would have refused before
binding, but I did not retry it. The `--allow-remote` rule is verified by reading the code plus the
existing test and its mutation (see P5-7).

## Verdict: APPROVE WITH NITS

No blocker or major finding remains. P5-1 to P5-7 are fixed and checked independently. Two minor
residuals follow (index pin bypass, semaphore starvation from a cross-site page), plus test-gap nits.

## Baseline
```
python3 -m unittest discover -s tests        -> Ran 145 tests ... OK (3.14.4)
python3.12 -m unittest discover -s tests     -> OK (uv 3.12.14)
python3 -m engine.build_index --check        -> content_sha256 ecfdfc47202aba3c..., 0 difference(s)  (= lock after a177eed)
validate_quran OK | validate_markdown 174 files 0 errors | check_sources 0 errors (quarantined=27) | check_duplicates 0
build_register.py; git status --porcelain -> empty;  git diff a177eed...HEAD -- sources quran .github scripts -> empty
```

---

## P1 delta (42b00c5 → a177eed): correct

`engine/normalize.py:39`. `_SEATED` now allows U+06D6–U+06ED between the seat and the hamza sign.
- **Independent check:** my own derivation, written without the regex, drops a seat only when the
  nearest preceding *base* character of a hamza sign is ا/و/ي/ى. It agrees with `normalize(w, "strict")`
  on all **19,001** distinct Tanzil words: **0 mismatches**.
- **What occurs in the text between a seat and its sign:** after NFD this is only harakat/tanwin
  (U+064B–U+0652), plus exactly one `U+064D U+06ED` (52:21 «ٱمْرِئٍۭ»).
- **No merge across letters:** the class contains no letters and no tatweel, so a seat cannot be
  merged across a letter.
- **Nit (query input only):** the range includes three non-combining characters (combining class 0),
  which NFD never places between a seat and its sign:
  - U+06E5 and U+06E6, the small waw/yeh (category Lm);
  - U+06DD, the end-of-ayah sign (Cf).

  So artificial input such as `ا + U+06E6 + U+0654` drops the alef (`normalize(..., "strict") == "ء"`),
  although the hamza then sits on the small yeh. This never occurs in Tanzil. Restricting the class to
  characters with `unicodedata.combining() > 0` would make the rule exact.

## P5 round-1 findings: verification

| # | Status | Evidence |
|---|---|---|
| P5-1 free text | **Fixed** | Injection into every derived field of a real answer (`"ما معنى يعقلون 2:255"`) is refused: `retrieval_method`, `ignored_words`, `matched_words_norm`, `retrieved_by`, `word_levels[].word`, `references_not_found`, `surah_name_ar`, `question`, `returned` as a string. Replacing a lexical hit with 1:1 is refused, and so is a span on a non-query word. On `/search`, an extra key and a hit without spans are refused. Still accepted, information only (no text can be carried): flipping `truncated`, changing `total_ayat_lexical` or `total_ayat` upward, dropping a hit, or substituting another genuine hit. |
| P5-2 swapped index | **Fixed for replacement; bypass for in-place edits** | See P5R2-1. Byte-identical replacement gives 503 (test). |
| P5-3 exact cost | **Fixed** | A 1-letter exact query gets 400 in 3 ms; «ٱل» gets 400 `query_too_common` in 14 ms. The worst accepted query (979 candidates) takes 0.36 s. Residual: P5R2-2. |
| P5-4 slow clients | **Fixed** | A 1-byte drip is closed at exactly **10.0 s** (total deadline). 40–60 idle connections: the surplus gets an immediate JSON 503. After 64 connections aborted with RST mid-search, 40 sequential requests all succeed and the thread count returns to 1: no slot leak. |
| P5-5 overflow | **Fixed** | Covered by test (`test_number_overflow_and_reference_limits`). |
| P5-6 duplicate Host | **Fixed** | Both orders give 400 `duplicate_header`. |
| P5-7 HTTP/0.9 | **Fixed** | `GET /health\r\n` gets `HTTP/1.1 400` with headers and a JSON body. |
| P5-7 Unicode digits | **Fixed** | `/ayah/٢:٢٥٥` gets 400. |
| P5-7 `--allow-remote` | **Fixed (by code reading and test)** | `make_server` raises `BindRefused` before binding when no allowed host is given (`api.py` make_server). The mutation that removes this is caught by `test_remote_bind_refused_without_flag`. |
| HEAD body, Server header | **Fixed** | Both are now tested. |

The full raw attack set was re-run against the live server and every case matched round 1:
- CL+TE smuggling, a TE-only body and pipelining each get exactly one response.
- A TLS hello gets 400, HTTP/9.9 gets 505, and a huge header or 101 headers get 431.
- CRLF in `q`, bad UTF-8, traversal and 9 fields are refused.
- Evil, missing, `localhost.`, userinfo and `127.1` Hosts get 421.

---

## Findings (verified)

### P5R2-1 (minor): the identity pin is bypassed by an in-place edit that restores the mtime
`engine/api.py:172` pins `(st_dev, st_ino, st_size, st_mtime_ns)`. A process that can write the file can
edit it in place without changing its size, then restore the mtime with `os.utime`. That leaves all four
values identical. Live server:
```
before: /search?q=يعقلون -> 200, total 22
in place: FTS 'delete' of 2:164 (size unchanged, same inode), os.utime(ns=(atime, mtime)) restored
identity restored: True; ctime changed: True
after:  /search?q=يعقلون -> 200, total 21        (no 503)
```
The impact is limited by the new validators. Text, references and spans cannot be faked, and every hit
must carry a matching span. What remains possible is omitting hits or changing counts. The same blind
spot allows an ABA rename race (swap the file in, swap it back with a hardlink to the original between
the two `_check_pinned` calls). That race was not reproduced; it is listed for completeness.
Fix: add `st_ctime_ns` to the identity. Ordinary users cannot set it, and both an in-place write and a
rename update it.

### P5R2-2 (minor): any web page can starve the 2-slot semaphore
The 2-slot semaphore (`api.py:65`) is shared by `/search` and `/assistant`. Cross-site requests reach the
server, because the Host allowlist accepts `127.0.0.1:<port>`, which a browser sends for a cross-site
no-cors request. With 8 looping clients sending the worst accepted exact query (0.36 s each), legitimate
searches got 503 four times out of ten:
```
8 attackers: legit /search {200: 6, 503: 4} | /ayah {200: 5} | attacker {200: 76}
3 attackers: legit /search {200: 10}, max latency 1.02 s
```
This affects availability only, which is the intended trade-off for a loopback tool. Cheap mitigation:
refuse requests carrying `Sec-Fetch-Site: cross-site`. The page's own fetches are `same-origin`;
curl and scripts send no such header.

### P5R2-3 (nit) test gaps (code correct, mutation survives)
- Each of the two `_check_pinned` calls (`api.py:283`, `api.py:291`) can be removed alone and the suite
  stays green: the replacement test triggers whichever remains. The mid-request swap (the post-check)
  is untested.
- The start-up identity re-check (`if self._identity() != before`) has no test.
- The duplicate `Content-Length` check (`api.py:211`) has no test; only Host is tested.
- In `validate_answer`, two checks survive removal on their own: "each span matches one of its words"
  and "each word has a span". I confirmed by probe that the real code refuses a span on a non-query
  word. A direct test would pin it.
- The custom HTTP/0.9 branch survives removal on 3.14, but the test fails without it on 3.12, which
  CI uses. So it is covered where it matters.

### P5R2-4 (nit)
- `EXACT_MIN_LETTERS` counts tatweel as a letter (`c.isalpha()` is true for U+0640, Lm): `ــ` is accepted
  (27 ms). This is harmless, because the candidate cap still applies.
- `/health` still has only `validate_citations` (no closed schema). It carries no Quran text apart from
  the stored Tanzil notice.
- Under a burst of idle connections, a few connections beyond the 32nd were refused even though fewer
  than 32 handler threads were visible. The cause is the release timing of the previous burst's slots;
  no leak was found (thread count returned to 1, and 40 sequential requests then succeeded).

## Python 3.12
The suite passes on 3.12.14. The 3.12-specific 0.9 handling is needed and works.

## Response (coordinator)

| Finding | Change | Test |
|---|---|---|
| P5R2-1 in-place edit with mtime restored | `st_ctime_ns` added to the pinned identity | `test_in_place_edit_with_restored_mtime_is_refused` (fails without the change) |
| P5R2-2 search slots starved from any web page | `Sec-Fetch-Site: cross-site` refused with 403 before routing | `test_cross_site_browser_requests_refused` (fails without the change) |
| P1 nit: seat class includes non-combining annotation signs | Accepted for now: never occurs in Tanzil (independent derivation matches all words); recorded as a known limit in the implementation report | — |
| Untested mutations, tatweel in exact minimum, `/health` schema | Accepted nits; listed in the implementation report | — |

Review done at 084755d; the branch was then rebased onto engine/p1-core 3154983 (normalisation version 4) without other changes.
