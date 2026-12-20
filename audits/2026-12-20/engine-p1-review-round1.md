# A7 review: othoth77/islam PR #3 (`engine/p1-core` @ 299a65f, base `v1-trust-audit`)

Reviewer: A7 (licensing, security, correctness). Review only: nothing edited, committed, pushed or posted.
Method: read `git diff v1-trust-audit...engine/p1-core` in full (18 files), ran the suites and validators in
the checkout, and ran attacks and mutations only on copies (`git archive HEAD`) under
`a scratch directory outside the repository`.
Environment: Python 3.14.4, SQLite 3.46.1.

## Verdict: CHANGES REQUESTED

No blocker against the owner rules as submitted: the canonical text, its sha256, `quran/`, `sources/`
(including the 166 `last_published` fingerprints and the 27 quarantined works) are untouched. No secrets
were found, no CI check is disabled, there is no GPL, QAC or QRCD code or data, and the reference counts
22/24 are reproduced independently. Changes are requested for three things: the "never write inside the
repository" guard can be bypassed through the manifest path (shown by overwriting `source-lock.json` in a
copy), normalisation silently merges «ماء» into «ما», and the docs claim protection against a tampered
index that the code does not give. Several tests would pass with the property they name broken.

## Baseline runs (checkout, all green)

```
$ python3 -m unittest discover -s tests          -> Ran 77 tests ... OK
$ python3 -m engine.build_index --check          -> content_sha256 c23dcddcf2e177bb..., 114 surahs, 6236 ayat, 0 difference(s)
$ python3 scripts/validate_quran.py              -> validate_quran: OK
$ python3 scripts/validate_markdown.py           -> 169 files, 0 error(s)
$ python3 scripts/check_sources.py               -> 35 register entries (editorial=1, not-imported=6, published=1, quarantined=27), 132 files covered, 0 error(s)
$ python3 scripts/check_duplicates.py            -> 128 content files, 0 duplicate(s)
$ python3 scripts/build_register.py; git status --porcelain   -> (empty)
$ git diff v1-trust-audit...engine/p1-core -- sources/ quran/ | wc -c   -> 0
```
Independent recount from the raw XML (regex parse, remove Unicode category M only, whole
whitespace-separated words): `{'يعقلون': 22, 'تعقلون': 24}`. This matches the engine.
FTS and token consistency: the `fts5vocab` document frequency equals
`count(distinct ayah_id) GROUP BY form_norm` for all 14,584 terms. Every `form_norm` character is in
category `Lo` (29 letters).

---

## Verified findings

### F1 (major, security/owner rule): the manifest write bypasses the "refuse to write inside repo" guard
`engine/build_index.py:148` checks only `out`. `engine/build_index.py:201` then writes
`out.with_suffix(".manifest.json")` with `write_text`, which follows a symlink (or writes through a
hardlink) at that path. A symlink in the git-ignored `build/` therefore redirects the write to any file in
the repository, including the canonical lock.
Evidence (copy of the tree):
```
$ sha256sum quran/metadata/source-lock.json   -> 1092a26b...2f3e
$ mkdir build && ln -s ../quran/metadata/source-lock.json build/quran-index.manifest.json
$ python3 -m engine.build_index               -> built .../build/quran-index.sqlite ...   (exit 0, no error)
$ sha256sum quran/metadata/source-lock.json   -> 371859db...e78c
$ head quran/metadata/source-lock.json        -> {"engine_version": "0.1.0", "schema_version": 1, ...   (overwritten by the manifest)
```
Vectors checked and handled correctly: `out` itself a symlink into `quran/`, `build/` symlinked to
`../quran`, and `..` segments. All are refused because `resolve()` runs before the check.
Fix: apply the same resolved-path check to the manifest path, refuse symlinks or non-regular files at
both targets, and write the manifest through a temp file plus `os.replace`, as the index already is.
Add a test that plants this symlink.

