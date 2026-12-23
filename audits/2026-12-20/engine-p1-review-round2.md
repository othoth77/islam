# A7 review, round 2: othoth77/islam PR #3 (`engine/p1-core` @ 0ef91db, base `v1-trust-audit`)

Review only: nothing edited, committed, pushed or posted. I verified the round-1 fixes independently
(attacks and mutations on `git archive HEAD` copies under
`<scratch>`) and
reviewed the new code in 1b06e53, 5861c59 and 0ef91db.

## Verdict: CHANGES REQUESTED

The round-1 findings are fixed or mostly fixed (table below). The owner rules still hold:
- `quran/` and `sources/` are unchanged (`git diff v1-trust-audit...HEAD -- sources quran` is empty).
- No secrets were found.
- CI is unchanged since round 1.
- 22/24 is reproduced.

Two new major problems were introduced by the fixes:
- **N1:** the v2 hamza routing depends on Unicode normalisation. An NFC copy of any Quran word that has
  alef + maddah returns **0 results**. That is 840 distinct words, including «ٱلضَّآلِّينَ», «وَمَآ» and
  «سَوَآءٌ».
- **N2:** default verification accepts an index whose surah/ayah labels were swapped. Correct verbatim
  text is then shown under the wrong reference.

## Baseline (checkout, all green)
```
python3 (3.14.4, SQLite 3.46.1) -m unittest discover -s tests      -> Ran 89 tests ... OK
python3.12 (3.12.14, SQLite 3.53.1, uv) -m unittest discover -s tests -> Ran 89 tests ... OK
python3 / python3.12 -m engine.build_index --check  -> content_sha256 eb46a384fe533b7c..., 0 difference(s)  (same digest on both)
validate_quran OK | validate_markdown 170 files, 0 error(s) | check_sources 0 error(s), quarantined=27 | check_duplicates 0
build_register.py; git status --porcelain -> empty
```

## Round-1 findings: verification

| # | Status | Evidence |
|---|---|---|
| F1 manifest symlink | **Fixed** | A copy with `build/quran-index.manifest.json -> ../quran/metadata/source-lock.json` gives `ERROR: refusing to write through a symbolic link`, and the lock is unchanged. With a hardlink to the lock, the build succeeds and the lock is unchanged (`os.replace` replaces the directory entry). `build -> quran` and `--out build/../quran/x.sqlite` are refused. Residuals: N5, N6, and untested defences in F7. |
| F2 «ماء»→«ما» | **Fixed for typed hamza** | «ماء» gives 34 (strict), «ما» gives 918 (loose), and «الآخرة» = «الاخرة» = 69. The fix creates N1. |
| F3 tamper | **Partly fixed** | A changed ayah character is refused, with or without its hash updated (mutations caught). Not caught: reference relabelling at the default level (N2), and FTS index tampering even with `verify="full"` (N3). |
| F4 URI | **Fixed** | `as_uri()`. `test_path_with_uri_characters` and the `mode=rwc` mutation are both caught. |
| F5 check_sources | **Fixed, fails open** | In a git copy, three force-added files in `build/`, `engine/__pycache__/` and `scripts/__pycache__/` each give `ERROR: ... tracked by git inside a local-output folder` (3 errors). Residual: N7. |
| F6 attribution | **Fixed** | `meta.tanzil_notice` uses the same extractor as `scripts/build_quran.py:tanzil_notice`, so the block is identical. `DERIVED_NOTICE` has https://tanzil.net. |
| F7 weak tests | **Mostly fixed** | Mutation table below. |
| F8 nits | **Fixed** except temp-dir cleanup (N6) | Limit/offset are validated (test caught the offset mutation). `لقوم-يعقلون` phrase gives 8 hits, each with 2 spans. GPL scan covers `.md`. Manifest written atomically. `mkdtemp` is used. |

### Mutation re-run (fresh copy each, `python3 -m unittest tests.test_engine`)
Caught:
- ayah char changed (setUpClass refuses), span off by one, strict ء dropped
- `mode=rwc`, offset ignored, phrase built as word query, version check disabled
- routing always loose, `ayah_text_sha256` check disabled, `full` check disabled
- canonical_marks set to identity, Tanzil notice truncated, `as_uri` replaced by `file:`+path
- FTS tokenizer set to `trigram` (also `--check`: `1 difference(s)`)

Survive:
- `os.replace(tmp, out)` → `shutil.copyfile` (atomicity is still untested).
- `_atomic_write` → `path.write_text` (write-through). It is the **only** defence against a hardlinked
  manifest, and no test covers it.
- `target.is_symlink()` check removed. `test_refuses_to_write_through_symlinks` still passes, because its
  symlinks point into the repo and the resolve check catches them. A symlink to a target outside the
  repo is not tested.
- FTS quote escaping removed. **This is safe by construction:** `query_words` splits on `[\W_]+`, so `"`
  never reaches the FTS string. Information only.
- Per-row `text_sha256` check removed. It is redundant with `ayah_text_sha256`. Information only.
- `check_sources` tracked-file check removed: the whole suite still passes, so there is no automated test (declared "manual").

