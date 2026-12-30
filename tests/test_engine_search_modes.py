"""Search planning and paging: unknown modes, hamza level per word, limits of the affix mode."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import affix, build_index, search, spelling  # noqa: E402


class SearchModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="modes-"))
        build_index.build(cls.tmp / "i.sqlite")
        cls.con = search.open_index(cls.tmp / "i.sqlite")

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_a_mode_without_an_implementation_is_refused(self):
        """A name added to MODES only must not be answered as a word search."""
        self.assertEqual(search.MODES, ("word", "phrase", "prefix", "exact"))
        with mock.patch.object(search, "MODES", (*search.MODES, "ranked")):
            with self.assertRaises(search.SearchError):
                search.search(self.con, "يعقلون", "ranked")
        plan = [("يعقلون", "loose")]
        for call in (lambda: search._plan("يعقلون", "ranked"), lambda: search._fts_query(plan, "ranked"),
                     lambda: search._row(self.con, 1, plan, "ranked", ""), lambda: search._row(self.con, 1, [], "", "")):
            with self.assertRaises(search.SearchError):
                call()

    def test_a_separator_ends_the_reach_of_a_hamza(self):
        """«الأرض-ما» is «الأرض ما»: the hamza of one word does not make the other hamza-preserving."""
        spaced = "الأرض ما"
        for sep in ("-", "،", "/", "_", " - "):
            joined = spaced.replace(" ", sep)
            for run in (lambda q: search.search(self.con, q), lambda q: search.search(self.con, q, "prefix"),
                        lambda q: affix.affix_search(self.con, q), lambda q: spelling.spelling_search(self.con, q)):
                a, b = run(joined), run(spaced)
                self.assertEqual({**a, "query": ""}, {**b, "query": ""}, sep)
        self.assertEqual([w["level"] for w in search.search(self.con, "الأرض-ما", limit=0)["word_levels"]],
                         ["hamza-preserving", "hamza-insensitive"])

    def test_marks_do_not_split_a_word(self):
        for word in ("ٱلْأَرْضِ", "شَيْـًٔا", "الأَرْضِ", "ٱلسَّمَـٰوَٰتِ"):
            self.assertEqual(len(search.query_parts(word)), 1, word)

    def test_planning_of_the_golden_queries_is_unchanged(self):
        """Without a separator inside a word, the plan is the one made per whitespace-separated word."""
        golden = json.loads((REPO / "engine/golden/search-golden.json").read_text(encoding="utf-8"))["queries"]
        for e in golden:
            if e["mode"] in ("word", "prefix"):
                levels = [lv for _, lv in search._plan(e["query"], e["mode"])]
                self.assertEqual(levels, e["word_levels"], e["query"])

    def test_every_mode_refuses_the_same_limits_and_offsets(self):
        for run in (search.search, affix.affix_search, spelling.spelling_search):
            for kw in ({"limit": -1}, {"limit": search.LIMIT_MAX + 1}, {"offset": -3}, {"limit": 2.0}, {"offset": 0.0}):
                with self.subTest(run=run.__name__, **kw), self.assertRaises(search.SearchError):
                    run(self.con, "رحمة", **kw)
            self.assertEqual(run(self.con, "رحمة", limit=0)["results"], [])


if __name__ == "__main__":
    unittest.main()
