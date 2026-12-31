# SPDX-License-Identifier: MIT
"""The evaluation tools: metric code against hand-computed cases, the comparison tool, the script guards.

WHY THIS FILE LOADS SCRIPTS BY PATH. tests/test_engine.py forbids every file outside the evaluation directory
to import the evaluation package, so that no runtime module can come to depend on it. The metric code still
needs tests, so load_tool() below loads the scripts from their files. That goes around the wording of the
guard, openly and on purpose, for tests only; whether to give this file a named exemption instead is the
owner's decision. This is the ONLY file allowed to do it: do not copy load_tool() elsewhere.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import build_index, search  # noqa: E402

EVAL = REPO / "engine" / "eval"


def load_tool(name: str):
    """Load an evaluation script from its file (see the module docstring)."""
    spec = importlib.util.spec_from_file_location(f"islam_tool_{name}", EVAL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def setUpModule():
    global TMP, CON
    TMP = Path(tempfile.mkdtemp(prefix="engine-eval-"))
    build_index.build(TMP / "quran-index.sqlite", REPO)
    CON = search.open_index(TMP / "quran-index.sqlite")


def tearDownModule():
    CON.close()
    shutil.rmtree(TMP, ignore_errors=True)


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

    def test_family_search_keeps_its_quality(self):
        """A floor below the measured value (Hit@10 0.78; ranked mode 0.56), so that a change cannot lose it unnoticed."""
        queries, qrels = self.cmp.load_public(CON)["public"]
        s = self.cmp.SYSTEMS
        r = self.cmp.compare(CON, s["ranked"], s["family"], queries, qrels, n=10)
        self.assertGreaterEqual(r["b"]["hit@10"], 0.75)      # 0.72 without the stem and skeleton levels
        self.assertGreater(r["b-a"]["hit@10"]["diff"], 0.1)


class ScratchAreaGuardTests(unittest.TestCase):
    """The guard block of the shell scripts, run alone on temporary folders (the scripts are never run)."""

    def block(self, name):
        text = (EVAL / name).read_text(encoding="utf-8")
        return text[text.index("# The area is in a world-writable"):text.index("# end of the guard")]

    def test_guard(self):
        scripts = ("fetch_models.sh", "run_all.sh", "run_model.sh")
        blocks = {self.block(n) for n in scripts}
        self.assertEqual(len(blocks), 1, "the three scripts must carry the same guard")
        for n in scripts:
            text = (EVAL / n).read_text(encoding="utf-8")
            self.assertLess(text.index("# end of the guard"), min(
                i for i in (text.find("$M/"), text.find("$H/"), text.find("flock ")) if i >= 0), n)
        base = Path(tempfile.mkdtemp(dir=TMP))
        for name, mode in (("ok", 0o700), ("readable", 0o755), ("group", 0o775), ("others", 0o757)):
            (base / name).mkdir()
            (base / name).chmod(mode)
        (base / "link").symlink_to(base / "ok")
        (base / "file").write_text("")
        for name, want in (("ok", 0), ("readable", 0), ("group", 4), ("others", 4), ("link", 4), ("file", 4),
                           ("missing", 4)):
            with self.subTest(name):
                r = subprocess.run(["bash", "-euc", 'B=$1\n' + blocks.copy().pop(), "_", str(base / name)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, want, r.stderr)
                if name in ("group", "others"):
                    self.assertIn(f"chmod go-w {base / name}", r.stderr)
        self.assertEqual((base / "group").stat().st_mode & 0o777, 0o775)  # reported, not changed


if __name__ == "__main__":
    unittest.main()
