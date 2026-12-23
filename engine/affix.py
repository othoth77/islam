# SPDX-License-Identifier: MIT
"""HEURISTIC clitic splitting: an optional, separate search mode. It is not morphology.

    python3 -m engine.affix رحمة                 # ayat whose words are رحمة with attached clitics
    python3 -m engine.affix الله --json

Everything this module returns carries ``"heuristic": true``. Its counts are never the exact-word
counts of ``engine.search`` and must not be presented as such; the exact count is returned beside it,
under its own key, so the two can be compared but not confused.

How it works (own implementation, written for this repository; no third-party stemmer is used):

* Both sides are in a normalised form of ``engine.normalize``, at the level word mode would use for
  each query word: strict (hamza-preserving) for a word containing a hamza, loose (hamza-insensitive)
  otherwise. The query word is kept as it is: it is the core that must be found.
* An index word matches when it equals the core, or when removing one PROCLITIC chain from its start
  and/or one PRONOUN SUFFIX from its end leaves the core, with at least ``min_stem`` letters left.
* Proclitic chains: an optional conjunction (و or ف), then an optional particle (ب, ك or ل), then an
  optional article (ال). Contracted ل + ال is written لل: a word starting with (conjunction +) لل is
  also tried as rest, as ال + rest and as الل + rest (للارض -> ارض, لله -> الله).
* Pronoun suffixes: ه ها هما هم هن ك كما كم كن ي ني نا.
* Spelling adjustments when a suffix was removed: a stem ending in ت is also tried with ة (رحمته ->
  رحمة), and a stem ending in ا is also tried with ي (هداه -> هدي, the normalised alef maksura).

Known risks (measured in engine/QUALITY.md): letters that look like clitics are often root letters
(و ف ب ك ل at the start, ه ك ي نا at the end), so a short core matches unrelated words; ل + ال
contraction can make لله match the core اله; verb affixes, the future سـ, the oath تـ, vocative and
dual/plural endings are not handled (under-matching). Results are lexical guesses, not roots or lemmas.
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

from . import search as _search  # noqa: E402
from .normalize import level_of, query_words  # noqa: E402

_COLUMN = {"strict": "form_strict", "loose": "form_loose"}

AFFIX_VERSION = 1
CONJUNCTIONS = ("", "و", "ف")
PARTICLES = ("", "ب", "ك", "ل")
ARTICLES = ("", "ال")
SUFFIXES = ("", "ه", "ها", "هما", "هم", "هن", "ك", "كما", "كم", "كن", "ي", "ني", "نا")
DEFAULT_MIN_STEM = 2
HEURISTIC_NOTICE = ("HEURISTIC: affix mode removes letters that look like attached particles, the article and "
                    "pronoun suffixes. It can match unrelated words whose root letters look like clitics and it "
                    "misses other affixes. total_ayat here is NOT an exact-word count; see exact_word_total_ayat.")


def _prefix_chains() -> list[str]:
    chains = {c + p + a for c in CONJUNCTIONS for p in PARTICLES for a in ARTICLES}
    return sorted(chains, key=lambda x: (len(x), x))


PREFIXES = tuple(_prefix_chains())


def decompositions(form: str, min_stem: int = DEFAULT_MIN_STEM) -> list[tuple[str, str, str]]:
    """Every (prefix, stem, suffix) reading of a normalised word under the rules above, sorted.

    The trivial reading ("", form, "") is always included. A stem shorter than ``min_stem`` is dropped.
    """
    out: set[tuple[str, str, str]] = {("", form, "")}
    heads: list[tuple[str, str]] = []
    for p in PREFIXES:
        if form.startswith(p):
            heads.append((p, form[len(p):]))
    for c in CONJUNCTIONS:
        if form.startswith(c + "لل"):
            rest = form[len(c) + 2:]
            heads.append((c + "لل", rest))
            heads.append((c + "ل", "ال" + rest))
            heads.append((c + "ل", "الل" + rest))
    for p, rest in heads:
        for s in SUFFIXES:
            if s and not rest.endswith(s):
                continue
            stem = rest[:len(rest) - len(s)] if s else rest
            cands = {stem}
            if s and stem.endswith("ت"):
                cands.add(stem[:-1] + "ة")
            if s and stem.endswith("ا"):
                cands.add(stem[:-1] + "ي")
            for st in cands:
                if len(st) >= min_stem:
                    out.add((p, st, s))
    return sorted(out)


def matching_forms(con: sqlite3.Connection, core: str, min_stem: int = DEFAULT_MIN_STEM,
                   level: str = "loose") -> dict[str, dict]:
    """Distinct normalised index words (at ``level``) that the heuristic relates to ``core`` -> the reading used."""
    col = _COLUMN[level]
    # Cheap pre-filter, implied by the rules: the core without a leading ال (لل contraction) and without
    # a final ة/ي (spelling adjustments) must occur inside the word.
    key = core[2:] if core.startswith("ال") else core
    key = key[:-1] if key[-1:] in ("ة", "ي") else key
    found: dict[str, dict] = {}
    for (form,) in con.execute(f"SELECT DISTINCT {col} FROM token WHERE kind = 'word' ORDER BY {col}"):  # noqa: S608
        if key and key not in form:
            continue
        for p, st, s in decompositions(form, min_stem):
            if st == core:
                found[form] = {"prefix": p, "suffix": s}
                break
    return found


def affix_search(con: sqlite3.Connection, query: str, limit: int | None = None, offset: int = 0,
                 min_stem: int = DEFAULT_MIN_STEM) -> dict:
    """Heuristic clitic search. Every query word (normalised) must be found in the ayah as a core.

    The level is chosen per query word as in word mode: a word with a hamza is matched hamza-preserving
    (strict forms), a word without hamza hamza-insensitive (loose forms).
    """
    query = query.strip()
    if not query:
        raise _search.SearchError("empty query")
    plan = [(w, level_of(part)) for part in query.split() for w in query_words(part, level_of(part))]
    if not plan:
        raise _search.SearchError("query has no searchable letters after normalisation")
    per_word: list[tuple[str, str, dict[str, dict]]] = []
    ids: set[int] | None = None
    for w, lv in plan:
        forms = matching_forms(con, w, min_stem, lv)
        per_word.append((w, lv, forms))
        got: set[int] = set()
        for f in forms:
            got.update(r[0] for r in con.execute(
                f"SELECT DISTINCT ayah_id FROM token WHERE {_COLUMN[lv]} = ? AND kind = 'word'", (f,)))  # noqa: S608
        ids = got if ids is None else ids & got
    ordered = sorted(ids or ())
    exact = _search.search(con, query, "word", limit=0)  # the exact word-mode count, kept under its own key
    row_plan = sorted({(f, lv) for _, lv, forms in per_word for f in forms})
    page = ordered[offset:offset + limit if limit is not None else None]
    return {
        "query": query, "query_norm": " ".join(w for w, _ in plan), "mode": "affix", "heuristic": True,
        "match_level": exact["match_level"], "word_levels": exact["word_levels"],
        "affix_version": AFFIX_VERSION, "min_stem": min_stem,
        "total_ayat": len(ordered), "exact_word_total_ayat": exact["total_ayat"],
        "matched_forms": {w: [{"form": f, **forms[f]} for f in sorted(forms)] for w, _, forms in per_word},
        "offset": offset,
        "results": [{**_search._row(con, i, row_plan, "word", ""), "heuristic": True} for i in page],
        "heuristic_notice": HEURISTIC_NOTICE, "notice": _search.DERIVED_NOTICE,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="HEURISTIC clitic search (not exact, not morphology).")
    ap.add_argument("query")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--min-stem", type=int, default=DEFAULT_MIN_STEM)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        res = affix_search(_search.open_index(args.index), args.query, args.limit, min_stem=args.min_stem)
    except _search.SearchError as e:
        print("ERROR:", e)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"HEURISTIC {res['total_ayat']} ayat (affix: {res['query_norm']}); "
          f"exact word mode: {res['exact_word_total_ayat']} ayat")
    for w, forms in res["matched_forms"].items():
        print(f"  {w}: " + " ".join(x["form"] for x in forms))
    for r in res["results"]:
        print(f"{r['ref']}\t{r['text_original']}")
    print(f"# {res['notice']}")  # source and licence travel with the text, also through a redirect
    return 0


if __name__ == "__main__":
    sys.exit(main())
