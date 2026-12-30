# SPDX-License-Identifier: MIT
"""Modern-spelling search: an optional, separate mode for queries typed in everyday Arabic spelling.

    python3 -m engine.spelling الصلاة                          # finds ٱلصَّلَوٰةَ
    python3 -m engine.spelling "يا أيها الذين آمنوا" --phrase   # finds يَـٰٓأَيُّهَا ٱلَّذِينَ ءَامَنُوا۟
    python3 -m engine.spelling السماوات --json

The Uthmani rasm writes many words without letters that modern spelling has. Word mode does not guess, so
such queries find nothing there. This module derives, for every distinct word form of the index, the
modern spellings that a small set of documented rules gives (RULES below, engine/SPELLING.md), and matches
the query against those as well as against the form word mode uses. search.MODES, the index, its schema,
its lock and the normalisation are unchanged; the keys exist in memory only.

Contract: ``spelling_search`` returns the shape of ``search.search`` with ``mode`` "modern", ``derived``
true, ``spelling_notice``, and the rules that matched, per result and per match. The ayah is always
verbatim and every span points into it. Everything word mode finds is also found here (rule ``as_written``);
``exact_word_total_ayat`` gives word mode's own count beside the wider one.

Cost: the key table is a pure function of the word forms. It is built on first use (about a second) and
kept for the process, for at most CACHE_SIZE different indexes, keyed by the index's text digest,
normalisation version and token count (sqlite3 connections cannot carry a weak reference, and the API opens
one per request). Hits are always read from the caller's connection, so a stale table could only miss, never
invent, a match. A query is limited to MAX_WORDS words.

The rules and the exception list were written by an AI agent from the forms in the Tanzil text. They have
not been reviewed by a linguist or a scholar of the Quranic orthography.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
import sqlite3
import sys
import threading
import unicodedata
import weakref
from collections import OrderedDict, defaultdict
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import search as _search  # noqa: E402
from .assistant import VerifiedText, _source, validate_citations  # noqa: E402
from .normalize import level_of, normalize, query_words  # noqa: E402

SPELLING_VERSION = 1
MAX_WORDS = 200    # the longest ayah has fewer words; also far below SQLite's expression depth limit
CACHE_SIZE = 2
LEVELS = ("strict", "loose")
AS_WRITTEN = "as_written"

RULES = {
    AS_WRITTEN: "the form word mode matches; no spelling rule used",
    "dagger_alef": "a dagger alef (U+0670) is written as a full alef",
    "alef_seat": "an unvowelled waw, or a yeh inside the word, that only carries a dagger alef is written as alef",
    "silent_letter": "a letter marked silent (U+06DF) is left out",
    "silent_final_alef": "the silent alef after a final waw is left out",
    "small_letter": "a small waw, yeh or noon that stands for a letter is written in full",
    "small_seen": "a sad with a small seen above (U+06DC) or below (U+06E3) is written as seen",
    "double_lam": "alef wasla + one doubled lam is written with two lams (not in the relative pronouns that keep one)",
    "plural_alef": "a final waw after hamza gets the silent alef of the plural",
    "open_teh": "an open teh ending one of the listed nouns is written as teh marbuta",
    "wasl_alef": "the alef of the imperative of 'ask', absent after waw or feh, is written",
    "vocative_split": "the vocative joined to its word is written as a separate word",
    "exception": "a single form from the exception list",
    "query_madda": "query side: alef madda is read as hamza + alef",
    "query_hamza_omitted": "query side: one bare alef is read as a hamza (or hamza + alef) the user left out; only if nothing else matches",
}
SPELLING_NOTICE = ("DERIVED: modern mode matches modern spellings computed from the Uthmani word forms by rules made by "
                   "an AI agent, not reviewed by a linguist. It can match a different word that has the same modern "
                   "spelling, and it misses spellings no rule covers. total_ayat is NOT an exact-word count; see "
                   "exact_word_total_ayat.")

ALEF, WAW, YEH, MAKSURA, TATWEEL, HAMZA = "\u0627", "\u0648", "\u064A", "\u0649", "\u0640", "\u0621"
WASLA, LAM, TEH, MARBUTA, HEH, SAD, SEEN, NOON = (
    "\u0671", "\u0644", "\u062A", "\u0629", "\u0647", "\u0635", "\u0633", "\u0646")
FATHA, DAMMA, KASRA, SHADDA, SUKUN, MADDAH, HAMZA_ABOVE = "\u064E", "\u064F", "\u0650", "\u0651", "\u0652", "\u0653", "\u0654"
DAGGER, SILENT = "\u0670", "\u06DF"
SMALL_SEEN = frozenset("\u06DC\u06E3")     # above (2:245, 7:69) and below (52:37)
SMALL_WAW, SMALL_YEH, SMALL_HIGH_YEH, SMALL_NOON = "\u06E5", "\u06E6", "\u06E7", "\u06E8"
_VOWELLED = frozenset("\u064B\u064C\u064D\u064E\u064F\u0650\u0652")

# Nouns that the text writes at least once with an open teh where modern spelling has teh marbuta
# (loose forms, without an attached و ف ب ل). A closed list: feminine verbs end in the same letters,
# so no general rule separates them. Only a final teh carrying a vowel (not sukun) is considered.
OPEN_TEH = frozenset(("رحمت", "نعمت", "سنت", "لعنت", "كلمت", "غيبت", "فطرت", "شجرت", "معصيت", "ابنت", "امرات",
                      "بقيت", "قرت", "جنت", "بينت", "جملت", "مرضات"))

# Exceptions: (verbatim form, modern spelling as separate words, reason). Every form is a word of the text.
_FINAL_YEH = "modern spelling ends in alef maksura, this rasm in alef"
_YUHYI = "modern spelling writes both yehs; here the second is neither written nor marked"
_IBN = "modern spelling drops the alef between two names; applied to every place, since names are not recognised"
EXCEPTIONS = (
    ("رَءَا", "رأى", _FINAL_YEH), ("رَّءَا", "رأى", _FINAL_YEH), ("وَرَءَا", "ورأى", _FINAL_YEH),
    ("وَنَـَٔا", "ونأى", _FINAL_YEH), ("تَرَٰٓءَا", "تراءى", _FINAL_YEH), ("لَدَا", "لدى", _FINAL_YEH),
    ("ٱلْأَقْصَا", "الأقصى", _FINAL_YEH), ("أَقْصَا", "أقصى", _FINAL_YEH), ("طَغَا", "طغى", _FINAL_YEH),
    ("تَتْرَا", "تترى", _FINAL_YEH),
    ("يُحْىِ", "يحيي", _YUHYI), ("وَيُحْىِ", "ويحيي", _YUHYI), ("تُحْىِ", "تحيي", _YUHYI),
    ("وَأُحْىِ", "وأحيي", _YUHYI), ("نُحْىِ", "نحيي", _YUHYI), ("لَمُحْىِ", "لمحيي", _YUHYI),
    ("ٱبْنَ", "بن", _IBN), ("ٱبْنِ", "بن", _IBN), ("ٱبْنُ", "بن", _IBN),
    ("أَيُّهَ", "أيها", "final alef not written"),
    ("سَعَوْ", "سعوا", "alef of the plural not written"), ("وَعَتَوْ", "وعتوا", "alef of the plural not written"),
    ("لْـَٔيْكَةِ", "الأيكة", "the article's alef is not written"),
    ("لَتَّخَذْتَ", "لاتخذت", "alef not written after the lam"),
    ("بِأَييِّكُمُ", "بأيكم", "second yeh not written in modern spelling"),
    ("ءَا۬عْجَمِىٌّ", "أأعجمي", "the second hamza is written as a plain alef"),
    ("يَبْنَؤُمَّ", "يا ابن أم", "three words joined in one"),
    ("هَـٰٓأَنتُمْ", "ها أنتم", "two words joined in one"),
    ("وَأَلَّوِ", "وأن لو", "two words joined in one"),
)


def _nfd(text: str) -> str:
    return unicodedata.normalize("NFD", text)


def _exception(form: str) -> tuple[str, ...]:
    """The modern words listed for a form. The maddah sign only lengthens before a hamza in the next word, so
    رَءَآ (11:70) is the listed رَءَا."""
    return _EXCEPTIONS.get(_nfd(form).replace(MADDAH, ""), ())


_EXCEPTIONS = {_nfd(f).replace(MADDAH, ""): tuple(m.split()) for f, m, _ in EXCEPTIONS}
_WASL_ALEF = re.compile(f"^[\u0648\u0641]{FATHA}{SEEN}{SUKUN}{TATWEEL}{FATHA}{HAMZA_ABOVE}{LAM}")

Units = list[tuple[str, str]]


def _units(form: str) -> Units:
    """The form in NFD as (base character, its marks) pairs."""
    out: Units = []
    for ch in _nfd(form):
        if unicodedata.combining(ch) and out:
            out[-1] = (out[-1][0], out[-1][1] + ch)
        else:
            out.append((ch, ""))
    return out


def _is_open_teh_noun(units: Units) -> bool:
    if units[-1][0] != TEH or SUKUN in units[-1][1] or len(units) < 3 or DAGGER in units[-2][1]:   # dagger: plural
        return False
    loose = normalize("".join(b + m for b, m in units), "loose")
    return loose in OPEN_TEH or (loose[0] in "وفبل" and loose[1:] in OPEN_TEH)


def _options(units: Units, i: int) -> list[tuple[str, str | None]]:
    """The spellings of unit ``i``: as written first, then what each rule gives."""
    base, marks = units[i]
    last = i == len(units) - 1
    out: list[tuple[str, str | None]] = [(base + marks, None)]
    if DAGGER in marks and not (base == MAKSURA and last):
        rest = marks.replace(DAGGER, "")
        if base in (WAW, MAKSURA) and not _VOWELLED & set(marks):
            out.append((ALEF + rest, "alef_seat"))
        else:
            out.append((base + rest + ALEF, "dagger_alef"))
    if SILENT in marks:
        before, before_marks = units[i - 1] if i else ("", "")
        if base == ALEF and last and before in (WAW, SMALL_WAW) and HAMZA_ABOVE not in before_marks:
            # After an a-sound (وَلَّوْا۟) or a small waw the ending is always the plural, whose alef modern spelling keeps.
            if before == WAW and (DAGGER in before_marks or (i > 1 and DAMMA in units[i - 2][1])):
                out.append(("", "silent_final_alef"))
        elif not (base == WAW and not last and units[i + 1][0] == LAM):     # modern spelling keeps the waw of أولئك, أولي
            out.append(("", "silent_letter"))
    if (base == SMALL_WAW and not last) or (base == SMALL_YEH and not (last and i and units[i - 1][0] == HEH)):
        out.append(((WAW if base == SMALL_WAW else YEH) + marks, "small_letter"))
    elif SMALL_HIGH_YEH in marks or SMALL_NOON in marks:
        out.append((base + marks + (YEH if SMALL_HIGH_YEH in marks else NOON), "small_letter"))
    if base == SAD and SMALL_SEEN & set(marks):
        out.append((SEEN + marks, "small_seen"))
    if base == LAM and SHADDA in marks and i and units[i - 1][0] == WASLA and not last and \
            not (units[i + 1][0] in ("\u0630", TEH) and KASRA in units[i + 1][1]):
        out.append((LAM + base + marks, "double_lam"))
    if last and base == WAW and i and units[i - 1][0] == HAMZA:
        out.append((base + marks + ALEF, "plural_alef"))
    if last and _is_open_teh_noun(units):
        out.append((MARBUTA, "open_teh"))
    return out


Keys = dict[tuple[str, str], tuple[str, ...]]     # (level, key) -> the rules used


def _add(keys: Keys, spelling: str, rules: tuple[str, ...]) -> None:
    """Record a spelling at both levels, keeping the reading with the fewest rules."""
    for level in LEVELS:
        k = (level, normalize(spelling, level))
        if k[1] and (k not in keys or (len(rules), rules) < (len(keys[k]), keys[k])):
            keys[k] = rules


def _part_keys(units: Units, extra: tuple[str, ...] = ()) -> Keys:
    """Every key of one word: each rule may be applied or not, at each place it fits."""
    options = [_options(units, i) for i in range(len(units))]
    form = "".join(b + m for b, m in units)
    asks, modern = _WASL_ALEF.match(form), _exception(form)
    if not extra and not asks and len(modern) != 1 and all(len(o) == 1 for o in options):
        return {}      # no rule applies: only the form word mode finds
    spellings: dict[str, frozenset[str]] = {"": frozenset(extra)}
    for pieces in options:
        step: dict[str, frozenset[str]] = {}
        for text, rules in spellings.items():
            for piece, rule in pieces:
                new = rules | {rule} if rule else rules
                old = step.get(text + piece)
                if old is None or (len(new), sorted(new)) < (len(old), sorted(old)):
                    step[text + piece] = new
        spellings = step
    if asks:
        spellings.update({t[:2] + ALEF + t[2:]: r | {"wasl_alef"} for t, r in list(spellings.items())})
    if len(modern) == 1:
        spellings.setdefault(modern[0], frozenset(extra) | {"exception"})
    keys: Keys = {}
    for text, rules in spellings.items():
        _add(keys, text, tuple(sorted(rules)))
    return keys


def segmentations(form: str) -> list[list[Keys]]:
    """The readings of a verbatim word form: as one word, and as several modern words where a rule splits it."""
    units = _units(form)
    out = [[_part_keys(units)]]
    lead = 1 if units[0] == (WAW, FATHA) else 0
    if len(units) > lead + 2 and units[lead] == (YEH, FATHA) and units[lead + 1][0] == TATWEEL and \
            DAGGER in units[lead + 1][1]:
        head: Keys = {}
        _add(head, (WAW if lead else "") + YEH + ALEF, ("vocative_split",))
        out.append([head, _part_keys(units[lead + 2:], ("vocative_split",))])
    modern = _exception(form)
    if len(modern) > 1:
        parts: list[Keys] = []
        for word in modern:
            parts.append({})
            _add(parts[-1], word, ("exception",))
        out.append(parts)
    return out


Place = tuple[str, int, int]     # (verbatim form, segmentation, part)


class KeyTable:
    """Modern spelling keys of a set of verbatim word forms."""

    def __init__(self, forms) -> None:
        self.places: dict[tuple[str, str], list[tuple[Place, tuple[str, ...]]]] = defaultdict(list)
        self.splits: dict[str, list[int]] = {}    # form -> number of parts of each segmentation (split forms only)
        self.loose: dict[str, str] = {}
        self.max_key = 0
        for form in sorted(forms):
            self.loose[form] = normalize(form, "loose")
            segs = segmentations(form)
            if len(segs) > 1:
                self.splits[form] = [len(s) for s in segs]
            for s, parts in enumerate(segs):
                for p, keys in enumerate(parts):
                    for k, rules in keys.items():
                        if rules:      # keys without a rule are what word mode finds from the index itself
                            self.places[k].append(((form, s, p), rules))
                            self.max_key = max(self.max_key, len(k[1]))


_cache: OrderedDict[tuple, KeyTable] = OrderedDict()
_cache_lock = threading.Lock()


def key_table(con: sqlite3.Connection) -> KeyTable:
    """The key table for this index, built on first use and shared by later connections to the same text."""
    ident = (con.execute("SELECT group_concat(value, ' ') FROM (SELECT value FROM meta WHERE key IN "
                         "('ayah_text_sha256', 'normalization_version', 'source_sha256') ORDER BY key)").fetchone()[0],
             con.execute("SELECT count(*) FROM token").fetchone()[0])
    with _cache_lock:      # one builder at a time; concurrent first queries wait instead of building twice
        table = _cache.get(ident)
        if table is None:
            table = KeyTable(r[0] for r in con.execute("SELECT DISTINCT form_original FROM token WHERE kind = 'word'"))
            _cache[ident] = table
            while len(_cache) > CACHE_SIZE:
                _cache.popitem(last=False)
        _cache.move_to_end(ident)
        return table


def _query_plan(query: str, max_key: int) -> list[tuple[str, str, dict[str, tuple[str, ...]]]]:
    """Per query word: the word, its level (as in word mode), and the keys to look up with their query-side rules."""
    plan = []
    for part in _search.query_parts(query):
        level = level_of(part)
        words = query_words(part, level)
        madda = query_words(_nfd(part).replace(ALEF + MADDAH, HAMZA + ALEF), level) if level == "strict" else words
        if len(madda) != len(words):
            madda = words
        for word, with_madda in zip(words, madda):
            keys: dict[str, tuple[str, ...]] = {word: ()}
            if level == "strict" and len(word) <= max_key:     # a longer word matches nothing
                keys.setdefault(with_madda, ("query_madda",))
                if HAMZA in word:
                    for i, ch in enumerate(word):
                        if ch == ALEF:
                            for typed in (HAMZA, HAMZA + ALEF):
                                keys.setdefault(word[:i] + typed + word[i + 1:], ("query_hamza_omitted",))
            plan.append((word, level, keys))
    return plan


class _IndexWords:
    """The words of an open index, as the matching below reads them."""

    def __init__(self, con: sqlite3.Connection, table: KeyTable) -> None:
        self.con, self.table = con, table

    def with_key(self, level: str, key: str) -> list[tuple[str, int]]:
        column = {"strict": "form_strict", "loose": "form_loose"}[level]
        return self.con.execute(f"SELECT form_original, ayah_id FROM token WHERE {column} = ? "  # noqa: S608 (fixed names)
                                "AND kind = 'word'", (key,)).fetchall()

    def with_form(self, form: str) -> list[int]:
        return [r[0] for r in self.con.execute(
            "SELECT ayah_id FROM token WHERE form_loose = ? AND form_original = ? AND kind = 'word'",
            (self.table.loose[form], form))]

    def of_ayah(self, ayah_id: int) -> list[tuple[int, int, str]]:
        return self.con.execute("SELECT start, end, form_original FROM token WHERE ayah_id = ? AND kind = 'word' "
                                "ORDER BY idx", (ayah_id,)).fetchall()


class _TextWords:
    """The same, computed from the verbatim ayat of an assistant.VerifiedText instead of the index's token table."""

    def __init__(self, src: VerifiedText) -> None:
        self.refs = sorted(src.ayat)
        self.words: list[list[tuple[int, int, str]]] = []
        self.ayat_of: dict[str, list[int]] = defaultdict(list)
        for i, ref in enumerate(self.refs):
            row = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+", src.ayat[ref][0])]
            self.words.append(row)
            for _, _, form in row:
                self.ayat_of[form].append(i)
        self.by_key: dict[tuple[str, str], list[str]] = defaultdict(list)
        for form in sorted(self.ayat_of):
            for level in LEVELS:
                self.by_key[level, normalize(form, level)].append(form)
        marks = set(self.by_key.pop(("strict", ""), ()))      # standalone pause signs are not words
        self.words = [[w for w in row if w[2] not in marks] for row in self.words]
        self.table = KeyTable(form for form in self.ayat_of if form not in marks)

    def with_key(self, level: str, key: str) -> list[tuple[str, int]]:
        return [(form, i) for form in self.by_key.get((level, key), ()) for i in self.ayat_of[form]]

    def with_form(self, form: str) -> list[int]:
        return self.ayat_of[form]

    def of_ayah(self, ayah_id: int) -> list[tuple[int, int, str]]:
        return self.words[ayah_id]


