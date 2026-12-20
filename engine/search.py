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
* exact  - the query (surrounding whitespace removed) must be a substring of the verbatim ayah. The only
           tolerance: the order of marks on one letter (shadda+fatha = fatha+shadda) is ignored.

Word, phrase and prefix: a query containing any hamza form is matched hamza-preserving (ماء ≠ ما);
a query without hamza is matched hamza-insensitive (ما also finds ماء). See engine/normalize.py.

Counts are numbers of ayat. Matching is lexical over the derived index; it is not root or meaning search.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import AYAH_COUNT, DEFAULT_INDEX, INDEX_SCHEMA_VERSION, QURAN_XML_SHA256, ROOT  # noqa: E402
from .normalize import NORMALIZATION_VERSION, canonical_marks, has_hamza, query_words  # noqa: E402

MODES = ("word", "phrase", "prefix", "exact")
DERIVED_NOTICE = ("text_original is the verbatim Quran text: Tanzil Quran Text (Uthmani, Version 1.1), Copyright (C) "
                  "2007-2026 Tanzil Project, CC BY 3.0, verbatim copies only, https://tanzil.net. matches, counts "
                  "and the normalised query are derived search data, not Quran text.")


class SearchError(Exception):
    pass


LIMIT_MAX = 1000
VERIFY_LEVELS = ("text", "full", "none")


def _lock(root: Path = ROOT) -> dict:
    return json.loads((root / "engine/index-lock.json").read_text(encoding="utf-8"))


def verify_index(con: sqlite3.Connection, level: str = "text") -> None:
    """Check that an open index matches this engine and the pinned text. Raises SearchError.

    * ``text`` (default): metadata (source sha256, schema and normalisation versions); 6,236 ayat; every
      ``text_sha256`` equals the sha256 of its ``text_original``; the digest of all verbatim ayat equals
      ``ayah_text_sha256`` in engine/index-lock.json. A changed character in any ayah is refused.
    * ``full``: also recomputes ``content_sha256`` (schema, tokens, normalised text) against the lock, so
      tampering with derived data is refused too (slower: about a second).
    * ``none``: metadata only (for tests that inspect broken indexes).
    """
    from .build_index import ayah_text_digest, content_digest  # local import: build_index imports search-free
    if level not in VERIFY_LEVELS:
        raise SearchError(f"unknown verify level {level!r}")
    meta = dict(con.execute("SELECT key, value FROM meta"))
    if meta.get("source_sha256") != QURAN_XML_SHA256:
        raise SearchError("index was built from a different source text; rebuild it")
    if meta.get("schema_version") != str(INDEX_SCHEMA_VERSION) or \
            meta.get("normalization_version") != str(NORMALIZATION_VERSION):
        raise SearchError("index schema or normalisation version differs from this engine; rebuild it")
    if level == "none":
        return
    lock = _lock()
    rows = con.execute("SELECT text_original, text_sha256 FROM ayah ORDER BY id").fetchall()
    if len(rows) != AYAH_COUNT:
        raise SearchError(f"index has {len(rows)} ayat, expected {AYAH_COUNT}")
    for text, digest in rows:
        if hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
            raise SearchError("an ayah's text does not match its recorded sha256; rebuild the index")
    if ayah_text_digest(t for t, _ in rows) != lock["ayah_text_sha256"]:
        raise SearchError("the index's ayah text differs from the pinned text; rebuild the index")
    if level == "full" and content_digest(con) != lock["content_sha256"]:
        raise SearchError("the index's derived data differs from engine/index-lock.json; rebuild the index")


def open_index(path: Path | None = None, verify: str = "text") -> sqlite3.Connection:
    """Open the index read-only and verify it (see verify_index)."""
    path = Path(path or ROOT / DEFAULT_INDEX).resolve()
    if not path.is_file():
        raise SearchError(f"index not found: {path} (run: python3 -m engine.build_index)")
    con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)  # as_uri() percent-encodes '#', '?', ...
    try:
        verify_index(con, verify)
    except (SearchError, sqlite3.DatabaseError) as e:
        con.close()
        raise SearchError(str(e)) from e
    return con


