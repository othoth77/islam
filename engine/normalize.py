# SPDX-License-Identifier: MIT
"""Normalisation for the derived search index only.

The canonical text is never passed back through these functions for display: search results always
carry the verbatim ayah. Normalisation is applied to (1) each word of the canonical text when the
derived index is built and (2) the user's query, so that both meet in the same form.

Version 2 defines two levels. Both first remove the same signs:

* U+0610..U+061A  Arabic signs above/below (none occur in Tanzil Uthmani v1.1; kept for queries)
* U+064B..U+0653, U+0655..U+065F  harakat, tanwin, shadda, sukun, maddah, hamza-below mark, others
* U+0670          superscript (dagger) alef
* U+06D6..U+06ED  Quranic annotation signs (pause marks, small high/low letters, small waw/yeh,
                  sajdah sign, rounded zero, ...)
* U+0640          tatweel

Letters are then mapped:

| Letter | ``strict`` (hamza-preserving) | ``loose`` (hamza-insensitive) |
|---|---|---|
| ٱ U+0671 alef wasla | ا | ا |
| أ U+0623, إ U+0625 | ء | ا |
| آ U+0622 alef madda | ءا (Uthmani spells it ءا) | ا |
| ؤ U+0624 | ء | و |
| ئ U+0626 | ء | ي |
| ء U+0621 | ء | removed |
| U+0654 hamza above (on tatweel or a letter) | ء | removed |
| ى U+0649 alef maksura | ي | ي |

Teh marbuta and every other letter are unchanged. The ``strict`` level writes every hamza as ء whatever
its seat, so «ماء» and «ما» stay distinct and «الآخرة» meets Uthmani «ٱلْـَٔاخِرَةِ». The ``loose`` level
ignores hamza, for queries typed without it; there «ماء» and «ما» meet by design.

Uthmani spellings that differ from modern spelling (a word written without an alef that modern
spelling has, for example) are NOT rewritten: the engine does not guess spellings.
"""
from __future__ import annotations

import re
import unicodedata

NORMALIZATION_VERSION = 2
LEVELS = ("strict", "loose")

_STRIP = re.compile("[ؐ-ًؚ-ٕٓ-ٰٟۖ-ۭـ]")
_TABLES = {
    "strict": str.maketrans({
        "ٱ": "ا", "أ": "ء", "إ": "ء", "آ": "ءا",
        "ؤ": "ء", "ئ": "ء", "ٔ": "ء", "ى": "ي",
    }),
    "loose": str.maketrans({
        "ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا",
        "ؤ": "و", "ئ": "ي", "ء": None, "ٔ": None, "ى": "ي",
    }),
}
HAMZA_CHARS = frozenset("ءأإآؤئٔ")
_WORD = re.compile(r"\S+")
# Query words: runs of letters/digits after normalisation. Anything else separates words, as it does
# for the FTS5 unicode61 tokenizer, so that match spans and FTS hits agree (e.g. "a-b" = "a b").
_QUERY_SPLIT = re.compile(r"[\W_]+")


def normalize(text: str, level: str = "loose") -> str:
    """Return the normalised form of a word or phrase at ``level`` ('strict' or 'loose')."""
    if level not in _TABLES:
        raise ValueError(f"unknown level {level!r}")
    return " ".join(_STRIP.sub("", text).translate(_TABLES[level]).split())


def canonical_marks(text: str) -> str:
    """Reorder each run of combining marks into canonical (Unicode combining class) order.

    Tanzil stores shadda before the short vowel; keyboards and NFC put the vowel first. Reordering both
    text and query lets exact search match either typing order. Only the order inside a run of marks
    changes, never the characters or the length, so offsets stay valid in the verbatim text.
    """
    out, run = [], []
    for ch in text:
        if unicodedata.combining(ch):
            run.append(ch)
        else:
            out.extend(sorted(run, key=unicodedata.combining))
            run = []
            out.append(ch)
    out.extend(sorted(run, key=unicodedata.combining))
    return "".join(out)


def has_hamza(text: str) -> bool:
    return any(c in HAMZA_CHARS for c in text)


def query_words(text: str, level: str) -> list[str]:
    """Normalise a query and split it into words the way the index tokenizer does."""
    return [w for w in _QUERY_SPLIT.split(normalize(text, level)) if w]


def tokens(text: str) -> list[tuple[int, int, str, str, str, str]]:
    """Split a verbatim ayah into whitespace-separated tokens.

    Returns (start, end, form_original, form_strict, form_loose, kind) for each token.
    ``text[start:end]`` is exactly ``form_original``. ``kind`` is ``"word"`` when the normalised form is
    non-empty and ``"mark"`` for tokens made only of annotation signs (standalone pause or sajdah marks),
    which are not indexed.
    """
    out = []
    for m in _WORD.finditer(text):
        raw = m.group(0)
        strict, loose = normalize(raw, "strict"), normalize(raw, "loose")
        out.append((m.start(), m.end(), raw, strict, loose, "word" if strict else "mark"))
    return out