def _lookup(store: _IndexWords | _TextWords, level: str,
            keys: dict[str, tuple[str, ...]]) -> tuple[dict[Place, tuple[str, ...]], set[int]]:
    """Where a query word matches (place -> rules) and the ayat that contain it.

    A guessed missing hamza is tried only if the word as typed matches nothing: otherwise «وراء» would also find
    «ورئاء», a different word.
    """
    guesses = {k: r for k, r in keys.items() if r == ("query_hamza_omitted",)}
    if guesses:
        found = _lookup(store, level, {k: r for k, r in keys.items() if k not in guesses})
        return found if found[1] else _lookup_keys(store, level, guesses)
    return _lookup_keys(store, level, keys)


def _lookup_keys(store: _IndexWords | _TextWords, level: str,
                 keys: dict[str, tuple[str, ...]]) -> tuple[dict[Place, tuple[str, ...]], set[int]]:
    places: dict[Place, tuple[str, ...]] = {}
    ids: set[int] = set()
    for key, query_rules in keys.items():
        for form, ayah_id in store.with_key(level, key):
            places.setdefault((form, 0, 0), query_rules or (AS_WRITTEN,))
            ids.add(ayah_id)
    for key, query_rules in keys.items():
        for place, rules in store.table.places.get((level, key), ()):
            if place in places:
                continue
            places[place] = tuple(sorted({*rules, *query_rules}))
            ids.update(store.with_form(place[0]))
    return places, ids


