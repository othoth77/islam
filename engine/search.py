# SPDX-License-Identifier: MIT
"""Search the derived index. Every result carries the verbatim ayah, never a rewritten one.

    python3 -m engine.search يعقلون                  # word search (normalised, all words must occur)
    python3 -m engine.search "لقوم يعقلون" --mode phrase
    python3 -m engine.search عقل --mode prefix
    python3 -m engine.search "يَعْقِلُونَ" --mode exact   # substring of the verbatim text, diacritics included
    python3 -m engine.search يعقلون --json

Modes:
* word   - every normalised query word must be a whole normalised word of the ayah.
* phrase - the normalised words must be consecutive.
* prefix - each query word matches normalised words starting with it (wider, approximate).
* exact  - the query, unchanged, must be a substring of the verbatim ayah (no normalisation).

Counts are numbers of ayat. Matching is lexical over the derived index; it is not root or meaning search.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import DEFAULT_INDEX, INDEX_SCHEMA_VERSION, QURAN_XML_SHA256, ROOT  # noqa: E402
from .normalize import NORMALIZATION_VERSION, normalize  # noqa: E402

MODES = ("word", "phrase", "prefix", "exact")
DERIVED_NOTICE = ("text_original is the verbatim Quran text (Tanzil Uthmani v1.1, CC BY 3.0, verbatim copies only). "
                  "matches, counts and the normalised query are derived search data, not Quran text.")


class SearchError(Exception):
    pass


def open_index(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path or ROOT / DEFAULT_INDEX)
    if not path.is_file():
        raise SearchError(f"index not found: {path} (run: python3 -m engine.build_index)")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        meta = dict(con.execute("SELECT key, value FROM meta"))
        if meta.get("source_sha256") != QURAN_XML_SHA256:
            raise SearchError("index was built from a different source text; rebuild it")
        if meta.get("schema_version") != str(INDEX_SCHEMA_VERSION) or \
                meta.get("normalization_version") != str(NORMALIZATION_VERSION):
            raise SearchError("index schema or normalisation version differs from this engine; rebuild it")
    except (SearchError, sqlite3.DatabaseError) as e:
        con.close()
        raise SearchError(str(e)) from e
    return con


def _fts_query(words: list[str], mode: str) -> str:
    quoted = ['"' + w.replace('"', '""') + '"' for w in words]
    if mode == "phrase":
        return '"' + " ".join(w.replace('"', '""') for w in words) + '"'
    if mode == "prefix":
        return " ".join(q + "*" for q in quoted)
    return " ".join(quoted)


def _row(con: sqlite3.Connection, ayah_id: int, words: list[str], mode: str, query: str) -> dict:
    s, a, text, digest = con.execute(
        "SELECT surah, ayah, text_original, text_sha256 FROM ayah WHERE id = ?", (ayah_id,)).fetchone()
    matches = []
    if mode == "exact":
        i = text.find(query)
        while i != -1:
            matches.append({"start": i, "end": i + len(query), "form_original": text[i:i + len(query)]})
            i = text.find(query, i + 1)
    else:
        for st, en, raw, norm in con.execute(
                "SELECT start, end, form_original, form_norm FROM token WHERE ayah_id = ? AND kind = 'word' "
                "ORDER BY idx", (ayah_id,)):
            hit = any(norm.startswith(w) for w in words) if mode == "prefix" else norm in words
            if hit:
                matches.append({"start": st, "end": en, "form_original": raw})
    return {"ref": f"{s}:{a}", "surah": s, "ayah": a, "text_original": text, "text_sha256": digest,
            "matches": matches}


def search(con: sqlite3.Connection, query: str, mode: str = "word", limit: int | None = None,
           offset: int = 0) -> dict:
    if mode not in MODES:
        raise SearchError(f"unknown mode {mode!r}; use one of {', '.join(MODES)}")
    query = query.strip()
    if not query:
        raise SearchError("empty query")
    if mode == "exact":
        words: list[str] = []
        ids = [r[0] for r in con.execute(
            "SELECT id FROM ayah WHERE instr(text_original, ?) > 0 ORDER BY id", (query,))]
    else:
        words = normalize(query).split()
        if not words:
            raise SearchError("query has no searchable letters after normalisation")
        ids = [r[0] for r in con.execute(
            "SELECT rowid FROM ayah_fts WHERE ayah_fts MATCH ? ORDER BY rowid", (_fts_query(words, mode),))]
    page = ids[offset:offset + limit if limit is not None else None]
    return {"query": query, "query_norm": " ".join(words) if words else None, "mode": mode,
            "total_ayat": len(ids), "offset": offset, "results": [_row(con, i, words, mode, query) for i in page],
            "notice": DERIVED_NOTICE}


def get_ayah(con: sqlite3.Connection, surah: int, ayah: int) -> dict | None:
    row = con.execute("SELECT id FROM ayah WHERE surah = ? AND ayah = ?", (surah, ayah)).fetchone()
    return _row(con, row[0], [], "word", "") if row else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Search the Quran index (verbatim results).")
    ap.add_argument("query")
    ap.add_argument("--mode", choices=MODES, default="word")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        res = search(open_index(args.index), args.query, args.mode, args.limit)
    except SearchError as e:
        print("ERROR:", e)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"{res['total_ayat']} ayat ({res['mode']}: {res['query_norm'] or res['query']})")
    for r in res["results"]:
        print(f"{r['ref']}\t{r['text_original']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
