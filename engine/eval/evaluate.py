# SPDX-License-Identifier: MIT
"""P4 evaluation, step 4: metrics, RRF hybrids and the aggregate results file.

    python3 -I engine/eval/evaluate.py --work /var/tmp/islam-p4/work --out engine/eval/results/2026-12-20-results.json \
        [--stats /var/tmp/islam-p4/out]

Standard library only. Reads runs/<collection>/<system>.json and qrels.json from --work and writes
AGGREGATE metrics only (no question text, no per-question rows), so the output may be committed even
though the Qur'an QA data it is computed from is CC BY-NC-ND 4.0.

Metrics (cut-off 10 unless named): Hit@1/5/10, MRR@10, nDCG@10 (linear gain = relevance grade,
log2 discount), MAP@10 (pytrec_eval map_cut_10 definition: denominator = all relevant documents) and
RR (pytrec_eval recip_rank over the top-100 run). MAP@10 and RR are the Qur'an QA 2023 Task A official
measures, reimplemented here; zero-answer questions are excluded (their official scoring rewards an
empty answer, which these systems never give). Questions without any relevant document are skipped.

Hybrids are built on the lexical variant selected on train+dev. Hybrid = weighted reciprocal rank fusion: score = w/(60 + rank_lex) + (1 - w)/(60 + rank_dense),
w in {0.3, 0.5, 0.7}, union of both top-100 lists. The configuration reported as "selected" is chosen on
qqa23_train + qqa23_dev only and then reported on qqa23_test and on the public set unchanged.

Ranking follows the order of each run file (bm25 ties: SQLite rowid order; RRF ties: document id). For
the selected systems the file also gives the metrics under the trec_eval tie order (score descending,
then document id descending), which the official Task A scorer would use.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
from pathlib import Path

K_RRF = 60
WEIGHTS = (0.3, 0.5, 0.7)
LEXICAL = ("lex_or", "lex_or_sw")
SPLITS_SELECT = ("qqa23_train", "qqa23_dev")


def metrics_one(ranked: list, rel: dict) -> dict:
    ids = [d for d, _ in ranked]
    hits = [1 if d in rel else 0 for d in ids]
    first = next((i for i, h in enumerate(hits) if h), None)
    dcg = sum(rel.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ids[:10]))
    ideal = sorted(rel.values(), reverse=True)[:10]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    ap, n = 0.0, 0
    for i, h in enumerate(hits[:10]):
        if h:
            n += 1
            ap += n / (i + 1)
    return {"hit@1": float(first is not None and first < 1), "hit@5": float(first is not None and first < 5),
            "hit@10": float(first is not None and first < 10),
            "mrr@10": 1 / (first + 1) if first is not None and first < 10 else 0.0,
            "ndcg@10": dcg / idcg if idcg else 0.0, "map@10": ap / len(rel),
            "rr": 1 / (first + 1) if first is not None else 0.0}


def evaluate(run: dict, qrels: dict) -> tuple[dict, list]:
    per = []
    for qid, rel in qrels.items():
        if not rel:
            continue
        rel = {str(k): v for k, v in rel.items()}
        per.append(metrics_one([(str(d), s) for d, s in run.get(qid, [])], rel))
    if not per:
        return {}, []
    agg = {m: round(sum(p[m] for p in per) / len(per), 4) for m in per[0]}
    agg["n"] = len(per)
    return agg, per


def rrf(lex: dict, dense: dict, w: float) -> dict:
    out = {}
    for qid in set(lex) | set(dense):
        s: dict = {}
        for r, (d, _) in enumerate(lex.get(qid, [])):
            s[d] = s.get(d, 0) + w / (K_RRF + r + 1)
        for r, (d, _) in enumerate(dense.get(qid, [])):
            s[d] = s.get(d, 0) + (1 - w) / (K_RRF + r + 1)
        out[qid] = sorted(s.items(), key=lambda x: (-x[1], str(x[0])))[:100]
    return out


def trec_order(run: dict) -> dict:
    """Re-rank like trec_eval / pytrec_eval: score descending, ties by document id descending (string order)."""
    return {q: sorted(sorted(r, key=lambda x: str(x[0]), reverse=True), key=lambda x: -x[1])
            for q, r in run.items()}


def bootstrap_diff(a: list, b: list, metric: str, n: int = 2000, seed: int = 20261220) -> list:
    """95% paired bootstrap interval of mean(a) - mean(b) for one metric."""
    rng = random.Random(seed)
    d = [x[metric] - y[metric] for x, y in zip(a, b)]
    if not d:
        return []
    means = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(n))
    return [round(means[int(0.025 * n)], 4), round(means[int(0.975 * n) - 1], 4)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stats", type=Path, default=None, help="directory with <model>/stats.json")
    ap.add_argument("--meta", type=Path, default=None, help="JSON merged into the output (environment, pins)")
    args = ap.parse_args(argv)
    qrels_all = json.loads((args.work / "qrels.json").read_text(encoding="utf-8"))
    queries = [json.loads(x) for x in (args.work / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    overlap = {q["qid"]: q.get("word_overlap") for q in queries if q["set"] == "public"}
    result: dict = {"collections": {}, "selection": {}}
    for col, main_metric in (("ayah", "ndcg@10"), ("qpc", "map@10")):
        rdir = args.work / "runs" / col
        if not rdir.is_dir():
            continue
        runs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(rdir.glob("*.json"))
                if p.stem != "lexical_timing"}
        dense = [s for s in runs if s not in LEXICAL and s != "engine_word_and"]
        sets = {name: q for name, q in qrels_all[col].items()}
        if col == "ayah" and "public" in sets:
            sets["public:word_overlap"] = {k: v for k, v in sets["public"].items() if overlap.get(k)}
            sets["public:no_word_overlap"] = {k: v for k, v in sets["public"].items() if overlap.get(k) is False}
        if all(s in sets for s in SPLITS_SELECT):
            sets["qqa23_train+dev"] = {**sets.pop("qqa23_train"), **sets.pop("qqa23_dev")}
        table, per = {}, {}

        def score(names):
            for sname in names:
                table[sname] = {}
                for setname, q in sets.items():
                    agg, p = evaluate(runs[sname], q)
                    if agg:
                        table[sname][setname] = agg
                        per[(sname, setname)] = p
        score(list(runs))
        sel = {}
        if "qqa23_train+dev" in sets:
            def best(cands):
                return max(cands, key=lambda s: (table[s]["qqa23_train+dev"][main_metric], s))
            sel["lexical"] = best(list(LEXICAL))
            # hybrids are built on the lexical variant selected on train+dev only (keeps the file small)
            hyb = []
            for d in dense:
                for w in WEIGHTS:
                    runs[f"rrf[{sel['lexical']}+{d}]w{w}"] = rrf(runs[sel["lexical"]], runs[d], w)
                    hyb.append(f"rrf[{sel['lexical']}+{d}]w{w}")
            score(hyb)
            if dense:
                sel["dense"] = best(dense)
                sel["hybrid"] = best([s for s in runs if s.startswith("rrf[")])
            sel["chosen_on"] = "qqa23_train+dev"
            sel["by_metric"] = main_metric
            ci = {}
            for setname in ("qqa23_test", "public"):
                if (sel["lexical"], setname) not in per:
                    continue
                for k in ("dense", "hybrid"):
                    if k in sel:
                        ci[f"{setname}:{k}-lexical:{main_metric}"] = bootstrap_diff(
                            per[(sel[k], setname)], per[(sel["lexical"], setname)], main_metric)
                        ci[f"{setname}:{k}-lexical:hit@10"] = bootstrap_diff(
                            per[(sel[k], setname)], per[(sel["lexical"], setname)], "hit@10")
                if "dense" in sel and (sel["hybrid"], setname) in per:
                    ci[f"{setname}:hybrid-dense:{main_metric}"] = bootstrap_diff(
                        per[(sel["hybrid"], setname)], per[(sel["dense"], setname)], main_metric)
                    ci[f"{setname}:hybrid-dense:hit@10"] = bootstrap_diff(
                        per[(sel["hybrid"], setname)], per[(sel["dense"], setname)], "hit@10")
            sel["paired_bootstrap_95ci"] = ci
            # N2: the tables rank in run order; trec_eval breaks score ties by document id instead
            alt = {}
            for k in ("lexical", "dense", "hybrid"):
                if k in sel:
                    for setname in ("qqa23_test", "public"):
                        if setname in sets:
                            agg, _ = evaluate(trec_order(runs[sel[k]]), sets[setname])
                            if agg:
                                alt[f"{sel[k]}|{setname}"] = agg
            sel["trec_eval_tie_order"] = alt
        result["collections"][col] = {"main_metric": main_metric, "systems": table}
        result["selection"][col] = sel
    if args.stats and args.stats.is_dir():
        result["resources"] = {p.parent.name: json.loads(p.read_text()) for p in sorted(args.stats.glob("*/stats.json"))}
        for r in result["resources"].values():
            r.pop("model_files", None)  # recorded in models.json instead
    lt = args.work / "runs" / "lexical_timing.json"
    if lt.exists():
        result["lexical_latency_ms"] = json.loads(lt.read_text())
    if args.meta:
        result = {**json.loads(args.meta.read_text(encoding="utf-8")), **result}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, ensure_ascii=False, indent=1)
    # one line per (system, set) row keeps the file small and diff-friendly
    text = re.sub(r'\{\n\s+"hit@1"[^{}]*\}', lambda m: re.sub(r"\s*\n\s*", " ", m.group(0)), text)
    args.out.write_text(text + "\n", encoding="utf-8")
    print(args.out, args.out.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