def _phrase_hits(forms: list[str], table: KeyTable, hits: list[dict[Place, tuple[str, ...]]]) -> dict[int, set[str]]:
    """Token positions (with rules) covered by consecutive occurrences of the query words.

    A phrase may begin or end inside a split token («أيها الذين» begins inside يَـٰٓأَيُّهَا); the whole token is
    then the match, because spans always cover verbatim tokens.
    """
    n = len(hits)
    found: dict[int, set[str]] = defaultdict(set)
    for start in range(len(forms)):
        states: dict[int, dict[int, set[str]]] = {0: {}}     # words matched so far -> rules per token
        for t in range(start, len(forms)):
            step: dict[int, dict[int, set[str]]] = {}
            for done, path in states.items():
                for s, size in enumerate(table.splits.get(forms[t], (1,))):
                    for first in range(size if t == start else 1):
                        q, used = done, set()
                        for p in range(first, size):
                            rules = hits[q].get((forms[t], s, p))
                            if rules is None:
                                break
                            used.update(rules)
                            q += 1
                            if q == n:
                                for pos, r in {**path, t: used}.items():
                                    found[pos] |= r
                                break
                        else:
                            step.setdefault(q, {**path, t: used})
            if not step:
                break
            states = step
    return found


def _matches(store: _IndexWords | _TextWords, ayah_id: int, hits: list[dict[Place, tuple[str, ...]]],
             phrase: bool) -> list[dict]:
    """The match spans of an ayah; empty if a phrase does not occur in it."""
    toks = store.of_ayah(ayah_id)
    if phrase:
        found = _phrase_hits([t[2] for t in toks], store.table, hits)
    else:
        rules_of: dict[str, set[str]] = defaultdict(set)
        for places in hits:
            for (form, _, _), rules in places.items():
                rules_of[form].update(rules)
        found = {i: rules_of[t[2]] for i, t in enumerate(toks) if t[2] in rules_of}
    return [{"start": toks[i][0], "end": toks[i][1], "form_original": toks[i][2], "rules": sorted(found[i])}
            for i in sorted(found)]


