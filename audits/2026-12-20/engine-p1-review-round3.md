# A7 review, round 3: othoth77/islam PR #3 (`engine/p1-core` @ 3610075, base `v1-trust-audit`)

Review only: nothing edited, committed, pushed or posted. Attacks and mutations ran on `git archive HEAD`
copies under `<scratch>`.
Scope: commits 36fb8ea and 3610075, the round-2 response table, N1–N8, and the remaining F7 mutations.

## Verdict: APPROVE WITH NITS

No blocker or major finding remains. N1–N8 are fixed and verified independently, and every
round-2 mutation that survived is now caught. The owner rules hold:
- The diff touches nothing under `quran/` or `sources/`. Against the base, the only CI change is the one
  added `build_index --check` step.
- No secrets were found.
- «يعقلون» gives 22 and «تعقلون» gives 24.
- Every result carries the verbatim `text_original`.

The nits below are optional.

## Baseline (checkout)
```
python3 3.14.4 / SQLite 3.46.1   -m unittest discover -s tests -> Ran 98 tests ... OK
python3.12 3.12.14 / SQLite 3.53.1 (uv) -m unittest discover -s tests -> OK
build_index --check (both)  -> content_sha256 96a12b3c90ccf33b..., 0 difference(s)   (= index-lock.json)
validate_quran OK | validate_markdown 171 files, 0 error(s) | check_sources 0 error(s), quarantined=27 | check_duplicates 0
build_register.py; git status --porcelain -> empty
```

## Round-2 findings: verification

| # | Status | Independent evidence |
|---|---|---|
| N1 NFC/NFD | **Fixed** | For all 18,993 distinct verbatim words, word-mode counts for `w`, `NFC(w)` and `NFD(w)` agree: **0 mismatches**. Exact mode over 4,000 words: every word finds itself, with 0 NFC/NFD mismatches. «ٱلضَّآلِّينَ», «وَمَآ», «الأرض», «سئل» and «مؤمن» now match in every form. «ماء» gives 34 (strict), «ما» gives 918 (loose), and «الآخرة» = «الاخرة» = 69 (loose). |
| N2 swapped refs | **Fixed** | Swapping the numbers of 2:164 and 2:165 is refused at both `text` and `full`. |
| N3 FTS not verified | **Fixed** | Three tampers: an FTS `delete` of 2:164, an FTS row replaced with bogus text, and a zeroed `ayah_fts_data` block. Each is accepted at `text` (as documented) and refused at `full`. Full open takes 1.1 s here; docs say about 0.7 s. |
| N4 exact spans | **Fixed** | For «عَلَ», «عَلَّ» in both mark orders, «ٱللَّهِ» and NFC «مَآءً»: 0 spans whose exact form differs from the needle, and 0 results without matches. «عَلَ» no longer matches «عَلَّ» (1271 vs 1382 before). |
| N5 symlinked index | **Fixed** | `build/quran-index.sqlite -> <outside>` is refused and the outside file is unchanged. Also refused: a symlinked manifest, `build -> quran`, and `build/sub -> ../quran`. A hardlinked index and manifest were replaced rather than written through: the lock is unchanged and validate_quran is OK. |
| N6 masked error | **Fixed** | A separator word injected mid-build produces `clean BuildError: 1:2: ...` and leaves no temp dir in `build/`. |
| N7 fails open | **Fixed** | Without `.git`: skipped, 0 errors. With a tracked `engine/__pycache__/s.txt`: 1 error. With `GIT_DIR=/nonexistent`, or git missing from PATH: `ERROR: cannot check for tracked files ...`. |
| N8 nits | **Fixed** | Levels are per word (test caught the mutation). The index is 0644 and the manifest follows the umask (0664 observed). A missing lock gives `SearchError` (mutation caught). U+0655 is treated as a hamza. |

### Mutations (fresh copy each, `python3 -m unittest tests.test_engine`)
Caught:
- `os.replace` replaced by a copy (3 tests), `_atomic_write` replaced by a direct write
- `is_symlink` check removed
- references removed from `ayah_text_sha256`, FTS integrity-check removed
- NFD removed from `normalize`, NFD removed from `exact_form`
- `_SEATED` seat-dropping removed, whole-letter rule removed, per-word level replaced by whole-query level
- check_sources fail-open restored, missing-lock handling removed

Survive:
- `has_hamza` without NFD (see nit 1).
- Two survivors from round 2 stay as information only, not defects:
  - FTS quote escaping is unreachable, because `query_words` splits on `[\W_]+`.
  - The per-row `text_sha256` check is redundant with `ayah_text_sha256`.

## Nits (non-blocking, verified)
1. **Test gap: composed-hamza routing.** Mutating `has_hamza` to skip NFD leaves the suite green, yet it
   changes behaviour. Composed «إن» then goes loose: 1352 instead of 1351, and «سأل» returns 1. A test
   asserting `match_level == "hamza-preserving"` for a composed query (e.g. «إن», «سأل») would pin it.
2. **Strict merges seats: «إن» = «أن» (both «ءن», 1,351 ayat).** This is the documented consequence of
   dropping seats (ARCHITECTURE.md:57), but the docs do not spell it out. A reader may expect that typing
   the hamza separates إن from أن. Suggest one line under "Known limits".
3. **Exact mode is slow for very short queries.** Single-letter exact queries recompute `exact_form` in
   Python for every candidate ayah: «ا» takes 3.0 s, «ل» 2.4 s, «ٱللَّهِ» 0.66 s, «يَعْقِلُونَ» 0.07 s. This
   is fine for the CLI. Before the P5 API, add a cap or store the position map.
4. **Exact mode binds one SQL variable per candidate.** It uses `IN (?, …)` with up to 6,236 variables.
   That needs SQLite ≥ 3.32 (default limit 32,766); older SQLite (limit 999) raises "too many SQL variables".
   CI (`ubuntu-latest`) and both local versions are fine. Fetching texts with a JOIN on `instr` avoids the limit.
5. The index file is fixed at 0644 rather than following the umask. This is harmless.

## Python 3.12
The full suite and `--check` pass on CPython 3.12.14 / SQLite 3.53.1, with the same `content_sha256` as
3.14.4 / 3.46.1 (BUILD.md states the same). The new code uses `unicodedata.normalize`, `Connection.backup`
(3.7+) and `shutil.rmtree(ignore_errors=True)`; nothing newer than 3.10.

## Docs spot-check
All test names in TESTING.md exist. The lock values (`ayah_text_sha256 eecd1afc…`, `content_sha256
96a12b3c…`) match a fresh build. SECURITY.md:11 now matches the behaviour: the default level covers
text and references; `full` covers derived tables and FTS. Timings vary by machine, as allowed.

---

## Response (coordinator, 2026-12-20)

Nit 1: `test_composed_hamza_queries_are_hamza_preserving` added (NFC and NFD). Nit 2 and nit 3: stated in engine/TESTING.md "Known limits"; the API (PR #4) is asked to cap one-letter exact queries. Nit 4: SQLite ≥ 3.32 holds for CI and local runtimes; left as is. Nit 5: left as is (index 0644 by design).