---

## New findings (verified)

### N1 (major, correctness): NFC or NFD input breaks the hamza routing; 840 Quran words return 0 results
`engine/normalize.py:23,48` maps U+0622 «آ» to «ءا» in strict, and `HAMZA_CHARS` (line 56) sends any
query with «آ» to strict. Tanzil writes madd as **alef + U+0653 maddah** (2,945 occurrences; U+0622
occurs once). That is a madd sign, not a hamza. Unicode NFC composes ا+U+0653 into U+0622. Many
input and copy paths apply NFC; my own tool input was NFC'd. The query then becomes "hamza + alef" in
strict and matches nothing.
```
verbatim token vs NFC(token), word mode, over all 840 distinct words containing alef+maddah:
  840 differ, e.g. ('ٱلضَّآلِّينَ', 6 -> 0), ('بِمَآ', 286 -> 0), ('وَمَآ', 555 -> 0), ('سَوَآءٌ', 26 -> 0)
'مَآءً' as stored (0627 0653): word 34, exact 26;   NFC (0622): word 0, exact 0
```
NFD has the reverse problem. A decomposed hamza on a seat (ا/و/ي + U+0654) becomes «اء»/«وء»/«يء» in
strict, while the text has «ء»:
```
NFC vs NFD query counts: الأرض [275, 0]  سئل [2, 0]  مؤمن [11, 0]
```
Exact mode has the same NFC problem: `canonical_marks` reorders marks but does not decompose them.
Exact search for the NFC form of «جَآءَ» or «مَآءً» gives 0. The docstring and test say "keyboard / NFC
order" is handled.
Suggested fix: apply `unicodedata.normalize("NFD", …)` first, for both text and query, in `normalize`
and `canonical_marks`. In strict, map *base + U+0654/U+0655* to ء, and treat U+0653 as a mark (strip
it). Because «الآخرة» decomposes to ا+ٓ, it then routes loose and still finds 69. Add a test that searches
`NFC(w)` and `NFD(w)` for every verbatim word and expects the same count as `w`.

### N2 (major, fidelity): default verification accepts swapped references
`ayah_text_digest` (`engine/build_index.py`, used by `verify_index`, `engine/search.py:84`) hashes only
the text sequence, not `(surah, ayah)`. Swapping the ayah numbers of 2:164 and 2:165 in a copy:
```
relabel  text: ACCEPTED | full: refused
search('يعقلون', limit=1) -> first hit now labelled 2:165 (the text is 2:164's)
```
Correct text is cited under a wrong reference. Fix: include `id, surah, ayah` in `ayah_text_digest`
(e.g. `f"{s}:{a}\t{text}\n"`) and test the swap. It costs nothing (default open is about 20–50 ms).

### N3 (minor): `verify="full"` does not check the FTS index, though SECURITY.md says it does
`content_digest` skips the `ayah_fts_%` shadow tables. Removing one ayah from the FTS index only:
```
INSERT INTO ayah_fts(ayah_fts, rowid, ...) VALUES('delete', <2:164>, ...)
fts-delete text: ACCEPTED | full: ACCEPTED ; search('يعقلون') -> 21 (was 22)
```
SECURITY.md:11 says "Derived tables (tokens, normalised text, FTS) are checked only with
`verify="full"`". FTS5 `integrity-check` fails on the `mode=ro` connection ("attempt to write a readonly
database"). Fix options: open a second, non-URI connection on a temp copy for `full`; or compare
`fts5vocab` row counts with the token table. Or reword SECURITY.md.

### N4 (minor): exact-mode spans can disagree with the query
`engine/search.py:120-125` finds the needle in `text_marks` (marks reordered) and slices the same
offsets from `text_original`. A needle that ends inside a run of marks gets a span that cuts the
verbatim run at a different mark.
```
query عَلَ (0639 064E 0644 064E), exact: 1382 ayat; 153 of 1747 spans are not canonically equal to the query
e.g. 2:21 form_original = 0639 064E 0644 0651 (shadda), next char 064E
```
The ayah counted as a hit really has «لَّ», so whether it should match «عَلَ» at all is debatable.
The returned `form_original` shows a shadda that is not in the query. Fix: extend the span to the end
of the mark run, or require needle boundaries at mark-run edges. Document whichever is chosen.

