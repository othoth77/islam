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
  sha256, spans inside the verbatim text). validate_answer() also checks every value of an answer: each
  derived field must be exactly what the question produces (references, ignored words, normalised words
  and their levels), enums for methods, canonical refs, surah names from the index, and every lexical
  citation must carry spans that match its words. The API refuses to send a response that fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from collections.abc import Callable
from functools import cached_property
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import INDEX_SCHEMA_VERSION, QURAN_XML_SHA256, __version__  # noqa: E402
from .normalize import NORMALIZATION_VERSION, exact_form, level_of, normalize, query_words  # noqa: E402
from .search import (DERIVED_NOTICE, LEVEL_NAME, MODES, SearchError, _lock, _plan, open_index,  # noqa: E402
                     search)  # noqa: E402
from .stats import DEFINITIONS, LETTER_RE, STATS_VERSION, count_letters  # noqa: E402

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
_NUM_REF = re.compile(r"(?<![0-9])([0-9]{1,3})\s*[:：]\s*([0-9]{1,3})(?![0-9])")
# Arabic letters and their marks, without Arabic punctuation and symbols (، ؛ ؟ ۔ and U+06FD, U+06FE, which the
# engine's query splitter treats as separators) and digits. NUL is _REF_GAP, never part of a question word.
_REF_GAP = " \x00 "  # left where a numeric reference was, so the words around it do not become neighbours
_TOKEN = re.compile(r"[0-9]+|[ؐ-ؚؠ-ٰٟ-ۓە-ۭۺ-ۼۿ]+|[A-Za-z]+|\x00")

