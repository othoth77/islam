# SPDX-License-Identifier: MIT
"""Statistics tests (P3): engine/stats.py against independent computations from the XML files.

Independent means: the canonical XML and the Tanzil metadata are parsed here with regular expressions
(no ElementTree, no index), tokens are split on single spaces, marks are recognised by an explicit
code-point list, and letters by Unicode properties (category Lo, name 'ARABIC LETTER ...') rather than
the character class used in engine/stats.py.
"""
import collections
import contextlib
import html
import io
import json
import re
import shutil
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import METADATA_XML, QURAN_XML, build_index, search, stats  # noqa: E402

IGNORABLE = set(chr(c) for c in [*range(0x0610, 0x061B), *range(0x064B, 0x0660), 0x0670, 0x0640,
                                 *range(0x06D6, 0x06EE)])


def xml_surahs() -> dict[int, list[str]]:
    raw = (REPO / QURAN_XML).read_text(encoding="utf-8")
    out = {}
    for sm in re.finditer(r'<sura index="(\d+)"[^>]*>(.*?)</sura>', raw, re.S):
        out[int(sm.group(1))] = [html.unescape(t) for t in re.findall(r'<aya index="\d+" text="([^"]*)"', sm.group(2))]
    return out


def xml_metadata() -> dict[int, tuple[int, str]]:
    raw = (REPO / METADATA_XML).read_text(encoding="utf-8")
    return {int(m.group(1)): (int(m.group(2)), m.group(3))
            for m in re.finditer(r'<sura index="(\d+)" ayas="(\d+)"[^>]*? type="(\w+)"', raw)}


def is_letter(ch: str) -> bool:
    return unicodedata.category(ch) == "Lo" and unicodedata.name(ch, "").startswith("ARABIC LETTER ")


def split_tokens(text: str) -> tuple[list[str], list[str]]:
    toks = text.split(" ")
    marks = [t for t in toks if all(c in IGNORABLE for c in t)]
    return [t for t in toks if t not in marks], marks


def independent_norm(word: str, level: str) -> str:
    """Category-based normaliser written for this test (not engine.normalize): NFD; strict: a hamza sign
    becomes ء and drops a seat letter ا و ي ى under it; loose: hamza signs and ء removed; then only
    category Lo letters are kept, ٱ → ا, ى → ي."""
    out: list[str] = []
    for ch in unicodedata.normalize("NFD", word):
        if ch in "\u0654\u0655":
            if level == "loose":
                continue
            k = len(out) - 1
            while k >= 0 and unicodedata.category(out[k]) == "Mn":
                k -= 1
            if k >= 0 and out[k] in "\u0627\u0648\u064a\u0649":
                del out[k]
            out.append("\u0621")
        elif not (ch == "\u0621" and level == "loose"):
            out.append(ch)
    return "".join(c for c in out if unicodedata.category(c) == "Lo").replace("\u0671", "\u0627").replace(
        "\u0649", "\u064a")


# History: this independent normaliser found an engine bug in ٱمْرِئٍۭ (52:21) — NFD orders the small low
# meem U+06ED before the hamza sign and the seat rule kept the yeh. Fixed in engine/p1-core a177eed; the
# engine and this normaliser now agree on every token.


class StatsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="engine-stats-"))
        cls.manifest = build_index.build(cls.tmp / "quran-index.sqlite", REPO)
        cls.con = search.open_index(cls.tmp / "quran-index.sqlite")
        cls.stats = stats.compute(cls.con)
        cls.xml = xml_surahs()
        cls.meta = xml_metadata()

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_totals_match_independent_counts(self):
        t = self.stats["totals"]
        ayat = [a for s in sorted(self.xml) for a in self.xml[s]]
        words = marks = letters = 0
        for a in ayat:
            w, m = split_tokens(a)
            words += len(w)
            marks += len(m)
            letters += sum(1 for ch in a if is_letter(ch))
        self.assertEqual((t["surahs"], t["ayat"], t["words"], t["marks"], t["tokens"]),
                         (114, 6236, 77433, 4379, 81812))
        self.assertEqual((len(self.xml), len(ayat), words, marks), (114, 6236, 77433, 4379))
        self.assertEqual(t["letters"], letters)
        self.assertEqual(t["letters"], 325386)

    def test_per_surah_counts(self):
        rows = self.stats["surahs"]
        self.assertEqual([r["number"] for r in rows], list(range(1, 115)))
        for r in rows:
            n = r["number"]
            w, m = zip(*(split_tokens(a) for a in self.xml[n]))
            with self.subTest(surah=n):
                self.assertEqual(r["ayat"], self.meta[n][0])
                self.assertEqual(r["ayat"], r["ayah_count_metadata"])
                self.assertEqual(r["ayat"], len(self.xml[n]))
                self.assertEqual(r["words"], sum(map(len, w)))
                self.assertEqual(r["marks"], sum(map(len, m)))
                self.assertEqual(r["letters"], sum(1 for a in self.xml[n] for ch in a if is_letter(ch)))
                self.assertEqual(r["revelation"], self.meta[n][1])
        for k in ("ayat", "words", "marks", "letters"):
            self.assertEqual(sum(r[k] for r in rows), self.stats["totals"][k], k)

    def test_known_surah_values(self):
        by = {r["number"]: r for r in self.stats["surahs"]}
        self.assertEqual((by[1]["ayat"], by[1]["words"]), (7, 29))
        self.assertEqual((by[2]["ayat"], by[108]["ayat"]), (286, 3))
        self.assertEqual(max(by.values(), key=lambda r: r["ayat"])["number"], 2)

    def test_meccan_medinan_totals(self):
        rev = self.stats["revelation"]
        self.assertEqual(sorted(rev), ["Meccan", "Medinan"])
        for kind in rev:
            nums = [n for n, (_, k) in self.meta.items() if k == kind]
            self.assertEqual(rev[kind]["surahs"], len(nums))
            self.assertEqual(rev[kind]["ayat"], sum(self.meta[n][0] for n in nums))
        self.assertEqual((rev["Meccan"]["surahs"], rev["Meccan"]["ayat"]), (86, 4613))
        self.assertEqual((rev["Medinan"]["surahs"], rev["Medinan"]["ayat"]), (28, 1623))
        for k in ("surahs", "ayat", "words", "marks", "letters"):
            self.assertEqual(rev["Meccan"][k] + rev["Medinan"][k], self.stats["totals"][k], k)

    def test_word_frequency(self):
        wf = self.stats["word_frequency"]
        top = wf["loose"]
        self.assertEqual(len(top), stats.DEFAULT_TOP)
        self.assertEqual([x["rank"] for x in top], list(range(1, len(top) + 1)))
        keys = [(-x["occurrences"], x["form"]) for x in top]
        self.assertEqual(keys, sorted(keys))
        # Independent occurrence counts for two forms, by explicit patterns over the verbatim tokens.
        ig = "[" + re.escape("".join(sorted(IGNORABLE))) + "]*"
        allah = re.compile("^" + ig + "ء?" + ig + "[اٱأإآ]" + ig + ig.join("لله") + ig + "$")
        # Hamza-preserving level: no hamza may precede the alef (excludes the interrogative ءَآللَّهُ).
        allah_strict = re.compile("^" + ig + "[اٱ]" + ig + ig.join("لله") + ig + "$")
        yaqilun = re.compile("^" + ig + ig.join("يعقلون") + ig + "$")
        counts = collections.Counter()
        for s in self.xml:
            for a in self.xml[s]:
                for tok in a.split(" "):
                    counts["الله"] += bool(allah.match(tok))
                    counts["الله strict"] += bool(allah_strict.match(tok))
                    counts["يعقلون"] += bool(yaqilun.match(tok))
        by = {x["form"]: x for x in top}
        self.assertEqual(by["الله"]["occurrences"], counts["الله"])
        self.assertEqual(counts["الله"], 2155)
        self.assertEqual(by["الله"]["ayat"], 1567)
        strict = {x["form"]: x for x in wf["strict"]}
        self.assertEqual(strict["الله"]["occurrences"], counts["الله strict"])
        self.assertEqual((counts["الله strict"], strict["الله"]["ayat"]), (2153, 1566))
        self.assertEqual(top[0]["form"], "من")
        full = stats.compute(self.con, top=10**6)
        self.assertEqual(sum(x["occurrences"] for x in full["word_frequency"]["loose"]), 77433)
        self.assertEqual(len(full["word_frequency"]["loose"]), self.stats["totals"]["distinct_word_forms_loose"])
        self.assertEqual(sum(x["occurrences"] for x in full["word_frequency"]["strict"]), 77433)
        self.assertEqual(len(full["word_frequency"]["strict"]), self.stats["totals"]["distinct_word_forms_strict"])
        y = {x["form"]: x for x in full["word_frequency"]["loose"]}["يعقلون"]
        self.assertEqual((y["occurrences"], y["ayat"]), (counts["يعقلون"], 22))

    def test_statistics_md_names_the_locked_index(self):
        lock = json.loads((REPO / "engine" / "index-lock.json").read_text(encoding="utf-8"))
        h = lock["content_sha256"]
        text = (REPO / "engine" / "STATISTICS.md").read_text(encoding="utf-8")
        self.assertIn(f"content_sha256 `{h[:8]}…{h[-4:]}`", text)

    def test_figures_quoted_in_statistics_md(self):
        """Every figure engine/STATISTICS.md presents, recomputed independently and pinned."""
        occ = {lv: collections.Counter() for lv in ("loose", "strict")}
        ayat_of = {lv: collections.defaultdict(set) for lv in ("loose", "strict")}
        for s in self.xml:
            for i, a in enumerate(self.xml[s]):
                for w in split_tokens(a)[0]:
                    for lv in occ:
                        f = independent_norm(w, lv)
                        occ[lv][f] += 1
                        ayat_of[lv][f].add((s, i))
        full = stats.compute(self.con, top=10**6)
        for lv in occ:
            got = {x["form"]: (x["occurrences"], x["ayat"]) for x in full["word_frequency"][lv]}
            self.assertEqual(got, {f: (n, len(ayat_of[lv][f])) for f, n in occ[lv].items()}, lv)
        t = self.stats["totals"]
        self.assertEqual((len(occ["loose"]), len(occ["strict"])), (14584, 14694))
        self.assertEqual((t["distinct_word_forms_loose"], t["distinct_word_forms_strict"]), (14584, 14694))
        hapax = {lv: sum(1 for n in occ[lv].values() if n == 1) for lv in occ}
        self.assertEqual((hapax["loose"], hapax["strict"]), (8516, 8613))
        self.assertEqual((t["hapax_word_forms_loose"], t["hapax_word_forms_strict"]), (8516, 8613))
        top = {lv: [(x["form"], x["occurrences"], x["ayat"]) for x in self.stats["word_frequency"][lv][:5]]
               for lv in occ}
        self.assertEqual(top["loose"], [("من", 2763, 2023), ("الله", 2155, 1567), ("ان", 1605, 1352),
                                        ("في", 1185, 1005), ("ما", 1048, 918)])
        self.assertEqual(top["strict"][:3], [("من", 2763, 2023), ("الله", 2153, 1566), ("ءن", 1604, 1351)])
        self.assertEqual((occ["strict"]["ما"], len(ayat_of["strict"]["ما"])), (1013, 890))
        # Revelation classes: words, letters and marks per Tanzil type, from the XML and the metadata.
        rev = {}
        for n, (_, kind) in self.meta.items():
            r = rev.setdefault(kind, [0, 0, 0])
            for a in self.xml[n]:
                w, m = split_tokens(a)
                r[0] += len(w)
                r[1] += sum(1 for ch in a if is_letter(ch))
                r[2] += len(m)
        self.assertEqual(rev, {"Meccan": [47440, 196964, 2356], "Medinan": [29993, 128422, 2023]})
        for kind, (w, letters, m) in rev.items():
            got = self.stats["revelation"][kind]
            self.assertEqual((got["words"], got["letters"], got["marks"]), (w, letters, m))
        # Surah examples.
        by = {r["number"]: r for r in self.stats["surahs"]}
        for n, want in ((1, (7, 29, 139)), (2, (286, 6117, 25841))):
            ind = (len(self.xml[n]), sum(len(split_tokens(a)[0]) for a in self.xml[n]),
                   sum(1 for a in self.xml[n] for ch in a if is_letter(ch)))
            self.assertEqual(ind, want)
            self.assertEqual((by[n]["ayat"], by[n]["words"], by[n]["letters"]), want)

    def test_hamza_signs_are_not_letters(self):
        """Hamza written as a combining sign (U+0654/U+0655) is not a letter under the definition."""
        signs = [(a, i) for s in self.xml for a in self.xml[s] for i, ch in enumerate(a) if ch in "\u0654\u0655"]
        self.assertEqual(len(signs), 773)
        self.assertEqual(sum(1 for a, i in signs if i and a[i - 1] == "\u0640"
                             or i > 1 and a[i - 2] == "\u0640"), 772)
        self.assertEqual(stats.count_letters("\u0640\u0654\u0655"), 0)
        self.assertEqual(self.stats["totals"]["letters"] + len(signs), 326159)  # quoted in STATISTICS.md
        self.assertEqual(stats.count_letters("ءأإؤئ"), 5)

    def test_output_is_deterministic_and_traceable(self):
        a = stats.render(self.stats)
        b = stats.render(stats.compute(self.con))
        self.assertEqual(a, b)
        lock = json.loads((REPO / "engine/index-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(self.stats["index"]["content_sha256"], self.manifest["content_sha256"])
        self.assertEqual(self.stats["index"]["content_sha256"], lock["content_sha256"])
        self.assertEqual(self.stats["index"]["source_sha256"], lock["source"]["sha256"])
        self.assertEqual(json.loads(a)["totals"]["ayat"], 6236)

    def test_letter_definition_matches_unicode_properties(self):
        used = sorted({ch for s in self.xml for a in self.xml[s] for ch in a})
        self.assertEqual([c for c in used if stats.count_letters(c)], [c for c in used if is_letter(c)])
        self.assertEqual(len([c for c in used if is_letter(c)]), 36)  # 35 of U+0621..U+064A (no U+0622) + U+0671
        self.assertEqual(stats.count_letters("ٱلرَّحْمَـٰنِ"), 6)  # ٱ ل ر ح م ن; tatweel, dagger alef excluded

    def test_cli_writes_only_to_allowed_places(self):
        out = self.tmp / "s.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self._cli(out)
        self.assertEqual(len(json.loads(out.read_text(encoding="utf-8"))["word_frequency"]["loose"]), 5)
        self.assertFalse((REPO / "engine" / "x.json").exists())

    def _cli(self, out):
        self.assertEqual(stats.main(["--index", str(self.tmp / "quran-index.sqlite"), "--top", "5",
                                     "--out", str(out)]), 0)
        self.assertEqual(stats.main(["--index", str(self.tmp / "quran-index.sqlite"),
                                     "--out", str(REPO / "engine" / "x.json")]), 1)


if __name__ == "__main__":
    unittest.main()
