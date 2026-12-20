# SPDX-License-Identifier: MIT
"""Cite-only assistant: a question in, a list of verbatim ayat out. Nothing else.

    python3 -m engine.assistant "البقرة 255"
    python3 -m engine.assistant "2:255"
    python3 -m engine.assistant "ما معنى يعقلون"

What it does
* Reads explicit references in the question ("2:255", "٢:٢٥٥", "البقرة 255", "سورة البقرة آية 255").
* Extracts the Arabic words of the question, drops a short, fixed list of question and function words
  (reported back in derived.ignored_words) and runs the existing lexical search (engine.search, word mode).
  Words are passed as typed, so engine.search applies its own per-word rule (normalize.level_of): a word
  with hamza is matched hamza-preserving (ماء is not ما), otherwise hamza-insensitive. Stopwords use the
  same rule. derived.word_levels passes the engine's per-word levels through.
  If no ayah contains all the words, each word is searched on its own and the results are merged.
* Returns the ayat in two separate parts:
    quran   - verbatim items only: ref, surah, ayah, surah_name_ar, text_original, text_sha256
    derived - how each ayah was retrieved, matched spans, normalised words, counts

What it never does
* It writes no sentence of its own about any ayah: no interpretation, no tafsir, no paraphrase, no summary,
  no attribution of meaning to the Quran. It uses no language model and no network.
* validate_citations() checks every ayah text in a response against the index (byte-equal text, equal
  sha256, spans inside the verbatim text); the API refuses to send a response that fails the check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from .normalize import level_of, normalize  # noqa: E402
from .search import DERIVED_NOTICE, SearchError, open_index, search  # noqa: E402

TANZIL_ATTRIBUTION = ("Quran text: Tanzil Quran Text (Uthmani, Version 1.1), Copyright (C) 2007-2026 Tanzil Project, "
                      "licensed under Creative Commons Attribution 3.0, verbatim copies only, https://tanzil.net")
POLICY = ("Cite-only: the quran items are verbatim ayat retrieved lexically from the canonical text. This tool "
          "gives no interpretation, tafsir, translation or paraphrase, and a match does not mean that an ayah "
          "answers the question. Refer to qualified scholars for meaning.")

MAX_QUESTION = 200
DEFAULT_LIMIT = 10
MAX_LIMIT = 50
MAX_WORDS = 8
MAX_REFS = 10

# Question and function words dropped before lexical search (normalised forms). Fixed and reported back.
_STOP_LIST = (
    "ما", "ماذا", "من", "عن", "في", "على", "إلى", "هل", "كيف", "لماذا", "أين", "متى", "كم", "أي", "الذي",
    "التي", "هو", "هي", "و", "أو", "ثم", "معنى", "تفسير", "شرح", "يقول", "قال", "قول", "القرآن", "القران",
    "سورة", "آية", "اية", "آيات", "ايات", "الآية", "رقم", "عند", "حول", "ذكر", "أريد", "اريد", "ابحث",
)
STOPWORDS = {lv: frozenset(normalize(w, lv) for w in _STOP_LIST) for lv in ("strict", "loose")}


def _is_stopword(token: str) -> bool:
    """Compared at the word's own level, as engine.search matches it: ماء (hamza) is not the stopword ما."""
    lv = level_of(token)
    return normalize(token, lv) in STOPWORDS[lv]
_AYAH_WORDS = frozenset(normalize(w) for w in ("آية", "اية", "ايه", "الآية", "رقم"))
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_NUM_REF = re.compile(r"(?<!\d)(\d{1,3})\s*[:：]\s*(\d{1,3})(?!\d)")
# Arabic letters and their marks, without Arabic punctuation (، ؛ ؟ ۔) and digits.
_TOKEN = re.compile(r"\d+|[ؐ-ؚؠ-ٰٟ-ۓە-ۭۺ-ۿ]+|[A-Za-z]+")

QURAN_ITEM_KEYS = frozenset({"ref", "surah", "ayah", "surah_name_ar", "text_original", "text_sha256"})
RESPONSE_KEYS = frozenset({"question", "quran", "derived", "notice", "attribution", "policy"})
DERIVED_KEYS = frozenset({"references_requested", "references_not_found", "query_words_norm", "word_levels",
                          "ignored_words",
                          "retrieval_method", "total_ayat_lexical", "returned", "truncated", "citations"})