def _fts_query(words: list[str], mode: str, column: str) -> str:
    quoted = ['"' + w.replace('"', '""') + '"' for w in words]
    if mode == "phrase":
        expr = '"' + " ".join(w.replace('"', '""') for w in words) + '"'
    elif mode == "prefix":
        expr = " AND ".join(q + "*" for q in quoted)
    else:
        expr = " AND ".join(quoted)
    return f"{column} : ({expr})"


def _row(con: sqlite3.Connection, ayah_id: int, words: list[str], mode: str, query: str, level: str) -> dict:
    s, a, text, digest = con.execute(
        "SELECT surah, ayah, text_original, text_sha256 FROM ayah WHERE id = ?", (ayah_id,)).fetchone()
    matches = []
    if mode == "exact":
        hay, needle = con.execute("SELECT text_marks FROM ayah_norm WHERE ayah_id = ?",
                                  (ayah_id,)).fetchone()[0], canonical_marks(query)
        i = hay.find(needle)
        while i != -1:
            matches.append({"start": i, "end": i + len(needle), "form_original": text[i:i + len(needle)]})
            i = hay.find(needle, i + 1)
    elif words:
        col = "form_strict" if level == "strict" else "form_loose"
        toks = con.execute(f"SELECT start, end, form_original, {col} FROM token "  # noqa: S608 (fixed names)
                           "WHERE ayah_id = ? AND kind = 'word' ORDER BY idx", (ayah_id,)).fetchall()
        if mode == "phrase":
            n = len(words)
            for i in range(len(toks) - n + 1):
                if [t[3] for t in toks[i:i + n]] == words:
                    matches.extend({"start": st, "end": en, "form_original": raw} for st, en, raw, _ in toks[i:i + n])
        else:
            for st, en, raw, norm in toks:
                if (any(norm.startswith(w) for w in words) if mode == "prefix" else norm in words):
                    matches.append({"start": st, "end": en, "form_original": raw})
    return {"ref": f"{s}:{a}", "surah": s, "ayah": a, "text_original": text, "text_sha256": digest,
            "matches": matches}


def search(con: sqlite3.Connection, query: str, mode: str = "word", limit: int | None = None,
           offset: int = 0) -> dict:
    """Search the index. ``limit`` None means all results (up to LIMIT_MAX per call is advised).

    Word, phrase and prefix modes choose the normalisation level from the query: if it contains any
    hamza form, matching is hamza-preserving (``strict``), otherwise hamza-insensitive (``loose``).
    Exact mode uses the query as given (surrounding whitespace removed), ignoring only the order of marks
    on a letter.
    """
    if mode not in MODES:
        raise SearchError(f"unknown mode {mode!r}; use one of {', '.join(MODES)}")
    if offset < 0 or (limit is not None and not 0 <= limit <= LIMIT_MAX):
        raise SearchError(f"offset must be >= 0 and limit between 0 and {LIMIT_MAX}")
    query = query.strip()
    if not query:
        raise SearchError("empty query")
    level = None
    if mode == "exact":
        words: list[str] = []
        ids = [r[0] for r in con.execute(
            "SELECT ayah_id FROM ayah_norm WHERE instr(text_marks, ?) > 0 ORDER BY ayah_id",
            (canonical_marks(query),))]
    else:
        level = "strict" if has_hamza(query) else "loose"
        words = query_words(query, level)
        if not words:
            raise SearchError("query has no searchable letters after normalisation")
        col = "text_strict" if level == "strict" else "text_loose"
        ids = [r[0] for r in con.execute(
            "SELECT rowid FROM ayah_fts WHERE ayah_fts MATCH ? ORDER BY rowid", (_fts_query(words, mode, col),))]
    page = ids[offset:offset + limit if limit is not None else None]
    return {"query": query, "query_norm": " ".join(words) if words else None, "mode": mode,
            "match_level": {"strict": "hamza-preserving", "loose": "hamza-insensitive", None: "verbatim"}[level],
            "total_ayat": len(ids), "offset": offset,
            "results": [_row(con, i, words, mode, query, level) for i in page], "notice": DERIVED_NOTICE}


def get_ayah(con: sqlite3.Connection, surah: int, ayah: int) -> dict | None:
    row = con.execute("SELECT id FROM ayah WHERE surah = ? AND ayah = ?", (surah, ayah)).fetchone()
    return _row(con, row[0], [], "word", "", "loose") if row else None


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
