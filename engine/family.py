# SPDX-License-Identifier: MIT
"""Family search: ranked any-word search that also finds related forms of a word («صبر»: الصابرين, اصبروا).

    python3 -m engine.family "ما جزاء الصابرين؟"
    python3 -m engine.family "الصلاة" --limit 5 --json

Every word of the text is first written in modern spelling (``modern_form``) and then compared with the query's words at
three levels, each looser than the one before (LEVELS):

* ``word``      the same word, without vowels and hamza;
* ``stem``      the same after attached particles and one common ending are taken off;
* ``skeleton``  the same after the long vowels inside the stem are left out too (``skeleton``).

The score is BM25 (K1, B) summed over the three levels, so a closer form, which matches at more levels, counts more. Question
words are left out as in ``engine.rank``. This is letter work, not morphology: it has no dictionary and no roots. It joins
unrelated words that happen to share letters, and misses related words that do not. Each match says how it was found (``how``).

The affix list, the levels and the numbers were chosen by an AI agent on question sets (engine/FAMILY.md), not by a linguist.

``family_search`` returns the shape of ``search.search`` with ``mode`` "family" and the fields in RESPONSE_KEYS,
RESULT_KEYS and MATCH_KEYS. The ayah is always verbatim. Scores are rounded to SCORE_DIGITS before sorting; equal
scores stand in mushaf order. ``validate_family`` recomputes the whole answer from the verified text without the index.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import re
import sqlite3
import sys
import threading
import unicodedata
import weakref
from collections import defaultdict
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import search as _search, spelling as _sp  # noqa: E402
from .normalize import level_of, normalize, query_words, tokens  # noqa: E402

FAMILY_VERSION = 1
SCORE_DIGITS = 4
MAX_WORDS = 100
K1, B = 1.2, 0.2
LEVELS = ("word", "stem", "skeleton")          # closest first
FAMILY_NOTICE = ("DERIVED: family mode compares words after removing common Arabic prefixes, endings and long vowels, by rules "
                 "made by an AI agent and not reviewed by a linguist. It joins some unrelated words and misses some related "
                 "ones. score is lexical closeness, not relevance, authority or meaning, and total_ayat is NOT a count of a word.")
RESPONSE_KEYS = frozenset({"query", "query_norm", "mode", "ranked", "derived", "family_version", "match_level", "word_levels",
                           "ignored_words", "only_stopwords", "unmatchable_words", "total_ayat", "offset", "results",
                           "family_notice", "notice"})
RESULT_KEYS = frozenset({"ref", "surah", "ayah", "text_original", "text_sha256", "matches", "rank", "score",
                         "matched_words_norm", "derived"})
MATCH_KEYS = frozenset({"start", "end", "form_original", "how"})

ARTICLES = ("وبال", "وال", "فال", "بال", "كال", "ولل", "فلل", "ال", "لل")
PARTICLES = ("و", "ف", "ب", "ل", "ك", "ا", "وب", "ول", "وك", "فب", "فل", "فك", "وا", "فا")      # alef: the wasla of a verb
SUFFIXES = ("كموه", "تموه", "هما", "كما", "تما", "وها", "ناه", "هم", "هن", "كم", "كن", "نا", "ها", "ات", "ون", "ين", "ان",
            "وا", "تم", "ية", "ه", "ة", "ي", "ا", "ك", "ت")
MIN_STEM = 3

# What the spelling rules give -> what people write: these words keep their short spelling. Also after one attached letter.
SHORT = {"هاذا": "هذا", "هاذه": "هذه", "هاذان": "هذان", "هاؤلاء": "هؤلاء", "ذالك": "ذلك", "ذالكم": "ذلكم", "ذالكما": "ذلكما",
         "ذالكن": "ذلكن", "كذالك": "كذلك", "كذالكم": "كذلكم", "لاكن": "لكن", "لاكنا": "لكنا", "لاكنه": "لكنه",
         "لاكنهم": "لكنهم", "لاكنكم": "لكنكم", "لاكني": "لكني", "أولائك": "أولئك", "أولائكم": "أولئكم", "إلاه": "إله",
         "إلاهكم": "إلهكم", "إلاهنا": "إلهنا", "إلاهك": "إلهك", "إلاهه": "إلهه", "إلاهين": "إلهين", "إلاها": "إلها",
         "الرحمان": "الرحمن", "للرحمان": "للرحمن", "هاكذا": "هكذا", "أهاكذا": "أهكذا"}
_ATTACHED = "وفبلكأ"
_ASKING = "\u0623\u064E\u0621"      # the question hamza before another one


_MARKS = re.compile("[\u064B-\u0652\u0656-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]")


def _seat_hamza(text: str) -> str:
    """Drop vowels and Quranic signs, and give a hamza written without a letter the seat everyday spelling uses."""
    text = _MARKS.sub("", unicodedata.normalize("NFD", text)).replace(_sp.MADDAH, "")
    free = _sp.TATWEEL + _sp.HAMZA_ABOVE
    text = re.sub(f"(?<!{_sp.YEH}){free}{_sp.ALEF}", "\u0622", text)             # الآخرة, but شيئا
    text = unicodedata.normalize("NFC", text.replace(free, "\u0626"))
    return text.replace(_sp.ALEF + _sp.ALEF, _sp.ALEF)


def _pick(units: list, i: int, seat: bool) -> str:
    """One spelling of a unit: the last rule that fits, but the alef of استيأس before the yeh of كهيئة (kept before teh and alef)."""
    base, options = units[i][0], _sp._options(units, i)
    if seat and 0 < i < len(units) - 1 and base == _sp.HAMZA and _sp.HAMZA_ABOVE in units[i - 1][1]:
        letter = _sp._hamza_seat(units, i)      # أَءِذَا: أئذا. engine.spelling leaves it out, because أينا is also another word
        if letter != _sp.ALEF:
            return letter + units[i][1]
    texts = [t for t, rule in options if rule != "silent_final_alef" and (seat or (base, rule) != (_sp.HAMZA, "hamza_seat"))]
    seats = [t for t, rule in options if rule == "hamza_seat"]
    if len(seats) == 2 and units[i + 1:] and units[i + 1][0] not in (_sp.MARBUTA, _sp.ALEF):
        return seats[0]
    return texts[-1]


def modern_form(form: str, seat: bool = True) -> str:
    """One modern spelling of a verbatim word (sometimes two words): every rule of engine.spelling that fits is applied.

    For comparison only, never for display. Without ``seat``, a hamza the text writes on the line stays there (يستهزءون).
    """
    listed = _sp._exception(form)
    if listed:
        return " ".join(listed)
    units, head = _sp._units(form), ""
    lead = 1 if units[0] == (_sp.WAW, _sp.FATHA) else 0
    if len(units) > lead + 2 and units[lead] == (_sp.YEH, _sp.FATHA) and units[lead + 1][0] == _sp.TATWEEL and \
            _sp.DAGGER in units[lead + 1][1]:
        head, units = (_sp.WAW if lead else "") + _sp.YEH + _sp.ALEF + " ", units[lead + 2:]
    text = "".join(_pick(units, i, seat) for i in range(len(units)))
    if len(units) > 2 and units[-1] == (_sp.ALEF, "\u06DF") and units[-2][0] == _sp.WAW and _sp.HAMZA_ABOVE in units[-2][1] and \
            _sp.DAMMA not in units[-3][1]:      # ٱلْمَلَؤُا۟, جَزَٰٓؤُا۟: only the hamza is said, today الملأ, جزاء (not ٱمْرُؤٌا۟)
        long = _sp.DAGGER in units[-3][1] or units[-3][0] == _sp.ALEF
        text = "".join(_pick(units, i, seat) for i in range(len(units) - 2)) + (_sp.HAMZA if long else _sp.ALEF + _sp.HAMZA_ABOVE)
    if _sp._WASL_ALEF.match(form):
        text = text[:2] + _sp.ALEF + text[2:]
    text = _seat_hamza(text)
    plain = normalize(text, "strict")
    for word, attached in ((plain, ""), (plain[1:], plain[:1])):
        if word in _SHORT and (not attached or attached in _ATTACHED):
            text = attached + _SHORT[word]
    return head + text      # with its hamza seats: a word already normalised for hamza would lose the alef under it


_SHORT = {normalize(k, "strict"): v for k, v in SHORT.items()}


def written(word: str) -> str:
    """A word without vowels and hamza, but with its small alef kept as a sign: ٱلْقِيَـٰمَةِ is then not القيمة."""
    return normalize(word.replace(_sp.DAGGER, "|"), "loose")


STOP = "stop"      # where a table keeps function words; looked up only if the query has no other word


def ending(word: str) -> str:
    """A hamza-insensitive word without one common ending, if MIN_STEM letters stay."""
    for s in SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= MIN_STEM:
            return word[:-len(s)]
    return word


def skeleton(stem: str) -> str:
    """A stem without the long vowels between its first and last letter, if MIN_STEM letters stay."""
    short = stem[:1] + re.sub("[اوي]", "", stem[1:-1]) + stem[-1:]
    return short if len(short) >= MIN_STEM else stem


# How a vowelled word shows what is attached to it. The verbatim text is vowelled, so كِتَاب keeps its first letter
# (the particle would be كَ) and أَلْوَاح its first two (the article begins with alef wasla).
_F, _K = _sp.FATHA, _sp.KASRA
_ARTICLE = re.compile(f"(?:[وف]{_F})?(?:(?:ب{_K}|ك{_F})?{_sp.WASLA}ل|ل{_K}ل)")
_PARTICLES = re.compile(f"([وف]{_F})?(ب{_K}|ك{_F}|ل[{_F}{_K}])?({_sp.WASLA})?")

# A preposition puts its noun in the genitive, so لِبَاسٌ and بَلَـٰغًا begin with a root letter
# (not لَرَحْمَةً: that lam only stresses).
_ROOT_LETTER = re.compile(f"(?:[بك]|ل(?!{_F})).*[\u064B\u064C][^\u0621-\u064A]*{_sp.ALEF}?$")


def _cuts(word: str, form: str) -> tuple[list[str], bool]:
    """What ``word``, the modern spelling of the verbatim ``form``, may be without its particles: most taken off first, the
    word itself last. The flag says that the first reading is certain, because an article or an alef wasla shows it."""
    marked = unicodedata.normalize("NFD", form)
    if _ARTICLE.match(marked):
        for p in ARTICLES:
            if word.startswith(p) and len(word) - len(p) >= 2:      # certain, so a short word may be left: ٱلْمَآءِ
                rest = word[len(p):]
                return ["لله" if rest in ("له", "لهم") else rest], True      # الله, اللهم: not the pronoun in لَهُۥ
    lead, second, wasla = (bool(g) for g in _PARTICLES.match(marked).groups())
    if _ROOT_LETTER.match(marked) and not lead:
        return [word], True
    sizes = {0, lead + second + wasla} | ({1} if lead else set())
    out = [word[n:] for n in sorted(sizes, reverse=True) if n == 0 or len(word) - n >= MIN_STEM]
    return out, wasla and not lead and not second and len(out) > 1


# Function and framing words left out besides engine.assistant's. Names and nouns (الله, النبي) are not in the list.
_MORE = ("الذين", "اللاتي", "اللذين", "المذكورة", "المذكور", "إن", "أن", "بعد", "بين", "قبل", "تعالى", "سبحانه", "سيدنا", "تلك",
         "ذلك", "هذا", "هذه", "حكم", "قصة", "قد", "كان", "كانت", "كل", "لا", "لم", "لن", "مع", "هم", "هما")
_MORE_STOP = frozenset(normalize(w, "strict") for w in _MORE)
_PASTED_STOP = frozenset(written(w) for w in ("سُبْحَـٰنَهُۥ", "تَعَـٰلَىٰ", "قَـٰلَ"))      # their letters alone are other words


def _is_stopword(word: str) -> bool:
    from .assistant import _is_stopword as stop   # imported here, so that engine.assistant may itself use this module
    return stop(word) or normalize(word, "strict") in _MORE_STOP


class _Table:
    """Which ayat hold which terms, for a text given as (ayah number, its verbatim word forms)."""

    def __init__(self, ayat) -> None:
        self.ayat_of: dict[str, dict[int, int]] = defaultdict(dict)       # verbatim form -> ayah -> times
        self.forms_of: dict[tuple[str, str], list[str]] = defaultdict(list)   # (level, term) -> forms, repeated if twice in one
        self.length: dict[int, int] = {}
        ayat = [(i, list(forms)) for i, forms in ayat]
        words: dict[str, list[tuple[str, bool]]] = {}      # verbatim form -> its modern words; is it a function word
        on_line: dict[str, str] = {}      # verbatim form -> its modern word with the hamza on the line, if that differs
        cuts: dict[tuple[str, str], tuple[list[str], bool]] = {}
        for form in sorted({f for _, forms in ayat for f in forms}):
            words[form] = [(normalize(w, "loose"), _is_stopword(w)) for w in modern_form(form).split()]
            other = normalize(modern_form(form, seat=False), "loose") if _sp.HAMZA in form[1:] else words[form][0][0]
            if len(words[form]) == 1 and not words[form][0][1] and other != words[form][0][0]:
                on_line[form] = other      # its stem is that of يستهزئ, the stem of يستهزئون another
            for w, stop in [*words[form], *((w, False) for w in [other] if form in on_line)]:
                if not stop:
                    cuts[form, w] = _cuts(w, form) if len(words[form]) == 1 else ([w], True)
        # Stems seen without any doubt. A particle is taken off a word only if one of these is left.
        known = {ending(c[0]) for c, sure in cuts.values() if sure or len(c) == 1}
        self.stems: set[str] = set()
        seen: dict[str, dict[str, int]] = defaultdict(dict)      # modern word -> its stems -> number of forms
        for form in words:
            for w, stop in [*words[form], *((w, False) for w in [on_line.get(form)] if w)]:
                if stop:      # kept apart, so that ماء does not find ما, and not counted in the length of the ayah
                    self.forms_of[STOP, w].append(form)
                    continue
                stems = [ending(c) for c in cuts[form, w][0]]
                stem = stems[0] if cuts[form, w][1] else next((x for x in (stems[-1], *stems) if x in known), stems[-1])
                self.stems.add(stem)
                seen[w][stem] = seen[w].get(stem, 0) + 1
                for level, term in zip(LEVELS, (w, stem, skeleton(stem))):
                    if form not in on_line or form not in self.forms_of[level, term]:      # one word, two spellings
                        self.forms_of[level, term].append(form)
        self.usual = {w: max(sorted(found), key=found.get) for w, found in seen.items()}
        # The other spellings of one word that modern mode accepts (الرحمان), at the closest level only. Two are left out: an
        # ending the text omits (عَذَابِ for عذابي), if the form also stands where nothing is omitted, and the letters of the
        # mushaf, if they spell another word of the text (ٱلْقِيَـٰمَة is not القيمة), unless only a hamza differs (أَءِلَـٰهٌ).
        single = {ws[0][0] for ws in words.values() if len(ws) == 1}      # not the ابن of يَبْنَؤُمَّ, which is ٱبْن otherwise
        others: dict[str, dict[str, int]] = defaultdict(dict)
        places: dict[str, int] = defaultdict(int)
        for _, forms in ayat:
            for form in set(forms):
                places[form] += form in _sp._ENDINGS
        for form, ws in words.items():
            if len(ws) > 1 or ws[0][1]:
                continue
            readings = _sp.segmentations(form)
            if form in _sp._ENDINGS and places[form] != len(_sp._ENDINGS[form][2]):
                readings.pop()
            rasm = normalize(form, "loose")
            for w in sorted({k for parts in readings if len(parts) == 1 for level, k in parts[0] if level == "loose"}):
                if (w != rasm or w not in single or form.startswith(_ASKING)) and form not in self.forms_of.get(("word", w), ()):
                    self.forms_of["word", w].append(form)
                if w not in self.usual:
                    stem = max(sorted(seen[ws[0][0]]), key=seen[ws[0][0]].get)
                    others[w][stem] = others[w].get(stem, 0) + 1
        self.stem_of_other = {w: max(sorted(found), key=found.get) for w, found in others.items()}
        # The rasm of the text -> the modern word, for a query typed as the mushaf writes it (الصلوة, العلمين).
        self.modern_of = {normalize(form, "loose"): ws[0][0] for form, ws in words.items() if len(ws) == 1 and not ws[0][1]}
        # The same for a word pasted with its small alef, which says more than the letters alone (ٱلْقِيَـٰمَةِ), function words
        # and joined words (يَـٰقَوْمِ) included.
        self.pasted = {written(form): [w for w in ws if not w[1]] or ws for form, ws in words.items() if _sp.DAGGER in form}
        size = {form: sum(not stop for _, stop in ws) for form, ws in words.items()}
        for i, forms in ayat:
            n = 0
            for form in forms:
                n += size[form]
                at = self.ayat_of[form]
                at[i] = at.get(i, 0) + 1
            self.length[i] = n
        self.average = sum(self.length.values()) / max(len(self.length), 1) or 1.0

    def _terms(self, words: list[str], only_stop: bool, marked: dict[str, list[str | None]]) -> list[tuple[str, str, str]]:
        """(level, query word, term to look up), closest level first. ``marked`` has every way a word was typed: with a
        small alef (``written``), or None. كُتِبَ and كِتَـٰبٌ are one word without vowels, but two questions."""
        terms = []
        for w, key in dict.fromkeys((w, key) for w in words for key in marked.get(w, [None])):
            if key in self.pasted:
                read = self.pasted[key]
            elif only_stop and (STOP, w) in self.forms_of:      # القرآن is a stop word by its strict form only
                read = [(w, True)]
            else:
                read = [(w if w in self.usual else self.modern_of.get(w, w), False)]
            for m, stop in read:
                stem = self.stem_of(m)
                terms += [(STOP, w, m)] if stop else [("word", w, m), ("stem", w, stem), ("skeleton", w, skeleton(stem))]
        return sorted(terms, key=lambda t: (STOP, *LEVELS).index(t[0]))

    def stem_of(self, word: str) -> str:
        """The stem of a query word: the one it has in the text, if the word stands there. Otherwise, as it has no vowels to
        go by, the first reading that is a stem of the text, beginning with nothing taken off."""
        if word in self.usual:
            return self.usual[word]
        if word in self.stem_of_other:
            return self.stem_of_other[word]
        heads = [p for p in ("", *ARTICLES, *PARTICLES) if word.startswith(p) and
                 (not p or len(word) - len(p) >= (2 if p in ARTICLES else MIN_STEM))]
        readings = [ending(word[len(p):]) for p in heads]
        return next((x for x in readings if x in self.stems), readings[0])

    def order(self, words: list[str], only_stop: bool = False, marked: dict[str, list[str | None]] = {}) -> list[tuple[float, int]]:
        """(minus score, ayah) of every ayah with a term of the query, closest first."""
        sums: dict[int, float] = defaultdict(float)
        for level, term in dict.fromkeys((level, term) for level, _, term in self._terms(words, only_stop, marked)):
            times: dict[int, int] = defaultdict(int)
            for form in self.forms_of.get((level, term), ()):
                for i, n in self.ayat_of[form].items():
                    times[i] += n
            idf = math.log(1 + (len(self.length) - len(times) + 0.5) / (len(times) + 0.5))
            for i, n in times.items():
                sums[i] += idf * n * (K1 + 1) / (
                    n + K1 * (1 - B + B * self.length[i] / self.average))
        return sorted((round(-v, SCORE_DIGITS), i) for i, v in sums.items())

    def matched(self, words: list[str], only_stop: bool = False,
                marked: dict[str, list[str | None]] = {}) -> dict[str, tuple[str, frozenset[str]]]:
        """Verbatim form -> how it matches (the closest level) and the query words it matches."""
        how: dict[str, str] = {}
        by: dict[str, set[str]] = defaultdict(set)
        for level, w, term in self._terms(words, only_stop, marked):
            for form in self.forms_of.get((level, term), ()):
                how.setdefault(form, "word" if level == STOP else level)
                by[form].add(w)
        return {f: (h, frozenset(by[f])) for f, h in how.items()}


_tables: "weakref.WeakKeyDictionary[object, _Table]" = weakref.WeakKeyDictionary()     # of verified texts
_index_tables: dict[tuple, _Table] = {}                                                # the newest index only
_lock = threading.Lock()


def index_table(con: sqlite3.Connection) -> _Table:
    """The table of this index, built on first use (about a second) and shared by later connections to the same text.

    The index is recognised by the digests it states, not by its content: a program that opens altered copies must open them
    with verify="full", as the API does."""
    ident = (*con.execute("SELECT group_concat(value, ' ') FROM (SELECT value FROM meta WHERE key IN "
                          "('ayah_text_sha256', 'normalization_version', 'source_sha256') ORDER BY key)").fetchone(),
             *con.execute("SELECT count(*) FROM token").fetchone())
    with _lock:      # one builder at a time
        if ident not in _index_tables:
            forms: dict[int, list[str]] = {i: [] for i, in con.execute("SELECT id FROM ayah ORDER BY id")}
            for i, form in con.execute("SELECT ayah_id, form_original FROM token WHERE kind = 'word' ORDER BY ayah_id, idx"):
                forms[i].append(form)
            table = _Table(forms.items())
            _index_tables.clear()
            _index_tables[ident] = table
        return _index_tables[ident]


def text_table(src) -> _Table:
    """The table of an engine.assistant.VerifiedText, computed from its verbatim ayat and kept while it lives."""
    with _lock:
        if src not in _tables:
            _tables[src] = _Table((i, [t[2] for t in tokens(src.ayat[key][0]) if t[5] == "word"])
                                  for i, key in enumerate(sorted(src.ayat), 1))
        return _tables[src]


def _request(query: str, limit: int | None, offset: int) -> tuple[list[str], dict, dict[str, list[str | None]]]:
    """The words to look up, every response field that follows from the query alone, and for each word the ways it was
    typed (see ``_Table._terms``); SearchError if refused."""
    _search.check_page(limit, offset)
    query = query.strip()
    if not query:
        raise _search.SearchError("empty query")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as e:
        raise _search.SearchError("query is not valid Unicode text") from e
    marked: dict[str, list[str | None]] = {}
    asked: dict[str, bool] = {}      # word without hamza -> is it a question word wherever it stands
    for part in _search.query_parts(query):
        strict = query_words(unicodedata.normalize("NFD", part), "strict")
        loose = query_words(part, "loose")
        for k, w in enumerate(loose):
            stop = _is_stopword(strict[k] if len(strict) == len(loose) and level_of(part) == "strict" else w)
            key = written(part) if len(loose) == 1 and _sp.DAGGER in part else None
            asked[w] = asked.get(w, True) and (stop or key in _PASTED_STOP)
            marked.setdefault(w, []).append(key)
    if not asked:
        raise _search.SearchError("query has no searchable letters after normalisation")
    if len(asked) > MAX_WORDS:
        raise _search.SearchError(f"more than {MAX_WORDS} different words in a family query")
    usable = [w for w in asked if _search.INDEX_WORD.fullmatch(w)]
    words = [w for w in usable if not asked[w]]
    only_stop = bool(usable) and not words
    words = words or usable
    level = _search.LEVEL_NAME["loose"]
    return words, {"query": query, "query_norm": " ".join(words) or None, "mode": "family", "ranked": True, "derived": True,
                   "family_version": FAMILY_VERSION, "match_level": level if words else None,
                   "word_levels": [{"word": w, "level": level} for w in words],
                   "ignored_words": [] if only_stop else [w for w in usable if asked[w]], "only_stopwords": only_stop,
                   "unmatchable_words": [w for w in asked if w not in usable],
                   "family_notice": FAMILY_NOTICE, "notice": _search.DERIVED_NOTICE}, marked


def _result(key: tuple[int, int], text: str, digest: str, spans, found: dict, words: list[str], n: int, minus: float) -> dict:
    matches = [{"start": s, "end": e, "form_original": f, "how": found[f][0]} for s, e, f in spans if f in found]
    hit = set().union(*(found[m["form_original"]][1] for m in matches)) if matches else set()
    return {"ref": f"{key[0]}:{key[1]}", "surah": key[0], "ayah": key[1], "text_original": text, "text_sha256": digest,
            "matches": matches, "rank": n, "score": 0.0 - minus, "matched_words_norm": [w for w in words if w in hit],
            "derived": True}


def _page(order: list, limit: int | None, offset: int) -> list:
    return list(enumerate(order[offset:offset + limit if limit is not None else None], offset + 1))


def family_search(con: sqlite3.Connection, query: str, limit: int | None = 20, offset: int = 0) -> dict:
    """Ayat with a word of the query or a related form, closest first (see module docstring). ``limit`` None = all."""
    words, fields, marked = _request(query, limit, offset)
    table = index_table(con)
    order, found = (find(words, fields["only_stopwords"], marked) for find in (table.order, table.matched))
    results = []
    for n, (minus, i) in _page(order, limit, offset):
        s, a, text, digest = con.execute("SELECT surah, ayah, text_original, text_sha256 FROM ayah WHERE id = ?", (i,)).fetchone()
        spans = con.execute("SELECT start, end, form_original FROM token WHERE ayah_id = ? AND kind = 'word' ORDER BY idx", (i,))
        results.append(_result((s, a), text, digest, spans, found, words, n, minus))
    return {**fields, "total_ayat": len(order), "offset": offset, "results": results}


def validate_family(src, payload: object, query: str, limit: int | None = 20, offset: int = 0) -> list[str]:
    """Problems of a ``family_search(con, query, limit, offset)`` response; an empty list means valid.

    ``src`` is an engine.assistant.VerifiedText, or a connection to the index (slow). The verified text gives
    the whole expected answer, which is compared in value and type, so a wrong, missing, extra or misplaced ayah, span or label is
    refused. It shares the word rules and the formula with family_search: it cannot say whether those rules are good ones.
    """
    from .assistant import _source
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        return ["family: keys differ from the family-search schema"]
    try:
        words, fields, marked = _request(query, limit, offset)
    except _search.SearchError as e:
        return [f"family: family search refuses this request: {e}"]
    src = _source(src)
    table = text_table(src)
    order, found = (find(words, fields["only_stopwords"], marked) for find in (table.order, table.matched))
    want = {**fields, "total_ayat": len(order), "offset": offset}
    errors = [f"family: {k} is not the expected value" for k, v in want.items() if not _sp._same(payload[k], v)]
    results, page, refs = payload["results"], _page(order, limit, offset), sorted(src.ayat)
    if not isinstance(results, list) or len(results) != len(page):
        return errors + ["family: results is not a list of the expected length"]
    for r, (n, (minus, i)) in zip(results, page):
        text, digest = src.ayat[refs[i - 1]]
        row = _result(refs[i - 1], text, digest, [t[:3] for t in tokens(text)], found, words, n, minus)
        if not isinstance(r, dict) or set(r) != RESULT_KEYS:
            errors.append(f"family.results[{n - offset - 1}]: keys differ from the family-search schema")
            continue
        errors += [f"family.results[{n - offset - 1}]: {k} is not the expected value" for k in sorted(row)
                   if not _sp._same(r[k], row[k])]
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Ranked search that also finds related word forms (derived, verbatim results).")
    ap.add_argument("query")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        with contextlib.closing(_search.open_index(args.index)) as con:
            res = family_search(con, args.query, args.limit, args.offset)
    except _search.SearchError as e:
        print("ERROR:", e)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"{res['total_ayat']} ayat with a word of the query or a related form: {res['query_norm'] or '(no searchable word)'}")
    for r in res["results"]:
        print(f"{r['rank']}\t{r['ref']}\t{r['score']:.{SCORE_DIGITS}f}\t{r['text_original']}")
    print(f"# {res['family_notice']}")
    print(f"# {res['notice']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
