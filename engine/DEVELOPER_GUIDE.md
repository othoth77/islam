# Developer guide

For people who change the engine. It says where things are and what to touch for a given change; the details stay in the
pages it links to. How to use the engine: [USER_GUIDE.ar.md](USER_GUIDE.ar.md) (Arabic).

## First run

```bash
python3 -m engine.build_index                     # writes build/quran-index.sqlite (git-ignored)
python3 -m engine.search يعقلون --limit 3         # 22 ayat
python3 -m unittest tests.test_engine -v          # the core tests
```

Python 3.10+ with FTS5; no packages. Clone the full history: `check_sources.py` and the backup need it.

## Repo map

| Path | Content | Changed by |
|---|---|---|
| `quran/metadata/source/`, `quran/metadata/source-lock.json` | The pinned Tanzil files and their sha256 | Nobody, without the owner's decision |
| `quran/surahs/`, `quran/quran-full.md` | Generated Markdown of the text | `scripts/build_quran.py` only |
| `sources/` | Register, rights assessments, bibliography | [CONTRIBUTING.md](../CONTRIBUTING.md) rule 3 |
| `engine/` | This engine (MIT) | You |
| `engine/golden/` | Expected search results and hand labels | You, with an independent value (below) |
| `engine/eval/` | Evaluation of semantic models; never imported by the engine | See [eval/README.md](eval/README.md) |
| `engine/web/`, `engine/deploy/` | The one static page; an example systemd unit, not installed anywhere | You |
| `scripts/` | Validators, generators, backup, release gate. They never import `engine` | You, with a tamper test |
| `tests/` | All tests, `unittest` only | You |
| `audits/` | Dated evidence | Add; do not rewrite old results |
| `build/` | Local output. Git ignores **every** folder named `build`, at any depth | The build |

## Module dependencies

An arrow points from a module to the one that uses it. Checked against the `import` lines on 2026-12-23.

```mermaid
graph TD
  XML[pinned Tanzil XML + source-lock.json] --> BI[build_index]
  INIT[__init__: pins, ROOT] --> BI
  NORM[normalize] --> BI
  BI --> IDX[(build/quran-index.sqlite)]
  IDX --> SE[search]
  LOCK[index-lock.json] --> SE
  NORM --> SE
  BI -. schema and digests .-> SE
  SE --> AF[affix: heuristic]
  SE --> SP[spelling: derived]
  NORM --> SP
  AS --> SP
  SE --> RK[rank: ranked]
  NORM --> RK
  SE --> FA[family: derived, ranked]
  NORM --> FA
  SP -. spelling rules .-> FA
  AS -. stop words .-> FA
  AS -. stop words .-> RK
  SE --> PV[provenance: source evidence]
  BI --> PV
  NORM --> PV
  XML --> PV
  SP -. notice .-> PV
  RK -. notice .-> PV
  SE --> ST[stats]
  BI --> ST
  SE --> AS[assistant: answers, and the validators of all routes]
  NORM --> AS
  ST --> AS
  AS --> API[api]
  SP --> API
  RK --> API
  SP --> OA
  RK --> OA
  BQ[scripts/build_quran.py: rendering] -. loaded by path .-> PV
  SE --> API
  NORM --> API
  ST --> API
  AS --> OA[openapi]
  ST --> OA
  SE --> OA
  OA --> API
  WEB[web/index.html] --> API
  SE --> EV[eval: evaluation only]
  NORM --> EV
```

There is no import cycle at load time: `rank` imports the assistant's stop words only when it runs. `__init__` is used by most modules. What each module does: [ARCHITECTURE.md](ARCHITECTURE.md#modules).

`ISLAM_ROOT` moves the root of the engine and of the scripts to another checkout, including where `search` reads
`index-lock.json`. It exists for tests. Do not set it for a service.

## Add a search mode

First decide which kind it is.

- **Heuristic, derived or ranked (the usual case): a module of its own**, like [`affix.py`](affix.py), [`spelling.py`](spelling.py) or [`rank.py`](rank.py). `search.MODES` stays the
  four strict modes; a test pins it.
  1. Write the search function. Read the index through `search.open_index`; return the verbatim ayah, its reference, its
     sha256 and the matched spans, as `search` does.
  2. Label the answer so that nobody takes it for an exact count: `"heuristic": true` on the answer **and every row** (`affix`),
     or an own mode name and flag (`spelling`, `rank`). Add a fixed notice that says what the result is not.
  3. Write a `validate` function beside it, like `rank.validate_rank` or `spelling.validate_spelling`: closed keys, `assistant.validate_citations` first, then recompute from the
     query whatever can be recomputed.
  4. Check `limit` and `offset` with `search.check_page`.
  5. To serve it over HTTP, add one entry to `api.SEARCH_MODES` with its `validate` function. API.md, "Adding a search mode",
     lists what the entry needs; the page needs a line in its `MODES` table; `ranked`, `family` and `modern` are the examples. A mode without its own validator stops the server from starting.
