# Semantic search evaluation (P4)

**Status:** measured locally on 2026-12-20. **No model is added to the engine.** Lexical search stays
the only search, needs no model, and is unchanged. This page records what was measured so that a later,
separate decision can be made on evidence. Harness and reproduce commands: [eval/README.md](eval/README.md).
Raw aggregate numbers: [eval/results/2026-12-20-results.json](eval/results/2026-12-20-results.json).

## Question

Would a multilingual embedding model retrieve relevant ayat for Arabic natural-language questions better
than the engine's lexical FTS5 index, and at what cost in memory, disk and time on this kind of host?

## Method

**Corpus.** The 6,236 ayat of the canonical text (Tanzil Uthmani v1.1) from the engine index, embedded
twice: the **verbatim** text and the engine's **normalised** text (`text_loose`, the hamza-insensitive level:
diacritics and Quranic marks removed, alef/hamza/yeh variants unified, Uthmani rasm kept). The exported
`text_loose` of all 6,236 ayat is byte-identical under engine normalisation versions 1, 2 and 4 (checked
after each rebase), so the runs stay valid for the current engine (`engine/p1-core` 53bb303).

**Systems.**

| System | Description |
|---|---|
| `engine_word_and` | The engine as it is: word mode, all query words required, canonical order |
| `lex_or` | Evaluation-only: OR over the normalised query words, ranked by FTS5 `bm25()` on `text_loose` |
| `lex_or_sw` | The same without a fixed list of Arabic question/function words (written before any run) |
| `e5-small`, `e5-base` | intfloat/multilingual-e5, ONNX, mean pooling, prefixes `query: ` / `passage: ` |
| `bge-m3` | BAAI/bge-m3, ONNX, dense CLS vector (sparse and multi-vector modes not evaluated) |
| `rrf[lex+dense]wW` | Weighted reciprocal rank fusion, `W/(60+rank_lex) + (1-W)/(60+rank_dense)`, W = 0.3, 0.5, 0.7 |

Suffix `_norm` = normalised corpus and normalised query; `_orig` = verbatim corpus and the query as typed.
Models are pinned by Hugging Face commit and sha256 ([eval/models.json](eval/models.json)); all three are
MIT. Packages: numpy 2.5.5, onnxruntime 1.32.0, tokenizers 0.23.3 (+ flatbuffers, packaging, protobuf),
installed from hashed wheels ([eval/requirements.lock](eval/requirements.lock)).

**Isolation.** Every model step ran in a rootless podman container (python:3.12-slim pinned by digest)
with `--network=none --userns=keep-id --cap-drop=ALL --security-opt no-new-privileges --read-only`,
inside a transient user service limited to `MemoryMax=12G`, no swap, `CPUQuota=600%`, one model at a time
on the shared heavy-job lock. Network was used only to download wheels (in a container) and the pinned
ONNX files (plain HTTPS; `fetch_models.sh` checks every file against the sha256 and size in `models.json`). No pickle weights, no `trust_remote_code`, no conversion needed
(official ONNX exports exist at the pinned revisions).

**Evaluation data.**

| Set | Size | Relevance | Status |
|---|---|---|---|
| `public` | 36 questions, 72 gold ayat (6 removed, see below) | binary; each gold ayah justified by a verbatim quote in [eval/questions_public.json](eval/questions_public.json) | agent-written, **pending human review**, committed |
| `public:no_word_overlap` | 12 of the 36 | questions sharing no content word with any of their gold ayat after normalisation | subset |
| Qur'an QA 2023 Task A, ayah level | train+dev 169, test 44 questions | AyaTEC v1.2 verse-based answers: direct = 2, indirect = 1 | CC BY-NC-ND 4.0, local only |
| Qur'an QA 2023 Task A, passage level (`qpc`) | same questions, 1,266 Thematic QPC passages | official qrels | CC BY-NC-ND 4.0, local only |

The Qur'an QA files were mapped to our text **by reference** (`surah:ayah` ranges); their own Arabic text
was not used. All 1,266 passages and all answers resolve to canonical ayat; 1,588 of 1,597 direct answers
fall inside a relevant passage, which confirms the label reading (2 = direct). The 37 zero-answer
questions are excluded (no relevant document), and one test question has no line at all in the official
test qrels (52 questions, 51 judged), so it is skipped too. Passages were embedded directly (e5, 512-token limit) or
scored as the maximum over their ayat (`_maxp`; the only passage mode for bge-m3, to keep the run short).