def _find(store: _IndexWords | _TextWords, query: str, phrase: bool, limit: int | None,
          offset: int) -> tuple[dict, list[tuple[int, list[dict]]]]:
    """Everything a response derives from the query, and the page as (ayah id, matches)."""
    plan = _query_plan(query, store.table.max_key)
    looked_up: dict[tuple[str, str], tuple[dict[Place, tuple[str, ...]], set[int]]] = {}
    ids: set[int] | None = None
    for word, level, keys in plan:
        if (word, level) not in looked_up:
            looked_up[word, level] = _lookup(store, level, keys)
        got = looked_up[word, level][1]
        ids = set(got) if ids is None else ids & got
    ordered = sorted(ids or ())
    end = None if limit is None else offset + limit
    if phrase:
        hits = [looked_up[word, level][0] for word, level, _ in plan]
        rows = [(i, ms) for i in ordered if (ms := _matches(store, i, hits, True))]
        total, page = len(rows), rows[offset:end]
    else:
        distinct = [places for places, _ in looked_up.values()]
        total, page = len(ordered), [(i, _matches(store, i, distinct, False)) for i in ordered[offset:end]]
    levels = {level for _, level, _ in plan}
    matched = {}
    for (word, _), (places, _) in looked_up.items():
        by_form: dict[str, tuple[str, ...]] = {}
        for (form, _, _), rules in sorted(places.items()):
            by_form.setdefault(form, rules)
        matched[word] = [{"form_original": f, "rules": list(r)} for f, r in by_form.items()]
    return {"query": query.strip(), "query_norm": " ".join(w for w, _, _ in plan), "mode": "modern",
            "phrase": phrase, "derived": True, "spelling_version": SPELLING_VERSION,
            "match_level": _search.LEVEL_NAME[levels.pop()] if len(levels) == 1 else "mixed",
            "word_levels": [{"word": w, "level": _search.LEVEL_NAME[lv]} for w, lv, _ in plan],
            "total_ayat": total, "matched_forms": matched, "offset": offset, "spelling_notice": SPELLING_NOTICE,
            "notice": _search.DERIVED_NOTICE}, page