- **Strict: a change to `search.py`**, only after agreement in the pull request. Every place that tells modes apart must
  change together: `MODES`, `_plan`, `_fts_query` and `_row` in `search.py`; `_span_matches`, `_expected_level` and
  `validate_search` in `assistant.py`; `SEARCH_MODES` in `api.py`; the page. Test a new mode with a query where word mode gives
  another result: up to `851d9b6` a name added only to `MODES` was silently served as word search. Now it is refused.

Then add golden queries, tests, a section in [QUALITY.md](QUALITY.md) with measured errors, and an entry in
[CHANGELOG.md](CHANGELOG.md).

Traps:
- `engine/` may import the standard library only, and the test reads text, not syntax: a docstring line that begins with
  `import` or `from` can fail it too.
- A file outside the published works may hold at most 5,000 Arabic letters, so a large word table fails
  `check_sources.py`. Derive variants by rule or from the index. Do not raise the limit.

## Add an API route

1. Add one `Route` entry to `ROUTES` in [`api.py`](api.py): path, pattern, handler, parameters with their limits, and error codes.
   Parsing, the log filter and `/openapi.json` read that table. The pattern is what the log may quote, so it must never match
   query text. A new error code goes into `ERRORS`.
2. Describe the response in [`openapi.py`](openapi.py) with the validator's key set; a difference stops the server from starting. Open the index through `_with_index`; wrap anything slow in `_expensive`.
3. Write a validator with closed keys and checked values, and send the answer only through `_emit`, which adds the
   attribution and withholds an answer that fails. Never replace that with a warning.
4. In [`tests/test_engine_api.py`](../tests/test_engine_api.py) test: a normal answer, each bad input, text injected into
   every field, and a tampered ayah that must be withheld.
5. Document it in [API.md](API.md#routes); a test compares its routes, parameters and errors with the code. GET only: the API writes nothing.

## Add a golden query

[`golden/search-golden.json`](golden/search-golden.json) holds the expected results of the strict modes.
**Never copy the engine's own output into it.**

1. Add an entry: next free `id`, `query`, `mode`, `level`, `word_levels`, `category`, `note`, and for modes other than
   `exact` a `pattern` with one item per query word. The shorthands are described in [QUALITY.md](QUALITY.md#golden-query-set).
2. Get `expected_ayat` and `expected_refs` from `independent_refs()` in
   [`tests/test_engine_quality.py`](../tests/test_engine_quality.py), which reads the XML without the index or FTS5:

   ```python
   from tests.test_engine_quality import independent_refs, xml_ayat
   refs = independent_refs(entry, xml_ayat()); print(len(refs), refs)
   ```
3. Look up a few of the ayat yourself. Then run `python3 -m unittest tests.test_engine_quality`.
4. A query that should find something but cannot gets `"expected_miss": true` and `found_instead_by`. Record misses; do not hide them.

If the engine and the independent value differ, find out which is wrong before changing either.

## Checks to run

| You changed | Run at least |
|---|---|
| A document | `python3 scripts/validate_markdown.py`, `python3 scripts/check_sources.py` |
| `normalize.py`, `build_index.py` | `python3 -m engine.build_index --check` and all engine tests |
| `search.py`, `affix.py`, `stats.py` | `tests.test_engine`, `tests.test_engine_search_modes`, `tests.test_engine_spelling`, `tests.test_engine_quality`, `tests.test_engine_stats`, `tests.test_engine_api` |
| `api.py`, [`openapi.py`](openapi.py), `assistant.py`, the page | `tests.test_engine_api` |
| [`spelling.py`](spelling.py), [`rank.py`](rank.py), [`provenance.py`](provenance.py) | `tests.test_engine_spelling`, `tests.test_engine_rank`, `tests.test_engine_provenance` |
| `scripts/` | `tests.test_validators`, `tests.test_backup`, `tests.test_security_hardening` |
| Before any merge | The full list in [CONTRIBUTING.md](../CONTRIBUTING.md#local-checks), then `validate` on GitHub |

What each test covers: [TESTING.md](TESTING.md). Write down a check you did not run as **not run**, never as passed; the
open ones are in [deferred-tests.md](../audits/2026-12-23/build-round/deferred-tests.md).

## What may never change

- The Quran text. It is returned exactly as in the source, with its reference and sha256. No repair, no normalised form
  shown as Quran.
- The pinned hashes, to make an error go away. `--update-lock` belongs only in a reviewed change to the rules or schema.
  `__version__` is part of `content_sha256` too: changing it breaks the lock ([ROADMAP.md](../ROADMAP.md), stage 5).
- Derived and heuristic output is labelled as such, and no code writes a sentence about the meaning of an ayah.
- The separate implementations in the tests. They find errors because they do not share code with the engine.
- The checks and their limits. Change the file, not the limit.
- The history: merge commits only, no squash, rebase or force-push ([why](../audits/2026-12-23/release-plan.md)).
- No text of a quarantined work, no QAC data, no GPL code, no Qur'an QA text ([DATA_SOURCES.md](DATA_SOURCES.md)).
- The API stays on loopback until the steps in [OPERATIONS.md](OPERATIONS.md#before-any-public-exposure) are done.

Quran words in examples are from Tanzil Quran Text (Uthmani, version 1.1), Tanzil Project, CC BY 3.0, https://tanzil.net,
and are not covered by the engine's MIT licence.