**Metrics.** Hit@1/5/10, MRR@10, nDCG@10 (gain = grade), MAP@10 and RR (the Task A official measures,
reimplemented). **No tuning on the test split:** the lexical variant, the best dense system and the
hybrid weight were selected on Qur'an QA train+dev (nDCG@10 for ayat, MAP@10 for passages) and then
reported unchanged on test and on the public set. 95 % intervals are paired bootstrap (2,000 resamples).
Ranking follows each run's own order. The official scorer (trec_eval) breaks score ties by document id
instead; bm25 produces many ties, and under that order `lex_or_sw` ayah test Hit@10 is 0.318 instead of
0.295 (nDCG@10 0.109 instead of 0.107), so the gains below are about 0.02 smaller in Hit@10. Dense and
hybrid numbers do not change. Both orders are in the results file (`trec_eval_tie_order`).

**Independence of the public set from Qur'an QA (review P4-1).** The Qur'an QA files were on disk before
the public draft was written, so independence cannot be shown by the timeline. Four questions (pub02,
pub30, pub32, pub35) were found by the reviewer to be near-duplicates of Qur'an QA questions (same content
words or a high character-trigram overlap), and the new local check
[eval/check_qqa_overlap.py](eval/check_qqa_overlap.py) flagged two more (pub07, pub29). All six were
removed rather than reworded (rewording would need re-encoding and would still be derived from the
comparison); no Qur'an QA text is quoted anywhere. The check, run on 2026-12-20 with the Qur'an QA files
present, gives: `PASS: 36 public questions vs 251 Qur'an QA questions; flagged 0; max content-word Jaccard
0.50 (limit 0.6); max trigram Jaccard 0.43 (limit 0.45)`. On the previous 42-question set it fails with
6 flagged (a control). The hand-written `type` labels were dropped: they disagreed with the measured word
overlap for 10 questions, and only the measured subset is reported. The public numbers below were
recomputed from the existing runs (no re-encoding); every Qur'an QA number is unchanged.

## Results

### Ayah retrieval (6,236 ayat)

| System | public nDCG@10 | public Hit@10 | no-overlap Hit@10 | QQA train+dev nDCG@10 | QQA test nDCG@10 | QQA test Hit@10 | QQA test MRR@10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| engine_word_and | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 | 0.000 | 0.000 |
| lex_or | 0.383 | 0.583 | 0.000 | 0.085 | 0.096 | 0.295 | 0.154 |
| lex_or_sw (selected lexical) | 0.370 | 0.556 | 0.000 | 0.111 | 0.107 | 0.295 | 0.179 |
| e5-small_orig | 0.096 | 0.167 | 0.167 | 0.036 | 0.017 | 0.091 | 0.030 |
| e5-small_norm | 0.458 | 0.722 | 0.583 | 0.156 | 0.109 | 0.386 | 0.210 |
| e5-base_orig | 0.067 | 0.139 | 0.000 | 0.036 | 0.025 | 0.136 | 0.060 |
| e5-base_norm | 0.509 | 0.806 | 0.583 | 0.162 | 0.113 | 0.523 | 0.221 |
| bge-m3_orig | 0.099 | 0.250 | 0.000 | 0.086 | 0.029 | 0.227 | 0.073 |
| **bge-m3_norm (selected dense)** | **0.595** | 0.806 | **0.750** | **0.212** | 0.148 | 0.591 | 0.325 |
| rrf[lex_or_sw+bge-m3_norm]w0.5 | 0.548 | 0.806 | 0.583 | 0.198 | 0.142 | 0.477 | 0.305 |
| **rrf[lex_or_sw+bge-m3_norm]w0.3 (selected hybrid)** | 0.564 | 0.778 | 0.667 | 0.210 | **0.162** | **0.636** | **0.355** |

