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

from engine import build_index, search  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