### F2 (major, correctness): dropping «ء» merges distinct words, e.g. «ماء» (water) into «ما»
`engine/normalize.py:38` maps U+0621 to nothing. Because the same rule applies to queries, «ماء» and
«مَآءً» normalise to «ما». A search for water returns every ayah that contains the particle ما.
```
ماء   -> norm 'ما'  918 ayat      ما -> 918 ayat      مَآءً -> 918 ayat
group 'ما' in the token table: {'ما': 1013 tokens, 'ماء': 35 tokens}
normalised forms that merge a hamza-bearing skeleton with a hamza-free one: 26
```
The docs list "drop ء" but do not say it collapses content words into function words. TESTING.md
"Known limits" does not mention it. The rule is not needed for the reference counts.
Fix: keep ء as a letter, or at least do not drop it in word-final position, and add a regression test
(«ماء» != «ما»).

### F3 (major, docs overclaim / fidelity): a tampered index is served without error
SECURITY.md:11 lists "Tampered or stale index" as controlled. `open_index` (`engine/search.py:46-53`)
checks only three `meta` values. Neither `text_sha256` nor `content_sha256` is verified, so results can
show text that is not the canonical ayah. The owner rule is that results point to the original text.
```
(copy of a built index) UPDATE ayah SET text_original = replace(..., 'يَعْقِلُونَ', 'يَفْقَهُونَ') WHERE id = <first hit>
search('يعقلون') -> 22  2:164  '...لِّقَوْمٍ يَفْقَهُونَ'  matches=[{'start':378,'end':389,'form_original':'يَعْقِلُونَ'}]
sha256(text_original) == text_sha256 -> False      (no exception raised)
```
Fix: in `_row`, verify `sha256(text_original) == text_sha256`, and check it against a pinned per-ayah hash
list or against the lock's `content_sha256`, at least optionally (`--verify`) and in `open_index`. Or reword
SECURITY.md to say a modified index is not detected.

### F4 (minor, security): the read-only open is not read-only for paths containing `#` or `?`
`engine/search.py:46` builds `f"file:{path}?mode=ro"` without escaping. `#` ends the URI path and `?`
starts the parameters, so SQLite opens a truncated path and `mode=ro` is lost or never parsed. SQLite
then creates an empty file at the truncated path. The `is_file()` check passed for a different path.
```
$ python3 -m engine.search يعقلون --index ".../idx/we#ird/q.sqlite"   -> ERROR: no such table: meta
$ python3 -m engine.search يعقلون --index ".../idx/q?x.sqlite"        -> ERROR: no such table: meta
$ ls -la .../idx/  ->  -rw-r--r-- 0 bytes  q      -rw-r--r-- 0 bytes  we      (new empty files)
```
Fix: `sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)`.

### F5 (minor, validator weakening): `check_sources.py` hides any `build/` or `__pycache__/` file from the size check
`scripts/check_sources.py:70,225,231` skip by name, not by "git-ignored and untracked". The only check
skipped is the size limit; the content-dir "unregistered content file" check still runs. A force-added
file under e.g. `engine/__pycache__/` or `scripts/__pycache__/` escapes every validator.
`test_build_output_is_never_committed` covers only `build` and `*.sqlite`.
```
(copy) 600 KB file at engine/__pycache__/smuggled.txt and build/smuggled.txt
$ python3 scripts/check_sources.py   -> 0 error(s)
same file at engine/smuggled.txt     -> ERROR: engine/smuggled.txt: 810527 bytes outside the content directories (limit 131072)
```
Fix: skip only paths that `git ls-files` does not list, or add a check that no tracked path contains a
`build`/`__pycache__` component.

### F6 (minor, licence): the Tanzil attribution in the index and in search output is incomplete
Tanzil's block says the notice "shall be reproduced appropriately in all files derived from or
containing substantial portion of this text". It also requires a link to tanzil.net in applications.
LICENSES.md says "Every derived file carries the complete block (checked byte-for-byte)".
- `engine/build_index.py:164` (`meta.derived_notice`) is a one-line summary, not the block, although the
  `.sqlite` contains all 6,236 ayat.