Paired 95 % intervals against `lex_or_sw`, QQA test (44 questions): bge-m3_norm nDCG@10 +0.041
[-0.028, +0.096], Hit@10 +0.30 [+0.11, +0.48]; hybrid nDCG@10 +0.055 [-0.013, +0.101], Hit@10 +0.34
[+0.16, +0.52]. Public set: bge-m3_norm nDCG@10 +0.225 [+0.094, +0.352]; hybrid +0.193 [+0.081, +0.300].
Hybrid against bge-m3_norm alone: QQA test nDCG@10 +0.014 [-0.009, +0.039], Hit@10 +0.045 [0.000, +0.114];
public nDCG@10 -0.032 [-0.093, +0.030], Hit@10 -0.028 [-0.139, +0.056]. Neither is clearly better.

### Passage retrieval (Qur'an QA 2023 Task A, 1,266 passages, official measures)

| System | train+dev MAP@10 | test MAP@10 | test RR | test Hit@10 |
|---|---:|---:|---:|---:|
| lex_or_sw (selected lexical) | 0.146 | 0.104 | 0.239 | 0.318 |
| e5-small_norm (direct) | 0.206 | 0.092 | 0.265 | 0.500 |
| e5-base_norm (direct) | 0.206 | 0.087 | 0.256 | 0.432 |
| bge-m3_norm_maxp (selected dense) | 0.226 | 0.101 | 0.309 | 0.568 |
| rrf[lex_or_sw+bge-m3_norm_maxp]w0.3 (selected hybrid) | 0.246 | 0.105 | 0.347 | 0.614 |
| e5-small_orig (direct) | 0.017 | 0.008 | 0.071 | 0.091 |

Test MAP@10 differences against lexical are not significant (bge-m3 [-0.063, +0.035], hybrid
[-0.056, +0.035]); Hit@10 gains are (bge-m3 [+0.07, +0.43], hybrid [+0.14, +0.45]). Hybrid against
bge-m3 alone: MAP@10 [-0.008, +0.020], Hit@10 [0.000, +0.114].

### Verbatim versus normalised text

The earlier anecdote is **confirmed, and the effect is larger than expected**. On every model and set the
verbatim Uthmani text performs far worse than the normalised text, and usually worse than lexical search
(bge-m3, public nDCG@10 0.099 versus 0.595; QQA test 0.029 versus 0.148). The most likely cause is
tokenisation: the tokenizers split Uthmani diacritics and marks into separate pieces, and a verbatim ayah averages 97-99 tokens against 24-26 for the
normalised form, 15-16 ayat exceed the 512-token limit, and 479 of 1,266 verbatim passages are truncated
(none normalised). This was not isolated by an ablation: the `_orig` condition also pairs the
diacritised corpus with undiacritised queries, and Uthmani rasm differs from modern spelling in both
conditions. The practical conclusion does not depend on the cause. Any future embedding index must embed the normalised text and keep returning the
verbatim ayah for display, as lexical search already does.

### Resources (CPU only, 6 threads, AMD Ryzen 5 1600, HDD, shared host)

| Model | Disk (ONNX + tokenizer) | Load | Peak RSS | Encode 6,236 ayat, normalised | Encode, verbatim | Query p50 / p95 (encode + search) | Vectors (float32) |
|---|---:|---:|---:|---:|---:|---:|---:|
| e5-small | 0.49 GB | 1.7 s | 1.6 GiB | 69 s | 189 s | 37 / 75 ms | 9.6 MB (384-d) |
| e5-base | 1.13 GB | 9.9 s | 2.2 GiB | 190 s | 725 s | 42 / 107 ms | 19.2 MB (768-d) |
| bge-m3 | 2.28 GB | 2.1 s | 2.6 GiB | 450 s | 1,893 s | 73 / 134 ms | 25.5 MB (1024-d) |
| lexical (`lex_or_sw`) | index only | - | - | - | - | 0.14 / 0.90 ms | - |

Other CI jobs ran on the host during the measurements (load average 5-24), so times are upper bounds.
Query latency is dominated by encoding the question; the brute-force search over 6,236 vectors adds 1-5 ms. Peak RSS includes the corpus encoding batches; a query-only process would need less.

## Findings

1. Embedding the **verbatim** Uthmani text does not work with these models; the **normalised** text is
   required.