CITATION_KEYS = frozenset({"ref", "retrieved_by", "matched_words_norm", "matches"})
MATCH_KEYS = frozenset({"start", "end", "form_original"})
WORD_LEVEL_KEYS = frozenset({"word", "level"})
WORD_LEVELS = frozenset({"hamza-preserving", "hamza-insensitive"})


class CitationError(Exception):
    pass


def _surahs(con: sqlite3.Connection) -> dict[int, tuple[str, int]]:
    return {n: (name, count) for n, name, count in con.execute("SELECT number, name_ar, ayah_count FROM surah")}


def parse_question(question: str, surahs: dict[int, tuple[str, int]]) -> dict:
    """Split a question into explicit references and searchable words. Pure; no index access."""
    text = question.translate(_DIGITS)
    refs: list[tuple[int, int]] = []
    for m in _NUM_REF.finditer(text):
        refs.append((int(m.group(1)), int(m.group(2))))
    text = _NUM_REF.sub(" ", text)
    raw = _TOKEN.findall(text)
    norm = [normalize(t) if not t.isdigit() else t for t in raw]
    names: dict[str, int] = {}
    for n, (name, _) in surahs.items():
        names[normalize(name)] = n
    used = [False] * len(norm)
    i = 0
    while i < len(norm):
        hit = None
        for length in (2, 1):
            key = " ".join(norm[i:i + length])
            if len(norm[i:i + length]) == length and key in names:
                j = i + length
                while j < len(norm) and norm[j] in _AYAH_WORDS:
                    j += 1
                if j < len(norm) and norm[j].isdigit():
                    hit = (names[key], int(norm[j]), j)
                    break
        if hit:
            refs.append((hit[0], hit[1]))
            for k in range(i, hit[2] + 1):
                used[k] = True
            i = hit[2] + 1
        else:
            i += 1
    words, seen, ignored = [], set(), []
    for t, n, u in zip(raw, norm, used):
        if u or t.isdigit():
            continue
        key = normalize(t, level_of(t))
        if not n or _is_stopword(t) or len(key) < 2 or t.isascii():
            ignored.append(t)
        elif key not in seen:  # keep the word as typed: engine.search chooses the hamza level from it
            seen.add(key)
            words.append(t)
    dedup_refs = list(dict.fromkeys(refs))
    return {"refs": dedup_refs[:MAX_REFS], "words": words[:MAX_WORDS], "ignored": ignored + words[MAX_WORDS:]}


def _quran_item(con: sqlite3.Connection, surah: int, ayah: int, names: dict[int, tuple[str, int]]) -> dict | None:
    row = con.execute("SELECT text_original, text_sha256 FROM ayah WHERE surah = ? AND ayah = ?",
                      (surah, ayah)).fetchone()
    if not row:
        return None
    return {"ref": f"{surah}:{ayah}", "surah": surah, "ayah": ayah, "surah_name_ar": names[surah][0],
            "text_original": row[0], "text_sha256": row[1]}