### N5 (minor, docs): a symlinked index path is followed, though docs say it is refused
`engine/build_index.py:175` resolves `out` before `is_symlink()`, so the check never fires for the
index path. With `build/quran-index.sqlite -> <outside>/outside.sqlite`, the build succeeds, replaces
the outside file (14 MB), and writes `outside.manifest.json` next to it. This cannot reach the
repository, because the resolve check still applies. But SECURITY.md ("Index and manifest paths are
refused if they are symbolic links"), BUILD.md step 0 and the response table claim otherwise. Fix: run
`is_symlink()` on the unresolved path, or reword the docs.

### N6 (minor): a mid-build error is masked by `rmdir`, and the temp dir is left behind
`engine/build_index.py` `finally: ... tmpdir.rmdir()` runs while the sqlite connection and its
`-journal` file may still be open. I injected a separator word into 1:2, which triggers the build's own
`BuildError` inside an open transaction:
```
OSError: [Errno 39] Directory not empty: '.../build/.quran-index-8hvr1pzg'   (BuildError lost; main() prints a traceback)
build/.quran-index-8hvr1pzg left behind
```
`test_failed_build_keeps_previous_index` injects its failure after commit, so it does not exercise this.
Fix: `con.close()` in `finally`, then `shutil.rmtree(tmpdir, ignore_errors=True)`.

### N7 (minor): `git_tracked_ignored_local` fails open
`scripts/check_sources.py:87-95` returns `[]` on any git error. Example: "dubious ownership" in a
container or another user's checkout. With `GIT_DIR=/nonexistent` and three tracked files present:
`0 error(s)`. There is no test. Fix: report an error when `ROOT/.git` exists but `git ls-files` fails,
and add a unit test with a force-added file.

### N8 (nits)
- Routing is per query, not per word. In «ماء السما», the hamza in the first word forces strict on
  «السما», which then misses «ٱلسَّمَآءِ». This is documented, but per-word levels would be better.
- U+0655 (hamza below) is stripped at both levels, while U+0654 maps to ء in strict. This is
  inconsistent (see N1). NFD «إن» goes loose and gives 1352, versus 1351 for «إن».
- `_atomic_write` uses `mkstemp`, so the manifest and an `--update-lock` rewrite of
  `engine/index-lock.json` end up mode 0600 (observed on the manifest).
- `verify_index` reads `ROOT/engine/index-lock.json`. If that file is missing (engine used outside a
  checkout), the `FileNotFoundError` is not converted to `SearchError`.

## Python 3.12
- The full suite and `--check` pass under a local uv CPython **3.12.14** (SQLite 3.53.1), with the same
  `content_sha256` as 3.14.4/3.46.1.
- No 3.13+ APIs: I searched for `Path.from_uri`, `walk`, `copy`, `full_match`, `autocommit=`,
  `delete_on_close`, `batched`. Everything used is 3.10 or older (`sys.stdlib_module_names` needs 3.10).
- The FTS5 column-filter syntax `col : (a AND b)` is long supported.
- Not checked: the exact SQLite that `actions/setup-python` 3.12 links on `ubuntu-latest`. The digest
  covers `CREATE` text, which SQLite stores verbatim, so it should be independent of the version.
- Unicode combining classes are stable across Python's Unicode 15/16 databases.

## Docs spot-check
These match a fresh build: 14.4 MB index; counts 81,812/77,433/4,379; `ayah_text_sha256` 092674c5…;
`content_sha256` eb46a384…; «الله» 1,567 including 27:59; «ماء» 34 vs «ما» 918; open timings
(text ≈ 0.02 s here, full 0.72 s). All test names in TESTING.md exist. Overclaims: N3 (SECURITY.md
FTS), N5 (symlink refusal), and the response table's "atomic replace covered" (F7: the mutation
survives).

---

## Response (coordinator, 2026-12-20)

| Finding | Change | Test |
|---|---|---|
| N1 NFC/NFD | Normalisation v3: NFD first; hamza signs (U+0654, U+0655) handled after decomposition; maddah U+0653 stripped as a mark (آ is a madd, not a hamza); exact mode compares NFD + canonical mark order with a position map back to the verbatim text | `test_queries_in_nfc_and_nfd_give_the_same_results`, `NormalizeTests.test_rules` |
| N2 swapped references | `ayah_text_sha256` now hashes `surah:ayah<TAB>text` per ayah | `test_swapped_references_are_refused` |
| N3 FTS not verified | `verify="full"` runs the FTS5 integrity check on an in-memory copy | `test_damaged_fts_index_is_refused_by_full_verification` |
| N4 exact spans | Exact matches must cover whole letters (no match ends between a letter and its marks) | `test_exact_matches_whole_letters_only` |
| N5 symlinked index followed | `is_symlink` checked on the unresolved absolute path | symlink cases in `test_refuses_to_write_through_symlinks` |
| N6 masked error | Temp directory removed with `shutil.rmtree`, original error propagates | `test_mid_build_error_is_not_masked_and_leaves_no_temp_dir` |
| N7 fails open | Inside a checkout a git failure is an error; skipped only without `.git` | `test_check_sources_reports_tracked_local_outputs` |
| N8 nits | Level chosen per query word (phrase: one level, documented); U+0655 is a hamza; index 0644 and manifest/lock follow the umask; missing lock → `SearchError` | `test_word_levels_are_chosen_per_word`, `test_missing_lock_is_a_clean_error` |
| F7 remaining mutations | Hard-linked index/manifest test (catches copy instead of replace, direct write); symlink pointing outside the repository (catches removal of `is_symlink`) | `test_hardlinked_outputs_are_replaced_not_written_through` |