- `engine/search.py:34` `DERIVED_NOTICE` (put in every JSON response) has no tanzil.net link.
The index is not committed, so this matters only if someone redistributes `build/` or the JSON output.
Fix: store the exact block (reuse `scripts/build_quran.py`'s extractor) in `meta` and in the manifest. Add
the link to `DERIVED_NOTICE`. Optionally state in BUILD.md that a built index also carries normalised
(changed) forms and should not be redistributed as Quran text.

### F7 (minor, tests do not prove what they claim): mutation results
Each mutation was applied to a fresh copy, followed by `python3 -m unittest tests.test_engine`:

| Mutation | Result |
|---|---|
| one character of ayah id 100 changed in the index | FAIL (3 tests) - caught |
| one span `end` off by one | FAIL (round trip + lock) - caught |
| ى→ي rule removed / ء rule removed / every token "word" | FAIL - caught |
| exact mode normalises the query | FAIL - caught |
| FTS quote escaping removed | ERROR in test_fts_syntax - caught |
| prefix built as word query | FAIL - caught |
| refuse guard removed | FAIL - caught (but the test then writes `quran/x.sqlite` into the real repo) |
| `token` dropped from `content_digest` | FAIL (lock) - caught |
| **phrase mode built as word mode** | **OK - not caught** (`لقوم يعقلون` gives 8 in both modes; reversed `يعقلون لقوم`: word 8, phrase 0 - not tested) |
| **`mode=ro` changed to `mode=rwc`** | **OK - not caught** (the read-only claim is untested) |
| **schema/normalisation version check disabled** | **OK - not caught** (TESTING.md:22 claims "another source **or rule version** refused"; test changes only `source_sha256`) |
| **pagination replaced by `ids[:limit]` (offset ignored)** | **OK - not caught** (no offset/limit test) |
| **`os.replace` replaced by copy (non-atomic)** | **OK - not caught** |
| **FTS tokenizer changed to `trigram`** | **OK - not caught, and `build_index --check` reports 0 differences**; then `search('ما')` returns 0 ayat instead of 918. The FTS definition is outside `content_sha256` and the lock. |

Fix: add a reversed-phrase test, a rule-version refusal test, a write-attempt-fails test on the ro
connection, and an offset test. Hash `SELECT sql FROM sqlite_master ORDER BY name` into `content_sha256`.

### F8 (nit) smaller issues
- `engine/search.py:93`: exact mode strips the query, but the docstring says "the query, unchanged".
- `engine/search.py:106`: there is no validation of `limit`/`offset`. `offset=-1, limit=2` gives 0 results;
  `limit=-1` gives 21 of 22. The CLI has no `--offset`.
- `engine/search.py:101-105`: a query word that contains a non-letter separator (e.g. `لقوم-يعقلون`)
  becomes an FTS phrase. Word mode then returns 8 ayat whose `matches` are all `[]`, which breaks the
  "every result carries match spans" contract.
- `tests/test_engine.py:217`: the GPL/QAC marker scan skips `.md` files (needed because
  DATA_SOURCES.md quotes the QAC header), so GPL text pasted into engine docs would not be caught.
- `tests/test_engine.py:225`: the "never committed" test silently passes whenever `git ls-files` fails,
  not only when git is missing (e.g. outside a work tree).
- `engine/build_index.py:153-157`: `mkstemp`, then `unlink`, then `sqlite3.connect` reopens a now-free
  name. In a shared writable `--out` dir (e.g. `/tmp`) there is a small window for a planted symlink. A
  private `mkdtemp` in `out.parent` avoids it. If an exception occurs before `con.close()`, the `finally`
  unlink would fail on Windows and mask the error.
- `engine/build_index.py:201`: the manifest is written after the index is replaced, not atomically. A
  failure there leaves a new index with a stale manifest (BUILD.md says a failed build never leaves a
  partial index; true for the `.sqlite` only).
- DATA_SOURCES.md: the metadata XML licence is given only as "Tanzil Project".

## Licence check (item 4)
- `engine/LICENSE`: standard MIT text, holder "islam repository contributors", no GPL exception text.
- SPDX `MIT` header on all 4 `.py` files and on `tests/test_engine.py`. No third-party code was found.
  Imports are stdlib only (`argparse hashlib json os re sqlite3 sys tempfile xml.etree pathlib`).
- LICENSES.md row and heading are consistent. It correctly says the Quran text in `build/` stays under
  Tanzil. See F6 for the attribution content.
- No QAC/QRCD/AyaTEC data. DATA_SOURCES.md only quotes QAC header phrases and word-count facts. The
  canonical side of those facts was checked: 2:181, 8:6, 13:37 tokenise as «بعد ما» and 37:130 as
  «ال ياسين»; 77,433 words. The QAC side (77,429) cannot be checked because no QAC data is present.

## Docs accuracy (item 5)
- The counts 114 / 6,236 / 81,812 tokens / 77,433 words / 4,379 marks and `content_sha256`
  `c23dcddc...94ad` match a fresh build and `index-lock.json`. The metadata sha `8867c1d8...` matches the lock.
- «الله» 1,567 ayat: confirmed. Index size 9,543,680 bytes ≈ 9.5 MB: confirmed. Timings were not re-measured (allowed to vary).
- «لقوم يعقلون» phrase = 8: confirmed. Prefix «يعقل» = 23 (test asserts ≥ 22).
- All 16 test names in TESTING.md exist. TESTING.md:22 overstates coverage (F7). SECURITY.md:11 overstates (F3).
- ARCHITECTURE.md says check_sources skips "git-ignored" `build/`/`__pycache__/`. It skips by name, whatever their git status (F5).

## Security (item 6)
- Secrets: grep of the added lines for key/token/password/private-key/PAT/AWS/Slack patterns found
  nothing; the only hits were tokeniser vocabulary. Commits are authored with the GitHub noreply address.
- SQL: all values are bound parameters. The f-string in `content_digest` uses fixed table names.
- FTS5: terms are double-quoted with `""` escaping. Operators (`OR`, `NEAR(`, `*`, `:`) are not
  interpreted (`يعقلون OR تعقلون` → 0). Escaping is covered by a test (mutation caught).
- XML: only the sha256-pinned files are parsed, and only after the hash check. ElementTree does not
  resolve external entities. No risk found.
- CI: one step added (`build_index --check`). Nothing was removed, skipped or made `continue-on-error`.

## Suspicions (not proven)
- On case-insensitive filesystems (macOS/Windows) the guard compares path strings without case folding.
  Analysis says it fails safe (refuses), but it was not tested on such a filesystem.
- The ى→ي and ؤ/ئ mappings also merge some distinct words (e.g. preposition على with عليّ forms). This
  fits the "recall-oriented" design, but the precision cost is not measured or documented as F2 is.

---

## Response (coordinator, 2026-12-20)

Every finding was addressed in the commit following 299a65f on `engine/p1-core`:

| Finding | Change | Test |
|---|---|---|
| F1 symlinked manifest | Index and manifest paths refused if symbolic links or inside the repository outside `build/`; both written via a new temp file + `os.replace`; temp index in a private `mkdtemp` directory | `test_refuses_to_write_through_symlinks`, `test_failed_build_keeps_previous_index` |
| F2 «ماء» → «ما» | Normalisation v2: hamza-preserving level used whenever the query has a hamza; hamza-insensitive level otherwise (documented) | `test_hamza_levels` |
| F3 tamper overclaim | `verify_index` on every open: each ayah vs its sha256 and all ayat vs `ayah_text_sha256` pinned in `index-lock.json`; `verify="full"` recomputes `content_sha256`; SECURITY.md states what the default does not cover | `test_tampered_ayah_text_is_refused`, `test_tampered_derived_data_is_refused_by_full_verification` |
| F4 URI | `Path.as_uri()` (percent-encoded) + `mode=ro` | `test_path_with_uri_characters`, `test_index_is_opened_read_only` |
| F5 check_sources skip | Skip limited to top-level `build/` and `__pycache__/`; any git-tracked file there is an error (verified with a force-added 600 KB file) | manual check recorded in the PR |
| F6 attribution | Full Tanzil block in meta `tanzil_notice`; tanzil.net link in every JSON notice | `test_index_carries_full_tanzil_notice` |
| F7 weak tests | Phrase order, read-only, version checks, offset, atomic replace, FTS tokenizer (now inside `content_sha256`) each covered | see TESTING.md |
| F8 nits | Exact mode documented (whitespace stripped; mark order ignored); limit/offset validated; query split like the FTS tokenizer; GPL scan covers `.md` (licence texts/SPDX) and `.html`; manifest write atomic | `test_offset_and_limit`, `test_separators_in_query_split_words_like_the_index` |

A second review round is requested on the new head.
