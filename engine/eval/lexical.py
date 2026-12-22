# SPDX-License-Identifier: MIT
"""P4 evaluation, step 2: lexical baselines over the engine's FTS5 index (evaluation-only code).

    python3 -I engine/eval/lexical.py --repo . --work /var/tmp/islam-p4/work

Standard library only. The engine's own word mode requires ALL query words (AND) and returns ayat in
canonical order (it picks the strict level when the query contains a hamza); that is kept as the reference
"engine_word_and". For ranked retrieval of natural-language
questions this harness adds, here only (not in engine/search.py):

* lex_or     - OR over the normalised query words (engine level 'loose' = column text_loose,
               hamza-insensitive; the same output as the engine's first normalisation rules), ranked by FTS5 bm25()
               (k1=1.2, b=0.75, SQLite defaults)
* lex_or_sw  - the same after removing a fixed list of Arabic question/function words (STOPWORDS below,
               written before any result was looked at; not tuned)

Collections: "ayah" (the engine index, 6,236 ayat) and "qpc" (the Qur'an QA 2023 Thematic passages, rebuilt
by prepare.py out of our canonical ayat; a temporary FTS5 table with the engine's tokenizer, in --work).
Writes runs/<collection>/<system>.json = {qid: [[doc_id, score], ...]} (top 100) and timing.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import sys
import time
from pathlib import Path

TOP = 100
# Normalised forms (engine normalisation, loose level). Interrogatives, particles, pronouns, honorifics.
STOPWORDS = frozenset("""
ما ماذا من هل كيف لماذا لم متي اين كم اي اية الذي التي الذين اللاتي اللذين في علي عن الي ان او و ثم قد
لا لن هو هي هم هما ذلك هذا هذه تلك كان كانت عند مع كل بعد قبل بين الله تعالي سبحانه سيدنا النبي القران
حكم قصة ذكر المذكورة
""".split())
_NONLETTER = re.compile(r"[^\w\s]|[\d_]")


def query_words(text: str) -> list[str]:
    from engine.normalize import normalize
    return [w for w in _NONLETTER.sub(" ", normalize(text)).split() if w]


def content_words(text: str) -> list[str]:
    return [w for w in query_words(text) if w not in STOPWORDS]


def fts_or(words: list[str], column: str) -> str:
    return column + " : (" + " OR ".join('"' + w.replace('"', '""') + '"' for w in dict.fromkeys(words)) + ")"


def run_bm25(con: sqlite3.Connection, table: str, words: list[str], column: str) -> list[list]:
    if not words:
        return []
    rows = con.execute(f"SELECT rowid, bm25({table}) AS s FROM {table} WHERE {table} MATCH ? "
                       f"ORDER BY s, rowid LIMIT {TOP}", (fts_or(words, column),)).fetchall()
    return [[r, -s] for r, s in rows]  # bm25() is lower-is-better; store higher-is-better


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    args = ap.parse_args(argv)
    repo, work = args.repo.resolve(), args.work.resolve()
    if work == repo or repo in work.parents:
        sys.exit("refusing to write evaluation data inside the repository")
    sys.path.insert(0, str(repo))
    from engine.search import open_index, search  # noqa: E402

    queries = [json.loads(x) for x in (work / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    con = open_index(repo / "build/quran-index.sqlite")
    cols = {"ayah": (con, "ayah_fts", "text_loose")}
    qpc_file = work / "qpc.jsonl"
    if qpc_file.exists():
        db = work / "qpc_fts.sqlite"
        db.unlink(missing_ok=True)
        pcon = sqlite3.connect(db)
        pcon.execute("CREATE VIRTUAL TABLE qpc_fts USING fts5(text_loose, tokenize='unicode61 remove_diacritics 0')")
        pids = []
        for i, line in enumerate(qpc_file.read_text(encoding="utf-8").splitlines(), 1):
            p = json.loads(line)
            pids.append(p["pid"])
            pcon.execute("INSERT INTO qpc_fts(rowid, text_loose) VALUES (?, ?)", (i, p["norm"]))
        pcon.commit()
        cols["qpc"] = (pcon, "qpc_fts", "text_loose")
    timing = {}
    for cname, (c, table, column) in cols.items():
        out = work / "runs" / cname
        out.mkdir(parents=True, exist_ok=True)
        for system, fn in (("lex_or", query_words), ("lex_or_sw", content_words)):
            run, lat = {}, []
            for q in queries:
                t = time.perf_counter()
                res = run_bm25(c, table, fn(q["text"]), column)
                lat.append((time.perf_counter() - t) * 1000)
                if cname == "qpc":
                    res = [[pids[r - 1], s] for r, s in res]
                run[q["qid"]] = res
            (out / f"{system}.json").write_text(json.dumps(run), encoding="utf-8")
            lat.sort()
            timing[f"{cname}/{system}"] = {"p50_ms": round(statistics.median(lat), 3),
                                          "p95_ms": round(lat[int(0.95 * (len(lat) - 1))], 3)}
        if cname == "ayah":  # the engine as it is today: AND over all words, canonical order
            run, lat = {}, []
            for q in queries:
                t = time.perf_counter()
                try:
                    res = search(c, q["text"], "word", limit=TOP)["results"]
                except Exception:
                    res = []
                lat.append((time.perf_counter() - t) * 1000)
                ids = [con.execute("SELECT id FROM ayah WHERE surah=? AND ayah=?", (r["surah"], r["ayah"])).fetchone()[0]
                       for r in res]
                run[q["qid"]] = [[i, -k] for k, i in enumerate(ids)]
            (out / "engine_word_and.json").write_text(json.dumps(run), encoding="utf-8")
            lat.sort()
            timing["ayah/engine_word_and"] = {"p50_ms": round(statistics.median(lat), 3),
                                              "p95_ms": round(lat[int(0.95 * (len(lat) - 1))], 3)}
    (work / "runs" / "lexical_timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")
    print(json.dumps(timing, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
