# A7 review, round 2: P4 (`engine/p4-semantic-eval` @ 57e3a47; 3383278 = response, 57e3a47 = N12)

Review only: nothing edited, committed, pushed or posted. No models downloaded and no containers run.
Copies live under
`<scratch>`,
and `<local path>` was only read. This file deliberately contains no Qur'an QA question text
and no Qur'an QA ids.

One check could not be run. Auto mode blocked my attempt to call `run_model.sh` with invalid
arguments, which should be rejected before it takes the lock or starts podman. I did not retry it, so
the shell fixes were checked by reading the code and by `bash -n` only.

## Verdict: CHANGES REQUESTED (one new major finding, caused by my round-1 report; text-only fix)

P4-1 is resolved and every round-1 nit is addressed. The recomputed public numbers match my
reimplementation, and the Qur'an QA numbers and selections are unchanged. The one remaining issue is
new: the round-1 review stored in the repository republishes Qur'an QA ids, and wording from which two
QQA questions can be rebuilt (R2-1). This comes from my own round-1 table, which I should have written
without those details. Once that table is redacted and the branch history is cleaned before merge, I
would approve, with only nits.

## Baseline (git clone at 57e3a47)
```
unittest discover -s tests   -> OK (3.14.4) and OK (uv 3.12.14)
check_sources 0 error(s) (quarantined=27) | validate_markdown 181 files 0 error(s) | check_duplicates 0 | validate_quran OK
build_register.py; git status --porcelain -> empty
build_index --check -> content_sha256 be4a1176..., 0 difference(s)   (engine runtime still unchanged)
```

## R2-1 (MAJOR, new): the committed `audits/2026-12-20/engine-p4-review-round1.md` contains Qur'an QA ids and enough to rebuild two of their questions

- **Where:** lines 47–52 of the stored review hold my round-1 table. Its "closest QQA" column lists
  four Qur'an QA question ids (split:number). Its "difference" column says, for two rows, that the QQA
  question is the public question plus only a copula pronoun, which effectively republishes those two
  QQA questions. A third row is close to that.
- **Not affected:** no QQA text appears verbatim, I checked all 251 questions. Elsewhere in the diff
  there are no QQA ids (the only 4 matches of the id pattern are these lines).
- **Contradiction:** SEMANTIC.md now says "no Qur'an QA text is quoted anywhere", which is not
  true while this table is in the file.
- **Already pushed:** commit 3383278 is on `origin/engine/p4-semantic-eval`.
- **Why it matters:** the owner rule names ids and questions explicitly. The cause is my wording, not
  the response.
- **Fix:**
  1. In the stored copy, drop the "closest QQA" and "difference" columns. Keep the public ids and the
     two similarity values, or just say "near-duplicate of a Qur'an QA question".
  2. Make sure 3383278's version of the file never reaches main: squash or rewrite the branch before
     merge. Its blob stays visible in the pushed branch history until then.
  3. Optionally, have `check_qqa_overlap.py` also scan `audits/` and `engine/` for QQA ids or
     near-copies of QQA questions. That would have caught this.
- **Going forward:** I will keep QQA ids and text out of my reports.

## P4-1: resolved
- **Removed questions:** the six flagged questions (pub02, pub07, pub29, pub30, pub32, pub35) are
  gone. The other 36 questions and their 72 gold ayat are byte-identical to round 1 apart from the
  dropped `type` field. Status: still "agent-written, pending human review".
- **The project's check, run on my copies:**
  - new set: `PASS: 36 public questions vs 251 ...; flagged 0; max content-word Jaccard 0.50; max
    trigram Jaccard 0.43`, exit 0;
  - round-1 set (control): `FAIL ... flagged 6`, exit 1, listing only the six PUBLIC ids.
- **What the script can print:** by reading the code, only PASS/FAIL, counts, maxima and public ids;
  QQA rows are reduced to feature sets right away. My runs printed no QQA text or ids.
