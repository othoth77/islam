# SPDX-License-Identifier: MIT
"""P4 evaluation, step 1: export the canonical ayat, passages, queries and qrels to a work directory.

    python3 -I engine/eval/prepare.py --repo . --work /var/tmp/islam-p4/work [--qqa /var/tmp/islam-p4/data/qqa2023]

Standard library only. Reads the engine index (build/quran-index.sqlite, built by engine.build_index),
the public question set (engine/eval/questions_public.json) and, if given, the LOCAL-ONLY Qur'an QA 2023
Task A files (CC BY-NC-ND 4.0, never committed). Those files are treated as untrusted data: they are
parsed as TSV/text only, every reference is validated against the index, nothing in them is executed.

Qur'an QA passages and answers are mapped to OUR canonical text by reference (surah:ayah ranges); their
own Arabic text (a different Tanzil text type) is never used. Writes into --work only:
  ayat.jsonl      id, ref, orig (verbatim), norm (the index column text_loose, hamza-insensitive)
  qpc.jsonl       Thematic QPC passages rebuilt from our ayat by reference (pid, ids, orig, norm)
  queries.jsonl   qid, set, text, text_norm
  qrels.json      {"ayah": {set: {qid: {ayah_id: grade}}}, "qpc": {set: {qid: {pid: grade}}}}
  prepare.json    counts and sanity checks
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

SPLITS = ("train", "dev", "test")


def load_ayat(repo: Path):
    sys.path.insert(0, str(repo))
    from engine.search import open_index  # noqa: E402  (verifies source sha256 and versions)
    con = open_index(repo / "build/quran-index.sqlite")
    rows = con.execute("SELECT a.id, a.surah, a.ayah, a.text_original, n.text_loose FROM ayah a "
                       "JOIN ayah_norm n ON n.ayah_id = a.id ORDER BY a.id").fetchall()
    return con, rows


def parse_range(s: str, by_ref: dict) -> list[int]:
    m = re.fullmatch(r"(\d{1,3}):(\d{1,3})-(\d{1,3})", s.strip())
    if not m:
        raise ValueError(f"bad range {s!r}")
    su, a, b = map(int, m.groups())
    if b < a:
        raise ValueError(f"bad range {s!r}")
    ids = [by_ref.get((su, x)) for x in range(a, b + 1)]
    if None in ids:
        raise ValueError(f"range outside the canonical text: {s!r}")
    return ids


def read_tsv(path: Path, ncols: int) -> list[list[str]]:
    rows = []
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not r or not "".join(r).strip():
                continue
            if len(r) != ncols:
                raise ValueError(f"{path.name}: expected {ncols} columns, got {len(r)}")
            rows.append([c.strip() for c in r])
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--qqa", type=Path, default=None, help="local Qur'an QA 2023 checkout (Task-A/...)")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    work = args.work.resolve()
    if work == repo or repo in work.parents:
        sys.exit("refusing to write evaluation data inside the repository")
    work.mkdir(parents=True, exist_ok=True)
    con, rows = load_ayat(repo)
    from engine.normalize import normalize  # noqa: E402  (path set in load_ayat)
    from engine.eval.lexical import content_words  # noqa: E402
    by_ref = {(s, a): i for i, s, a, _, _ in rows}
    by_id = {i: (s, a, o, n) for i, s, a, o, n in rows}
    report: dict = {"ayat": len(rows)}
    with (work / "ayat.jsonl").open("w", encoding="utf-8") as f:
        for i, s, a, o, n in rows:
            f.write(json.dumps({"id": i, "ref": f"{s}:{a}", "orig": o, "norm": n}, ensure_ascii=False) + "\n")

    queries, qrels = [], {"ayah": {}, "qpc": {}}
    pub = json.loads((repo / "engine/eval/questions_public.json").read_text(encoding="utf-8"))
    qrels["ayah"]["public"] = {}
    overlap = {}
    for q in pub["questions"]:
        g = {}
        qwords = set(content_words(q["question"]))
        has_overlap = False
        for gold in q["gold"]:
            s, a = map(int, gold["ref"].split(":"))
            aid = by_ref[(s, a)]
            if gold["quote"] not in by_id[aid][2]:
                sys.exit(f"{q['id']}: quote not in verbatim {gold['ref']}")
            g[aid] = 1
            has_overlap |= bool(qwords & set(by_id[aid][3].split()))
        overlap[q["id"]] = has_overlap
        queries.append({"qid": q["id"], "set": "public", "word_overlap": has_overlap,
                        "text": q["question"], "text_norm": normalize(q["question"])})
        qrels["ayah"]["public"][q["id"]] = g
    report["public"] = {"questions": len(pub["questions"]),
                        "gold_refs": sum(len(v) for v in qrels["ayah"]["public"].values()),
                        "with_content_word_overlap": sum(overlap.values())}

    if args.qqa:
        ta = args.qqa / "Task-A" / "data"
        passages = read_tsv(ta / "Thematic_QPC" / "QQA23_TaskA_QPC_v1.1.tsv", 2)
        seen: dict[int, list[str]] = {}
        pids = set()
        with (work / "qpc.jsonl").open("w", encoding="utf-8") as f:
            for pid, _their_text in passages:  # their text is NOT used
                ids = parse_range(pid, by_ref)
                for i in ids:
                    seen.setdefault(i, []).append(pid)
                pids.add(pid)
                f.write(json.dumps({"pid": pid, "ids": ids, "orig": " ".join(by_id[i][2] for i in ids),
                                    "norm": " ".join(by_id[i][3] for i in ids)}, ensure_ascii=False) + "\n")
        report["qpc"] = {"passages": len(passages), "ayat_covered": len(seen),
                         "ayat_in_more_than_one_passage": sum(1 for v in seen.values() if len(v) > 1)}
        consistency = {"direct_answers": 0, "direct_answers_inside_a_relevant_passage": 0}
        for split in SPLITS:
            qs = read_tsv(ta / f"QQA23_TaskA_ayatec_v1.2_{split}.tsv", 2)
            name = f"qqa23_{split}"
            for qid, text in qs:
                queries.append({"qid": f"{split}:{qid}", "set": name, "text": text, "text_norm": normalize(text)})
            pq = {}
            for qid, _q0, pid, rel in read_tsv(ta / "qrels" / f"QQA23_TaskA_ayatec_v1.2_qrels_{split}.gold", 4):
                if pid == "-1":
                    pq.setdefault(f"{split}:{qid}", {})
                    continue
                if pid not in pids:
                    sys.exit(f"qrels passage {pid} not in QPC")
                pq.setdefault(f"{split}:{qid}", {})[pid] = int(rel)
            vq = {}
            for qid, ans, rel in read_tsv(ta / "qrels" / "verse_based_answers" /
                                          f"ayatec_v1.2_qrels_over_verse_answers_{split}.gold", 3):
                grade = {"2": 2, "1": 1}[rel]  # 2 = direct answer, 1 = indirect (checked below)
                d = vq.setdefault(f"{split}:{qid}", {})
                for i in parse_range(ans, by_ref):
                    d[i] = max(d.get(i, 0), grade)
                if grade == 2:
                    consistency["direct_answers"] += 1
                    rel_pids = set(pq.get(f"{split}:{qid}", {}))
                    if any(set(seen[i]) & rel_pids for i in parse_range(ans, by_ref)):
                        consistency["direct_answers_inside_a_relevant_passage"] += 1
            qrels["qpc"][name] = pq
            qrels["ayah"][name] = vq
            report[name] = {"questions": len(qs),
                            "zero_answer_questions": sum(1 for v in pq.values() if not v),
                            "questions_with_verse_answers": len(vq),
                            "relevant_passages": sum(len(v) for v in pq.values()),
                            "relevant_ayat_direct": sum(1 for v in vq.values() for g in v.values() if g == 2),
                            "relevant_ayat_indirect": sum(1 for v in vq.values() for g in v.values() if g == 1)}
        report["label_check"] = consistency
    with (work / "queries.jsonl").open("w", encoding="utf-8") as f:
        for q in queries:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    (work / "qrels.json").write_text(json.dumps(qrels), encoding="utf-8")
    (work / "prepare.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