def _check_request(query: str, phrase: bool, limit: int | None, offset: int) -> None:
    """Raise SearchError for a request this mode does not answer. Used by the search and by its validator."""
    _search.check_page(limit, offset)
    if not isinstance(query, str) or not isinstance(phrase, bool):
        raise _search.SearchError("query must be a string and phrase true or false")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as e:
        raise _search.SearchError("query is not valid Unicode text") from e
    if len(query.split()) > MAX_WORDS or len(query_words(query, "loose")) > MAX_WORDS:
        raise _search.SearchError(f"query has more than {MAX_WORDS} words")
    if not query.strip():
        raise _search.SearchError("empty query")
    if not _search._plan(query, "phrase" if phrase else "word"):
        raise _search.SearchError("query has no searchable letters after normalisation")


def spelling_search(con: sqlite3.Connection, query: str, limit: int | None = None, offset: int = 0,
                    phrase: bool = False) -> dict:
    """Search with modern spelling. All words must occur in the ayah; with ``phrase`` they must be consecutive.

    The hamza level is chosen per query word as in word mode, also inside a phrase. Raises SearchError for the
    same bad input as ``search.search``, and for more than MAX_WORDS words.
    """
    _check_request(query, phrase, limit, offset)
    exact = _search.search(con, query, "phrase" if phrase else "word", limit=0)
    res, page = _find(_IndexWords(con, key_table(con)), query, phrase, limit, offset)
    res["exact_word_total_ayat"] = exact["total_ayat"]
    res["results"] = [{**_search._row(con, i, [], "word", ""), "matches": matches, "derived": True,
                       "rules": sorted({x for m in matches for x in m["rules"]})} for i, matches in page]
    return res


