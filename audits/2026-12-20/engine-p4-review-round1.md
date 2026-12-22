# A7 review: P4 semantic evaluation (`engine/p4-semantic-eval` @ 80a429d, on `engine/p1-core` @ 53bb303)

Review only: nothing edited, committed, pushed or posted. I downloaded no models and ran no containers.
All recomputation used the standard library, on copies under
`<scratch>/a7/p4/`.
`<local path>/` was only read.

## Verdict: CHANGES REQUESTED (one major finding, cheap to fix)

The engineering is sound. The aggregate results reproduce byte-for-byte, and an independent
reimplementation of the metrics matches them. Selection used train+dev only, and the published files
contain no Qur'an QA content. The one problem is the provenance of the public question set
(P4-1): four committed questions closely match Qur'an QA questions, and the QQA files were already on
disk when the draft was written. That cannot be accepted under the owner rule as it stands. The fix
needs no model run (see P4-1). Everything else is nits.

## Baseline (git clone of 80a429d in scratch)
```
python3 -m unittest discover -s tests      -> Ran 111 tests ... OK (3.14.4); OK on uv 3.12.14
check_sources        0 error(s) (quarantined=27, 35 entries)
validate_markdown    180 files, 0 error(s)
check_duplicates     0 duplicate(s)
validate_quran       OK
build_register.py; git status --porcelain -> empty
build_index --check  content_sha256 be4a1176..., 0 difference(s)  (engine runtime unchanged)
```
Files changed relative to p1-core:
- new: `engine/eval/**` and `engine/SEMANTIC.md`;
- edited docs: `ARCHITECTURE.md`, `CHANGELOG.md`, `DATA_SOURCES.md`;
- edited test: the two-line skip in `tests/test_engine.py`.

Nothing changed in `engine/search.py`, `normalize.py`, `build_index.py`, `__init__.py`, the lock,
sources/, quran/ or .github/.

---

## Findings

### P4-1 (MAJOR): the public question set's independence from Qur'an QA cannot be shown, and four questions nearly duplicate QQA questions

`engine/eval/questions_public.json`

**Method.** I compared every public question with every QQA 2023 question (train, dev and test,
read locally from `<local path>/work/queries.jsonl`). I used content words after engine
normalisation and stopword removal, plus character-trigram Jaccard. I quote no QQA text here.

| public | content-word Jaccard | trigram Jaccard |
|---|---:|---:|
| pub35 | 1.00 | 0.68 |
| pub02 | 1.00 | 0.62 |
| pub30 | 0.40 | 0.48 |
| pub32 | 0.67 | 0.47 |

