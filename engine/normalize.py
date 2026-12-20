# SPDX-License-Identifier: MIT
"""Normalisation for the derived search index only.

The canonical text is never passed back through these functions for display: search results always
carry the verbatim ayah. Normalisation is applied to (1) each word of the canonical text when the
derived index is built and (2) the user's query, so that both meet in the same form.

Rules (version 1). Every rule is listed; nothing else is changed:

1. Remove (they carry vocalisation or recitation annotation, not letters of the rasm):
   * U+0610..U+061A  Arabic signs above/below (none occur in Tanzil Uthmani v1.1; kept for queries)
   * U+064B..U+065F  harakat, tanwin, shadda, sukun, maddah, hamza above/below marks
   * U+0670          superscript (dagger) alef
   * U+06D6..U+06ED  Quranic annotation signs: pause marks, small high/low letters, small waw/yeh,
                     sajdah sign, rounded zero, etc.
   * U+0640          tatweel
2. Map letter variants to one form:
   * U+0671 alef wasla, U+0623 alef hamza above, U+0625 alef hamza below, U+0622 alef madda -> U+0627 alef
   * U+0649 alef maksura -> U+064A yeh
   * U+0624 waw with hamza -> U+0648 waw
   * U+0626 yeh with hamza -> U+064A yeh
   * U+0621 standalone hamza -> removed
3. Teh marbuta (U+0629) and all other letters are kept unchanged.

These rules are deliberately coarse (recall-oriented) and are the same for text and query. Uthmani
spellings that differ from modern spelling (for example a word written without an alef that modern
spelling has) are NOT rewritten: the engine does not guess spellings.
"""
from __future__ import annotations

import re

NORMALIZATION_VERSION = 1

_STRIP = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_MAP = str.maketrans({
    "ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا",
    "ى": "ي", "ؤ": "و", "ئ": "ي", "ء": None,
})
_WORD = re.compile(r"\S+")


def normalize(text: str) -> str:
    """Return the normalised form of a word or phrase (rules above). Whitespace runs collapse to one space."""
    return " ".join(_STRIP.sub("", text).translate(_MAP).split())


def tokens(text: str) -> list[tuple[int, int, str, str, str]]:
    """Split a verbatim ayah into whitespace-separated tokens.

    Returns (start, end, form_original, form_norm, kind) for each token. ``text[start:end]`` is exactly
    ``form_original``. ``kind`` is ``"word"`` when the normalised form is non-empty and ``"mark"`` for
    tokens made only of annotation signs (standalone pause or sajdah marks), which are not indexed.
    """
    out = []
    for m in _WORD.finditer(text):
        raw = m.group(0)
        norm = normalize(raw)
        out.append((m.start(), m.end(), raw, norm, "word" if norm else "mark"))
    return out
