# SPDX-License-Identifier: MIT
"""Reproducible statistics computed from the derived index (P3). Read-only; nothing is estimated.

    python3 -m engine.stats                    # JSON on stdout
    python3 -m engine.stats --top 50           # top 50 normalised word forms (default 100)
    python3 -m engine.stats --out build/quran-stats.json

Definitions (also in engine/STATISTICS.md and in the JSON under "definitions"):

* ayah   - an <aya> element of the canonical XML. The basmala printed before surahs 2-114 (except 9)
           is an attribute of the XML, not an ayah, and is not counted; 1:1 and 27:30 are ayat.
* token  - a run of non-space characters of the verbatim ayah (the index's token table).
* word   - a token that still has letters after normalisation (token.kind = 'word').
* mark   - a token made only of annotation signs: standalone pause or sajdah marks (kind = 'mark').
* letter - a code point of the VERBATIM ayah text in U+0621-U+063A, U+0641-U+064A or U+0671 (alef
           wasla); over the code points that occur in the text this equals "Unicode category Lo, name
           ARABIC LETTER ...". Letters with hamza (ء أ إ ؤ ئ) count once each. Not counted: hamza
           written as a combining sign U+0654/U+0655 (773 in the text, 772 of them on tatweel, e.g.
           شَيْـًٔا), vowel and annotation signs, the superscript (dagger) alef U+0670, the small waw/yeh
           U+06E5/U+06E6, tatweel U+0640, spaces. This is a code-point rule, chosen so that the count
           is reproducible; it is not a count of pronounced hamzas.
* frequency - occurrences of each normalised word form over all words, at both normalisation levels
           of engine.normalize: "loose" (hamza-insensitive) and "strict" (hamza-preserving);
           "ayat" is the number of ayat in which the form occurs. Normalised forms are search keys,
           not Quran text, and are not lemmas or roots: different words can share a form.

The output records the index content_sha256 it was computed from (the value pinned in
engine/index-lock.json), so every number can be traced to an exact build of the canonical text.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import DEFAULT_INDEX, ROOT, __version__  # noqa: E402
from .build_index import _atomic_write, content_digest  # noqa: E402
from .search import DERIVED_NOTICE, SearchError, open_index  # noqa: E402

STATS_VERSION = 1
DEFAULT_TOP = 100
LETTER_RE = re.compile("[ء-غف-يٱ]")
DEFINITIONS = {
    "ayah": "an <aya> element of the canonical XML; the basmala attribute before surahs is not an ayah",
    "token": "a run of non-space characters of the verbatim ayah",
    "word": "a token with letters left after normalisation (token.kind = 'word')",
    "mark": "a token made only of annotation signs (standalone pause or sajdah mark, token.kind = 'mark')",
    "letter": ("a code point of the verbatim ayah in U+0621-U+063A, U+0641-U+064A or U+0671 (Unicode category Lo, "
               "name 'ARABIC LETTER ...', over the code points in the text); ء أ إ ؤ ئ count once each; hamza signs "
               "U+0654/U+0655 (773, almost all on tatweel), U+0670 dagger alef, U+06E5/U+06E6 small waw/yeh, U+0640 "
               "tatweel, vowel and annotation signs excluded"),
    "frequency": ("occurrences of each normalised word form over all words, per normalisation level: 'loose' = "
                  "hamza-insensitive, 'strict' = hamza-preserving; 'ayat' = number of ayat containing the form; forms "
                  "are search keys, not lemmas or roots"),
    "revelation": "Meccan/Medinan as given per surah by Tanzil quran-data.xml (v1.0), copied into the index unchanged",
}


def count_letters(text: str) -> int:
    return len(LETTER_RE.findall(text))


def compute(con: sqlite3.Connection, top: int = DEFAULT_TOP) -> dict:
    """All statistics as a JSON-ready dict. Deterministic for a given index."""
    meta = dict(con.execute("SELECT key, value FROM meta"))
    surahs = {}
    for n, name_ar, tr, rev, order, count in con.execute(
            "SELECT number, name_ar, name_translit, revelation, revelation_order, ayah_count FROM surah ORDER BY number"):
        surahs[n] = {"number": n, "name_ar": name_ar, "name_translit": tr, "revelation": rev,
                     "revelation_order": order, "ayah_count_metadata": count,
                     "ayat": 0, "words": 0, "marks": 0, "letters": 0}
    for s, text in con.execute("SELECT surah, text_original FROM ayah ORDER BY id"):
        surahs[s]["ayat"] += 1
        surahs[s]["letters"] += count_letters(text)
    for s, kind, n in con.execute(
            "SELECT a.surah, t.kind, count(*) FROM token t JOIN ayah a ON a.id = t.ayah_id GROUP BY a.surah, t.kind"):
        surahs[s]["words" if kind == "word" else "marks"] += n
    keys = ("ayat", "words", "marks", "letters")
    totals = {k: sum(x[k] for x in surahs.values()) for k in keys}
    totals["surahs"] = len(surahs)
    totals["tokens"] = totals["words"] + totals["marks"]
    revelation: dict[str, dict] = {}
    for x in surahs.values():
        r = revelation.setdefault(x["revelation"], {"surahs": 0, **{k: 0 for k in keys}})
        r["surahs"] += 1
        for k in keys:
            r[k] += x[k]
    frequency = {}
    for level in ("loose", "strict"):
        occ: Counter = Counter()
        ayat_of: Counter = Counter()
        col = "form_loose" if level == "loose" else "form_strict"
        for form, n, a in con.execute(f"SELECT {col}, count(*), count(DISTINCT ayah_id) FROM token "  # noqa: S608
                                      f"WHERE kind = 'word' GROUP BY {col}"):
            occ[form] = n
            ayat_of[form] = a
        ranked = sorted(occ, key=lambda f: (-occ[f], f))
        totals[f"distinct_word_forms_{level}"] = len(occ)
        totals[f"hapax_word_forms_{level}"] = sum(1 for n in occ.values() if n == 1)
        frequency[level] = [{"rank": i, "form": f, "occurrences": occ[f], "ayat": ayat_of[f]}
                            for i, f in enumerate(ranked[:top], 1)]
    return {
        "stats_version": STATS_VERSION, "engine_version": __version__,
        "index": {"content_sha256": content_digest(con), "schema_version": meta.get("schema_version"),
                  "normalization_version": meta.get("normalization_version"),
                  "source_path": meta.get("source_path"), "source_sha256": meta.get("source_sha256"),
                  "metadata_sha256": meta.get("metadata_sha256")},
        "definitions": DEFINITIONS,
        "totals": totals,
        "revelation": {k: revelation[k] for k in sorted(revelation)},
        "surahs": [surahs[n] for n in sorted(surahs)],
        "word_frequency": {"top_n": top, "tie_break": "occurrences descending, then form in code-point order",
                           **frequency},
        "notice": DERIVED_NOTICE + " All statistics are derived data computed from the index.",
    }


def render(stats: dict) -> str:
    return json.dumps(stats, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Reproducible statistics from the Quran index (JSON).")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--top", type=int, default=DEFAULT_TOP, help=f"top-N word forms (default {DEFAULT_TOP})")
    ap.add_argument("--out", type=Path, default=None, help="write to a file (under build/ or outside the repository)")
    args = ap.parse_args(argv)
    if args.top < 0:
        print("ERROR: --top must be >= 0")
        return 1
    try:
        con = open_index(args.index)
    except SearchError as e:
        print("ERROR:", e)
        return 1
    try:
        text = render(compute(con, args.top))
    finally:
        con.close()
    if args.out is None:
        sys.stdout.write(text)
        return 0
    if args.out.exists() and not args.out.is_file():   # a device, pipe or folder must not be replaced by a file
        print(f"ERROR: not a regular file: {args.out} (leave out --out to write to stdout)")
        return 1
    out, root = args.out.resolve(), ROOT.resolve()
    if out.is_relative_to(root) and not out.is_relative_to(root / "build"):
        print(f"ERROR: refusing to write inside the repository outside build/: {out}")
        return 1
    if out in ((root / DEFAULT_INDEX).resolve(), Path(args.index or DEFAULT_INDEX).resolve()):
        print(f"ERROR: refusing to replace the index: {out}")
        return 1
    try:
        mode = out.stat().st_mode & 0o777 if out.exists() else None
        out.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out, text)  # a new file moved into place: a hard link is replaced, not written through
        if mode is not None:
            out.chmod(mode)
    except OSError as e:
        print(f"ERROR: cannot write {out}: {e.strerror}")
        return 1
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