(Coordinator's note: the reviewer's table also showed each public question's text, named the closest
Qur'an QA question and said how it differed. That text and those two columns were removed from this
stored copy, because the owner rule keeps Qur'an QA ids and question text out of published files. The
values above compare each public question with its closest Qur'an QA question.)

- **The rest of the set:** no exact match. The mean best trigram Jaccard is 0.23. For 25 of 42
  questions, all gold ayat lie inside the answer set of some QQA question. That is expected for
  common topics and is not evidence on its own.
- **Timeline:**
  - the QQA files were downloaded at 01:21:40 (`<local path>/data/qqa2023`);
  - the draft `harness/public_draft.tsv` is dated 01:29:37;
  - the public set was committed at 01:34 (ebd09df).

  So the data was available to whoever wrote the draft, and nothing records that the writer did not
  look at it.
- **`make_public.py`** only reads the draft and the index; it does not read QQA. That rules out
  automated copying but not a paraphrase.
- **Assessment:** these are generic, canonical questions ("the virtue of Laylat al-Qadr", "Luqman's
  advice to his son"), and an independent writer could well produce them. Short questions are also
  weak copyright material. But the owner rule asks for a set that is demonstrably not taken from QQA.
  Two near-verbatim matches, with the data on disk beforehand, mean that cannot be claimed today.
- **Fix (no model run needed):** either remove or reword pub02, pub30, pub32 and pub35 and recompute
  the public metrics from the existing runs (dropping questions only filters runs that already exist;
  rewording does need the questions re-encoded), or attach the drafting agent's transcript showing it
  never read the QQA files. Then add an automated check, run locally with the QQA files present and
  never in CI, that fails on high overlap with any QQA question. The 0.45 trigram threshold I used
  separates these four from the rest.
- **Second issue in the same file:** the `type` labels disagree with the measured word overlap for
  10 of 42 questions (pub08, 09, 14, 17, 18, 21, 27, 36, 37, 38, from `prepare.json`). SEMANTIC.md
  rightly uses the measured subset. The labels should be corrected or dropped during the human
  review, so readers are not misled.

### Owner rules: verified
- **No QQA content in published files.** The full diff p1-core...80a429d contains none of the 251
  QQA question texts, no `train:/dev:/test:` qids and no passage ids (`s:a-b`). Results JSON: 0 Arabic
  characters, aggregate rows only (`n` = 44 / 169 / 42 / 29 / 13), no per-question rows. The QQA files
  appear only as names and sha256 values.
- **QQA files never committed.** No `.tsv` or `.gold` file appears in any commit of the range. The
  only per-question data committed is `questions_public.json` (see P4-1).
- **Models pinned.** Pins and sha256 values in `models.json` agree three ways:
  - the sha256 computed inside the container (`out/<model>/stats.json`) matches every listed file,
    byte sizes included;
  - so does `logs/fetch_models.log`;
  - so does the revision in the saved HF API response (`logs/*.api.json`), which also gives
    `cardData.license = mit` for all three models and lists no `.py` files.

  Only `onnx/` files are loaded: no pickle files, no `trust_remote_code`, and nothing that can run
  remote code (onnxruntime + tokenizers only).
- **Wheels pinned and licences as claimed.** The 6 wheels in `<local path>/wheels` match the
  `requirements.lock` hashes, and `wheels-verify.txt` shows a PyPI match for each. Wheel METADATA
  (read with zipfile, nothing executed):
  - flatbuffers: Apache 2.0;
  - numpy: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (bundled OpenBLAS, no libgfortran);
  - onnxruntime: MIT;
  - packaging: Apache-2.0 OR BSD-2-Clause;
  - protobuf: BSD-3-Clause;
  - tokenizers: Apache.

  These are consistent with DATA_SOURCES.md. (`wheels-new/` holds an unused tokenizers 1.0.0.)
- **No model in production.** Engine runtime files are unchanged and `--check` is unchanged. No GPL
  code, no QAC, no external service at evaluation time: model runs use `--network=none`, and
  `run_model.sh` mounts no repository path.
- **Stdlib-only test exclusion.** Only `engine/eval/container/` is skipped (`f.parents` check).
  Mutation: adding `import numpy` to `engine/search.py` still fails the test. See nit N1 for the one
  gap.

### Metrics: correct
I reimplemented them independently (`indep.py` in scratch), reading the work runs and qrels directly.

| check | expected | mine |
|---|---|---|
| ayah lex_or_sw test (nDCG / Hit@10 / MRR) | .107 / .295 / .179 | .1075 / .2955 / .1789 |
| bge-m3_norm test (nDCG / Hit@10 / MRR) | .148 / .591 / .325 | .1485 / .5909 / .3245 |
| hybrid w0.3 test (nDCG / Hit@10 / MRR) | .162 / .636 / .355 | .1620 / .6364 / .3555 |
| hybrid − lexical Hit@10 | +0.34 | +0.3409 |
| qpc bge-m3_norm_maxp test (MAP@10 / RR / Hit@10) | .101 / .309 / .568 | .1006 / .3089 / .5682 |
| qpc lex_or_sw train+dev MAP@10 | .146 | .1462 |

- **Whole file:** re-running `evaluate.py` from a copy gives `collections`, `selection`, `resources`
  and `lexical_latency_ms` identical to the committed results file.
- **Definitions:**
  - nDCG@10: linear gain, log2 discount, ideal taken from all judged documents. Correct.
  - MAP@10: denominator = all relevant documents, which equals trec_eval `map_cut_10`.
  - RR: over the top 100.

  The official `QQA23_TaskA_eval.py` (local copy) uses pytrec_eval `['map_cut_10','recip_rank']`,
  which is consistent with this. Excluding zero-answer questions departs from the official scoring;
  the code says so and SEMANTIC.md states it (37 excluded = 26 + 4 + 7). The qrels contain no
  grade-0 entries (ayah grades {2: 2476, 1: 846}; qpc all 1), so "in rel" equals "relevant".
- **Label reading:** 1,588 of 1,597 direct answers fall inside a relevant passage, which matches
  `prepare.json`.
- **RRF:** `w/(60+rank)` with 1-based rank over the union of the two top-100 lists. Correct.
- **Paired bootstrap:** 2,000 resamples with a fixed seed. The percentile indices (50 and 1,949)
  are fine.
- **Nit N2, tie order:** ranked lists are taken in run order. pytrec_eval re-sorts by score and breaks
  ties by document id, descending. bm25 produces many ties, so under trec_eval ordering lex_or_sw
  ayah test Hit@10 is 0.318 instead of 0.295. The hybrid gain over lexical would then be about +0.32
  rather than +0.34; the conclusions do not change. Either document that ranking follows run order,
  or break ties the trec_eval way.

### Selection without test leakage: verified
- **Code:** `best()` looks only at `qqa23_train+dev`, and the hybrids are scored and chosen the same
  way.
- **My recomputation of all 9 hybrids on train+dev (nDCG@10):**
  - bge-m3_norm: w0.3 = .210, w0.5 = .198, w0.7 = .182;
  - every e5 hybrid scores ≤ .177;
  - so the selection is correct.
- **History:** `git log` shows that the STOPWORDS list and `questions_public.json` never changed
  after their first commits (01:34–01:35). The first lexical runs date from 01:35:11
  (`work-v1-runs`).
- **The 178330f change:** it restricted the hybrids to the lexical variant selected on train+dev.
  `test-results.json` (02:48) exists, so the test numbers were visible at some point, but this change
  has no effect: every `lex_or` hybrid scores below the corresponding `lex_or_sw` hybrid on train+dev
  for both collections (e.g. ayah bge w0.3 .178 vs .210; qpc bge_maxp w0.3 .211 vs .246).
- **Public set:** never used for selection.
- **Data versions:** the work inputs before and after v4 are byte-identical
  (`work` vs `work-pre-v4`: ayat, qpc, queries, qrels, prepare).
- **Nit N3:** the chosen weight 0.3 is the edge of the grid, so lower lexical weights were not
  explored. SEMANTIC.md says "a grid of three"; it could also say the optimum is at the boundary.

### Claims in SEMANTIC.md against the results file
All of the following match the results file:
- **Tables:** every number checked.
- **Intervals:**
  - hybrid Hit@10 +0.34 [+0.16, +0.52] (file: [0.1591, 0.5227]);
  - dense +0.30 [+0.11, +0.48];
  - nDCG intervals cross 0, and the text says so;
  - public +0.215 [+0.094, +0.336] and +0.175 [+0.085, +0.273];
  - qpc MAP@10 not significant, Hit@10 significant.
- **Token counts:** 97–99 tokens versus 24–26, 15–16 truncated ayat, 479 truncated passages (e5).
- **Resources:** e5-small is "a fifth of the disk" (0.49 / 2.28), "about 60 % of the RAM" (1.64 / 2.66)
  and "a sixth of the encoding time" (69 / 450 s).

**Nits on wording (no overclaim in the recommendation itself):**
- **N4, "best on every set":** Findings 2 says "bge-m3 is the best model on every set". On public
  Hit@10, e5-base scores 0.833 against 0.809. Suggest "best on the selection metrics (nDCG@10 /
  MAP@10) on every set".
- **N5, cause of the verbatim collapse:** the `_orig` condition changes two things at once. It pairs
  the verbatim corpus with the query "as typed", which is undiacritised. Mark fragmentation is the
  plausible mechanism, and the 4x token counts support it, but no ablation separates tokenisation from
  the query/corpus mismatch or from rasm differences, and truncation affects only 15–16 ayat. Suggest
  "most likely" and naming the confound. The practical conclusion (embed the normalised text) stands
  either way.
- **N6, hybrid versus dense:** recommending the hybrid over bge-m3 alone rests on point estimates.
  The hybrid is better on QQA test and worse on public, and no hybrid-versus-dense interval was
  computed. "Keeps exact-word matches in the list" is not measured. The recommendation is otherwise
  appropriately hedged: no model is added, it is optional and in a separate phase, a human review
  comes first, and int8 is unevaluated.
- **N7, missing test question:** the test TSV has 52 questions but the qrels cover 51 (44 answerable
  + 7 zero-answer). One test question has no qrels line and is silently skipped. Worth one sentence.

### Shell scripts
- **`run_model.sh`:** inside `bash -c '…'`, `NAME`, `MDIR`, `POOL`, `PREFIX` and `$*` are spliced into
  the command string, so any argument containing a quote or `;` would run on the host. Today every
  caller is the fixed `run_all.sh`, so this is a nit (N8). Pass the arguments as positional parameters
  instead (`bash -c '... "$@"' _ "$NAME" ...`). Otherwise the mounts are fine: models, venv and harness
  read-only; work and out under `/var/tmp`; no repository mount; `--network=none`, `--read-only`,
  `--cap-drop=ALL`, `no-new-privileges`, and a 4 GiB MemAvailable floor under the heavy lock.
- **`fetch_models.sh` (N9):** the header says "Verifies LFS sha256 / git blob sha1", but the script
  only prints sha256 values. The comparison with `models.json` was manual. The harness copy of
  `run_all.sh` had a grep gate for bge-m3's data file, and the committed version dropped it. Either
  implement the check (compare with `models.json` and exit non-zero on mismatch) or fix the header.
  SEMANTIC.md's "sha256 checked" is true only in that manual sense. Unquoted `$repo`/`$M` inside
  `echo|tr` is harmless here.
- **`run_all.sh` (N10):** the committed version differs from the harness copy that produced the logs.
  The committed one adds `--skip-qpc-direct` for bge-m3 and drops the fetch wait and sha gate. The
  bge-m3 log (no "passages encoded" lines) and the `out/bge-m3` contents (no `qpc_*.npy`) show that
  the result did come from a `--skip-qpc-direct` run, so the committed script matches the data. The
  committed `embed_onnx.py` matches the results-file sha (0fa0c52c…); e5-small ran with the previous
  revision, which the results file records.
- **Writing into the repository:** `prepare.py` refuses to write inside the repo; `lexical.py` has no
  such guard on `--work` (nit N11). `evaluate.py --out` writes into the repo by design.

### Other nits
- **N1:** the stdlib-test skip cannot be abused to ship third-party imports in engine runtime files,
  but runtime code could still import the container module through the `engine` package. Mutation:
  appending `try: from engine.eval.container import embed_onnx … except: pass` to `engine/search.py`
  passes the licence test. Add a test that no file outside `engine/eval/` references `engine.eval`.
- **N12:** DATA_SOURCES.md cites "gitlab bigirqu/quran-qa-2023 @ 24bce06". The local `COMMIT` file
  and the results file give 24bce063cd52…, which is consistent; prefer the full hash in the doc.

## Summary of required change
P4-1 only: remove or reword pub02, pub30, pub32 and pub35 (or prove independent authorship), recompute
the public metrics from the existing runs, and correct the `type` labels or note that they are
unreviewed. With that done I would approve, with nits N1–N12.

## Response (A5, 2026-12-20)

All findings were addressed in the commit that stores this review, on top of `80a429d`. No model was
downloaded, no container was run, and nothing was re-encoded: every number was recomputed from the existing runs.

| Finding | Change | Evidence |
|---|---|---|
| P4-1 public set independence | pub02, pub30, pub32 and pub35 removed (not reworded). The new local check `engine/eval/check_qqa_overlap.py` (stdlib; reads Qur'an QA only from the local scratch path; prints only PASS/FAIL, counts and maxima, never Qur'an QA text or ids) flagged two more, pub07 and pub29 (trigram Jaccard >= 0.45 after engine normalisation), and they were removed too. The set is now 36 questions with 72 gold ayat; `removed` and `independence_check` are recorded in the JSON; SEMANTIC.md explains why, without quoting Qur'an QA | check run: `PASS: 36 public questions vs 251 Qur'an QA questions; flagged 0; max content-word Jaccard 0.50 (limit 0.6); max trigram Jaccard 0.43 (limit 0.45)`; control on the 42-question set at 80a429d: FAIL, 6 flagged. Public metrics recomputed; all Qur'an QA rows in the results file unchanged (0 rows differ) |
| P4-1 `type` labels | Field dropped from `questions_public.json` and `prepare.py`; only the measured word-overlap subset is reported (24 with overlap, 12 without) | SEMANTIC.md, Method |
| N1 import loophole | New test `test_nothing_outside_engine_eval_imports_the_evaluation_harness`: no `.py` file outside `engine/eval/` may reference the evaluation package (`engine.eval`, `from .eval`, `from . import eval`) | mutation (append `try: from engine.eval.container import embed_onnx …` to `engine/search.py` in a copy) fails the test |
| N2 tie order | `evaluate.py` also reports the selected systems under the trec_eval tie order (`selection.*.trec_eval_tie_order`); SEMANTIC.md gives the effect (lexical ayah test Hit@10 0.318 vs 0.295, nDCG@10 0.109 vs 0.107; dense and hybrid unchanged) | results file |
| N3 grid edge | Limits: 0.3 is the lower edge of the grid; smaller weights not explored | SEMANTIC.md |
| N4 "best on every set" | Now "best on the selection metrics (nDCG@10, MAP@10) on every set; e5-base ties on public Hit@10 (0.806)" | SEMANTIC.md, Findings 2 |
| N5 cause of the verbatim collapse | "Most likely" tokenisation; the query/corpus diacritics mismatch and rasm differences named as confounds; no ablation | SEMANTIC.md |
| N6 hybrid vs dense | Paired intervals hybrid − dense added (QQA test nDCG@10 [-0.009, +0.039], Hit@10 [0, +0.114]; public nDCG@10 [-0.093, +0.030]); Findings 4 and the recommendation now say neither is shown better; the unmeasured "keeps exact-word matches" claim removed | results file, SEMANTIC.md |
| N7 test question without qrels | Stated (52 questions, 51 judged; one skipped) | SEMANTIC.md, Method |
| N8 `run_model.sh` splicing | Arguments validated against fixed patterns (name, `<repo>@<40-hex>`, mean/cls, e5/none, `--batch N`, `--skip-qpc-direct`) and passed to the inner shell as positional parameters (`bash -c '…' _ args`) | bad NAME, MODEL_SUBDIR and `--batch '1;id'` refused with exit 2 |
| N9 `fetch_models.sh` | Now driven by `models.json`: every listed file is checked for sha256 and size; a mismatch exits 1 and renames the file `.bad` | run on the existing files: 8/8 OK; a copy of models.json with one wrong hash: FAIL, exit 1 |
| N10 `run_all.sh` | Header documents that the logged runs came from an equivalent scratch script (same model commands and options, plus a download wait and sha grep now covered by `fetch_models.sh`) | script header |
| N11 `lexical.py` repo writes | Same guard as `prepare.py`: refuses `--work` inside the repository | code |
| N12 short commit hash in DATA_SOURCES.md | Not changed (file outside the P4 brief); proposed: replace `@ 24bce06` by `@ 24bce063cd52087e62e42d0e5cb7abee26aa2845` | for the coordinator |
