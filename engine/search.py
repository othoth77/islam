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
* exact  - the query (surrounding whitespace removed) must occur in the verbatim ayah covering whole letters
           with all their marks. Tolerated: composed vs decomposed characters (NFC/NFD) and the order
           of marks on one letter (shadda+fatha = fatha+shadda). A query that itself starts with a mark is
           the one exception: its first match position may lie inside a letter's marks.

Word and prefix: each query word containing a hamza is matched hamza-preserving (ماء ≠ ما); a word
without hamza is matched hamza-insensitive (ما also finds ماء). Phrase: one level for the whole phrase.
See engine/normalize.py.

Counts are numbers of ayat. Matching is lexical over the derived index; it is not root or meaning search.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import AYAH_COUNT, DEFAULT_INDEX, INDEX_SCHEMA_VERSION, QURAN_XML_SHA256, ROOT  # noqa: E402
from .normalize import (NORMALIZATION_VERSION, QUERY_SPLIT, exact_form, has_hamza, level_of,  # noqa: E402
                        normalize, query_words)  # noqa: E402

MODES = ("word", "phrase", "prefix", "exact")
DERIVED_NOTICE = ("text_original is the verbatim Quran text: Tanzil Quran Text (Uthmani, Version 1.1), Copyright (C) "
                  "2007-2026 Tanzil Project, CC BY 3.0, verbatim copies only, https://tanzil.net. matches, counts "
                  "and the normalised query are derived search data, not Quran text.")


class SearchError(Exception):
    pass


LIMIT_MAX = 1000
# Every normalised word of the index consists of these letters only (tested). A query word with any other
# character cannot match, and must not reach FTS5: its tokenizer silently drops characters it does not
# know (e.g. U+19B0), so «ما» + U+19B0 would match every ayah containing «ما».
INDEX_WORD = re.compile("[\u0621-\u064A]+")
VERIFY_LEVELS = ("text", "full", "none")


