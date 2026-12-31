# SPDX-License-Identifier: MIT
"""Family search (engine/family.py) and its validator.

Quran words quoted here are verbatim from Tanzil Quran Text (Uthmani, version 1.1), CC BY 3.0, https://tanzil.net.
"""
import contextlib
import copy
import io
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import assistant, build_index, family, search  # noqa: E402
from engine.normalize import exact_form  # noqa: E402


def setUpModule():
    global TMP, INDEX, CON, SRC
    TMP = Path(tempfile.mkdtemp(prefix="engine-family-"))
    INDEX = TMP / "quran-index.sqlite"
    build_index.build(INDEX, REPO)
    CON = search.open_index(INDEX)
    SRC = assistant.VerifiedText(CON)


def tearDownModule():
    CON.close()
    shutil.rmtree(TMP, ignore_errors=True)


def forms(query: str) -> dict[str, set[str]]:
    """level -> the verbatim words found, without their vowels"""
    out: dict[str, set[str]] = {level: set() for level in family.LEVELS}
    for r in family.family_search(CON, query, None)["results"]:
        for m in r["matches"]:
            out[m["how"]].add(family.normalize(m["form_original"], "loose"))
    return out


class FamilySearchTests(unittest.TestCase):
    def test_related_forms_are_found_and_say_how(self):
        found = forms("صبر")
        self.assertEqual(found["word"], {"صبر"})
        self.assertLessEqual({"صبروا", "واصبر", "بالصبر"}, found["stem"])
        self.assertLessEqual({"الصبرين", "صبار"}, found["skeleton"])

    def test_vowels_tell_a_particle_from_a_root_letter(self):
        for query, there, absent in (("كتاب", {"الكتب", "بالكتب", "كتبهم"}, {"تاب", "فتاب", "تابوا"}),
                                     ("فتح", {"فتحنا", "الفتح", "بالفتح"}, set()),
                                     ("وجدوا", {"وجدنا", "فوجد"}, {"جدا", "جدد"}),
                                     ("الألواح", {"الالواح", "الوح"}, set()),
                                     ("لباس", {"لباسا"}, {"باس", "الباسا"}),
                                     ("رحمة", {"لرحمة", "برحمة", "ورحمة"}, set()),
                                     ("ماء", {"ما", "الما"}, {"وما", "فما", "بما"}),
                                     ("الماء", {"ما", "الما"}, {"الم", "اليم"})):
            found = set().union(*forms(query).values())
            self.assertLessEqual(there, found, query)
            self.assertFalse(absent & found, query)

    def test_modern_spelling_is_found(self):
        for query in ("الصلاة", "إبراهيم", "السماوات", "شيئا"):
            self.assertTrue(forms(query)["word"], query)

    def test_the_spelling_of_the_mushaf_is_found_too(self):
        for typed, modern in (("الصلوة", "الصلاة"), ("العلمين", "العالمين"), ("السموت", "السماوات"), ("رحمت", "رحمة")):
            refs = [[(r["ref"], r["score"]) for r in family.family_search(CON, q, 100)["results"]] for q in (typed, modern)]
            self.assertEqual(*refs)

    def test_a_hamza_on_the_line_is_found_with_and_without_a_seat(self):
        """The text has يَسْتَهْزِءُونَ: its stem is that of يستهزئ, and the spelling of today is يستهزئون."""
        for query, least in (("يستهزئ", 16), ("يستهزئون", 14), ("يقرأ", 2), ("يشاء", 114), ("جاؤوا", 19), ("رؤوف", 11),
                             ("إسرائيل", 40), ("استيأسوا", 1), ("كهيئة", 2), ("أئذا", 12), ("أئنا", 9)):
            self.assertGreaterEqual(family.family_search(CON, query, 1)["total_ayat"], least, query)

    def test_what_modern_mode_finds_for_a_word_is_found_here_too(self):
        """Both spelling sets, whole expected answers. The gaps are gaps of modern mode too, ties of its reader (يأتي, يؤتي), or
        an ending that the text omits at some places of the form only (دعائي)."""
        known, short = {"يأتي", "يؤتي", "دعائي", "بمسيطر", "إذن", "وحيثما", "إلي"}, set()
        for name in ("modern-spelling", "modern-spelling-2"):
            for entry in json.loads((REPO / f"engine/golden/{name}.json").read_text(encoding="utf-8"))["queries"]:
                if " " not in entry["query"]:
                    found = {r["ref"] for r in family.family_search(CON, entry["query"], None)["results"]}
                    short |= {entry["query"]} if set(entry["expected_refs"]) - found else set()
        self.assertEqual(short, known)

    def test_a_different_word_is_not_called_the_same(self):
        for query, form in (("القيمة", "ٱلْقِيَـٰمَةِ"), ("سلم", "سَلَـٰمٌ"), ("عذابي", "عَذَابِ"), ("ديني", "دِينِ"), ("يأتي", "يَأْتِ")):
            found = family.family_search(CON, query, None)["results"]
            with self.subTest(query):
                self.assertNotIn((form, "word"), {(m["form_original"], m["how"]) for r in found for m in r["matches"]})

    def test_an_everyday_spelling_is_not_taken_for_another_word(self):
        """«ابن» stands in the text as ٱبْنُ and inside يَبْنَؤُمَّ; the second must not hide the first."""
        for query, least in (("ابن", 39), ("إله", 108)):
            self.assertGreaterEqual(family.family_search(CON, query, 1)["total_ayat"], least, query)

    def test_a_word_pasted_from_the_mushaf_finds_itself(self):
        table = family.index_table(CON)
        lost = set()
        for form in table.ayat_of:
            words, fields, marked = family._request(form, None, 0)
            if form not in table.matched(words, fields["only_stopwords"], marked):
                lost.add(exact_form(form)[0])
        self.assertEqual(lost, set(exact_form("""ٱلْأُمِّيِّـۧنَ أَلَّن يَـُٔودُهُۥ ٱمْرُؤٌا۟ بَـِٔيسٍۭ فَإِلَّمْ أَسْـَٔلَكَ لَدَا لِيَسُـۥٓـُٔوا۟ يَبْنَؤُمَّ بِـَٔالِ ٱلَّذَيْنِ وَجَنَّتُ وَأَلَّوِ
            ٱلْـَٔايَةَ ٱلْمَوْءُۥدَةُ""")[0].split()))
        for pasted, modern in (("ٱلْقِيَـٰمَةِ", "القيامة"), ("ءَايَـٰتِنَا", "آياتنا"), ("القيٰمة", "القيامة"), ("يَـٰقَوْمِ", "يا قوم")):
            refs = [[r["ref"] for r in family.family_search(CON, q, 100)["results"]] for q in (pasted, modern)]
            self.assertEqual(*refs)
        for both, words in (("كُتِبَ كِتَـٰبٌ", ("كُتِبَ", "كِتَـٰبٌ")), ("القيمة ٱلْقِيَـٰمَةِ", ("ٱلْقَيِّمَةِ", "ٱلْقِيَـٰمَةِ"))):
            found = family.family_search(CON, both, None)["results"]
            same = {exact_form(m["form_original"])[0] for r in found for m in r["matches"] if m["how"] == "word"}
            self.assertLessEqual({exact_form(w)[0] for w in words}, same)
        self.assertEqual(family.family_search(CON, "سُبْحَـٰنَهُۥ صبر")["ignored_words"], ["سبحنه"])
        answer = family.family_search(CON, "يَوْمَ ٱلْقِيَـٰمَةِ", 5)
        self.assertEqual(family.validate_family(SRC, answer, "يَوْمَ ٱلْقِيَـٰمَةِ", 5), [])
        self.assertTrue(family.validate_family(SRC, answer, "يوم القيمة", 5))

    def test_a_hamza_keeps_its_letter(self):
        """Normalising twice, with and then without hamza, would turn أصحاب into صحاب."""
        self.assertEqual(family.normalize(family.modern_form("أَصْحَـٰبُ"), "loose"), "اصحاب")

    def test_results_are_verbatim_and_ordered(self):
        res = family.family_search(CON, "ما جزاء الصابرين؟", 50)
        self.assertEqual(res["ignored_words"], ["ما"])
        self.assertEqual([r["rank"] for r in res["results"]], list(range(1, 51)))
        keys = [(-r["score"], r["surah"], r["ayah"]) for r in res["results"]]
        self.assertEqual(keys, sorted(keys))
        for r in res["results"]:
            self.assertEqual(SRC.ayah(r["surah"], r["ayah"]), (r["text_original"], r["text_sha256"]))
            self.assertTrue(r["matches"] and r["matched_words_norm"])
            for m in r["matches"]:
                self.assertEqual(r["text_original"][m["start"]:m["end"]], m["form_original"])
        parts = [family.family_search(CON, "ما جزاء الصابرين؟", 20, o)["results"] for o in (0, 20, 40)]
        self.assertEqual(sum(parts, [])[:50], res["results"])

    def test_score_is_bm25_of_the_three_levels(self):
        """Recomputed from the matches: «زوج» has a stem and a skeleton that are the word itself."""
        res = family.family_search(CON, "زوج", None)
        n, table = len(SRC.ayat), family.index_table(CON)
        times = {level: {} for level in family.LEVELS}
        for r in res["results"]:
            for m in r["matches"]:
                for level in family.LEVELS[family.LEVELS.index(m["how"]):]:
                    times[level][r["ref"]] = times[level].get(r["ref"], 0) + 1
        length = {f"{s}:{a}": table.length[i] for i, (s, a) in enumerate(sorted(SRC.ayat), 1)}
        for r in res["results"]:
            score = 0.0
            for found in times.values():
                f = found.get(r["ref"], 0)
                score += math.log(1 + (n - len(found) + .5) / (len(found) + .5)) * f * 2.2 / (
                    f + 1.2 * (0.8 + 0.2 * length[r["ref"]] / table.average))
            self.assertAlmostEqual(r["score"], score, 3)

    def test_function_words(self):
        only = family.family_search(CON, "من هو")
        self.assertTrue(only["only_stopwords"] and only["total_ayat"])
        self.assertEqual(only["ignored_words"], [])
        self.assertGreater(family.family_search(CON, "إن")["total_ayat"], 0)
        self.assertEqual(family.family_search(CON, "النبي")["ignored_words"], [])

    def test_every_left_out_word_of_the_text_is_found_alone(self):
        """القرآن is left out of a question, but alone it must be found, though the text writes it otherwise (ٱلْقُرْءَانُ)."""
        for word in sorted({*assistant._STOP_LIST, *family._MORE}):
            if search.search(CON, word)["total_ayat"]:
                self.assertGreater(family.family_search(CON, word, 1)["total_ayat"], 0, word)
        self.assertEqual(*(family.family_search(CON, w, 1)["total_ayat"] for w in ("القرآن", "قرآن")))

    def test_the_name_of_god_is_not_the_pronoun(self):
        for word in ("الله", "لله", "اللهم"):
            found = set().union(*forms(word).values())
            self.assertLessEqual({"الله", "لله", "ولله", "اللهم"}, found, word)
            self.assertFalse({"له", "لهم"} & found, word)

    def test_a_word_given_twice_counts_once(self):
        """«الصلاة صلاة» have one stem, whose score must not be added twice."""
        table = family.index_table(CON)
        terms = {t[::2] for t in table._terms(["الصلاة", "صلاة"], False, {})}
        self.assertEqual(sum(level == "stem" for level, _ in terms), 1)
        holding = {i for form, at in table.ayat_of.items() if family.normalize(form, "loose") == "بالصلوة" for i in at}
        one, two = (dict((i, s) for s, i in table.order(w)) for w in (["صلاة"], ["الصلاة", "صلاة"]))
        only_stem = next(i for i in two if i in holding)
        self.assertEqual(one[only_stem], two[only_stem])

    def test_labels(self):
        res = family.family_search(CON, "صبر")
        self.assertEqual((res["mode"], res["derived"], res["notice"]), ("family", True, search.DERIVED_NOTICE))
        for word in ("DERIVED", "not reviewed by a linguist", "not relevance", "NOT a count"):
            self.assertIn(word, res["family_notice"])
        self.assertNotIn("family", search.MODES)

    def test_hostile_input(self):
        for q in ("", "  ", "؟!", "\ud800", " ".join(chr(0x62D + i % 14) + chr(0x641 + i // 14) for i in range(110))):
            with self.assertRaises(search.SearchError, msg=repr(q)):
                family.family_search(CON, q)
        for q in ('" OR 1', "NEAR(a b)", "a*", "ﷺ", "abc", "2:255", "ٱ" * 300, "و", "ال", "صبر\u200c"):
            res = family.family_search(CON, q, 3)
            self.assertEqual(family.validate_family(SRC, res, q, 3), [], q)
        res = family.family_search(CON, "abc صبر")
        self.assertEqual(res["unmatchable_words"], ["abc"])
        for page in ((-1, 0), (5, -1)):
            with self.assertRaises(search.SearchError):
                family.family_search(CON, "صبر", *page)

    def test_command_line(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(family.main(["صبر", "--index", str(INDEX), "--limit", "2"]), 0)
        self.assertIn(family.FAMILY_NOTICE, out.getvalue())
        self.assertIn("Tanzil", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(family.main(["؟", "--index", str(INDEX)]), 1)


class ValidatorTests(unittest.TestCase):
    Q = "ما جزاء الصابرين؟"

    def setUp(self):
        self.good = family.family_search(CON, self.Q, 5)

    def problems(self, payload, *request):
        return family.validate_family(SRC, payload, *(request or (self.Q, 5)))

    def test_real_answers_pass(self):
        for q in (self.Q, "الصلاة", "من هو", "كتاب", "إسرائيل", "أبا إبراهيم وموسى"):
            for limit, offset in ((5, 0), (7, 30), (3, 9999)):
                self.assertEqual(self.problems(family.family_search(CON, q, limit, offset), q, limit, offset), [], q)
        self.assertEqual(family.validate_family(CON, self.good, self.Q, 5), [])

    def test_another_request_fails(self):
        for request in (("صبر", 5), (self.Q, 4), (self.Q, 5, 1), ("", 5), (self.Q, -1)):
            self.assertTrue(self.problems(self.good, *request), request)

    def test_every_changed_value_is_refused(self):
        def changes(v):
            if isinstance(v, bool):
                return [not v, int(v)]
            if isinstance(v, (int, float)):
                return [v + 1, str(v), type(v) is int and float(v)]
            if isinstance(v, str):
                return [v + " ", "", None]
            return [None, [*v, "x"]] if isinstance(v, list) else ["x"]

        def walk(node, path=()):
            for k, v in list(node.items() if isinstance(node, dict) else enumerate(node)):
                yield (*path, k), v
                if isinstance(v, (dict, list)):
                    yield from walk(v, (*path, k))
        n = 0
        for path, value in walk(self.good):
            for new in changes(value):
                bad = copy.deepcopy(self.good)
                node = bad
                for k in path[:-1]:
                    node = node[k]
                node[path[-1]] = new
                self.assertTrue(self.problems(bad), (path, new))
                n += 1
        self.assertGreater(n, 200)

    def test_left_out_swapped_added_and_foreign_parts_are_refused(self):
        rows = self.good["results"]
        for changed in (rows[1:], rows[:-1], [rows[1], rows[0], *rows[2:]], [rows[0]] * 5, [*rows, rows[0]], "x", None, [1] * 5):
            self.assertTrue(self.problems({**self.good, "results": changed}))
        self.assertTrue(self.problems({**self.good, "comment": "x"}))
        self.assertTrue(self.problems({**self.good, "results": [{**rows[0], "tafsir": "x"}, *rows[1:]]}))
        for payload in (None, [], "x", {}):
            self.assertTrue(self.problems(payload))

    def test_a_changed_index_is_noticed(self):
        """The validator reads the verified text, not the index's word table."""
        table = copy.deepcopy(family.index_table(CON))
        table.forms_of["word", "الصابرين"].pop()
        with mock.patch.object(family, "index_table", return_value=table):
            self.assertTrue(self.problems(family.family_search(CON, self.Q, 5)))

    def test_json_round_trip(self):
        self.assertEqual(self.problems(json.loads(json.dumps(self.good))), [])


if __name__ == "__main__":
    unittest.main()
