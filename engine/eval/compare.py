# SPDX-License-Identifier: MIT
"""Compare two lexical retrieval functions on the committed query sets (evaluation-only code, no model).

    python3 -m engine.eval.compare --a word --b ranked
    python3 -m engine.eval.compare --a lex_or_sw --b ranked --sets public --json

Standard library only; needs the built index (python3 -m engine.build_index); writes nothing to disk.
Metrics and the paired bootstrap are evaluate.py's functions, the baselines lexical.py's; nothing is
reimplemented here.

Systems (each returns at most TOP references for a query text)
  word       engine.search word mode: all words required, mushaf order (its order is not a ranking)
  ranked     engine.rank.rank_search: any word, BM25, the hamza level per word, engine.assistant's stop words
  family     engine.family.family_search: any word or a related form, BM25 over three levels
  lex_or     lexical.py: any word, BM25, hamza-insensitive, no stop words
  lex_or_sw  lexical.py: the same with that file's own stop-word list

Sets (binary relevance)
  public   questions_public.json: AI-written, awaiting human review, gold lists incomplete
  public:word_overlap, public:no_word_overlap   subsets, by the same rule as prepare.py
  golden   word and phrase queries of ../golden/search-golden.json with a stored list of ayat. A query recorded
           as an expected miss is judged against the ayat of the entry named in found_instead_by, i.e. the
           ayat its author wanted. Lexical by construction: a regression check, not a measure of quality.
  modern   ../golden/modern-spelling.json, entries that expect at least one ayah; also lexical by construction

Output per set: Hit@1/5/10, MRR@10, nDCG@10 of both systems, the difference b - a and its 95 % paired
bootstrap interval (seeded). An interval that contains 0 shows no difference; one that excludes 0 holds for
these queries only, and no correction is made for looking at several metrics and sets.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from engine import family, rank, search as _search  # noqa: E402
from engine.eval import evaluate, lexical  # noqa: E402

HERE = Path(__file__).resolve().parent
METRICS = ("hit@1", "hit@5", "hit@10", "mrr@10", "ndcg@10")
SETS = ("public", "golden", "modern")
TOP = lexical.TOP
SEED = 20261223
RESAMPLES = 2000


def _word(con, text: str) -> list[str]:
    try:
        return [r["ref"] for r in _search.search(con, text, "word", limit=TOP)["results"]]
    except _search.SearchError:
        return []


def _ranked(con, text: str) -> list[str]:
    try:
        return [r["ref"] for r in rank.rank_search(con, text, limit=TOP)["results"]]
    except _search.SearchError:
        return []


def _family(con, text: str) -> list[str]:
    try:
        return [r["ref"] for r in family.family_search(con, text, limit=TOP)["results"]]
    except _search.SearchError:
        return []


def _baseline(split):
    def run(con, text: str) -> list[str]:
        rows = lexical.run_bm25(con, "ayah_fts", split(text), "text_loose")
        return ["%d:%d" % con.execute("SELECT surah, ayah FROM ayah WHERE id = ?", (i,)).fetchone() for i, _ in rows]
    return run


SYSTEMS = {"word": _word, "ranked": _ranked, "family": _family, "lex_or": _baseline(lexical.query_words),
           "lex_or_sw": _baseline(lexical.content_words)}


def load_public(con) -> dict[str, tuple[dict, dict]]:
    data = json.loads((HERE / "questions_public.json").read_text(encoding="utf-8"))
    queries = {q["id"]: q["question"] for q in data["questions"]}
    qrels = {q["id"]: {g["ref"]: 1 for g in q["gold"]} for q in data["questions"]}
    overlap = {}
    for qid, text in queries.items():
        words = set(lexical.content_words(text))
        overlap[qid] = False
        for ref in qrels[qid]:
            row = con.execute("SELECT text_loose FROM ayah_norm JOIN ayah ON id = ayah_id WHERE surah = ? AND ayah = ?",
                              tuple(map(int, ref.split(":")))).fetchone()
            overlap[qid] |= bool(words & set(row[0].split()))
    return {"public": (queries, qrels),
            "public:word_overlap": (queries, {q: r for q, r in qrels.items() if overlap[q]}),
            "public:no_word_overlap": (queries, {q: r for q, r in qrels.items() if not overlap[q]})}


def load_golden(con) -> dict[str, tuple[dict, dict]]:
    data = json.loads((HERE.parent / "golden/search-golden.json").read_text(encoding="utf-8"))
    by_id = {q["id"]: q for q in data["queries"]}
    queries, qrels = {}, {}
    for q in data["queries"]:
        wanted = by_id[q["found_instead_by"]] if q.get("expected_miss") else q
        if q["mode"] in ("word", "phrase") and wanted.get("expected_refs"):
            queries[q["id"]] = q["query"]
            qrels[q["id"]] = {r: 1 for r in wanted["expected_refs"]}
    return {"golden": (queries, qrels)}


def load_modern(con) -> dict[str, tuple[dict, dict]]:
    data = json.loads((HERE.parent / "golden/modern-spelling.json").read_text(encoding="utf-8"))
    hits = [q for q in data["queries"] if q["expected_refs"]]
    return {"modern": ({q["id"]: q["query"] for q in hits}, {q["id"]: {r: 1 for r in q["expected_refs"]} for q in hits})}


LOADERS = {"public": load_public, "golden": load_golden, "modern": load_modern}


def compare(con, fa, fb, queries: dict, qrels: dict, seed: int = SEED, n: int = RESAMPLES) -> dict:
    """Metrics of two retrieval functions ``f(con, text) -> [ref, ...]`` and the paired difference b - a."""
    out, per = {}, {}
    for key, fn in (("a", fa), ("b", fb)):
        run = {qid: [[ref, -i] for i, ref in enumerate(fn(con, queries[qid]))] for qid in qrels}
        agg, per[key] = evaluate.evaluate(run, qrels)
        out[key] = {m: agg[m] for m in METRICS} if agg else {}
        out["n"] = agg.get("n", 0)
    out["b-a"] = {}
    for m in METRICS if out["n"] else ():
        diff = sum(y[m] - x[m] for x, y in zip(per["a"], per["b"])) / out["n"]
        out["b-a"][m] = {"diff": round(diff, 4), "ci95": evaluate.bootstrap_diff(per["b"], per["a"], m, n, seed)}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compare two lexical retrieval functions (metrics, paired bootstrap).")
    ap.add_argument("--a", choices=sorted(SYSTEMS), default="word")
    ap.add_argument("--b", choices=sorted(SYSTEMS), default="ranked")
    ap.add_argument("--sets", nargs="+", choices=SETS, default=list(SETS))
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        con = _search.open_index(args.index)
    except _search.SearchError as e:
        print("ERROR:", e)
        return 1
    result = {"a": args.a, "b": args.b, "seed": args.seed, "resamples": RESAMPLES, "sets": {}}
    for s in args.sets:
        for name, (queries, qrels) in LOADERS[s](con).items():
            result["sets"][name] = compare(con, SYSTEMS[args.a], SYSTEMS[args.b], queries, qrels, args.seed)
    con.close()
    if args.json:
        print(json.dumps(result, indent=1))
        return 0
    print(f"a = {args.a}, b = {args.b}; 95 % paired bootstrap, {RESAMPLES} resamples, seed {args.seed}")
    for name, r in result["sets"].items():
        print(f"\n{name} (n = {r['n']})")
        for m, d in r["b-a"].items():
            print(f"  {m:8} a {r['a'][m]:.3f}  b {r['b'][m]:.3f}  b-a {d['diff']:+.3f} [{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