def answer(con: sqlite3.Connection, question: str, limit: int = DEFAULT_LIMIT) -> dict:
    """Return verbatim ayat for a question (see module docstring). Raises SearchError for unusable input."""
    question = question.strip()
    if not question:
        raise SearchError("empty question")
    if len(question) > MAX_QUESTION:
        raise SearchError(f"question longer than {MAX_QUESTION} characters")
    if not 1 <= limit <= MAX_LIMIT:
        raise SearchError(f"limit must be between 1 and {MAX_LIMIT}")
    names = _surahs(con)
    parsed = parse_question(question, names)
    items: dict[str, dict] = {}
    cites: dict[str, dict] = {}
    not_found = []
    for s, a in parsed["refs"]:
        q = _quran_item(con, s, a, names)
        if q is None:
            not_found.append(f"{s}:{a}")
            continue
        items[q["ref"]] = q
        cites[q["ref"]] = {"ref": q["ref"], "retrieved_by": ["explicit_reference"], "matched_words_norm": [],
                           "matches": []}
    method, total, more = None, None, False
    words, norm_words, levels = parsed["words"], [], []  # levels: engine.search word_levels
    if words:
        res = search(con, " ".join(words), "word", limit=limit)
        norm_words, levels = res["query_norm"].split(), list(res["word_levels"])
        method, total, groups = "lexical_all_words", res["total_ayat"], [(norm_words, res["results"])]
        if total == 0 and len(words) > 1:
            method, groups, levels = "lexical_any_word", [], []
            for w in words:
                one = search(con, w, "word", limit=limit)
                more = more or one["total_ayat"] > limit
                groups.append((one["query_norm"].split(), one["results"]))
                levels += [x for x in one["word_levels"] if x not in levels]
        merged: dict[tuple[int, int], tuple[dict, list[str]]] = {}
        for ws, results in groups:
            for r in results:
                key = (r["surah"], r["ayah"])
                if key in merged:
                    old, old_ws = merged[key]
                    spans = {(m["start"], m["end"]): m for m in old["matches"] + r["matches"]}
                    old["matches"] = [spans[k] for k in sorted(spans)]
                    merged[key] = (old, old_ws + [w for w in ws if w not in old_ws])
                else:
                    merged[key] = (dict(r), list(ws))
        more = more or len(merged) > limit
        for key in sorted(merged)[:limit]:
            r, ws = merged[key]
            ref = r["ref"]
            if ref in cites:
                cites[ref]["retrieved_by"].append(method)
                cites[ref]["matched_words_norm"] = ws
                cites[ref]["matches"] = r["matches"]
                continue
            items[ref] = _quran_item(con, r["surah"], r["ayah"], names)
            cites[ref] = {"ref": ref, "retrieved_by": [method], "matched_words_norm": ws, "matches": r["matches"]}
    refs = list(items)
    truncated = more or len(refs) > limit or (total is not None and total > limit)
    refs = refs[:limit]
    return {
        "question": question,
        "quran": [items[r] for r in refs],
        "derived": {
            "references_requested": [f"{s}:{a}" for s, a in parsed["refs"]],
            "references_not_found": not_found,
            "query_words_norm": norm_words,
            "word_levels": levels,
            "ignored_words": parsed["ignored"],
            "retrieval_method": method,
            "total_ayat_lexical": total,
            "returned": len(refs),
            "truncated": truncated,
            "citations": [cites[r] for r in refs],
        },
        "notice": DERIVED_NOTICE,
        "attribution": TANZIL_ATTRIBUTION,
        "policy": POLICY,
    }


# --- citation validation ---------------------------------------------------------------------------
_REF = re.compile(r"(\d{1,3}):(\d{1,3})")


class VerifiedText:
    """In-memory copy of every verbatim ayah and bismillah, taken from an index opened with verification.

    The API builds it once at start-up from ``open_index(verify="full")`` and validates every response
    against it, so a change to the index file after start-up cannot get altered ayah text past the check.
    """

    def __init__(self, con: sqlite3.Connection):
        self.ayat: dict[tuple[int, int], tuple[str, str]] = {}
        for s, a, text, digest in con.execute("SELECT surah, ayah, text_original, text_sha256 FROM ayah"):
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
                raise CitationError(f"{s}:{a}: index text does not match its sha256")
            self.ayat[(s, a)] = (text, digest)
        self.bismillah = dict(con.execute("SELECT number, bismillah_original FROM surah"))

    def ayah(self, s: int, a: int) -> tuple[str, str] | None:
        return self.ayat.get((s, a))


class _ConText:
    """Same interface as VerifiedText, reading a connection directly (CLI and tests)."""

    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.bismillah = dict(con.execute("SELECT number, bismillah_original FROM surah"))

    def ayah(self, s: int, a: int) -> tuple[str, str] | None:
        return self.con.execute("SELECT text_original, text_sha256 FROM ayah WHERE surah = ? AND ayah = ?",
                                (s, a)).fetchone()


def _source(src) -> VerifiedText | _ConText:
    return src if isinstance(src, (VerifiedText, _ConText)) else _ConText(src)


def _index_text(src, ref: object) -> tuple[str, str] | None:
    m = _REF.fullmatch(ref) if isinstance(ref, str) else None
    return src.ayah(int(m.group(1)), int(m.group(2))) if m else None


