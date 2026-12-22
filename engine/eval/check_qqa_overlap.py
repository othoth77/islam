# SPDX-License-Identifier: MIT
"""Local-only check: the public question set must not be close to any Qur'an QA 2023 question.

    python3 -I engine/eval/check_qqa_overlap.py --repo . --qqa /var/tmp/islam-p4/data/qqa2023

Standard library only. Needs the Qur'an QA files (CC BY-NC-ND 4.0), which are never committed, so it is
not part of the test suite or CI. They are read as untrusted TSV text. The output is only PASS/FAIL,
counts, the maximum similarity values and the ids of flagged PUBLIC questions; no Qur'an QA text or id is
ever printed.

Both texts are normalised with the engine rules (level 'loose', punctuation removed). A public question
fails if, against any Qur'an QA question (train, dev or test), either
* the Jaccard similarity of their content words (lexical.STOPWORDS removed) is >= 0.6, or
* the Jaccard similarity of their character trigrams is >= 0.45 (the threshold of review P4-1).
Exit status 0 = pass, 1 = fail, 2 = files missing.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

WORD_MAX = 0.6
TRIGRAM_MAX = 0.45
SPLITS = ("train", "dev", "test")


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--qqa", type=Path, required=True)
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    sys.path.insert(0, str(repo))
    from engine.eval.lexical import content_words, query_words  # noqa: E402

    def features(text: str):
        s = " ".join(query_words(text))
        return set(content_words(text)), {s[i:i + 3] for i in range(len(s) - 2)}

    qqa = []
    for split in SPLITS:
        path = args.qqa / "Task-A" / "data" / f"QQA23_TaskA_ayatec_v1.2_{split}.tsv"
        if not path.is_file():
            print(f"FAIL: missing {path.name}")
            return 2
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                if len(row) == 2 and row[1].strip():
                    qqa.append(features(row[1]))
    pub = json.loads((repo / "engine/eval/questions_public.json").read_text(encoding="utf-8"))["questions"]
    flagged, max_w, max_t = [], 0.0, 0.0
    for q in pub:
        w, t = features(q["question"])
        bw = max(jaccard(w, x[0]) for x in qqa)
        bt = max(jaccard(t, x[1]) for x in qqa)
        max_w, max_t = max(max_w, bw), max(max_t, bt)
        if bw >= WORD_MAX or bt >= TRIGRAM_MAX:
            flagged.append(q["id"])
    status = "PASS" if not flagged else "FAIL"
    print(f"{status}: {len(pub)} public questions vs {len(qqa)} Qur'an QA questions; "
          f"flagged {len(flagged)}; max content-word Jaccard {max_w:.2f} (limit {WORD_MAX}); "
          f"max trigram Jaccard {max_t:.2f} (limit {TRIGRAM_MAX})" + (f"; flagged public ids: {', '.join(flagged)}" if flagged else ""))
    return 0 if not flagged else 1


if __name__ == "__main__":
    sys.exit(main())