RESPONSE_KEYS = frozenset({
    "query", "query_norm", "mode", "phrase", "derived", "spelling_version", "match_level", "word_levels", "total_ayat",
    "exact_word_total_ayat", "matched_forms", "offset", "results", "spelling_notice", "notice"})
RESULT_KEYS = frozenset({"ref", "surah", "ayah", "text_original", "text_sha256", "matches", "rules", "derived"})

_text_words: weakref.WeakKeyDictionary[VerifiedText, _TextWords] = weakref.WeakKeyDictionary()


def _words_of(src: VerifiedText) -> _TextWords:
    with _cache_lock:
        if src not in _text_words:
            _text_words[src] = _TextWords(src)
        return _text_words[src]


def _exact_total(words: _TextWords, query: str, phrase: bool) -> int:
    """The count word (or phrase) mode gives, computed on the verified text."""
    plan = _search._plan(query, "phrase" if phrase else "word")
    ids = set.intersection(*({i for _, i in words.with_key(level, w)} for w, level in plan))
    if phrase:
        level = plan[0][1]
        want = [w for w, _ in plan]
        ids = {i for i in ids if any(
            [normalize(f, level) for _, _, f in words.of_ayah(i)[k:k + len(want)]] == want
            for k in range(len(words.of_ayah(i)) - len(want) + 1))}
    return len(ids)