- **My own comparison on the 36 questions (written independently):**

  | measure | maximum | question |
  |---|---:|---|
  | content-word Jaccard | 0.50 | pub10 |
  | all-word Jaccard | 0.50 | pub10 |
  | trigram Jaccard, no spaces | 0.39 | — |
  | trigram Jaccard, with spaces | 0.43 | — |

  For containment of a public question's content words inside one QQA question, the largest values
  are 1.00 (pub17) and 0.75 (pub39). I read those pairs, and the near-misses for pub10 and pub33,
  locally. In each case the QQA question asks something different about a shared topic or phrase (a
  different question about the same prophet; a different question that quotes the same ayah; another
  penalty; the purpose of the same act rather than its steps). This is topic overlap, not paraphrase,
  so I see no remaining near-duplicate.
- **Residual risk:** SEMANTIC.md's Limits now says the public set was written by the agent that had
  the QQA files on disk, and that the check measures surface similarity only. That is honest. The
  pending human review remains the real safeguard.
- **Type labels:** dropped, and `prepare.py` no longer reads them.

## Recomputed numbers
- **Work directory:** regenerated for 36 questions. Its QQA qrels (6 sets), the public qrels subset,
  queries (minus `type`), `ayat.jsonl` and `qpc.jsonl` are identical to `work-pre-v4`. The lexical
  runs were re-run, and every shared query has an identical ranking. The dense runs were not touched.
- **Rerun:** `evaluate.py` from a 57e3a47 copy gives `collections`, `selection`, `resources` and
  `lexical_latency_ms` identical to the committed results file.
- **QQA unchanged:** every non-public row, all three selections and every `qqa23_*` round-1 interval
  are unchanged.
- **My reimplementation on the public set** (n = 36, no-overlap n = 12, 72 gold), as nDCG@10 /
  Hit@10 / no-overlap Hit@10:

  | system | mine |
  |---|---|
  | lex_or | .383 / .583 / 0 |
  | lex_or_sw | .370 / .556 / 0 |
  | e5-small_norm | .458 / .722 / .583 |
  | e5-base_norm | .509 / .806 / .583 |
  | bge-m3_norm | .595 / .806 / .750 |
  | `_orig` (bge / e5-small / e5-base) | .099 / .096 / .067 |
  | hybrid w0.3 | .564 / .778 / .667 |
  | hybrid w0.5 | .548 / .806 / .583 |

  Differences: dense − lexical nDCG +0.225, hybrid − dense nDCG −0.032 and Hit@10 −0.028. All match
  the table and the text.
- **Nit:** the text says hybrid − lexical is +0.194; the means give +0.193 (0.5637 − 0.3705).
  This is rounding of the rounded table values.
- **Hybrid versus dense intervals:** the values in the text match the file. QQA test nDCG
  [−0.009, +0.039], Hit@10 [0.000, +0.114]; public [−0.093, +0.030] / [−0.139, +0.056]; qpc MAP@10
  [−0.008, +0.020]. "Neither is clearly better" is the right reading.
- **Tie order:** `trec_eval_tie_order` gives lex_or_sw test Hit@10 0.3182 and nDCG 0.1087, the same
  as my round-1 numbers. Dense and hybrid are unchanged, as SEMANTIC.md says.

## Round-1 nits: status
| Item | Status |
|---|---|
| N1 import guard | **Closed.** New test `test_nothing_outside_engine_eval_imports_the_evaluation_harness`. My round-1 mutation (`from engine.eval.container import embed_onnx` in `engine/search.py`) now fails it, and so does `from .eval import lexical`. A dynamic `importlib.import_module("engine." + "eval")` still passes. A static test cannot catch that, and it would be obvious in review, so it stays a nit |
| N2 tie order | Closed: documented, and both orders are in the file |
| N3 grid edge | Closed (Limits) |
| N4 "best on every set" | Closed ("selection metrics"; ties with e5-base on public Hit@10, 0.806) |
| N5 verbatim cause | Closed ("most likely", confound named) |
| N6 hybrid vs dense | Closed (intervals added; recommendation now says "alone or fused") |
| N7 missing test qrels line | Closed (documented) |
| N8 `run_model.sh` | Closed by reading: arguments validated against fixed patterns (NAME, `MODEL_SUBDIR` = `name@40hex`, pooling, prefix, `--batch` up to 3 digits, `--skip-qpc-direct`, anything else rejected) and passed as positional parameters (`bash -c '…' _ "$B" … "${EXTRA[@]}"`); nothing is spliced into the string any more. `bash -n` OK. Running it with bad arguments was blocked by auto mode (see the top) |
| N9 `fetch_models.sh` | Closed by reading: the file list now comes from `models.json`, with repo, revision, path (no `..`) and sha validated, and each file checked against sha256 + size. On mismatch the file is renamed `.bad` and the script exits 1: inside the `while` subshell, but `pipefail` + `set -e` make the script fail before `DONE`. `bash -n` OK. `models.json` passes its own validation. Not run: it would read and might rename files in `<local path>` |
| N10 `run_all.sh` provenance | Closed (header note). Nit: with the new `set -e`, a failing model stops the script before its `echo rc=…`, so the rc line never shows a failure (the log still does) |
| N11 `lexical.py` guard | Closed (same guard as `prepare.py`) |
| N12 full commit id | Closed (57e3a47) |