2. With normalised text, bge-m3 is the best model on the selection metrics (nDCG@10, MAP@10) on every
   set (chosen on train+dev); on public Hit@10 e5-base ties with it (0.806). e5-base is second, e5-small
   third. All three find relevant ayat for questions that share no word with them (12 public questions),
   where lexical search cannot by construction.
3. On the independent Qur'an QA test set the gain is mainly **recall in the first ten results**
   (ayah Hit@10 0.30 → 0.59 dense, 0.64 hybrid, both significant; 0.32 for lexical under the trec_eval
   tie order). Ranking quality measured by nDCG@10
   and the official MAP@10 improves little and not significantly on 44 questions.
4. The hybrid with a low lexical weight (0.3, chosen on train+dev) has the best point estimates on the
   QQA test set, and bge-m3 alone has the best on the public set; the paired intervals between the two
   include zero on both sets, so neither is shown to be better. Whether fusion helps exact-word queries
   was not measured separately.
5. The engine's current word mode (all words required) returns almost nothing for natural-language
   questions; this is expected (it is a word finder, not a question answerer) and is not a defect.
6. Cost: bge-m3 needs about 2.3 GB disk and 2.6 GiB RAM and about 7.5 minutes to embed the corpus on this
   host; query latency is 70-130 ms on CPU. e5-small needs a fifth of the disk, about 60 % of the RAM and a sixth of the encoding time, and keeps
   part of the gain.

## Recommendation

- **Do not add any model to the engine now.** The evidence supports an *optional* semantic layer later,
  not a change to lexical search.
- If the owner decides to build one (a separate phase), the candidate is **bge-m3, dense, over the
  normalised text**, alone or fused with lexical search (RRF, lexical weight 0.3; the data do not
  separate the two), as a separate optional module
  with precomputed vectors, lexical search always available without it, and every result returning the
  verbatim ayah and its reference. e5-small is the fallback if 2.6 GiB RAM is too much.
- Before that decision: (1) a human review of `questions_public.json` and a larger, human-judged question
  set; (2) a check of int8 quantised exports for memory and speed (not evaluated here); (3) a review of how
  semantic results are presented, since a model's notion of relatedness is not interpretation.

## Limits

- The public set is small, written by an AI agent and not yet reviewed; its gold lists are incomplete, so
  absolute numbers understate every system. Its no-overlap subset is defined by word overlap, so lexical
  search scores zero on it by construction.
- Qur'an QA test has 44 answerable questions; most differences in ranking metrics are within noise.
  Questions are thematic and judged at passage/answer level; ayah-level judgements are inherited from
  verse-based answers.
- One run per configuration on a shared host; latency figures are indicative. Only Arabic questions; no
  fine-tuning; bge-m3 sparse/multi-vector modes, quantised models and a GPU were not evaluated; bge-m3
  passages only by MaxP.
- Hybrid weights were chosen from a grid of three on train+dev, and the chosen 0.3 is the grid's lower
  edge, so smaller lexical weights were not explored. The public set was never used for selection.
- The public set was written by the same agent that had the Qur'an QA files on disk; six questions were
  removed for similarity (see Method), and the remaining 36 pass the local check, which measures surface
  similarity only.

## Interface for a later semantic layer (specification only)

**Nothing in this section exists.** No code, vectors or model are in the engine, and the results and the
recommendation above are unchanged. This fixes what a later, separately approved layer must do, so that it cannot
weaken the rules of the engine. "Must" marks a requirement for accepting it.

### Boundaries

- A separate optional module and process. `engine/` stays standard library only: the model runtime runs outside it
  (as the evaluation container does) and passes in only a query vector. No engine module may import it.
- Lexical search must work, unchanged, when the layer is absent, broken or switched off. Off is the default.
- Embedded text: `text_loose` of the index, never the verbatim text (finding 1). Displayed text: the verbatim
  ayah from the verified index, never text taken from the vector file or the model.
- No generated text of any kind: the layer returns references, not answers.

### Vector file

One file per model, built offline and never committed. Little-endian, no pickle and nothing executable:

| Part | Content |
|---|---|
| bytes 0-7 | ASCII `QVEC0001` |
| bytes 8-11 | unsigned 32-bit length H of the header, at most 65,536 |
| next H bytes | header, UTF-8 JSON object with exactly the keys below |
| padding | zero bytes up to the next multiple of 64 |
| data | `count` x `dim` IEEE 754 float32, row by row; row n (from 0) is ayah id n + 1 of the index; then end of file |

