# Morphology (roots, lemmas, part of speech): not implemented

The engine does not return roots, lemmas or grammatical analyses. The heuristic affix mode in
[`affix.py`](affix.py) is not morphology: it removes letters that look like clitics, says so in every
response (`"heuristic": true`), and its error rates are measured in [QUALITY.md](QUALITY.md).

## Why not

The best-known complete, word-aligned morphological dataset for the Quran is the Quranic Arabic Corpus
(QAC, corpus.quran.com). It is not used: no QAC data or files are in this repository, and the summary
figures below were measured in the 2026-12-20 Quran study and are quoted, not re-measured. The reasons,
recorded in that study and the owner's brief:

1. **Contradictory licence.** The file header states that it is licensed under the GNU General Public
   License and, in the same header, that changing the file is not allowed. A GPL licence permits
   modification; a ban on modification contradicts it. Which terms apply is unclear, and the engine is
   MIT with no GPL components. Owner decision: no QAC data before written clarification from the
   rights holder.
2. **Different base text.** QAC is aligned to Tanzil Uthmani 1.0.2; this repository pins Tanzil
   Uthmani 1.1.
3. **Measured misalignment** (from the 2026-12-20 study, not re-measured here, because this phase
   does not read QAC data): 77,429 QAC words against 77,433 words in the canonical text; 6,232 of
   6,236 ayat have the same word count; the 4 exceptions are 2:181, 8:6, 13:37 and 37:130.
   A per-word join would therefore need manual alignment for those ayat.

No other dataset (QRCD, AyaTEC, PyArabic, Tashaphyne, Qalsadi, Farasa, Miftah) is used either: GPL,
unclear licence, or not morphology of the canonical text. Owner rule: no external data without a
proven licence.

## How an optional layer would plug in later (design only)

A morphology layer would be a **separate table in a separate file**, never a change to the core index:

```
build/quran-morphology.sqlite        (derived, git-ignored, built by a separate module)
├── morph_meta   key, value          dataset name, version, licence, sha256 of the input file,
│                                    index content_sha256 it is aligned to
├── morph        ayah_id, token_idx, segment_idx, form, root, lemma, pos, features
│                (token_idx = token.idx of the core index; joined on (ayah_id, idx))
└── morph_align  ayah_id, status, note   'aligned' | 'manual' | 'unaligned' per ayah
```

Rules for that layer:

- Input dataset added only after the owner records its licence (in `DATA_SOURCES.md`) and its sha256
  is pinned; built by its own module (for example `engine/morphology.py`), never by `build_index.py`.
- It refuses to build if the core index `content_sha256` differs from the one it was aligned to.
- Ayat whose word count differs from the core index are marked `unaligned` (or `manual` once checked
  by a person); results for them are withheld, not guessed.
- Search on roots or lemmas is a new mode that returns the same result contract (verbatim ayah, spans
  from the core `token` table) plus the dataset name and licence, so every answer names its source.
- The core build, `index-lock.json`, lexical search and statistics never depend on it, and the core
  tests run without it.
