"""Tests for engine/spelling.py, the derived modern-spelling mode.

Expected ayat are computed here from the canonical XML, without engine.spelling or engine.normalize: the file is
read with a regular expression, each ayah is split on spaces, and every word is reduced to its bare Uthmani
letters (rasm). For each modern query the table below states, by hand, which rasm it should reach. The table was
written by an AI agent from knowledge of the orthography; it is not a linguist's review.

Quran words in this file are from Tanzil Quran Text (Uthmani, version 1.1), Tanzil Project, CC BY 3.0,
https://tanzil.net.
"""
import contextlib
import copy
import hashlib
import html
import io
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import QURAN_XML, assistant, build_index, search, spelling  # noqa: E402

GOLDEN = REPO / "engine/golden/search-golden.json"
MODERN = REPO / "engine/golden/modern-spelling.json"
MODERN_2 = REPO / "engine/golden/modern-spelling-2.json"
# Entries of the modern reference set where this mode returns more than the target: id -> ayat it returns only
# because of (word mode, which returns them too; the vocative written joined; the interrogative of 10:51 and 10:91).
EXTRA = {
    "M04": (0, 1, 0), "M30": (1, 0, 0), "M33": (0, 4, 0), "M35": (0, 1, 0), "M39": (0, 0, 2), "M61": (2, 1, 0),
    "M62": (0, 1, 0), "M63": (16, 0, 0), "M65": (43, 0, 0), "M67": (6, 0, 0), "M69": (1, 0, 0), "M71": (2, 0, 0),
    "M73": (3, 0, 0), "M75": (2, 0, 0), "M76": (21, 0, 0), "M77": (591, 0, 0),
}
# The same for set 2: id -> (expected ayat not found, ayat only because of word mode, other extra ayat). Reasons: SPELLING.md.
DIFFERENT_2 = {
    "N09": (0, 2, 1), "N10": (0, 2, 1), "N17": (0, 0, 1), "N25": (0, 0, 5), "N32": (9, 0, 0), "N52": (1, 0, 0),
    "N53": (26, 0, 0), "N56": (2, 0, 0), "N57": (1, 0, 0), "N60": (0, 0, 1), "N61": (0, 15, 0), "N62": (8, 377, 0),
    "N63": (0, 21, 0), "N64": (0, 4, 1), "N66": (0, 0, 19), "N67": (0, 4, 1), "N78": (0, 0, 2),
}
DAGGER = "\u0670"
SIGNS = re.compile("[\u0610-\u061A\u064B-\u065F\u0670\u0640\u06D6-\u06ED\u0621]")   # everything that is not a rasm letter

# modern word -> every rasm it stands for (hamza signs and standalone hamza removed, ٱ = ا, ى = ي)
WORDS = {
    "الصلاة": ["الصلوة"], "الزكاة": ["الزكوة"], "الحياة": ["الحيوة"], "السماوات": ["السموت"], "السموات": ["السموت"],
    "العالمين": ["العلمين"], "الرحمان": ["الرحمن"], "إبراهيم": ["ابرهيم", "ابرهم", "يابرهيم"],
    "ابراهيم": ["ابرهيم", "ابرهم", "يابرهيم"], "الليل": ["اليل"], "الظالمين": ["الظلمين"], "الكتاب": ["الكتب"],
    "إسرائيل": ["اسريل"], "اسرائيل": ["اسريل"], "الربا": ["الربوا"], "النبيين": ["النبين"], "داوود": ["داود", "يداود"],
    "الغاوون": ["الغاون"], "يستوون": ["يستون"], "العلماء": ["العلموا"], "سأريكم": ["ساوريكم"], "التوراة": ["التورية"],
    "واسأل": ["وسل"], "فاسألوا": ["فسلوا"], "يلوون": ["يلون"],
}
PHRASES = {
    "يا أيها الذين آمنوا": [["يايها", "الذين", "امنوا"]],
    "أيها الذين آمنوا": [["يايها", "الذين", "امنوا"], ["ايها", "الذين", "امنوا"]],
    "إنا لله وإنا إليه راجعون": [["انا", "لله", "وانا", "اليه", "رجعون"]],
    "عيسى ابن مريم": [["عيسي", "ابن", "مريم"], ["يعيسي", "ابن", "مريم"]],
    "عيسى بن مريم": [["عيسي", "ابن", "مريم"], ["يعيسي", "ابن", "مريم"]],
    "يا بني إسرائيل": [["يبني", "اسريل"]],
    "يا ابن أم": [["يبنوم"]],
    "رب العالمين": [["رب", "العلمين"], ["يرب", "العلمين"]],
}


