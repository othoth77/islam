# SPDX-License-Identifier: MIT
"""Ranked any-word search (engine/rank.py) and the evaluation's metric code, checked by hand-computed cases.

Quran words quoted here are verbatim from Tanzil Quran Text (Uthmani, version 1.1), CC BY 3.0, https://tanzil.net.
"""
import contextlib
import copy
import hashlib
import importlib.util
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

EVAL = REPO / "engine" / "eval"


def load_tool(name: str):
    """Load an evaluation script from its file, as its command line does (it is no part of the engine)."""
    spec = importlib.util.spec_from_file_location(f"islam_tool_{name}", EVAL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
        for lim, off in ((-1, 0), (search.LIMIT_MAX + 1, 0), (1, -1)):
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


class MetricTests(unittest.TestCase):
    """evaluate.py against values worked out by hand."""

    @classmethod
    def setUpClass(cls):
        cls.ev = load_tool("evaluate")

    def one(self, ids, rel):
        return self.ev.metrics_one([(d, -i) for i, d in enumerate(ids)], rel)

    def test_binary_case(self):
        m = self.one(["x", "a", "y", "b"], {"a": 1, "b": 1})
        self.assertEqual((m["hit@1"], m["hit@5"], m["hit@10"], m["mrr@10"], m["rr"]), (0.0, 1.0, 1.0, 0.5, 0.5))
        self.assertAlmostEqual(m["map@10"], (1 / 2 + 2 / 4) / 2)
        self.assertAlmostEqual(m["ndcg@10"], 0.650921, places=6)  # (0.630930 + 0.430677) / (1 + 0.630930)

    def test_graded_gain(self):
        m = self.one(["b", "a"], {"a": 2, "b": 1})
        self.assertAlmostEqual(m["ndcg@10"], 0.859719, places=6)  # (1 + 2*0.630930) / (2 + 0.630930)

    def test_cut_offs(self):
        m = self.one([*"0123456789", "a"], {"a": 1})  # first relevant document at rank 11
        self.assertEqual((m["hit@10"], m["mrr@10"], m["ndcg@10"], m["map@10"]), (0.0, 0.0, 0.0, 0.0))
        self.assertAlmostEqual(m["rr"], 1 / 11)
        self.assertEqual(self.one([*"01234", "a"], {"a": 1})["hit@5"], 0.0)  # rank 6
        rel = {str(i): 1 for i in range(12)}  # 12 relevant, 10 places: the ideal list is cut at 10 too
        m = self.one(list(rel), rel)
        self.assertAlmostEqual(m["ndcg@10"], 1.0)
        self.assertAlmostEqual(m["map@10"], 10 / 12)

    def test_aggregation_counts_unanswered_and_skips_unjudged_questions(self):
        agg, per = self.ev.evaluate({"q1": [["a", 1]]}, {"q1": {"a": 1}, "q2": {"b": 1}, "q3": {}})
        self.assertEqual((agg["n"], len(per), agg["hit@1"], agg["ndcg@10"]), (2, 2, 0.5, 0.5))

    def test_paired_bootstrap(self):
        def rows(*v):
            return [{"m": x} for x in v]
        b = self.ev.bootstrap_diff
        self.assertEqual(b(rows(1, 0, 1), rows(1, 0, 1), "m"), [0.0, 0.0])
        self.assertEqual(b(rows(.75, .5), rows(.5, .25), "m"), [0.25, 0.25])  # paired: a constant difference
        self.assertEqual(b(rows(1, 0), rows(0, 0), "m"), [0.0, 1.0])  # means 0, .5, 1 with p = 1/4, 1/2, 1/4
        many = rows(*[i % 3 == 0 for i in range(60)]), rows(*[i % 5 == 0 for i in range(60)])
        self.assertEqual(b(*many, "m", seed=7), b(*many, "m", seed=7))
        lo, hi = b(*many, "m", seed=7)
        self.assertLess(lo, 20 / 60 - 12 / 60)
        self.assertGreater(hi, 20 / 60 - 12 / 60)


class CompareToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cmp = load_tool("compare")

    def test_difference_is_b_minus_a(self):
        r = self.cmp.compare(None, lambda c, t: ["x"], lambda c, t: [t], {"1": "a", "2": "b"}, {"1": {"a": 1}, "2": {"b": 1}})
        self.assertEqual((r["n"], r["a"]["hit@1"], r["b"]["hit@1"]), (2, 0.0, 1.0))
        self.assertEqual(r["b-a"]["hit@1"], {"diff": 1.0, "ci95": [1.0, 1.0]})

    def test_sets(self):
        public = self.cmp.load_public(CON)
        self.assertEqual({k: len(q) for k, (_, q) in public.items()},
                         {"public": 36, "public:word_overlap": 24, "public:no_word_overlap": 12})
        queries, qrels = self.cmp.load_golden(CON)["golden"]
        self.assertEqual(set(queries), set(qrels))
        self.assertTrue(all(qrels.values()))
        self.assertIn("2:33", qrels["G36"])  # an expected miss is judged against the ayat its author wanted
        self.assertTrue(all(self.cmp.load_modern(CON)["modern"][1].values()))

    def test_baselines_reproduce_the_recorded_results(self):
        """lex_or, lex_or_sw and the engine's word mode give the public numbers recorded on 2026-12-20."""
        recorded = json.loads((EVAL / "results/2026-12-20-results.json").read_text(encoding="utf-8"))
        recorded = recorded["collections"]["ayah"]["systems"]
        queries, qrels = self.cmp.load_public(CON)["public"]
        s = self.cmp.SYSTEMS
        for a, b, name_a, name_b in (("lex_or", "lex_or_sw", "lex_or", "lex_or_sw"),
                                     ("word", "word", "engine_word_and", "engine_word_and")):
            r = self.cmp.compare(CON, s[a], s[b], queries, qrels, n=10)
            for key, name in (("a", name_a), ("b", name_b)):
                self.assertEqual(r[key], {m: recorded[name]["public"][m] for m in self.cmp.METRICS}, name)


if __name__ == "__main__":
    unittest.main()
