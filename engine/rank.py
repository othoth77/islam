# SPDX-License-Identifier: MIT
"""Ranked any-word search: ayat holding at least one query word, ordered by lexical closeness (BM25).

    python3 -m engine.rank "ما قصة أصحاب الكهف؟"
    python3 -m engine.rank "أصحاب الكهف" --limit 5 --json

A separate function, not one of ``search.MODES``: ``engine.search`` is unchanged (all words required,
mushaf order). ``rank_search`` returns the response shape of ``search.search`` with these additions:

* ``mode`` is ``"ranked"``, ``ranked`` is true, ``rank_notice`` says what a score is not;
* ``ignored_words``: normalised question/function words left out (the fixed list of engine.assistant).
  If the query has no other word, they are searched after all and ``only_stopwords`` is true;
* ``unmatchable_words``: words holding a character that no index word has (Latin letters, digits, ...).
  They match nothing and are never sent to FTS5; the remaining words are still searched;
* each result has ``rank`` (1, 2, 3, ... over the whole answer, so a second page goes on counting), ``score``
  and ``matched_words_norm`` (the query words found in that ayah, in query order).

Matching is word mode's, with OR instead of AND: whole normalised words, the hamza level chosen per word
(see engine/search.py). No stemming, no synonyms, no spelling rewriting, no meaning.

Order (deterministic): score, highest first; equal scores in mushaf order. The score is SQLite FTS5's
bm25() with its default parameters (k1 = 1.2, b = 0.75) and the sign turned so that higher is closer, rounded to
SCORE_DIGITS (4) decimals BEFORE sorting. The raw number is never returned or used for the order: SQLite
versions may differ in its last binary digits, and rounding first makes such a difference invisible (unless a
value lies exactly on a rounding boundary). Scores are comparable within one response only.

``validate_rank`` recomputes the whole expected response from the verified text, without FTS5 or the index file,
and compares every value: which ayat, how many, their scores and their order.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import sqlite3
import sys
import weakref
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import search as _search  # noqa: E402
from .normalize import query_words, tokens  # noqa: E402

RANK_VERSION = 1
SCORE_DIGITS = 4
MAX_WORDS = 100  # distinct words sent to FTS5; more is refused, not silently cut
RANK_NOTICE = ("score is lexical closeness: how many of the query's words an ayah contains, how rare those words "
               "are and how short the ayah is. It is not relevance, authority or meaning, and the order does not "
               "say that an ayah answers the query.")
RESPONSE_KEYS = frozenset({"query", "query_norm", "mode", "ranked", "rank_version", "match_level", "word_levels",
                           "ignored_words", "only_stopwords", "unmatchable_words", "total_ayat", "offset", "results",
                           "rank_notice", "notice"})
RESULT_KEYS = frozenset({"ref", "surah", "ayah", "text_original", "text_sha256", "matches", "rank", "score",
                         "matched_words_norm"})


def _split_plan(query: str) -> tuple[list[tuple[str, str]], list[str], list[str], bool]:
    """(plan, ignored words, unmatchable words, only_stopwords); every list without repeats, in query order."""
    from .assistant import STOPWORDS  # imported here, so that engine.assistant may itself use this module
    plan = list(dict.fromkeys(_search._plan(query, "word")))
    if not plan:
        raise _search.SearchError("query has no searchable letters after normalisation")
    usable = [(w, lv) for w, lv in plan if _search.INDEX_WORD.fullmatch(w)]
    unmatchable = [w for w, _ in plan if not _search.INDEX_WORD.fullmatch(w)]
    content = [(w, lv) for w, lv in usable if w not in STOPWORDS[lv]]
    if usable and not content:
        return usable, [], unmatchable, True
    return content, [w for w, lv in usable if w in STOPWORDS[lv]], unmatchable, False


def _fts_or(plan: list[tuple[str, str]]) -> str:
    return " OR ".join(f"{_search.COLUMN[lv]} : ({_search._q(w)})" for w, lv in plan)


def _matched_words(matches: list[dict], plan: list[tuple[str, str]]) -> list[str]:
    forms = {lv: {w for m in matches for w in query_words(m["form_original"], lv)} for lv in _search.COLUMN}
    return [w for w, lv in plan if w in forms[lv]]


def _describe(query: str) -> tuple[list[tuple[str, str]], dict]:
    """The query's plan and every response field that follows from the query alone."""
    plan, ignored, unmatchable, only_stop = _split_plan(query)
    levels = {lv for _, lv in plan}
    level = _search.LEVEL_NAME[levels.pop()] if len(levels) == 1 else "mixed" if levels else None
    return plan, {"query": query, "query_norm": " ".join(w for w, _ in plan) or None, "mode": "ranked",
                  "ranked": True, "rank_version": RANK_VERSION, "match_level": level,
                  "word_levels": [{"word": w, "level": _search.LEVEL_NAME[lv]} for w, lv in plan],
                  "ignored_words": ignored, "only_stopwords": only_stop, "unmatchable_words": unmatchable,
                  "rank_notice": RANK_NOTICE, "notice": _search.DERIVED_NOTICE}