def rasm(word: str) -> str:
    return SIGNS.sub("", unicodedata.normalize("NFD", word)).replace("\u0671", "ا").replace("ى", "ي")


def xml_ayat() -> list[tuple[str, str]]:
    raw = (REPO / QURAN_XML).read_text(encoding="utf-8")
    return [(f"{s.group(1)}:{a.group(1)}", html.unescape(a.group(2)))
            for s in re.finditer(r'<sura index="(\d+)"[^>]*>(.*?)</sura>', raw, re.S)
            for a in re.finditer(r'<aya index="(\d+)" text="([^"]*)"', s.group(2))]


def refs(res: dict) -> list[str]:
    return [r["ref"] for r in res["results"]]


class SpellingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="spelling-"))
        cls.index = cls.tmp / "i.sqlite"
        build_index.build(cls.index)
        cls.con = search.open_index(cls.index)
        cls.ayat = xml_ayat()
        cls.text = dict(cls.ayat)
        cls.words = {ref: [(w, r) for w in t.split(" ") if (r := rasm(w))] for ref, t in cls.ayat}
        cls.golden = json.loads(GOLDEN.read_text(encoding="utf-8"))["queries"]

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def modern(self, query, **kw):
        return spelling.spelling_search(self.con, query, **kw)

    def test_modern_words_reach_the_uthmani_rasm(self):
        for query, targets in WORDS.items():
            with self.subTest(query=query):
                want = [ref for ref, ws in self.words.items() if any(r in targets for _, r in ws)]
                self.assertTrue(want)
                self.assertEqual(refs(self.modern(query)), want)

    def test_modern_phrases_reach_the_uthmani_rasm(self):
        for query, targets in PHRASES.items():
            with self.subTest(query=query):
                want = []
                for ref, ws in self.words.items():
                    letters = [r for _, r in ws]
                    if any(letters[i:i + len(t)] == t for t in targets for i in range(len(letters))):
                        want.append(ref)
                self.assertTrue(want)
                self.assertEqual(refs(self.modern(query, phrase=True)), want)

    def test_recorded_expected_misses_are_found(self):
        """Every word and phrase miss recorded in the golden file is found; word and phrase mode still miss it."""
        misses = [e for e in self.golden if e.get("expected_miss") and e["mode"] in ("word", "phrase")]
        self.assertGreaterEqual(len(misses), 8)
        for e in misses:
            with self.subTest(query=e["query"]):
                res = self.modern(e["query"], phrase=e["mode"] == "phrase")
                self.assertGreater(res["total_ayat"], 0)
                self.assertEqual(res["exact_word_total_ayat"], 0)
                self.assertEqual(search.search(self.con, e["query"], e["mode"])["total_ayat"], 0)

    def test_hamza_and_small_waw_words(self):
        """Words whose bare letters are shared with another word, checked by their vocalised beginning instead."""
        for query, pattern in (("آباؤنا", "^ءَابَآ.*نَا"), ("الموءودة", "^ٱلْمَوْءُ"), ("القيامة", "^ٱلْقِيَ.*ةِ$")):
            with self.subTest(query=query):
                rx = re.compile(unicodedata.normalize("NFD", pattern))
                want = [ref for ref, ws in self.words.items()
                        if any(rx.match(unicodedata.normalize("NFD", w)) for w, _ in ws)]
                self.assertTrue(want)
                self.assertEqual(refs(self.modern(query)), want)

    def test_modern_reference_set(self):
        """All 99 entries: no expected ayah is missing, and every extra ayah is counted and explained above.

        The set was made without reading engine/spelling.py; its expected values come from the XML."""
        entries = json.loads(MODERN.read_text(encoding="utf-8"))["queries"]
        self.assertEqual(len(entries), 99)
        found = {}
        for e in entries:
            with self.subTest(id=e["id"], query=e["query"]):
                got = {r["ref"]: r for r in self.modern(e["query"], phrase=e["mode"] == "phrase")["results"]}
                self.assertEqual(sorted(set(e["expected_refs"]) - set(got)), [])
                extra = set(got) - set(e["expected_refs"])
                if not extra:
                    continue
                word = extra & set(refs(search.search(self.con, e["query"], e["mode"])))
                vocative = {r for r in extra - word
                            if all("vocative_split" in m["rules"] for m in got[r]["matches"])}
                rest = extra - word - vocative
                self.assertLessEqual(rest, {"10:51", "10:91"})
                found[e["id"]] = (len(word), len(vocative), len(rest))
        self.assertEqual(found, EXTRA)

    def test_second_modern_reference_set(self):
        """All 84 entries: exact, or different by the counted ayat above. Written before the rules of version 2."""
        entries = json.loads(MODERN_2.read_text(encoding="utf-8"))["queries"]
        self.assertEqual(len(entries), 84)
        found = {}
        for e in entries:
            got = set(refs(self.modern(e["query"], phrase=e["mode"] == "phrase")))
            want, word = set(e["expected_refs"]), set(refs(search.search(self.con, e["query"], e["mode"])))
            self.assertLessEqual(word, got)
            if got != want:
                extra = got - want
                found[e["id"]] = (len(want - got), len(extra & word), len(extra - word))
        self.assertEqual(found, DIFFERENT_2)

    def test_omitted_endings_match_at_the_listed_places_only(self):
        """Each listed form stands at its places and ends in the bare vowel; typed with the letter it is found there,
        and at no other place through this rule."""
        seen = set()
        for table, rule, letter, vowel in ((spelling.OMITTED_YEH, "omitted_yeh", "ي", "\u0650"),
                                           (spelling.OMITTED_WAW, "omitted_waw", "و", "\u064F")):
            for form, places in table:
                with self.subTest(form=form):
                    self.assertNotIn(form, seen)
                    seen.add(form)
                    self.assertTrue(form.endswith(vowel))
                    for ref in places.split():
                        self.assertIn(form, [w for w, _ in self.words[ref]])
                    res = self.modern(rasm(form) + letter)
                    self.assertEqual([r["ref"] for r in res["results"] if any(
                        m["form_original"] == form and rule in m["rules"] for m in r["matches"])], places.split())
        # the forms that are a complete word elsewhere, and so depend on their places
        elsewhere = {form for form, places in spelling.OMITTED_YEH + spelling.OMITTED_WAW
                     if {ref for ref, ws in self.words.items() if any(w == form for w, _ in ws)} - set(places.split())}
        self.assertEqual({rasm(f) for f in elsewhere}, {"يات", "يوت", "دعا", "عذاب", "دين", "تغن", "يدع"})
        self.assertNotIn("3:83", refs(self.modern("ديني")))                        # دِينِ ٱللَّهِ
        self.assertEqual(refs(self.modern("ولي ديني", phrase=True)), ["109:6"])
        self.assertEqual(self.modern("ديني الله", phrase=True)["total_ayat"], 0)   # bound in a phrase too
        for query in ("العذابي", "الكتابي", "يومي", "نحنو"):
            self.assertEqual(self.modern(query)["total_ayat"], 0, query)
        doc = (REPO / "engine/SPELLING.md").read_text(encoding="utf-8")
        for query in ("المنادي", "أكرمني", "سندعو", "بمسيطر"):
            self.assertIn(query, doc)

    def test_the_final_letter_typed_is_told_apart_by_a_label(self):
        """Final ى and ي stay one letter; the reader of the reference set says which matches are the typed word."""
        sets = [e for f in (MODERN, MODERN_2) for e in json.loads(f.read_text(encoding="utf-8"))["queries"]]
        entry = {e["query"]: e for e in sets}
        label = spelling.FINAL_DIFFERS
        for query, other in (("علي", "على"), ("على", "علي"), ("الهدى", "الهدي"), ("الهدي", "الهدى"), ("يحيي", "يحيى")):
            with self.subTest(query=query):
                res = self.modern(query)
                plain = [r["ref"] for r in res["results"] if any(label not in m["rules"] for m in r["matches"])]
                marked = [r["ref"] for r in res["results"] if any(label in m["rules"] for m in r["matches"])]
                self.assertEqual(plain, entry[query]["expected_refs"])
                self.assertLessEqual(set(entry[other]["expected_refs"]), set(marked))
        self.assertFalse([r for r in self.modern("على علي")["results"] if label in r["rules"]])     # both were typed
        self.assertFalse([r for r in self.modern("الصلاة")["results"] if label in r["rules"]])

    def test_every_form_with_a_seatless_hamza_is_found_without_its_sign(self):
        """A hamza on tatweel with a sukun before it: typed as the seat its own vowel gives, and without any sign."""
        seat = {"\u064E": "ا", "\u064F": "و", "\u0650": "ي"}
        n = 0
        for form in sorted({w for ws in self.words.values() for w, _ in ws}):
            nfd = unicodedata.normalize("NFD", form)
            m = re.search("[^يى]\u0652\u0640([\u064E\u064F\u0650])\u0654(?!ا)", nfd)
            if not m or nfd.count("\u0640") > 1:
                continue
            n += 1
            typed = rasm(nfd[:m.start(1)] + seat[m.group(1)] + nfd[m.end():])
            with self.subTest(form=form, typed=typed):
                hits = self.modern(typed, limit=0)["matched_forms"][typed]
                self.assertIn(form, [h["form_original"] for h in hits])
        self.assertGreater(n, 40)

    def test_word_mode_is_contained_for_every_word_of_the_text(self):
        """The superset rule, on every distinct normalised word instead of a sample of queries."""
        store = spelling._IndexWords(self.con, spelling.key_table(self.con))
        forms = {}
        for form, strict, loose in self.con.execute(
                "SELECT DISTINCT form_original, form_strict, form_loose FROM token WHERE kind = 'word'"):
            forms.setdefault(strict if "ء" in strict else loose, set()).add(form)
        for key, want in forms.items():
            (word, level, keys), = spelling._query_plan(key, store.table.max_key)
            got = {form for form, _, _ in spelling._lookup(store, level, keys)[0]}
            self.assertLessEqual(want, got, word)

    def test_dagger_alef_typed_as_alef(self):
        """Every 25th form with a dagger alef on a consonant: typed with a full alef, it is found."""
        forms = {w for ws in self.words.values() for w, _ in ws if DAGGER in w and not re.search("[وى]" + DAGGER, w)}
        sample = sorted(forms)[::25]
        self.assertGreater(len(sample), 50)
        for w in sample:
            typed = rasm(w.replace(DAGGER, "ا"))
            with self.subTest(form=w, typed=typed):
                hits = {h["form_original"] for h in self.modern(typed, limit=0)["matched_forms"][typed]}
                self.assertIn(w, hits)

    def test_small_seen_above_and_below(self):
        for query, want in (("المسيطرون", ["52:37"]), ("بسطة", ["2:247", "7:69"]), ("ويبسط", ["2:245"]), ("بمسيطر", [])):
            self.assertEqual(refs(self.modern(query)), want, query)
        self.assertEqual([r for r, t in self.ayat if re.search("ص[\u064B-\u0652]*\u06E3", t)], ["52:37"])
        self.assertEqual([r for r, t in self.ayat if re.search("ص[\u064B-\u0652]*\u06DC", t)], ["2:245", "7:69"])

    def test_an_exception_holds_with_a_maddah(self):
        """رَءَا is written رَءَآ in 11:70, before a hamza."""
        self.assertIn("11:70", refs(self.modern("رأى")))
        want = [ref for ref, ws in self.words.items() for w, _ in ws if w == "رَءَآ"]
        self.assertEqual(want, ["11:70"])

    def test_vocative(self):
        joined = re.compile("^ي\u064E\u0640" + DAGGER)
        want = [ref for ref, ws in self.words.items() if any(joined.match(w) or r in ("يا", "يبنوم") for w, r in ws)]
        self.assertEqual(refs(self.modern("يا")), want)
        res = self.modern("يا أيها", phrase=True)
        self.assertTrue(res["results"])
        self.assertTrue(all("vocative_split" in r["rules"] for r in res["results"]))

    def test_superset_of_word_and_phrase_mode(self):
        for e in self.golden:
            if e["mode"] not in ("word", "phrase"):
                continue
            with self.subTest(query=e["query"]):
                base = search.search(self.con, e["query"], e["mode"])
                res = self.modern(e["query"], phrase=e["mode"] == "phrase")
                self.assertEqual(res["exact_word_total_ayat"], base["total_ayat"])
                wide = {r["ref"]: {(m["start"], m["end"]) for m in r["matches"]} for r in res["results"]}
                for r in base["results"]:
                    self.assertLessEqual({(m["start"], m["end"]) for m in r["matches"]}, wide.get(r["ref"], set()))

    def test_results_are_verbatim_with_spans_and_rules(self):
        for query, phrase in (("الصلاة", False), ("يا أيها الذين آمنوا", True), ("السماوات والأرض", False)):
            res = self.modern(query, phrase=phrase)
            self.assertTrue(res["results"])
            for r in res["results"]:
                self.assertEqual(r["text_original"], self.text[r["ref"]])
                self.assertEqual(r["text_sha256"], hashlib.sha256(self.text[r["ref"]].encode()).hexdigest())
                self.assertTrue(r["matches"])
                self.assertEqual(r["rules"], sorted({x for m in r["matches"] for x in m["rules"]}))
                for m in r["matches"]:
                    self.assertEqual(r["text_original"][m["start"]:m["end"]], m["form_original"])
                    self.assertTrue(m["rules"] and set(m["rules"]) <= set(spelling.RULES))

    def test_response_shape_and_labels(self):
        res = self.modern("الصلاة", limit=2)
        base = search.search(self.con, "الصلاة", limit=2)
        self.assertLessEqual(set(base), set(res))
        self.assertEqual((res["mode"], res["derived"], res["notice"]), ("modern", True, base["notice"]))
        self.assertIn("not reviewed by a linguist", res["spelling_notice"])
        self.assertTrue(all(r["derived"] for r in res["results"]))
        self.assertEqual(search.MODES, ("word", "phrase", "prefix", "exact"))

    def test_validator_accepts_real_answers(self):
        src = assistant.VerifiedText(self.con)
        second = json.loads(MODERN_2.read_text(encoding="utf-8"))["queries"]
        for query, phrase in [(e["query"], e["mode"] == "phrase") for e in second] + [(q, False) for q in WORDS] + [(q, True) for q in PHRASES] + [("ما", False), ("xyz", False)] + \
                [(e["query"], e["mode"] == "phrase") for e in self.golden if e["mode"] in ("word", "phrase")]:
            for limit, offset in ((20, 0), (3, 2)):
                with self.subTest(query=query, limit=limit):
                    res = self.modern(query, phrase=phrase, limit=limit, offset=offset)
                    self.assertEqual(set(res), spelling.RESPONSE_KEYS)
                    self.assertEqual(spelling.validate_spelling(src, res, query, phrase, limit, offset), [])
        self.assertEqual(spelling.validate_spelling(self.con, self.modern("ما", limit=1), "ما", False, 1, 0), [])

    def test_validator_refuses_altered_answers(self):
        src = assistant.VerifiedText(self.con)
        good = self.modern("الصلاة ما", limit=3)
        self.assertGreater(len(good["results"]), 1)
        self.assertEqual(spelling.validate_spelling(src, good, "الصلاة ما", False, 3, 0), [])

        def row(key, value):
            return lambda p: p["results"][0].__setitem__(key, value)

        def match(key, value):
            return lambda p: p["results"][0]["matches"][0].__setitem__(key, value)
        changes = [lambda p, k=k: p.pop(k) for k in good]
        changes += [lambda p, k=k: p["results"][0].pop(k) for k in good["results"][0]]
        changes += [lambda p, k=k: p.__setitem__(k, None) for k in good]
        changes += [lambda p: p.update(extra=1), row("extra", 1), match("extra", 1), lambda p: p.update(derived=1),
                    lambda p: p.update(mode="word"), lambda p: p.update(total_ayat=p["total_ayat"] + 1),
                    lambda p: p.update(total_ayat=float(p["total_ayat"])),
                    lambda p: p.update(exact_word_total_ayat=p["total_ayat"]), lambda p: p["results"].reverse(),
                    lambda p: p["results"].pop(), lambda p: p["results"][0]["matches"].pop(),
                    row("text_original", good["results"][1]["text_original"]), row("ref", "1:1"), row("derived", False),
                    row("rules", ["as_written"]), match("rules", ["open_teh"]), match("rules", []),
                    match("end", good["results"][0]["matches"][0]["end"] - 1), row("matches", "x"),
                    lambda p: next(iter(p["matched_forms"].values())).pop(),
                    lambda p: p["word_levels"].reverse(), lambda p: p.update(notice=p["notice"] + " ")]
        for n, change in enumerate(changes):
            bad = copy.deepcopy(good)
            change(bad)
            with self.subTest(change=n):
                self.assertTrue(spelling.validate_spelling(src, bad, "الصلاة ما", False, 3, 0))
        for request in (("الصلاة", False, 3, 0), ("الصلاة ما", True, 3, 0), ("الصلاة ما", False, 2, 0),
                        ("الصلاة ما", False, 3, 1), ("", False, 3, 0), ("الصلاة ما", False, -1, 0)):
            self.assertTrue(spelling.validate_spelling(src, good, *request), request)
        for bad in (None, [], "x", {}):
            self.assertTrue(spelling.validate_spelling(src, bad, "ما", False, 3, 0))

    def test_a_lone_surrogate_in_the_text_is_a_problem_not_a_crash(self):
        src = assistant.VerifiedText(self.con)
        bad = self.modern("ما", limit=1)
        bad["results"][0]["text_original"] += "\ud800"
        for errors in (assistant.validate_citations(src, bad), spelling.validate_spelling(src, bad, "ما", False, 1, 0)):
            self.assertTrue(any("text_original differs" in e for e in errors))
            self.assertTrue(any("text_sha256 does not match" in e for e in errors))

    def test_limit_offset_and_determinism(self):
        for phrase, query in ((False, "السماوات"), (True, "يا أيها الذين آمنوا")):
            whole = self.modern(query, phrase=phrase)
            page = self.modern(query, phrase=phrase, limit=5, offset=7)
            self.assertEqual(page["results"], whole["results"][7:12])
            self.assertEqual(page["total_ayat"], whole["total_ayat"])
            spelling._cache.clear()
            self.assertEqual(self.modern(query, phrase=phrase), whole)

    def test_table_is_shared_between_connections(self):
        table = spelling.key_table(self.con)
        with contextlib.closing(search.open_index(self.index, verify="none")) as other:
            self.assertIs(spelling.key_table(other), table)

    def test_concurrent_first_queries_build_the_table_once(self):
        built, answers, start = [], [], threading.Barrier(4)

        class Slow(spelling.KeyTable):
            def __init__(self, forms):
                built.append(1)
                time.sleep(0.3)      # every other thread asks for the table meanwhile
                super().__init__(forms)

        def ask():
            with contextlib.closing(search.open_index(self.index, verify="none")) as con:
                start.wait(30)
                answers.append(spelling.spelling_search(con, "الصلاة", limit=0)["total_ayat"])
        spelling._cache.clear()
        with mock.patch.object(spelling, "KeyTable", Slow):
            threads = [threading.Thread(target=ask) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(60)
        self.assertEqual((len(built), answers), (1, [55] * 4))
        spelling._cache.clear()

    def test_alef_madda_is_a_reading_not_a_guess(self):
        """آ in a word with another hamza is hamza + alef: named query_madda, and used even when the word as typed
        matches something, where the guess query_hamza_omitted is not tried."""
        rules = {x for r in self.modern("آباؤنا")["results"] for x in r["rules"]}
        self.assertIn("query_madda", rules)
        self.assertNotIn("query_hamza_omitted", rules)
        self.assertEqual([k for k, r in spelling._query_plan("آباؤنا", 20)[0][2].items() if r == ("query_madda",)],
                         ["ءاباءنا"])

    def test_bad_input(self):
        for bad in ("", "  ", "\u064E", "!!", "\ud800", " ".join(["ما"] * (spelling.MAX_WORDS + 1)),
                    "-".join(["ما"] * (spelling.MAX_WORDS + 1))):
            with self.subTest(query=ascii(bad[:10])), self.assertRaises(search.SearchError):
                self.modern(bad)
        for kw in ({"limit": -1}, {"limit": search.LIMIT_MAX + 1}, {"offset": -1}, {"limit": 1.0}, {"offset": 0.0},
                   {"limit": True}, {"offset": None}, {"phrase": 1}):
            with self.subTest(**kw), self.assertRaises(search.SearchError):
                self.modern("ما", **kw)

    def test_validator_refuses_every_request_the_search_refuses(self):
        src = assistant.VerifiedText(self.con)
        good = self.modern("ما", limit=1)
        for query in ("", " ", "\u064E", "ما\ud800", " ".join(["ما"] * 300), None):
            with self.subTest(query=ascii(query)[:20]):
                with self.assertRaises(search.SearchError):
                    self.modern(query, limit=1)
                errors = spelling.validate_spelling(src, {**good, "query": query}, query, False, 1, 0)
                self.assertTrue(any("not a valid request" in e for e in errors), errors)
        for limit, offset in ((1.0, 0), (1, 0.0), (-1, 0), (1, None)):
            errors = spelling.validate_spelling(src, good, "ما", False, limit, offset)
            self.assertTrue(any("not a valid request" in e for e in errors), errors)

    def test_hostile_input_never_widens(self):
        for query in ("الصلاة\u19B0", "الصلاة OR", '"الصلاة" NEAR/2 xyz', "الصلاة*x", "' OR 1=1 --", "ا" * 50000 + "ء",
                      "الصلاة " + "\u19B0"):
            for phrase in (False, True):
                with self.subTest(query=ascii(query[:20]), phrase=phrase):
                    self.assertEqual(self.modern(query, phrase=phrase)["total_ayat"], 0)
        many = " ".join(sorted({r for ws in self.words.values() for _, r in ws})[:spelling.MAX_WORDS])
        self.assertEqual(self.modern(many)["total_ayat"], 0)

    def test_words_that_must_stay_apart(self):
        """Cases where a careless rule joins different words."""
        def forms(query):
            return {m["form_original"] for ms in self.modern(query, limit=0)["matched_forms"].values() for m in ms}
        self.assertEqual(self.modern("اللذين")["total_ayat"], 1)                       # the dual, not الذين
        self.assertNotIn("اوليك", {rasm(f) for f in forms("اليك")})                    # not أولئك
        self.assertFalse([f for f in forms("جنة") if DAGGER in f])                     # garden, not gardens
        self.assertNotIn("ولوا", {rasm(f) for f in forms("ولو")})                      # "and if", not "turned away"
        self.assertEqual(self.modern("وراء")["total_ayat"], search.search(self.con, "وراء")["total_ayat"])

    def test_exceptions_are_words_of_the_text_and_used(self):
        words = {w for ws in self.words.values() for w, _ in ws}
        self.assertEqual(len({f for f, _, _ in spelling.EXCEPTIONS}), len(spelling.EXCEPTIONS))
        for form, modern, reason in spelling.EXCEPTIONS:
            with self.subTest(form=form):
                self.assertIn(form, words)
                self.assertTrue(reason)
                hits = self.modern(modern, phrase=True)["results"]
                self.assertTrue(any(m["form_original"] == form and "exception" in m["rules"]
                                    for r in hits for m in r["matches"]))

    def test_open_teh_list_is_used(self):
        used = {rasm(place[0]) for places in spelling.key_table(self.con).places.values()
                for place, rules in places if "open_teh" in rules}
        for noun in spelling.OPEN_TEH:
            self.assertTrue(any(p + noun in used for p in ("", "و", "ف", "ب", "ل")), noun)

    def test_a_hamza_typed_without_its_sign(self):
        for typed, signed in (("يستهزيون", "يستهزئون"), ("اسراييل", "إسرائيل"), ("رووف", "رؤوف"), ("رووسهم", "رؤوسهم"),
                              ("جاووا", "جاؤوا"), ("الرويا", "الرؤيا"), ("يياس", "ييأس"), ("استياسوا", "استيأسوا"),
                              ("كهيية", "كهيئة"), ("يسالونك", "يسألونك")):
            got = [[r["ref"] for r in spelling.spelling_search(self.con, w)["results"]] for w in (typed, signed)]
            self.assertTrue(got[0], typed)
            self.assertEqual(*got)
        self.assertEqual(spelling.spelling_search(self.con, "أينا")["total_ayat"], 1)      # 20:71, not أَءِنَّا

    def test_documented_collision_counts(self):
        c = spelling.collisions(self.con)
        got = {"keys_added": c["keys_added"], "forms_with_added_key": c["forms_with_added_key"],
               "merged": len(c["merged"]), "different_sound": len(c["different_sound"]), "split_forms": c["split_forms"],
               "omitted_endings": c["omitted_endings"]}
        self.assertEqual(got, {"keys_added": 3582, "forms_with_added_key": 3766, "merged": 107,
                               "different_sound": 45, "split_forms": 69, "omitted_endings": 93})
        doc = (REPO / "engine/SPELLING.md").read_text(encoding="utf-8")
        for name, n in got.items():
            self.assertIn(f"| `{name}` | {n:,} |", doc)
        rows = re.search(r"<!-- different words -->(.*?)<!-- end -->", doc, re.S).group(1).strip().split("\n")[2:]
        self.assertEqual(len(rows), 8)
        for row in rows:
            self.assertIn(row.split("|")[1].strip(), c["different_sound"])
        for key in spelling.RESPONSE_KEYS | spelling.RESULT_KEYS:
            self.assertIn(f"`{key}`", doc)
        for rule in spelling.RULES:
            self.assertIn(f"`{rule}`", doc)

    def test_word_mode_output_is_unchanged(self):
        """Modern mode writes nothing to the index and leaves word mode's result as it was."""
        before = search.search(self.con, "الرحمن")
        digest = hashlib.sha256(self.index.read_bytes()).hexdigest()
        self.modern("الرحمان")
        self.assertEqual(search.search(self.con, "الرحمن"), before)
        self.assertEqual(hashlib.sha256(self.index.read_bytes()).hexdigest(), digest)
        with self.assertRaises(sqlite3.OperationalError):
            self.con.execute("DELETE FROM token")

    def test_cli(self):
        def run(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = spelling.main([*argv, "--index", str(self.index)])
            return code, out.getvalue()
        code, out = run("الصلاة", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("DERIVED 55 ayat"))
        self.assertEqual(out.rstrip("\n").split("\n")[-1], f"# {search.DERIVED_NOTICE}")
        code, out = run("يا أيها الذين آمنوا", "--phrase", "--json")
        self.assertEqual((code, json.loads(out)["total_ayat"]), (0, 89))
        self.assertEqual(run("")[0], 1)


if __name__ == "__main__":
    unittest.main()