def validate_citations(con, payload: object, _path: str = "$") -> list[str]:
    """Return a list of problems (empty when valid). Walks the whole payload.

    ``con`` is a VerifiedText (preferred) or an sqlite3 connection to the index.

    * Any object with ``text_original`` must have a ``ref`` that exists in the index; its text must be
      byte-identical (UTF-8) to the index text, ``text_sha256`` must equal sha256(text) and the index value,
      and ``surah``/``ayah`` (when present) must agree with ``ref``.
    * Any object with ``matches`` must have a valid ``ref``; each match must lie inside that ayah's verbatim
      text and ``form_original`` must equal ``text_original[start:end]``.
    * Any object with ``bismillah_original`` must carry the surah ``number`` and equal the index value.
    """
    errors: list[str] = []
    con = _source(con)
    if isinstance(payload, list):
        for i, v in enumerate(payload):
            errors += validate_citations(con, v, f"{_path}[{i}]")
        return errors
    if not isinstance(payload, dict):
        return errors
    if "text_original" in payload or "matches" in payload:
        ref = payload.get("ref")
        row = _index_text(con, ref)
        if row is None:
            errors.append(f"{_path}: ref {ref!r} is not an ayah of the index")
        else:
            text, digest = row
            if "text_original" in payload:
                t = payload["text_original"]
                if not isinstance(t, str) or t.encode("utf-8") != text.encode("utf-8"):
                    errors.append(f"{_path}: text_original differs from the index text of {ref}")
                given = payload.get("text_sha256")
                if not isinstance(t, str) or given != digest or \
                        hashlib.sha256(t.encode("utf-8")).hexdigest() != given:
                    errors.append(f"{_path}: text_sha256 does not match the text of {ref}")
                s, a = (int(x) for x in ref.split(":"))
                if payload.get("surah", s) != s or payload.get("ayah", a) != a:
                    errors.append(f"{_path}: surah/ayah fields disagree with ref {ref}")
            matches = payload.get("matches", [])
            if not isinstance(matches, list):
                errors.append(f"{_path}: matches is not a list")
                matches = []
            for j, m in enumerate(matches):
                ok = isinstance(m, dict) and isinstance(m.get("start"), int) and isinstance(m.get("end"), int) \
                    and 0 <= m["start"] < m["end"] <= len(text) and m.get("form_original") == text[m["start"]:m["end"]]
                if not ok:
                    errors.append(f"{_path}.matches[{j}]: span is not a verbatim slice of {ref}")
    if "bismillah_original" in payload:
        n = payload.get("number")
        if not isinstance(n, int) or n not in con.bismillah or con.bismillah[n] != payload["bismillah_original"]:
            errors.append(f"{_path}: bismillah_original differs from the index for surah {n!r}")
    for k, v in payload.items():
        if isinstance(v, (dict, list)):
            errors += validate_citations(con, v, f"{_path}.{k}")
    return errors


def validate_answer(con, payload: dict) -> list[str]:
    """validate_citations plus a closed schema for assistant answers: no field can carry free text."""
    errors = validate_citations(_source(con), payload)
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        return errors + ["answer: top-level keys differ from the cite-only schema"]
    if payload["notice"] != DERIVED_NOTICE or payload["attribution"] != TANZIL_ATTRIBUTION or \
            payload["policy"] != POLICY:
        errors.append("answer: notice, attribution or policy text was altered")
    quran, derived = payload["quran"], payload["derived"]
    if not isinstance(quran, list) or any(not isinstance(q, dict) or set(q) != QURAN_ITEM_KEYS for q in quran):
        errors.append("answer: a quran item has fields outside the verbatim schema")
    if not isinstance(derived, dict) or set(derived) != DERIVED_KEYS:
        return errors + ["answer: derived keys differ from the cite-only schema"]
    wl = derived["word_levels"]
    if not isinstance(wl, list) or any(not isinstance(x, dict) or set(x) != WORD_LEVEL_KEYS or
                                       x["level"] not in WORD_LEVELS for x in wl):
        errors.append("answer: word_levels has fields outside the cite-only schema")
    cites = derived["citations"]
    if not isinstance(cites, list) or any(not isinstance(c, dict) or set(c) != CITATION_KEYS or
                                          any(not isinstance(m, dict) or set(m) != MATCH_KEYS
                                              for m in c.get("matches", []))
                                          for c in cites):
        errors.append("answer: a citation has fields outside the cite-only schema")
    elif isinstance(quran, list) and [c["ref"] for c in cites] != [q.get("ref") for q in quran if isinstance(q, dict)]:
        errors.append("answer: citations do not correspond one-to-one with quran items")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Cite-only assistant: verbatim ayat for a question, no interpretation.")
    ap.add_argument("question")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = ap.parse_args(argv)
    try:
        con = open_index(args.index)
        res = answer(con, args.question, args.limit)
        problems = validate_answer(con, res)
    except SearchError as e:
        print("ERROR:", e)
        return 1
    if problems:
        print("ERROR: citation validation failed; nothing emitted")
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