def _request(query: str, limit: int | None, offset: int) -> tuple[list[tuple[str, str]], dict]:
    """Check a request and describe it. Raises SearchError for everything ranked search refuses."""
    if offset < 0 or (limit is not None and not 0 <= limit <= _search.LIMIT_MAX):
        raise _search.SearchError(f"offset must be >= 0 and limit between 0 and {_search.LIMIT_MAX}")
    query = query.strip()
    if not query:
        raise _search.SearchError("empty query")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as e:
        raise _search.SearchError("query is not valid Unicode text") from e
    plan, fields = _describe(query)
    if len(plan) > MAX_WORDS:
        raise _search.SearchError(f"more than {MAX_WORDS} different words in a ranked query")
    return plan, fields


def rank_search(con: sqlite3.Connection, query: str, limit: int | None = 20, offset: int = 0) -> dict:
    """Ayat with at least one query word, closest first (see module docstring). ``limit`` None = all."""
    plan, fields = _request(query, limit, offset)
    hits: list[tuple[float, int]] = []
    if plan:
        rows = con.execute("SELECT rowid, bm25(ayah_fts) FROM ayah_fts WHERE ayah_fts MATCH ?", (_fts_or(plan),))
        hits = sorted((round(s, SCORE_DIGITS), i) for i, s in rows)  # bm25() is lower-is-closer
    page = hits[offset:offset + limit if limit is not None else None]
    results = []
    for n, (s, i) in enumerate(page, offset + 1):
        row = _search._row(con, i, plan, "word", "")
        results.append({**row, "rank": n, "score": 0.0 - s,
                        "matched_words_norm": _matched_words(row["matches"], plan)})
    return {**fields, "total_ayat": len(hits), "offset": offset, "results": results}


class _Postings:
    """Word counts of every ayah of a VerifiedText: what BM25 needs, computed without the index file."""

    def __init__(self, ayat: dict[tuple[int, int], tuple[str, str]]):
        self.where: dict[str, dict[str, dict[tuple[int, int], int]]] = {lv: {} for lv in _search.COLUMN}
        self.length: dict[tuple[int, int], int] = {}
        for key, (text, _) in ayat.items():
            n = 0
            for t in tokens(text):
                for lv, form in (("strict", t[3]), ("loose", t[4])):
                    if form:
                        n += 1  # FTS5 counts the words of both indexed columns
                        found = self.where[lv].setdefault(form, {})
                        found[key] = found.get(key, 0) + 1
            self.length[key] = n
        self.average = sum(self.length.values()) / len(self.length) if self.length else 0.0

    def order(self, plan: list[tuple[str, str]]) -> list[tuple[float, tuple[int, int]]]:
        """(minus score, (surah, ayah)) of every ayah with a query word, sorted as rank_search sorts."""
        k1, b, sums = 1.2, 0.75, {}
        for w, lv in plan:
            found = self.where[lv].get(w, {})
            idf = math.log((len(self.length) - len(found) + 0.5) / (len(found) + 0.5))
            idf = idf if idf > 0 else 1e-6  # as FTS5 does for a word in more than half of the rows
            for key, f in found.items():
                part = f * (k1 + 1) / (f + k1 * (1 - b + b * self.length[key] / self.average))
                sums[key] = sums.get(key, 0.0) + idf * part
        return sorted((round(-v, SCORE_DIGITS), key) for key, v in sums.items())