def _lock(root: Path = ROOT) -> dict:
    try:
        return json.loads((root / "engine/index-lock.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SearchError(f"cannot read engine/index-lock.json: {e}") from e


def _objects(con: sqlite3.Connection) -> set[tuple]:
    return set(con.execute("SELECT type, name, tbl_name, sql FROM sqlite_master"))


def _expected_objects() -> set[tuple]:
    from .build_index import SCHEMA
    mem = sqlite3.connect(":memory:")
    try:
        mem.executescript(SCHEMA)
        return _objects(mem)
    finally:
        mem.close()


def verify_index(con: sqlite3.Connection, level: str = "text") -> None:
    """Check that an open index matches this engine and the pinned text. Raises SearchError.

    * ``text`` (default): the tables and indexes are exactly those of the engine's schema (a view in place
      of a table could change its rows after the check); metadata (source sha256, schema and normalisation versions); 6,236 ayat; every
      ``text_sha256`` equals the sha256 of its ``text_original``; the digest of all verbatim ayat equals
      ``ayah_text_sha256`` in engine/index-lock.json. A changed character in any ayah is refused.
    * ``full``: also recomputes ``content_sha256`` (schema, tokens, normalised text) against the lock and
      runs SQLite's integrity check and the FTS5 integrity check (on an in-memory copy, since the file is open read-only), so
      tampering with derived data or the full-text index is refused too (slower: about a second).
    * ``none``: metadata only (for tests that inspect broken indexes).
    """
    from .build_index import ayah_text_digest, content_digest  # local import: build_index imports search-free
    if level not in VERIFY_LEVELS:
        raise SearchError(f"unknown verify level {level!r}")
    if level != "none" and _objects(con) != _expected_objects():
        raise SearchError("the index's tables differ from the engine's schema; rebuild the index")
    meta = dict(con.execute("SELECT key, value FROM meta"))
    if meta.get("source_sha256") != QURAN_XML_SHA256:
        raise SearchError("index was built from a different source text; rebuild it")
    if meta.get("schema_version") != str(INDEX_SCHEMA_VERSION) or \
            meta.get("normalization_version") != str(NORMALIZATION_VERSION):
        raise SearchError("index schema or normalisation version differs from this engine; rebuild it")
    if level == "none":
        return
    lock = _lock()
    rows = con.execute("SELECT surah, ayah, text_original, text_sha256 FROM ayah ORDER BY id").fetchall()
    if len(rows) != AYAH_COUNT:
        raise SearchError(f"index has {len(rows)} ayat, expected {AYAH_COUNT}")
    for _, _, text, digest in rows:
        if not isinstance(text, str) or hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
            raise SearchError("an ayah's text does not match its recorded sha256; rebuild the index")
    if ayah_text_digest((s, a, t) for s, a, t, _ in rows) != lock.get("ayah_text_sha256"):
        raise SearchError("the index's ayat (references or text) differ from the pinned text; rebuild the index")
    if level == "full":
        if content_digest(con) != lock.get("content_sha256"):
            raise SearchError("the index's derived data differs from engine/index-lock.json; rebuild the index")
        mem = sqlite3.connect(":memory:")
        try:
            con.backup(mem)
            if mem.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:  # e.g. an index b-tree of other rows
                raise SearchError("the index file is internally inconsistent; rebuild the index")
            mem.execute("INSERT INTO ayah_fts(ayah_fts, rank) VALUES ('integrity-check', 1)")
        except sqlite3.DatabaseError as e:
            raise SearchError(f"the full-text index does not match the indexed text: {e}") from e
        finally:
            mem.close()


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


COLUMN = {"strict": "text_strict", "loose": "text_loose"}
TOKEN_COLUMN = {"strict": "form_strict", "loose": "form_loose"}
LEVEL_NAME = {"strict": "hamza-preserving", "loose": "hamza-insensitive"}


def _unknown_mode(mode: str) -> SearchError:
    """For every branch on the mode: a mode nobody implemented must fail, not run as word search."""
    return SearchError(f"mode {mode!r} is not implemented here")


def _q(w: str) -> str:
    return '"' + w.replace('"', '""') + '"'


def check_page(limit: int | None, offset: int) -> None:
    """Raise SearchError for a limit or offset outside the range every mode accepts."""
    if type(offset) is not int or offset < 0 or \
            (limit is not None and (type(limit) is not int or not 0 <= limit <= LIMIT_MAX)):
        raise SearchError(f"offset must be an integer >= 0 and limit one between 0 and {LIMIT_MAX}")


def query_parts(query: str) -> list[str]:
    """The typed words of a query, in NFD with their marks.

    Whitespace separates words, and so does every character that separates them after normalisation: "a-b" is
    "a b" (see normalize.QUERY_SPLIT). Vowel and hamza signs do not separate, although they are not word characters.
    """
    text = unicodedata.normalize("NFD", query)
    separators = {ord(c): " " for c in set(text) if QUERY_SPLIT.fullmatch(normalize(c, "loose"))}
    return text.translate(separators).split()


def _plan(query: str, mode: str) -> list[tuple[str, str]]:
    """Query words with their level. Word/prefix: per word. Phrase: one level for the whole phrase
    (strict if any word has a hamza), because an FTS5 phrase is matched in one column."""
    if mode == "phrase":
        level = "strict" if has_hamza(query) else "loose"
        return [(w, level) for w in query_words(query, level)]
    if mode not in ("word", "prefix"):
        raise _unknown_mode(mode)
    plan = []
    for part in query_parts(query):  # so that a hamza in one word does not set the level of its neighbour
        lv = level_of(part)
        plan.extend((w, lv) for w in query_words(part, lv))
    return plan


def _fts_query(plan: list[tuple[str, str]], mode: str) -> str:
    if mode == "phrase":
        return f"{COLUMN[plan[0][1]]} : (" + _q(" ".join(w for w, _ in plan)) + ")"
    if mode not in ("word", "prefix"):
        raise _unknown_mode(mode)
    star = "*" if mode == "prefix" else ""
    return " AND ".join(f"{COLUMN[lv]} : ({_q(w)}{star})" for w, lv in dict.fromkeys(plan))  # each word once


def _exact_matches(text: str, needle: str) -> list[dict]:
    """Occurrences of ``needle`` (an exact form) in ``text`` that cover whole letters with all their marks."""
    hay, omap = exact_form(text)
    out, i = [], hay.find(needle)
    mark_start = bool(needle) and unicodedata.combining(needle[0])
    while i != -1:
        j = i + len(needle)
        starts_ok = mark_start or not unicodedata.combining(hay[i])
        ends_ok = j == len(hay) or not unicodedata.combining(hay[j])
        if starts_ok and ends_ok:
            st, en = min(omap[i:j]), max(omap[i:j]) + 1
            out.append({"start": st, "end": en, "form_original": text[st:en]})
        i = hay.find(needle, i + 1)
    return out


def _row(con: sqlite3.Connection, ayah_id: int, plan: list[tuple[str, str]], mode: str, needle: str) -> dict:
    if mode not in ("word", "phrase", "prefix", "exact"):
        raise _unknown_mode(mode)
    s, a, text, digest = con.execute(
        "SELECT surah, ayah, text_original, text_sha256 FROM ayah WHERE id = ?", (ayah_id,)).fetchone()
    matches = []
    if mode == "exact":
        matches = _exact_matches(text, needle)
    elif plan:
        toks = con.execute("SELECT start, end, form_original, form_strict, form_loose FROM token "
                           "WHERE ayah_id = ? AND kind = 'word' ORDER BY idx", (ayah_id,)).fetchall()
        forms = [{"strict": t[3], "loose": t[4]} for t in toks]
        if mode == "phrase":
            n, lv = len(plan), plan[0][1]
            words = [w for w, _ in plan]
            for i in range(len(toks) - n + 1):
                if [f[lv] for f in forms[i:i + n]] == words:
                    matches.extend({"start": t[0], "end": t[1], "form_original": t[2]} for t in toks[i:i + n])
        else:
            for t, f in zip(toks, forms):
                if any(f[lv].startswith(w) if mode == "prefix" else f[lv] == w for w, lv in plan):
                    matches.append({"start": t[0], "end": t[1], "form_original": t[2]})
    return {"ref": f"{s}:{a}", "surah": s, "ayah": a, "text_original": text, "text_sha256": digest,
            "matches": matches}


def search(con: sqlite3.Connection, query: str, mode: str = "word", limit: int | None = None,
           offset: int = 0) -> dict:
    """Search the index. ``limit`` None means all results.

    Word and prefix modes choose the normalisation level per query word: a word containing a hamza is
    matched hamza-preserving (``strict``), a word without hamza hamza-insensitive (``loose``). Phrase mode
    uses one level for the phrase (strict if any word has a hamza). Exact mode compares the query with the
    verbatim text after NFD and canonical ordering of marks, and only at whole letters (a match never ends
    between a letter and one of its marks).
    """
    if mode not in MODES:
        raise SearchError(f"unknown mode {mode!r}; use one of {', '.join(MODES)}")
    check_page(limit, offset)
    query = query.strip()
    if not query:
        raise SearchError("empty query")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as e:  # lone surrogate, e.g. an undecodable byte in a command-line argument
        raise SearchError("query is not valid Unicode text") from e
    plan: list[tuple[str, str]] = []
    needle = ""
    if mode == "exact":
        needle = exact_form(query)[0]
        cand = [r[0] for r in con.execute(
            "SELECT ayah_id FROM ayah_norm WHERE instr(text_marks, ?) > 0 ORDER BY ayah_id", (needle,))]
        texts = dict(con.execute(f"SELECT id, text_original FROM ayah WHERE id IN ({','.join('?' * len(cand))})",
                                 cand)) if cand else {}
        ids = [i for i in cand if _exact_matches(texts[i], needle)]
        level_desc = "verbatim"
    else:
        plan = _plan(query, mode)
        if not plan:
            raise SearchError("query has no searchable letters after normalisation")
        ids = [r[0] for r in con.execute(
            "SELECT rowid FROM ayah_fts WHERE ayah_fts MATCH ? ORDER BY rowid", (_fts_query(plan, mode),))] \
            if all(INDEX_WORD.fullmatch(w) for w, _ in plan) else []
        levels = {lv for _, lv in plan}
        level_desc = LEVEL_NAME[levels.pop()] if len(levels) == 1 else "mixed"
    page = ids[offset:offset + limit if limit is not None else None]
    return {"query": query, "query_norm": " ".join(w for w, _ in plan) if plan else None, "mode": mode,
            "match_level": level_desc,
            "word_levels": [{"word": w, "level": LEVEL_NAME[lv]} for w, lv in plan],
            "total_ayat": len(ids), "offset": offset,
            "results": [_row(con, i, plan, mode, needle) for i in page], "notice": DERIVED_NOTICE}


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
    print(f"# {res['notice']}")  # source and licence travel with the text, also through a redirect
    return 0


if __name__ == "__main__":
    sys.exit(main())