QURAN_ITEM_KEYS = frozenset({"ref", "surah", "ayah", "surah_name_ar", "text_original", "text_sha256"})
RESPONSE_KEYS = frozenset({"question", "quran", "derived", "notice", "attribution", "policy"})
DERIVED_KEYS = frozenset({"references_requested", "references_not_found", "references_truncated",
                          "query_words_norm", "word_levels",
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
    text = _NUM_REF.sub(_REF_GAP, text)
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
                if j < len(norm) and norm[j].isdigit() and len(norm[j]) <= 3:  # bounded: no overflow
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
        if u or t == "\x00":
            continue
        if t.isdigit():
            ignored.append(t)
            continue
        key = normalize(t, level_of(t))
        if not n or _is_stopword(t) or len(key) < 2 or t.isascii():
            ignored.append(t)
        elif key not in seen:  # keep the word as typed: engine.search chooses the hamza level from it
            seen.add(key)
            words.append(t)
    dedup_refs = list(dict.fromkeys(refs))
    return {"refs": dedup_refs[:MAX_REFS], "refs_truncated": dedup_refs[MAX_REFS:], "words": words[:MAX_WORDS],
            "ignored": ignored + words[MAX_WORDS:]}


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
            "references_truncated": [f"{s}:{a}" for s, a in parsed["refs_truncated"]],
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
# A canonical reference: no sign, no zero padding, ASCII digits only.
REF_PATTERN = re.compile(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}", re.ASCII)
METHODS = frozenset({"lexical_all_words", "lexical_any_word"})
RETRIEVED_BY = METHODS | {"explicit_reference"}
SEARCH_KEYS = frozenset({"query", "query_norm", "mode", "match_level", "word_levels", "total_ayat", "offset",
                         "limit", "results", "notice", "attribution"})
SEARCH_RESULT_KEYS = frozenset({"ref", "surah", "ayah", "surah_name_ar", "text_original", "text_sha256", "matches"})
SURAH_KEYS = ("number", "name_ar", "name_translit", "name_en", "revelation", "revelation_order", "ayah_count",
              "bismillah_original")
SURAH_AYAH_KEYS = frozenset({"ref", "surah", "ayah", "text_original", "text_sha256"})
SURAH_LIST_KEYS = tuple(k for k in SURAH_KEYS if k != "bismillah_original")  # /surahs carries no Quran text
METADATA_SOURCE = ("Surah metadata: Tanzil Quran Metadata v1.0, Copyright (C) 2008-2009 Tanzil.info, license cc-by as "
                   "stated in the file, https://tanzil.net. Meccan/Medinan and the revelation order are Tanzil's "
                   "classification, not a finding of this project.")
HEALTH_KEYS = frozenset({"status", "engine_version", "read_only", "index", "tanzil_notice", "notice", "attribution"})
HEALTH_INDEX_KEYS = frozenset({"surahs", "ayat", "source_sha256", "schema_version", "normalization_version",
                               "verified_at_startup"})
STATS_KEYS = frozenset({"stats_version", "engine_version", "index", "definitions", "totals", "revelation", "surahs",
                        "notice", "attribution"})
STATS_INDEX_KEYS = ("content_sha256", "source_sha256", "metadata_sha256", "schema_version", "normalization_version")
STATS_COUNTS = ("ayat", "words", "marks", "letters")
STATS_TOTALS = ("surahs", "ayat", "words", "marks", "tokens", "letters")
STATS_SURAH_KEYS = ("number", "name_ar", "name_translit", "revelation", "revelation_order", *STATS_COUNTS)
# /stats leaves out the word-form frequencies: their definition goes with them
STATS_DEFINITIONS = {k: v for k, v in DEFINITIONS.items() if k != "frequency"}


class VerifiedText:
    """In-memory copy of every verbatim ayah and of the surah table, taken from a verified index.

    The API builds it once at start-up from ``open_index(verify="full")`` and validates every response
    against it, so a change to the index file after start-up cannot get altered text past the check.
    """

    def __init__(self, con: sqlite3.Connection):
        self.ayat: dict[tuple[int, int], tuple[str, str]] = {}
        for s, a, text, digest in con.execute("SELECT surah, ayah, text_original, text_sha256 FROM ayah"):
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
                raise CitationError(f"{s}:{a}: index text does not match its sha256")
            self.ayat[(s, a)] = (text, digest)
        self.surahs = {row[0]: dict(zip(SURAH_KEYS, row)) for row in con.execute(
            f"SELECT {', '.join(SURAH_KEYS)} FROM surah")}  # noqa: S608 (fixed names)
        self.bismillah = {n: r["bismillah_original"] for n, r in self.surahs.items()}
        self.meta = dict(con.execute("SELECT key, value FROM meta"))
        self.tanzil_notice = self.meta.get("tanzil_notice")  # Tanzil's full copyright block, served with surahs
        self.names = {n: (r["name_ar"], r["ayah_count"]) for n, r in self.surahs.items()}

    def ayah(self, s: int, a: int) -> tuple[str, str] | None:
        return self.ayat.get((s, a))

    @cached_property
    def counts(self) -> dict[int, dict[str, int]]:
        """Per surah: ayat, words, marks and letters, counted from the verified texts and not from the token table
        engine.stats reads: a word is a space-separated token with at least one letter, a mark one without."""
        out = {n: dict.fromkeys(STATS_COUNTS, 0) for n in sorted(self.surahs)}
        for (s, _), (text, _) in self.ayat.items():
            c = out[s]
            c["ayat"] += 1
            c["letters"] += count_letters(text)
            for tok in text.split():
                c["words" if LETTER_RE.search(tok) else "marks"] += 1
        return out

    @cached_property
    def pinned_content_sha256(self) -> str:
        return _lock()["content_sha256"]


def _source(src) -> VerifiedText:
    return src if isinstance(src, VerifiedText) else VerifiedText(src)


def _same(a: object, b: object) -> bool:
    """Equal as JSON: unlike ==, True is not 1 and 1.0 is not 1."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _fixed_texts(payload: dict) -> bool:
    return payload.get("notice") == DERIVED_NOTICE and payload.get("attribution") == TANZIL_ATTRIBUTION


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _ref(ref: object) -> tuple[int, int] | None:
    if not isinstance(ref, str) or not REF_PATTERN.fullmatch(ref):
        return None
    s, a = ref.split(":")
    return int(s), int(a)


def _index_text(src: VerifiedText, ref: object) -> tuple[str, str] | None:
    r = _ref(ref)
    return src.ayah(*r) if r else None


def validate_citations(con, payload: object, _path: str = "$") -> list[str]:
    """Return a list of problems (empty when valid). Walks the whole payload.

    ``con`` is a VerifiedText (preferred) or an sqlite3 connection to the index.

    * Any object with ``text_original`` must have a canonical ``ref`` that exists in the index; its text must
      be byte-identical (UTF-8) to the index text, ``text_sha256`` must equal sha256(text) and the index
      value, and ``surah``/``ayah`` (when present) must be ints equal to the ``ref``.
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
            errors.append(f"{_path}: ref {ref!r} is not a canonical reference to an ayah of the index")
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
                s, a = _ref(ref)
                for k, want in (("surah", s), ("ayah", a)):
                    if k in payload and (not _is_int(payload[k]) or payload[k] != want):
                        errors.append(f"{_path}: {k} is not the int {want} of ref {ref}")
            matches = payload.get("matches", [])
            if not isinstance(matches, list):
                errors.append(f"{_path}: matches is not a list")
                matches = []
            for j, m in enumerate(matches):
                ok = isinstance(m, dict) and _is_int(m.get("start")) and _is_int(m.get("end")) \
                    and 0 <= m["start"] < m["end"] <= len(text) and m.get("form_original") == text[m["start"]:m["end"]]
                if not ok:
                    errors.append(f"{_path}.matches[{j}]: span is not a verbatim slice of {ref}")
    if "bismillah_original" in payload:
        n = payload.get("number")
        if not _is_int(n) or n not in con.bismillah or con.bismillah[n] != payload["bismillah_original"]:
            errors.append(f"{_path}: bismillah_original differs from the index for surah {n!r}")
    for k, v in payload.items():
        if isinstance(v, (dict, list)):
            errors += validate_citations(con, v, f"{_path}.{k}")
    return errors


def _word_levels(plan: list[tuple[str, str]]) -> list[dict]:
    return [{"word": w, "level": LEVEL_NAME[lv]} for w, lv in plan]


def _span_matches(form: str, words: list[tuple[str, str]], mode: str, query: str = "") -> bool:
    """True when a verbatim span is a hit for one of the query words (or the exact query).

    Every mode is named: an unknown one matches nothing, so it cannot pass as word search."""
    if mode not in MODES:
        return False
    if mode == "exact":
        return exact_form(query.strip())[0] in exact_form(form)[0]
    for w, lv in words:
        forms = query_words(form, lv)
        if mode == "prefix" and any(f.startswith(w) for f in forms):
            return True
        if mode in ("word", "phrase") and w in forms:
            return True
    return False


def _check_items(src: VerifiedText, items: object, keys: frozenset, path: str) -> list[str]:
    """Closed keys, canonical unique refs, int surah/ayah, surah name equal to the index."""
    errors = []
    if not isinstance(items, list):
        return [f"{path}: not a list"]
    seen = set()
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it) != keys:
            errors.append(f"{path}[{i}]: fields outside the closed schema")
            continue
        r = _ref(it.get("ref"))
        if r is None or src.ayah(*r) is None:
            errors.append(f"{path}[{i}]: ref is not a canonical reference to an existing ayah")
            continue
        if r in seen:
            errors.append(f"{path}[{i}]: duplicate ref {it['ref']}")
        seen.add(r)
        if not (_is_int(it["surah"]) and _is_int(it["ayah"])) or (it["surah"], it["ayah"]) != r:
            errors.append(f"{path}[{i}]: surah/ayah are not the ints of ref")
        if "surah_name_ar" in keys and it["surah_name_ar"] != src.names[r[0]][0]:
            errors.append(f"{path}[{i}]: surah_name_ar differs from the index")
    return errors


def validate_answer(con, payload: dict, question: str | None = None, limit: int | None = None) -> list[str]:
    """validate_citations plus every value of an assistant answer (see module docstring).

    ``question`` is the request's question; when given, ``payload["question"]`` must equal it (stripped).
    All derived fields are recomputed from the question with the same parser and must be equal.
    ``limit`` is the request's limit; when given, the number of items is checked against it.
    """
    src = _source(con)
    errors = validate_citations(src, payload)
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        return errors + ["answer: top-level keys differ from the cite-only schema"]
    if payload["notice"] != DERIVED_NOTICE or payload["attribution"] != TANZIL_ATTRIBUTION or \
            payload["policy"] != POLICY:
        errors.append("answer: notice, attribution or policy text was altered")
    q = payload["question"]
    if not isinstance(q, str) or not q or len(q) > MAX_QUESTION or q != q.strip() or \
            (question is not None and q != question.strip()):
        return errors + ["answer: question is not the request's question"]
    quran, derived = payload["quran"], payload["derived"]
    errors += _check_items(src, quran, QURAN_ITEM_KEYS, "answer.quran")
    if not isinstance(derived, dict) or set(derived) != DERIVED_KEYS:
        return errors + ["answer: derived keys differ from the cite-only schema"]
    if errors:
        return errors
    parsed = parse_question(q, src.names)
    requested = [f"{s}:{a}" for s, a in parsed["refs"]]
    expect = {
        "references_requested": requested,
        "references_truncated": [f"{s}:{a}" for s, a in parsed["refs_truncated"]],
        "references_not_found": [f"{s}:{a}" for s, a in parsed["refs"] if src.ayah(s, a) is None],
        "ignored_words": parsed["ignored"],
    }
    plan = _plan(" ".join(parsed["words"]), "word") if parsed["words"] else []
    expect["query_words_norm"] = [w for w, _ in plan]
    for k, v in expect.items():
        if derived[k] != v:
            errors.append(f"answer.derived.{k} is not what the question produces")
    method, total = derived["retrieval_method"], derived["total_ayat_lexical"]
    if not plan:
        if method is not None or total is not None or derived["word_levels"] != []:
            errors.append("answer.derived: lexical fields set without searchable words")
    else:
        levels = _word_levels(plan)
        unique = [x for i, x in enumerate(levels) if x not in levels[:i]]
        if method not in METHODS or not _is_int(total) or not 0 <= total <= len(src.ayat):
            errors.append("answer.derived: retrieval_method or total_ayat_lexical out of range")
        elif derived["word_levels"] != (levels if method == "lexical_all_words" else unique):
            errors.append("answer.derived.word_levels is not what the question produces")
        elif method == "lexical_any_word" and (total != 0 or len(parsed["words"]) < 2):
            errors.append("answer.derived: lexical_any_word used without an empty all-words search")
    if not _is_int(derived["returned"]) or derived["returned"] != len(quran) or \
            not isinstance(derived["truncated"], bool):
        errors.append("answer.derived: returned/truncated out of range")
    if errors:
        return errors
    word_level = {w: lv for w, lv in plan}
    cites = derived["citations"]
    if not isinstance(cites, list) or len(cites) != len(quran):
        return errors + ["answer: citations do not correspond one-to-one with quran items"]
    for i, (c, item) in enumerate(zip(cites, quran)):
        p = f"answer.derived.citations[{i}]"
        if not isinstance(c, dict) or set(c) != CITATION_KEYS or c["ref"] != item["ref"]:
            errors.append(f"{p}: fields outside the schema or not aligned with quran[{i}]")
            continue
        by, words, matches = c["retrieved_by"], c["matched_words_norm"], c["matches"]
        if not isinstance(by, list) or not by or len(set(map(str, by))) != len(by) or \
                any(b not in RETRIEVED_BY for b in by) or any(b in METHODS and b != method for b in by):
            errors.append(f"{p}.retrieved_by: not a set of the allowed methods")
            continue
        if "explicit_reference" in by and c["ref"] not in requested:
            errors.append(f"{p}: explicit_reference for a ref the question does not contain")
        lexical = any(b in METHODS for b in by)
        if not isinstance(words, list) or not isinstance(matches, list) or \
                any(not isinstance(m, dict) or set(m) != MATCH_KEYS for m in matches):
            errors.append(f"{p}: matched_words_norm or matches malformed")
            continue
        if not lexical:
            if words or matches:
                errors.append(f"{p}: an explicit reference carries no words or spans")
            continue
        if not words or not _distinct_spans(matches, MATCH_KEYS) or len(set(words)) != len(words) or any(w not in word_level for w in words):
            errors.append(f"{p}: a lexical citation needs spans and words taken from the question")
            continue
        pairs = [(w, word_level[w]) for w in words]
        if any(not _span_matches(m["form_original"], pairs, "word") for m in matches):
            errors.append(f"{p}: a span does not match any of its words")
        if any(not any(_span_matches(m["form_original"], [pw], "word") for m in matches) for pw in pairs):
            errors.append(f"{p}: a matched word has no span")
    if errors:
        return errors
    # nothing may be missing without truncated saying so
    n, truncated = len(quran), derived["truncated"]
    if limit is not None and (n > limit or truncated and n != limit or not truncated and (total or 0) > limit):
        errors.append("answer: the number of ayat or truncated does not fit the limit")
    found = [r for r in requested if r not in expect["references_not_found"]]
    if [q["ref"] for q in quran[:len(found)]] != found[:n] or (n < len(found) and not truncated):
        errors.append("answer: the ayat asked for by reference are not the first ones")
    if any("explicit_reference" not in c["retrieved_by"] for c in cites[:len(found)]):
        errors.append("answer: an ayah asked for by reference is not marked as such")
    hits = sum(1 for c in cites if method in c["retrieved_by"])
    if method == "lexical_all_words" and (hits > total or (not truncated and hits != total)):
        errors.append("answer: the number of lexical hits does not fit total_ayat_lexical")
    return errors


def _expected_level(plan: list[tuple[str, str]], mode: str) -> str:
    if mode == "exact":
        return "verbatim"
    levels = {lv for _, lv in plan}
    return LEVEL_NAME[levels.pop()] if len(levels) == 1 else "mixed"


def _check_count(src: VerifiedText, total: object, returned: int, limit: int, offset: int) -> list[str]:
    if not _is_int(total) or not 0 <= total <= len(src.ayat):
        return ["search: total_ayat is not a possible count"]
    if returned != min(limit, max(0, total - offset)):
        return ["search: the number of results does not fit total_ayat, limit and offset"]
    return []


def _distinct_spans(matches: list, keys: frozenset) -> bool:
    """At least one match, each with exactly these keys, and no span twice. Read after validate_citations."""
    return bool(matches) and all(isinstance(m, dict) and set(m) == keys for m in matches) and \
        len({(m["start"], m["end"]) for m in matches}) == len(matches)


def validate_search(con, payload: dict, query: str, mode: str, limit: int, offset: int) -> list[str]:
    """Closed schema and values of a /search response for the given request parameters.

    Only for the modes of engine.search; any other mode is refused here and needs a validator of its own
    (validate_optional_mode). What this does not prove is listed in engine/API.md."""
    src = _source(con)
    if mode not in MODES:
        return [f"search: {mode!r} is not a mode of engine.search"]
    errors = validate_citations(src, payload)
    if not isinstance(payload, dict) or set(payload) != SEARCH_KEYS:
        return errors + ["search: keys differ from the closed schema"]
    q = query.strip()
    plan = _plan(q, mode) if mode != "exact" else []
    if payload["query"] != q or payload["mode"] != mode or payload["limit"] != limit or \
            payload["offset"] != offset or not _is_int(payload["limit"]) or not _is_int(payload["offset"]):
        errors.append("search: query, mode, limit or offset differ from the request")
    if payload["query_norm"] != (" ".join(w for w, _ in plan) if plan else None) or \
            payload["word_levels"] != _word_levels(plan) or payload["match_level"] != _expected_level(plan, mode):
        errors.append("search: query_norm, word_levels or match_level are not what the query produces")
    if not _fixed_texts(payload):
        errors.append("search: notice or attribution text was altered")
    results = payload["results"]
    errors += _check_items(src, results, SEARCH_RESULT_KEYS, "search.results")
    if errors:
        return errors
    errors += _check_count(src, payload["total_ayat"], len(results), limit, offset)
    keys = [(r["surah"], r["ayah"]) for r in results]
    if keys != sorted(keys):
        errors.append("search: results are not in mushaf order")
    for i, r in enumerate(results):
        ms = r["matches"]
        if not _distinct_spans(ms, MATCH_KEYS):
            errors.append(f"search.results[{i}]: a hit must carry at least one span, each once")
        elif any(not _span_matches(m["form_original"], plan, mode, q) for m in ms):
            errors.append(f"search.results[{i}]: a span does not match the query")
    return errors


def validate_optional_mode(con, payload: dict, query: str, mode: str, limit: int, offset: int,
                           extra: tuple, check: Callable) -> list[str]:
    """A /search response of a mode that lives in its own module.

    ``extra`` holds the names of the fields the mode adds to the response, to each result and to each match. The key
    sets are closed here, and so are the request's values, the fixed texts, the references and the counts, whatever
    the module's validator does. Then the response as the module returned it, without what the API adds (``limit``,
    ``attribution``, ``surah_name_ar``), goes to that closed validator, ``check(src, payload)``.
    """
    src = _source(con)
    errors = validate_citations(src, payload)
    top, row, match = (frozenset(x) for x in extra)
    if not isinstance(payload, dict) or set(payload) != SEARCH_KEYS | top:
        return errors + ["search: keys differ from the mode's closed schema"]
    if payload["mode"] != mode or mode in MODES:
        errors.append("search: the response is not labelled with the requested optional mode")
    if not (_same(payload["query"], query.strip()) and _same(payload["limit"], limit) and
            _same(payload["offset"], offset)):
        errors.append("search: query, limit or offset differ from the request")
    if not _fixed_texts(payload):
        errors.append("search: notice or attribution text was altered")
    results = payload["results"]
    errors += _check_items(src, results, SEARCH_RESULT_KEYS | row, "search.results")
    if errors:
        return errors
    errors += _check_count(src, payload["total_ayat"], len(results), limit, offset)
    for i, r in enumerate(results):
        if not _distinct_spans(r["matches"], MATCH_KEYS | match):
            errors.append(f"search.results[{i}]: a hit must carry distinct spans with the mode's closed fields")
    if errors:
        return errors
    own = {k: v for k, v in payload.items() if k not in ("limit", "attribution")}
    own["results"] = [{k: v for k, v in r.items() if k != "surah_name_ar"} for r in results]
    return list(check(src, own))


def validate_ayah(con, payload: dict, surah: int, ayah: int) -> list[str]:
    src = _source(con)
    errors = validate_citations(src, payload)
    if not isinstance(payload, dict) or set(payload) != {"ayah", "notice", "attribution"}:
        return errors + ["ayah: keys differ from the closed schema"]
    errors += _check_items(src, [payload["ayah"]], QURAN_ITEM_KEYS, "ayah")
    if not errors and payload["ayah"]["ref"] != f"{surah}:{ayah}":
        errors.append("ayah: not the requested reference")
    if payload["notice"] != DERIVED_NOTICE or payload["attribution"] != TANZIL_ATTRIBUTION:
        errors.append("ayah: notice or attribution text was altered")
    return errors


def validate_surah(con, payload: dict, number: int, first: int | None = None, last: int | None = None) -> list[str]:
    """``first`` and ``last`` are the request's from= and to=; with neither, the response is the whole surah and has
    no ``range``. An open end is the first or last ayah of the surah."""
    src = _source(con)
    errors = validate_citations(src, payload)
    keys = {"surah", "ayat", "tanzil_notice", "notice", "attribution"}
    ranged = first is not None or last is not None
    if not isinstance(payload, dict) or set(payload) != (keys | {"range"} if ranged else keys):
        return errors + ["surah: keys differ from the closed schema"]
    if not src.tanzil_notice or payload["tanzil_notice"] != src.tanzil_notice:
        errors.append("surah: the Tanzil copyright block is missing or was altered")
    if not _same(payload["surah"], src.surahs.get(number)):
        errors.append("surah: surah record differs from the index")
    errors += _check_items(src, payload["ayat"], SURAH_AYAH_KEYS, "surah.ayat")
    count = src.names.get(number, (None, 0))[1]
    lo, hi = 1 if first is None else first, count if last is None else last
    if not 1 <= lo <= hi <= count:
        errors.append("surah: the requested range is not inside the surah")
    if ranged and not _same(payload["range"], {"from": lo, "to": hi}):
        errors.append("surah: range is not the requested one")
    if not errors and [x["ref"] for x in payload["ayat"]] != [f"{number}:{a}" for a in range(lo, hi + 1)]:
        errors.append("surah: ayat are not exactly the requested ayat in order")
    if not _fixed_texts(payload):
        errors.append("surah: notice or attribution text was altered")
    return errors


def validate_surahs(con, payload: dict) -> list[str]:
    """/surahs: the metadata of every surah in order, equal to the start-up copy, and no Quran text."""
    src = _source(con)
    if not isinstance(payload, dict) or set(payload) != {"surahs", "metadata_source", "notice", "attribution"}:
        return ["surahs: keys differ from the closed schema"]
    errors = []
    if not _same(payload["surahs"], [{k: src.surahs[n][k] for k in SURAH_LIST_KEYS} for n in sorted(src.surahs)]):
        errors.append("surahs: the list differs from the index")
    if payload["metadata_source"] != METADATA_SOURCE or not _fixed_texts(payload):
        errors.append("surahs: a fixed text was altered")
    return errors


def validate_health(con, payload: dict) -> list[str]:
    src = _source(con)
    want = {"status": "ok", "engine_version": __version__, "read_only": True,
            "index": {"surahs": len(src.surahs), "ayat": len(src.ayat), "source_sha256": QURAN_XML_SHA256,
                      "schema_version": str(INDEX_SCHEMA_VERSION),
                      "normalization_version": str(NORMALIZATION_VERSION), "verified_at_startup": "full"},
            "tanzil_notice": src.tanzil_notice, "notice": DERIVED_NOTICE, "attribution": TANZIL_ATTRIBUTION}
    return [] if _same(payload, want) else ["health: not the state verified at start-up"]


def validate_stats(con, payload: dict) -> list[str]:
    """/stats: every figure is counted again from the verified verbatim texts (VerifiedText.counts)."""
    src = _source(con)
    counts = src.counts
    totals = {k: sum(c[k] for c in counts.values()) for k in STATS_COUNTS}
    totals.update(surahs=len(counts), tokens=totals["words"] + totals["marks"])
    revelation: dict[str, dict[str, int]] = {}
    for n, c in counts.items():
        group = revelation.setdefault(src.surahs[n]["revelation"], dict.fromkeys(("surahs", *STATS_COUNTS), 0))
        group["surahs"] += 1
        for k in STATS_COUNTS:
            group[k] += c[k]
    want = {
        "stats_version": STATS_VERSION, "engine_version": __version__,
        "index": {"content_sha256": src.pinned_content_sha256, "source_sha256": QURAN_XML_SHA256,
                  "metadata_sha256": src.meta.get("metadata_sha256"), "schema_version": str(INDEX_SCHEMA_VERSION),
                  "normalization_version": str(NORMALIZATION_VERSION)},
        "definitions": STATS_DEFINITIONS, "totals": totals, "revelation": revelation,
        "surahs": [{k: {**src.surahs[n], **c}[k] for k in STATS_SURAH_KEYS} for n, c in counts.items()],
        "notice": DERIVED_NOTICE, "attribution": TANZIL_ATTRIBUTION}
    if not isinstance(payload, dict) or set(payload) != STATS_KEYS:
        return ["stats: keys differ from the closed schema"]
    return [f"stats: {k} differs from a count of the verified text" for k in want if not _same(payload[k], want[k])]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Cite-only assistant: verbatim ayat for a question, no interpretation.")
    ap.add_argument("question")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = ap.parse_args(argv)
    try:
        con = open_index(args.index)
        res = answer(con, args.question, args.limit)
        problems = validate_answer(con, res, args.question)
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