_POSTINGS: "weakref.WeakKeyDictionary[object, _Postings]" = weakref.WeakKeyDictionary()


def prepare_validation(src) -> _Postings:
    """Word counts for ``src`` (an engine.assistant.VerifiedText), built on first use and kept while it lives.

    Takes about a second; a server can call it at start-up so that no request waits for it.
    """
    if src not in _POSTINGS:
        _POSTINGS[src] = _Postings(src.ayat)
    return _POSTINGS[src]


def _same(a: object, b: object) -> bool:
    """Equal in type as well as in value, all the way down (1 is not True, 1.0 is not 1, -0.0 is not 0.0)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return repr(a) == repr(b) if isinstance(a, float) else a == b


def _expected_row(src, plan: list[tuple[str, str]], n: int, minus_score: float, key: tuple[int, int]) -> dict:
    text, digest = src.ayat[key]
    matches = [{"start": t[0], "end": t[1], "form_original": t[2]} for t in tokens(text)
               if any(w == (t[3] if lv == "strict" else t[4]) for w, lv in plan)]
    return {"ref": f"{key[0]}:{key[1]}", "surah": key[0], "ayah": key[1], "text_original": text,
            "text_sha256": digest, "matches": matches, "rank": n, "score": 0.0 - minus_score,
            "matched_words_norm": _matched_words(matches, plan)}


def validate_rank(src, payload: object, query: str, limit: int | None = 20, offset: int = 0) -> list[str]:
    """Problems of a ``rank_search(con, query, limit, offset)`` response; an empty list means valid.

    ``src`` is an engine.assistant.VerifiedText, or a connection to the index (slow: read anew on each call).
    The expected response is computed from the verified text and the query alone, and every value must be equal
    in type and value: labels, query fields, ``total_ayat``, and for each place the ayah, its verbatim text and
    hash, spans, words, rank and score. So a wrong total, a missing, extra, repeated or misplaced ayah is
    refused, and so is a request that rank_search itself refuses. What it shares with rank_search, and cannot
    check independently: the normalisation, the stop words and the choice of level.

    The scores are the BM25 formula computed in Python. If they and SQLite's fell on different sides of a
    rounding boundary, a correct response would be refused (never a wrong one accepted).
    Call it on the response as returned, before adding fields of your own.
    """
    from .assistant import _source
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        return ["rank: keys differ from the ranked-search schema"]
    try:
        plan, fields = _request(query, limit, offset)
    except _search.SearchError as e:
        return [f"rank: ranked search refuses this request: {e}"]
    src = _source(src)
    order = prepare_validation(src).order(plan)
    want = {**fields, "total_ayat": len(order), "offset": offset}
    errors = [f"rank: {k} is not the expected value" for k, v in want.items() if not _same(payload[k], v)]
    results = payload["results"]
    page = order[offset:offset + limit if limit is not None else None]
    if not isinstance(results, list) or len(results) != len(page):
        return errors + ["rank: results is not a list of the expected length"]
    for i, (r, (s, key)) in enumerate(zip(results, page)):
        if not isinstance(r, dict) or set(r) != RESULT_KEYS:
            errors.append(f"rank.results[{i}]: keys differ from the ranked-search schema")
            continue
        row = _expected_row(src, plan, offset + i + 1, s, key)
        errors += [f"rank.results[{i}]: {k} is not the expected value" for k in sorted(row) if not _same(r[k], row[k])]
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Ranked any-word search (lexical closeness, verbatim results).")
    ap.add_argument("query")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        with contextlib.closing(_search.open_index(args.index)) as con:
            res = rank_search(con, args.query, args.limit, args.offset)
    except _search.SearchError as e:
        print("ERROR:", e)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"{res['total_ayat']} ayat with at least one of: {res['query_norm'] or '(no searchable word)'}")
    for r in res["results"]:
        print(f"{r['rank']}\t{r['ref']}\t{r['score']:.{SCORE_DIGITS}f}\t{r['text_original']}")
    print(f"# {res['rank_notice']}")
    print(f"# {res['notice']}")  # source and licence travel with the text, also through a redirect
    return 0


if __name__ == "__main__":
    sys.exit(main())