Header keys: `format` (1), `count` (6236), `dim`, `dtype` (`"<f4"`), `normalised` (true: each row has length 1
within 0.001), `text_column` (`"text_loose"`), `normalization_version`, `index_content_sha256`,
`ayah_text_sha256`, `model` (`repo`, `revision`, `files` with their sha256), `pooling`, `query_prefix`,
`passage_prefix`, `max_tokens`, `builder_sha256`, `runtime` (package versions), `data_sha256` (of the data part).

### Pins

A committed lock file, changed only by reviewed commits, must hold the sha256 of the whole vector file, of
every model and tokenizer file, and of the runtime's wheels. When the layer starts it must refuse to run unless
all of these hold: file sha256 equals the lock; exact file size; `index_content_sha256`, `ayah_text_sha256` and
`normalization_version` equal those of the open index after `verify_index(level="full")`; every value finite; row lengths within
tolerance; model files equal the lock. A new index or normalisation version makes the vectors invalid; they are
rebuilt, never adapted.

### Query and response

`semantic_search(con, vectors, query_vector, limit=10) -> dict`, where `query_vector` has `dim` finite numbers and
length 1. Score: dot product, rounded to a documented number of decimals before sorting; ties in mushaf order.
Limit 1-50, with no "all results": every ayah has some similarity, so a total would mean nothing. The query text
follows the same input checks as `engine.search` (length, valid Unicode) before it reaches the model.

The response has the shape of `engine.rank`, with these differences:

| Field | Value |
|---|---|
| `mode`, `semantic`, `heuristic` | `"semantic"`, `true`, `true` |
| `model` | repository, revision and vector-file sha256 |
| `semantic_notice` | fixed text: the order is a statistical model's similarity, not meaning, interpretation, relevance or authority; an ayah listed here may be unrelated to the question |
| `total_ayat`, `matches`, `matched_words_norm` | absent: there are no counted hits and no matching words, and none may be invented |
| each result | `ref`, `surah`, `ayah`, `text_original`, `text_sha256` from the verified index, `rank`, `similarity`, `heuristic: true` |

Before sending, every response must pass a closed validator like `validate_rank` (exact keys, verbatim text and
hash, order). A fused list (RRF) must name, per result, the lists it came from and its rank in each. Semantic and
lexical results must never be shown as one unlabelled list, and semantic results never as exact-word counts.

### Failure behaviour

| Case | Behaviour |
|---|---|
| layer not installed or switched off | the API says so with its own error code; lexical modes unaffected |
| any pin, size, version or number check fails | the layer stays off and logs the reason; no partial use, no automatic download or rebuild |
| model process down, slow (fixed time limit) or returning a wrong vector | error for this request; never a silent switch to lexical results under the semantic label |
| memory limit reached | the model process ends, not the engine |

### To decide and measure first

Owner decisions: whether to have the layer at all; which model and its licence check; where it may run and with
how much memory; who words and reviews `semantic_notice` (a scholar should see how results are presented).

Measurements, with acceptance thresholds written down **before** the run:

1. human review of `questions_public.json`, and a larger question set judged by people, with a held-out part;
2. the comparison against `engine.rank` (the lexical search that now exists), not against word mode, with paired
   intervals; also exact-word queries, where the layer must not make results worse;
3. harm check: how often unrelated ayat are shown for questions without an answer in the text, and on sensitive
   questions. A similarity threshold needs its own data;
4. int8 against float32: quality, memory, latency; peak memory of a query-only process;
5. that a rebuild on the target host gives the same file, or how large the differences are.

## Open items (for the coordinator)

- Review round 1 ([audits/2026-12-20/engine-p4-review-round1.md](../audits/2026-12-20/engine-p4-review-round1.md))
  is addressed in the commit that stores it.
- Done by the coordinator: the container step is committed as `engine/eval/container/embed_onnx.py`
  (sha256 as in the results file); the standard-library-only test skips only that directory;
  `DATA_SOURCES.md`, `CHANGELOG.md` and `ARCHITECTURE.md` record the evaluation.