## Owner rules (re-checked on the new head)
- QQA data: no files, texts or passage ids committed. QQA ids appear only in the stored review
  (R2-1).
- Results file: still aggregate only, with 0 Arabic characters.
- Engine runtime and lock: unchanged.
- No model, wheel, GPL or QAC material added.
- Model pins: unchanged from round 1, which was verified.

## Response (coordinator)

| Finding | Change |
|---|---|
| R2-1 stored round-1 review named Qur'an QA ids and how the questions differed | The question text, the closest-question column and the difference column were removed from the stored round-1 review. The P4 branch was squashed into one commit on `engine/p1-core`, so no commit on the branch carries those ids or the removed near-duplicate questions |
| Nit: +.194 vs +.193 | SEMANTIC.md uses the value in the results file |
| Nit: `set -e` in `run_all.sh` hides the rc line | rc is printed by a trap before exit |

## Final head: e5f1bc0 (one squashed commit on `engine/p1-core` 53bb303, force-pushed)

**Verdict: APPROVE.** R2-1 is fixed, and only nits remain (the dynamic-import gap from N1).

1. **The diff 57e3a47 → e5f1bc0 contains only the announced changes.** Four files:
   - the stored round-1 review: the table now keeps only the public ids pub35/02/30/32 and the two
     Jaccard values, plus a coordinator note;
   - a new file holding the stored round-2 review and its response table;
   - SEMANTIC.md: +0.194 corrected to +0.193;
   - `run_all.sh`: an ERR trap (`bash -n` OK).

   `git diff --quiet 57e3a47 e5f1bc0` on every other path passes. `origin/engine/p4-semantic-eval` is
   e5f1bc0, and `53bb303..e5f1bc0` is one commit.
2. **No Qur'an QA ids or text anywhere in the tree at e5f1bc0.** I scanned every text file of
   `git archive e5f1bc0`, audits included, for:
   - split:number id patterns: 0 hits;
   - any of the 251 QQA questions, verbatim: 0 hits;
   - any Arabic passage outside quran/ and sources/ with trigram Jaccard ≥ 0.45 to any QQA question:
     0 hits;
   - the text of the six removed public questions: 0 hits.

   The project's `check_qqa_overlap.py` still prints PASS (36 vs 251, maxima 0.50 / 0.43).

   **Can a reader rebuild a QQA question from what remains?** No. The remaining table pairs public
   ids with two similarity numbers. The texts of pub35/02/30/32 are no longer in the tree, because
   they were removed from `questions_public.json` and the history was squashed. So the numbers, and
   the stored round-2 sentence saying that two QQA questions differ from "the public question" only by
   a copula pronoun, give a reader nothing to rebuild from. The new branch history no longer carries
   the old commits.
3. **Tests and checks (git clone at e5f1bc0):**
   - unittest: 112 tests OK on 3.14.4, OK on uv 3.12.14;
   - check_sources: 0 errors (quarantined = 27);
   - validate_markdown: 182 files, 0 errors;
   - check_duplicates: 0;
   - validate_quran: OK;
   - `build_register` leaves `git status` empty;
   - `build_index --check`: be4a1176…, 0 differences.

**Residual (owner decision, not blocking):** the pre-squash commits that held the QQA ids and the
removed questions (3383278 and earlier) were pushed before the force-push. GitHub keeps unreferenced
commits reachable by SHA, and in any PR's force-push timeline, until it garbage-collects them. Removing
them completely needs GitHub support or a fresh branch/PR; that call belongs to the owner.
