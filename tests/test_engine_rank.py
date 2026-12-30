# SPDX-License-Identifier: MIT
"""Ranked any-word search and its validator (engine/rank.py).

Quran words quoted here are verbatim from Tanzil Quran Text (Uthmani, version 1.1), CC BY 3.0, https://tanzil.net.
"""
import contextlib
import copy
import hashlib
import io
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import assistant, build_index, rank, search  # noqa: E402


def setUpModule():
    global TMP, INDEX, CON
    TMP = Path(tempfile.mkdtemp(prefix="engine-rank-"))
    INDEX = TMP / "quran-index.sqlite"
    build_index.build(INDEX, REPO)
    CON = search.open_index(INDEX)


def tearDownModule():
    CON.close()
    shutil.rmtree(TMP, ignore_errors=True)


class RankSearchTests(unittest.TestCase):
    QUESTION = "ما قصة أصحاب الكهف والرقيم؟"

    def test_a_question_word_mode_cannot_answer_is_ranked(self):
        self.assertEqual(search.search(CON, self.QUESTION)["total_ayat"], 0)
        res = rank.rank_search(CON, self.QUESTION)
        self.assertEqual(res["results"][0]["ref"], "18:9")
        self.assertEqual(res["results"][0]["matched_words_norm"], ["الكهف", "والرقيم"])
        self.assertEqual(res["ignored_words"], ["ما"])

    def test_response_shape_and_labels(self):
        base = search.search(CON, "الكهف")
        res = rank.rank_search(CON, "الكهف")
        self.assertLessEqual(set(base), set(res))
        self.assertLessEqual(set(base["results"][0]), set(res["results"][0]))
        self.assertEqual((res["mode"], res["ranked"]), ("ranked", True))
        for word in ("relevance", "authority", "meaning"):
            self.assertIn(word, res["rank_notice"])
        self.assertEqual(res["notice"], search.DERIVED_NOTICE)
        self.assertNotIn("ranked", search.MODES)  # the search modes are unchanged
        json.dumps(res)

    def test_results_are_verbatim_with_verbatim_spans(self):
        for r in rank.rank_search(CON, "جنات تجري الأنهار ماء", limit=50)["results"]:
            text, digest = CON.execute("SELECT text_original, text_sha256 FROM ayah WHERE surah = ? AND ayah = ?",
                                       (r["surah"], r["ayah"])).fetchone()
            self.assertEqual((r["text_original"], r["text_sha256"]), (text, digest))
            self.assertEqual(hashlib.sha256(r["text_original"].encode()).hexdigest(), digest)
            self.assertTrue(r["matches"] and r["matched_words_norm"])
            for m in r["matches"]:
                self.assertEqual(text[m["start"]:m["end"]], m["form_original"])

    def test_hits_are_the_union_of_the_single_word_searches(self):
        words = ["ماء", "نار", "الكهف"]
        want = {r["ref"] for w in words for r in search.search(CON, w)["results"]}
        res = rank.rank_search(CON, " ".join(words), limit=None)
        self.assertEqual({r["ref"] for r in res["results"]}, want)
        self.assertEqual(res["total_ayat"], len(want))
        self.assertEqual(res["match_level"], "mixed")

    def test_order_is_score_then_mushaf_and_paging_is_stable(self):
        q = "الله رحيم غفور"
        full = rank.rank_search(CON, q, limit=None)
        keys = [(-r["score"], r["surah"], r["ayah"]) for r in full["results"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual([r["rank"] for r in full["results"]], list(range(1, full["total_ayat"] + 1)))
        self.assertTrue(all(round(r["score"], rank.SCORE_DIGITS) == r["score"] for r in full["results"]))
        self.assertLess(len({k[0] for k in keys}), len(keys), "the query must have ties for this test")
        self.assertEqual(full, rank.rank_search(CON, q, limit=None))
        pages = [r["ref"] for o in range(0, 60, 20) for r in rank.rank_search(CON, q, 20, o)["results"]]
        self.assertEqual(pages, [r["ref"] for r in full["results"][:60]])
        self.assertEqual(rank.rank_search(CON, q, 5, 10 ** 9)["results"], [])

    def test_score_is_bm25(self):
        """The documented formula, computed here from the normalised words without FTS5."""
        plan = [("ماء", "strict"), ("نار", "loose")]
        docs = {(s, a): {"strict": st.split(), "loose": lo.split()} for s, a, st, lo in CON.execute(
            "SELECT surah, ayah, text_strict, text_loose FROM ayah_norm JOIN ayah ON id = ayah_id")}
        length = {k: len(d["strict"]) + len(d["loose"]) for k, d in docs.items()}  # both indexed columns
        avg, k1, b = sum(length.values()) / len(docs), 1.2, 0.75
        idf = {}
        for w, lv in plan:
            n = sum(w in d[lv] for d in docs.values())
            idf[w] = math.log((len(docs) - n + 0.5) / (n + 0.5))
        res = rank.rank_search(CON, "ماء نار", limit=None)["results"]
        self.assertGreater(len(res), 40)
        for r in res:
            k = (r["surah"], r["ayah"])
            want = 0.0
            for w, lv in plan:
                f = docs[k][lv].count(w)
                want += idf[w] * f * (k1 + 1) / (f + k1 * (1 - b + b * length[k] / avg))
            self.assertLessEqual(abs(r["score"] - want), 0.51 * 10 ** -rank.SCORE_DIGITS)

    def test_stop_words(self):
        only = rank.rank_search(CON, "ما", limit=1)
        self.assertEqual((only["only_stopwords"], only["ignored_words"], only["query_norm"]), (True, [], "ما"))
        self.assertEqual(only["total_ayat"], search.search(CON, "ما", limit=0)["total_ayat"])
        both = rank.rank_search(CON, "ماء ما", limit=0)  # ماء (hamza) is not the stop word ما
        self.assertEqual((both["query_norm"], both["ignored_words"]), ("ماء", ["ما"]))

    def test_hostile_input(self):
        clean = [r["ref"] for r in rank.rank_search(CON, "الكهف")["results"]]
        for q in ('" OR * الكهف ) NEAR(', "text_loose : الكهف", "الكهف*", "الكهف\x00", "{الكهف} + ^", "الكهف'; DROP TABLE ayah;--"):
            with self.subTest(q):
                self.assertEqual([r["ref"] for r in rank.rank_search(CON, q)["results"]], clean)
        # U+19B0 is dropped by FTS5's tokenizer: the word must match nothing, not «ما» (engine/search.py)
        odd = rank.rank_search(CON, "ما\u19b0")
        self.assertEqual((odd["total_ayat"], len(odd["unmatchable_words"])), (0, 1))
        self.assertEqual(rank.rank_search(CON, "abc 12")["unmatchable_words"], ["abc", "12"])
        for bad in ("", "  ", "؟!", "\u064e", "\udc80"):
            with self.subTest(bad), self.assertRaises(search.SearchError):
                rank.rank_search(CON, bad)
        for lim, off in ((-1, 0), (search.LIMIT_MAX + 1, 0), (1, -1), (1.0, 0), (1, 0.0), (True, 0), ("1", 0)):
            with self.assertRaises(search.SearchError):
                rank.rank_search(CON, "ماء", lim, off)
        letters = "بتثجحخدذرزسش"
        many = [a + b for a in letters for b in letters]
        self.assertEqual(rank.rank_search(CON, " ".join(many[:rank.MAX_WORDS]), 0)["results"], [])
        with self.assertRaises(search.SearchError):
            rank.rank_search(CON, " ".join(many[:rank.MAX_WORDS + 1]))
        rank.rank_search(CON, "ماء " * 5000, 1)  # repeats count once

    def test_command_line_prints_notice_and_licence(self):
        for extra in ([], ["--json"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(rank.main(["الكهف", "--index", str(INDEX), "--limit", "2", *extra]), 0)
            self.assertIn("CC BY 3.0", out.getvalue())
            self.assertIn("tanzil.net", out.getvalue())
            self.assertIn("not relevance", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rank.main(["؟", "--index", str(INDEX)]), 1)


class ValidateRankTests(unittest.TestCase):
    Q = "ماء نار الكهف ما abc"

    @classmethod
    def setUpClass(cls):
        cls.src = assistant.VerifiedText(CON)
        cls.good = rank.rank_search(CON, cls.Q, 5, 2)

    def check(self, payload, q=Q, limit=5, offset=2):
        return rank.validate_rank(self.src, payload, q, limit, offset)

    def test_real_responses_pass(self):
        self.assertEqual(self.check(self.good), [])
        self.assertEqual(self.check(json.loads(json.dumps(self.good))), [])
        for q, limit, offset in (("ما", 20, 0), ("abc", 20, 0), (" الكهف ", None, 0), ("ماء ما", 0, 0), ("نار", 7, 9999),
                                 ("الله رحيم غفور", 1000, 0), ("شيئا ٱلسَّمَـٰوَٰتِ إن", 200, 100)):
            with self.subTest(q):
                self.assertEqual(self.check(rank.rank_search(CON, q, limit, offset), q, limit, offset), [])

    def test_another_request_fails(self):
        self.assertTrue(self.check(self.good, q="نار"))
        self.assertTrue(self.check(self.good, limit=4))
        self.assertTrue(self.check(self.good, offset=1))
        self.assertTrue(self.check(self.good, q="؟"))

    def test_every_changed_value_is_refused(self):
        def swap(p):
            p["results"][0], p["results"][1] = p["results"][1], p["results"][0]
        other = search.get_ayah(CON, 1, 1)
        edits = {
            "extra key": lambda p: p.update(comment="x"), "missing key": lambda p: p.pop("rank_notice"),
            "notice": lambda p: p.update(rank_notice="relevance"), "label": lambda p: p.update(ranked=1),
            "mode": lambda p: p.update(mode="word"), "ignored": lambda p: p.update(ignored_words=[]),
            "levels": lambda p: p["word_levels"][0].update(level="x"), "total": lambda p: p.update(total_ayat=3),
            "total type": lambda p: p.update(total_ayat=True), "results": lambda p: p.update(results=None),
            "row type": lambda p: p["results"].__setitem__(0, "x"),
            "row key": lambda p: p["results"][0].update(comment="x"),
            "text": lambda p: p["results"][0].update(text_original=p["results"][0]["text_original"][:-1]),
            "hash": lambda p: p["results"][0].update(text_sha256="0" * 64),
            "surah": lambda p: p["results"][0].update(surah=1), "ref": lambda p: p["results"][0].update(ref="0:1"),
            "ayah without a query word": lambda p: p["results"][0].update(other),
            "no spans": lambda p: p["results"][0].update(matches=[]),
            "span moved": lambda p: p["results"][0]["matches"][0].update(start=0),
            "words": lambda p: p["results"][0].update(matched_words_norm=["ما"]),
            "rank": lambda p: p["results"][0].update(rank=1), "swapped": swap,
            "repeated": lambda p: p["results"].__setitem__(1, copy.deepcopy(p["results"][0])),
            "score rises": lambda p: p["results"][-1].update(score=99.0),
            "raw score": lambda p: p["results"][0].update(score=p["results"][0]["score"] + 1e-7),
            "score nan": lambda p: p["results"][0].update(score=float("nan")),
            "score text": lambda p: p["results"][0].update(score="9"),
        }
        for name, edit in edits.items():
            with self.subTest(name):
                p = copy.deepcopy(self.good)
                edit(p)
                self.assertTrue(self.check(p))
        for junk in (None, [], "x", {}):
            self.assertTrue(self.check(junk))

    def first_page(self):
        return copy.deepcopy(rank.rank_search(CON, self.Q, 5))

    def test_one_ayah_repeated_with_falling_scores_is_refused(self):
        p = self.first_page()
        row = p["results"][0]
        p["results"] = [{**copy.deepcopy(row), "rank": n, "score": row["score"] - n + 1} for n in range(1, 6)]
        errors = self.check(p, offset=0)
        self.assertFalse(any("results[0]" in e for e in errors))
        for n in range(1, 5):
            self.assertIn(f"rank.results[{n}]: ref is not the expected value", errors)

    def test_a_left_out_closer_ayah_is_refused(self):
        p, longer = self.first_page(), rank.rank_search(CON, self.Q, 6)
        p["results"] = [{**r, "rank": n} for n, r in enumerate(longer["results"][1:], 1)]
        self.assertTrue(self.check(p, offset=0))

    def test_only_the_true_total_passes(self):
        true = self.good["total_ayat"]
        self.assertGreater(true, 5)
        for total in (0, 1, 5, true - 1, true + 1, 6236, 6237, -1, float(true), None):
            p = self.first_page()
            p["total_ayat"] = total
            with self.subTest(total):
                self.assertIn("rank: total_ayat is not the expected value", self.check(p, offset=0))
        empty = {**self.first_page(), "total_ayat": 0, "results": []}
        self.assertTrue(self.check(empty, offset=0))
        self.assertTrue(self.check({**self.first_page(), "results": []}, offset=0))
        none = rank.rank_search(CON, "abc")  # no searchable word: no ayah may be counted
        self.assertEqual(self.check(none, "abc", 20, 0), [])
        self.assertTrue(self.check({**none, "total_ayat": 1}, "abc", 20, 0))
        beyond = rank.rank_search(CON, self.Q, 5, true + 10)
        self.assertEqual(self.check(beyond, offset=true + 10), [])
        self.assertTrue(self.check({**beyond, "offset": 0}, offset=true + 10))

    def test_hostile_values_are_reported_not_raised(self):
        for key, value in (("text_original", "\ud800"), ("text_original", None), ("ref", "\udc80"), ("ref", []),
                           ("matches", None), ("matches", []), ("score", -0.0), ("score", -1.0), ("score", 10 ** 400),
                           ("score", float("inf")), ("rank", True), ("surah", 18.0)):
            p = self.first_page()
            p["results"][0][key] = value
            with self.subTest(key, value=str(value)[:9].encode("unicode_escape")):
                self.assertIn(f"rank.results[0]: {key} is not the expected value", self.check(p, offset=0))
        self.assertFalse(rank._same(-0.0, 0.0))

    def test_requests_that_ranked_search_refuses_are_refused(self):
        letters = "بتثجحخدذرزسش"
        many = " ".join([a + b for a in letters for b in letters][:rank.MAX_WORDS + 1])
        for q, limit, offset in ((many, 5, 0), (self.Q, search.LIMIT_MAX + 1, 0), (self.Q, -1, 0), (self.Q, 5, -1),
                                 (self.Q + " \udc80", 5, 0), ("", 5, 0)):
            with self.subTest(limit=limit, offset=offset, words=len(q.split())):
                with self.assertRaises(search.SearchError):
                    rank.rank_search(CON, q, limit, offset)
                self.assertIn("refuses this request", self.check(self.first_page(), q, limit, offset)[0])

    def test_python_and_sqlite_scores_agree_over_many_queries(self):
        words = [w for (w,) in CON.execute("SELECT DISTINCT form_loose FROM token WHERE kind = 'word' AND "
                                           "form_loose != '' ORDER BY form_loose")]
        for i in range(0, len(words) - 5, len(words) // 60):
            q = " ".join(words[i:i + 4]) + " الله ما ماء"
            with self.subTest(i):
                self.assertEqual(self.check(rank.rank_search(CON, q, 1000), q, 1000, 0), [])


if __name__ == "__main__":
    unittest.main()