def _same(a: object, b: object) -> bool:
    """Equal in value and in JSON type (1, 1.0 and true are different)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def validate_spelling(src, payload: dict, query: str, phrase: bool, limit: int | None, offset: int) -> list[str]:
    """Problems of a ``spelling_search`` response for the given request; empty when it is valid.

    ``src`` is an assistant.VerifiedText (preferred: its word table is built once, on first use) or a connection.
    The key sets are closed, and every value must equal what the query gives on the verified text: labels, notices,
    totals, the refs of the page, verbatim text and hash, each span and the rules named for it. The index is not
    read, so a token table changed after start-up is caught. The rules themselves are the ones of this module:
    this check cannot find a wrong rule.
    """
    src = _source(src)
    errors = validate_citations(src, payload)
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        return errors + ["spelling: keys differ from the closed schema"]
    results = payload["results"]
    if not isinstance(results, list) or any(not isinstance(r, dict) or set(r) != RESULT_KEYS for r in results):
        return errors + ["spelling.results: fields outside the closed schema"]
    try:
        _check_request(query, phrase, limit, offset)
    except _search.SearchError as e:
        return errors + [f"spelling: not a valid request: {e}"]
    words = _words_of(src)
    want, page = _find(words, query, phrase, limit, offset)
    want["exact_word_total_ayat"] = _exact_total(words, query, phrase)
    errors += [f"spelling.{k} is not what the request produces" for k in sorted(want) if not _same(payload[k], want[k])]
    if len(results) != len(page):
        return errors + ["spelling.results: not the ayat of this page"]
    for n, (r, (i, matches)) in enumerate(zip(results, page)):
        s, a = words.refs[i]
        text, digest = src.ayat[s, a]
        row = {"ref": f"{s}:{a}", "surah": s, "ayah": a, "text_original": text, "text_sha256": digest, "matches": matches,
               "derived": True, "rules": sorted({x for m in matches for x in m["rules"]})}
        errors += [f"spelling.results[{n}].{k} is not what the request produces" for k in sorted(row)
                   if not _same(r[k], row[k])]
    return errors


def _sound(form: str) -> str:
    """A rough vocalised skeleton used only to sort collisions: pronounced alefs written, silent letters and the
    final vowel removed, alef wasla and article assimilation ignored."""
    out = []
    units = _units(form)
    for i, (base, marks) in enumerate(units):
        if SILENT in marks or base in (SMALL_WAW, SMALL_YEH) or (base == TATWEEL and not marks):
            continue
        seat = base in (WAW, MAKSURA) and DAGGER in marks and not _VOWELLED & set(marks)
        hamza = HAMZA_ABOVE in marks or "\u0655" in marks
        letter = "" if seat or base == TATWEEL else HAMZA if hamza else base
        if base == TATWEEL and hamza:
            letter = HAMZA
        if letter == MAKSURA:
            letter = YEH
        vowels = "".join(c for c in marks if c in "\u064E\u064F\u0650") if i < len(units) - 1 else ""
        shadda = SHADDA if SHADDA in marks and i else ""
        out.append(letter + shadda + vowels + (ALEF if DAGGER in marks else ""))
    return "".join(out)


def collisions(con: sqlite3.Connection) -> dict:
    """Over-matching, measured on the loose keys (the wider level).

    * ``merged``: every key by which rules join word forms that word mode keeps apart, with the forms word mode
      finds for that key (``written``) and those only a rule adds (``by_rule``).
    * ``different_sound``: the merged keys where a form added by a rule has a vocalised skeleton that no written
      form has. These are candidates for different words; many are other inflections of one word. The sorting is
      mechanical, not a linguistic judgement.
    * ``split_forms``: forms that are also read as several words.
    """
    table = key_table(con)
    written: dict[str, set[str]] = defaultdict(set)
    for form, loose in table.loose.items():
        written[loose].add(form)
    merged: dict[str, dict[str, list[str]]] = {}
    different = []
    for (level, key), places in sorted(table.places.items()):
        if level != "loose":
            continue
        direct = written.get(key, set())
        by_rule = {form for (form, seg, _), _ in places if seg == 0} - direct
        if len({table.loose[f] for f in by_rule | direct}) < 2:
            continue
        merged[key] = {"written": sorted(direct), "by_rule": sorted(by_rule)}
        if {_sound(f) for f in by_rule} - {_sound(f) for f in direct or by_rule}:
            different.append(key)
    return {"keys_added": sum(1 for level, _ in table.places if level == "loose"),
            "forms_with_added_key": len({place[0] for (level, _), places in table.places.items() if level == "loose"
                                         for place, _ in places}),
            "merged": merged, "different_sound": different, "split_forms": len(table.splits)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Search with modern Arabic spelling (derived keys, verbatim results).")
    ap.add_argument("query")
    ap.add_argument("--phrase", action="store_true", help="the words must be consecutive")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        with contextlib.closing(_search.open_index(args.index)) as con:
            res = spelling_search(con, args.query, args.limit, phrase=args.phrase)
    except _search.SearchError as e:
        print("ERROR:", e)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"DERIVED {res['total_ayat']} ayat (modern spelling{', phrase' if args.phrase else ''}: {res['query_norm']}); "
          f"exact {'phrase' if args.phrase else 'word'} mode: {res['exact_word_total_ayat']} ayat")
    for r in res["results"]:
        print(f"{r['ref']}\t[{', '.join(r['rules'])}]\t{r['text_original']}")
    print(f"# {res['spelling_notice']}")
    print(f"# {res['notice']}")  # source and licence travel with the text, also through a redirect
    return 0


if __name__ == "__main__":
    sys.exit(main())
