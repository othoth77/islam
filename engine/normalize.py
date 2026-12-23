# SPDX-License-Identifier: MIT
"""Normalisation for the derived search index only.

The canonical text is never passed back through these functions for display: search results always
carry the verbatim ayah. Normalisation is applied to (1) each word of the canonical text when the
derived index is built and (2) the user's query, so that both meet in the same form.

Version 4 (v3 plus the 52:21 seat fix: any combining mark other than
the hamza signs may stand between a seat and its hamza sign). Every input (canonical word or query)
is first decomposed to Unicode NFD, so a query gives
the same result whether it was typed composed (أ, آ) or decomposed (ا + hamza sign, ا + maddah sign);
Tanzil itself writes madd as a letter + U+0653 and some hamzas as tatweel + U+0654.

Then:

* **strict** (hamza-preserving): a hamza sign (U+0654 above, U+0655 below) becomes the letter ء; if it sits
  on an alef, waw, yeh or alef maksura, that seat letter is dropped (أ إ ؤ ئ → ء), so the spelling of the
  seat does not matter (modern «شيئا» meets Uthmani «شَيْـًٔا»). A standalone ء stays.
* **loose** (hamza-insensitive): hamza signs are removed and standalone ء is dropped (أ → ا, ؤ → و, ئ → ي).

Both levels then remove: harakat, tanwin, shadda, sukun, the maddah sign U+0653 (a lengthening mark,
not a hamza), superscript alef U+0670, U+0610..U+061A, the Quranic annotation signs U+06D6..U+06ED and
tatweel; and map ٱ (alef wasla) → ا, ى (alef maksura) → ي. Teh marbuta and all other letters stay.

The search chooses the level per query word: a word containing a hamza (after NFD: ء, U+0654 or U+0655)
is matched strict, a word without hamza loose. «ماء» therefore matches only «ماء»; «ما» also matches
«ماء». «آ» is a madd, not a hamza: «الآخرة» is matched loose and meets «ٱلْـَٔاخِرَةِ».

Uthmani spellings that differ from modern spelling (a word written without an alef that modern
spelling has, for example) are NOT rewritten: the engine does not guess spellings.
"""
from __future__ import annotations

import re
import unicodedata

NORMALIZATION_VERSION = 4
LEVELS = ("strict", "loose")

_MARKS = "\u0610-\u061A\u064B-\u0653\u0656-\u065F\u0670\u06D6-\u06ED\u0640"
_SEATED = re.compile("[\u0627\u0648\u064A\u0649]([\u064B-\u0653\u0656-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]*)[\u0654\u0655]")
# (any combining mark other than the hamza signs may stand between the seat and the sign after NFD reordering,
#  e.g. the small low meem U+06ED, class 220, sorts before U+0654, class 230, in 52:21 «ٱمْرِئٍۭ»)
_HAMZA_SIGN = re.compile("[\u0654\u0655]")
_STRIP = re.compile(f"[{_MARKS}]")
_LETTERS = str.maketrans({"\u0671": "\u0627", "\u0649": "\u064A"})
HAMZA_CHARS = frozenset("\u0621\u0654\u0655")
_WORD = re.compile(r"\S+")
# Query words: runs of letters/digits after normalisation. Anything else separates words, as it does
# for the FTS5 unicode61 tokenizer, so that match spans and FTS hits agree (e.g. "a-b" = "a b").
QUERY_SPLIT = re.compile(r"[\W_]+")


def normalize(text: str, level: str = "loose") -> str:
    """Return the normalised form of a word or phrase at ``level`` ('strict' or 'loose')."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}")
    t = unicodedata.normalize("NFD", text)
    if level == "strict":
        t = _SEATED.sub("\u0621\\1", t)
        t = _HAMZA_SIGN.sub("\u0621", t)
    else:
        t = _HAMZA_SIGN.sub("", t).replace("\u0621", "")
    return " ".join(_STRIP.sub("", t).translate(_LETTERS).split())


def has_hamza(text: str) -> bool:
    return any(c in HAMZA_CHARS for c in unicodedata.normalize("NFD", text))


def level_of(word: str) -> str:
    return "strict" if has_hamza(word) else "loose"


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


def query_words(text: str, level: str) -> list[str]:
    """Normalise a query and split it into words the way the index tokenizer does."""
    return [w for w in QUERY_SPLIT.split(normalize(text, level)) if w]


def exact_form(text: str) -> tuple[str, list[int]]:
    """NFD + canonical mark order, with a map from each output position to its index in ``text``.

    Used by exact search: two strings that differ only in composition (أ vs ا+U+0654) or in the order
    of marks on a letter give the same exact form.
    """
    chars, origin = [], []
    for i, ch in enumerate(text):
        for d in unicodedata.normalize("NFD", ch):
            chars.append(d)
            origin.append(i)
    out, omap, k = [], [], 0
    while k < len(chars):
        j = k + 1
        while j < len(chars) and unicodedata.combining(chars[j]):
            j += 1
        # keep the base, sort its marks (stable) by combining class
        idx = [k] + sorted(range(k + 1, j), key=lambda m: unicodedata.combining(chars[m])) \
            if not unicodedata.combining(chars[k]) else sorted(range(k, j), key=lambda m: unicodedata.combining(chars[m]))
        out.extend(chars[m] for m in idx)
        omap.extend(origin[m] for m in idx)
        k = j
    return "".join(out), omap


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
