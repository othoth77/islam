# SPDX-License-Identifier: MIT
"""Search-quality tests (P2): the engine against an INDEPENDENT computation over the verbatim XML.

The golden set is engine/golden/search-golden.json. For every query the expected ayat are recomputed
here without engine.normalize (used only to check how many words a pattern must have), the token
table or FTS5:

* the canonical XML is parsed with a regular expression (not ElementTree) and html.unescape;
* each ayah is split on single spaces (the engine uses a regex tokenizer);
* each entry states the level of every query word. Word and prefix mode: a whitespace-separated query
  word containing a hamza (one of HAMZA_FORMS below: ء أ إ ؤ ئ or a hamza sign; alef madda آ is a madd,
  not a hamza) is "strict" (hamza-preserving), any other word "loose" (hamza-insensitive). Phrase mode:
  one level for the phrase, strict if any word has a hamza. The test checks the levels against the
  query text and against the engine's word_levels and match_level;
* each query word is an explicit pattern written in the golden file. Letters are literal; shorthands:
    loose:  A = [ا ٱ أ إ آ], Y = [ي ى ئ], W = [و ؤ], H = an optional standalone hamza ء;
    strict: A = [ا ٱ], Y = [ي ى], Z = one hamza: ء أ إ ؤ ئ, or a hamza sign U+0654/U+0655 (optionally
            on a seat letter ا و ي ى with only vowel signs between seat and sign);
* between letters, only the code points listed in IGNORABLE below may occur (vocalisation and
  Quranic annotation signs, written here by code point, not imported from the engine); at the strict
  level the hamza signs U+0654/U+0655 are hamzas, not ignorable;
* exact-mode queries: ayah and query are decomposed (NFD), each run of Unicode non-spacing marks
  (category Mn) is sorted by code point, and a match must start at a letter (unless the query starts
  with a mark) and must not be followed by a mark of the same letter.

The heuristic affix mode (engine/affix.py) is measured against hand labels in
engine/golden/affix-labels.json. Those labels were made by an AI agent reading the matched forms in
context; they are not a scholarly judgement.
"""
import html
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

from engine import QURAN_XML, QURAN_XML_SHA256, affix, build_index, search  # noqa: E402
from engine.normalize import NORMALIZATION_VERSION, query_words  # noqa: E402

GOLDEN = REPO / "engine/golden/search-golden.json"
AFFIX_LABELS = REPO / "engine/golden/affix-labels.json"

# Code points allowed between and around the letters of a query pattern (written out, by range):
IGNORABLE = "".join(chr(c) for c in [
    *range(0x0610, 0x061B),  # Arabic signs above/below (sallallahou etc.)
    *range(0x064B, 0x0660),  # fathatan .. wavy hamza below: harakat, tanwin, shadda, sukun, maddah, hamza marks
    0x0670,                  # superscript (dagger) alef
    0x0640,                  # tatweel
    *range(0x06D6, 0x06EE),  # Quranic annotation signs, small letters, sajdah sign, small low meem
])
IGNORABLE_STRICT = IGNORABLE.replace("\u0654", "").replace("\u0655", "")
HAMZA_FORMS = "\u0621\u0623\u0625\u0624\u0626\u0654\u0655"  # ء أ إ ؤ ئ, hamza above/below signs (not آ)
_VOWELS = "[\u064B-\u0653\u0656-\u065F\u0670]*"
_Z = "(?:[\u0621\u0623\u0625\u0624\u0626]|[\u0627\u0648\u064A\u0649]?" + _VOWELS + "[\u0654\u0655])"
SHORTHAND = {
    "loose": {"A": "[اٱأإآ]", "Y": "[يىئ]", "W": "[وؤ]", "H": "ء?"},
    "strict": {"A": "[اٱ]", "Y": "[يى]", "Z": _Z},
}


def word_has_hamza(word: str) -> bool:
    return any(c in HAMZA_FORMS for c in word)


def word_levels(query: str, mode: str) -> list[str]:
    """Expected level of each whitespace-separated query word (one level for a whole phrase)."""
    parts = query.split()
    if mode == "phrase":
        return ["strict" if any(map(word_has_hamza, parts)) else "loose"] * len(parts)
    return ["strict" if word_has_hamza(p) else "loose" for p in parts]


def sort_marks(text: str) -> str:
    """NFD, then sort every run of non-spacing marks by code point (independent of engine.normalize)."""
    out, run = [], []
    for ch in unicodedata.normalize("NFD", text) + "\x00":
        if unicodedata.category(ch) == "Mn":
            run.append(ch)
            continue
        out.extend(sorted(run))
        run = []
        out.append(ch)
    return "".join(out[:-1])


def exact_hit(needle: str, hay: str) -> bool:
    starts_with_mark = bool(needle) and unicodedata.category(needle[0]) == "Mn"
    i = hay.find(needle)
    while i != -1:
        j = i + len(needle)
        if (starts_with_mark or unicodedata.category(hay[i]) != "Mn") and \
                (j == len(hay) or unicodedata.category(hay[j]) != "Mn"):
            return True
        i = hay.find(needle, i + 1)
    return False


def xml_ayat() -> list[tuple[int, int, str]]:
    raw = (REPO / QURAN_XML).read_text(encoding="utf-8")
    out = []
    for sm in re.finditer(r'<sura index="(\d+)"[^>]*>(.*?)</sura>', raw, re.S):
        for am in re.finditer(r'<aya index="(\d+)" text="([^"]*)"', sm.group(2)):
            out.append((int(sm.group(1)), int(am.group(1)), html.unescape(am.group(2))))
    return out


def word_regex(pattern: str, level: str, whole: bool = True) -> re.Pattern:
    ig = "[" + re.escape(IGNORABLE_STRICT if level == "strict" else IGNORABLE) + "]*"
    short = {k: v.replace("{ig}", ig) for k, v in SHORTHAND[level].items()}
    atoms = [short.get(ch, re.escape(ch)) for ch in pattern]
    return re.compile("^" + ig + ig.join(atoms) + ig + ("$" if whole else ""))


def is_mark_token(tok: str) -> bool:
    return all(ch in IGNORABLE for ch in tok)


def independent_refs(entry: dict, ayat: list[tuple[int, int, str]]) -> list[str]:
    """Ayat matching a golden entry, computed without the engine."""
    mode = entry["mode"]
    refs = []
    if mode == "exact":
        q = sort_marks(entry["query"])
        return [f"{s}:{a}" for s, a, t in ayat if exact_hit(q, sort_marks(t))]
    regs = [word_regex(p, lv, whole=(mode != "prefix")) for p, lv in zip(entry["pattern"], entry["word_levels"])]
    for s, a, t in ayat:
        words = [w for w in t.split(" ") if not is_mark_token(w)]
        if mode in ("word", "prefix"):
            ok = all(any(r.search(w) for w in words) for r in regs)
        elif mode == "phrase":
            n = len(regs)
            ok = any(all(regs[k].search(words[i + k]) for k in range(n)) for i in range(len(words) - n + 1))
        else:
            raise ValueError(mode)
        if ok:
            refs.append(f"{s}:{a}")
    return refs


def independent_norm(word: str, level: str) -> str:
    """A second, category-based normaliser (not engine.normalize): NFD; at the strict level a hamza sign
    becomes ء and drops the seat letter (ا و ي ى) it sits on, at the loose level hamza signs and ء go;
    then only Unicode category Lo letters are kept, with ٱ → ا and ى → ي."""
    chars = list(unicodedata.normalize("NFD", word))
    out: list[str] = []
    for ch in chars:
        if ch in "\u0654\u0655":
            if level == "loose":
                continue
            k = len(out) - 1
            while k >= 0 and unicodedata.category(out[k]) == "Mn":
                k -= 1
            if k >= 0 and out[k] in "\u0627\u0648\u064a\u0649":
                del out[k]
            out.append("\u0621")
        elif ch == "\u0621" and level == "loose":
            continue
        else:
            out.append(ch)
    kept = "".join(c for c in out if unicodedata.category(c) == "Lo")
    return kept.replace("\u0671", "\u0627").replace("\u0649", "\u064a")


# --- modern spelling (engine/golden/modern-spelling.json) -------------------------------------------
# An independent reader of the Uthmani words: a modern-spelled query becomes a regular expression over the
# VERBATIM word, using its vowels and signs. No engine module is used. Rules: engine/QUALITY.md.
MODERN = REPO / "engine/golden/modern-spelling.json"
MODERN_2 = REPO / "engine/golden/modern-spelling-2.json"
MODERN_FLAGS = ("omitted-alef", "final-alef-for-ya", "open-teh")
_DAGGER, _SILENT = "\u0670", "\u06DF"
# May stand between two letters unread. Not listed, so never skipped: dagger alef, hamza signs, and the small
# yeh U+06E7 and small noon U+06E8, which stand for letters that modern spelling writes.
_SKIP = "".join(c for c in IGNORABLE if c not in "\u0670\u0654\u0655\u06E7\u06E8")
_ALEF_Y = "(?<=[\u064B\u064E])\u0649(?![\u064C-\u0652])"  # ى read as a long a: after a fatha, itself bare
_HAMZA = "(?:[\u0621\u0623\u0625\u0624\u0626]|[\u0627\u0648\u064A\u0649]?" + _VOWELS + "[\u0654\u0655])"


def modern_word_regex(word: str, flags=()) -> re.Pattern:
    """Regular expression for the Uthmani writings of one word in modern (imla'i) spelling."""
    if not re.fullmatch("[\u0621-\u063A\u0641-\u064A]+", word):
        raise ValueError(f"not a bare modern word: {word!r}")
    skip = re.escape(_SKIP) + (_DAGGER if "omitted-alef" in flags else "")
    gap = "(?:[" + skip + "]|[\u0627\u0648\u064A\u0649]" + _SILENT + ")*"
    atoms, i = [], 0
    while i < len(word):
        ch, last = word[i], i == len(word) - 1
        if word[i:i + 2] == "لل":  # written with one lam and a shadda in ٱلَّيْلِ
            atoms.append("(?:ل" + gap + "ل|ل(?=[" + re.escape(_SKIP) + "]*\u0651))")
            i += 2
            continue
        if ch == "ا":
            atom = "(?:[اٱ]|\u0670|و\u0653?\u0670" + ("" if last else "|ى\u0653?\u0670") + ")"
        elif ch == "آ":
            atom = _HAMZA + gap + "[ا\u0670]"
        elif ch in "ءأإؤئ":
            atom = _HAMZA
        elif ch == "ى":
            atom = "(?:" + _ALEF_Y + "\u0653?\u0670?" + ("|ا" if "final-alef-for-ya" in flags else "") + ")"
        elif ch == "ي":
            atom = "(?:[ي\u06E6\u06E7]|(?!" + _ALEF_Y + ")ى(?!\u0653?\u0670))"
        elif ch == "و":
            atom = "(?:و(?!\u0653?\u0670)|\u06E5)"
        elif ch == "ن":
            atom = "[ن\u06E8]"
        elif ch == "ة":
            atom = "[ةت]" if "open-teh" in flags else "ة"
        else:
            atom = ch
        atoms.append(atom)
        i += 1
    return re.compile(gap + gap.join(atoms) + gap)


def modern_words(query: str) -> list[str]:
    """Query words, with the vocative يا joined to the next word as the Uthmani text always writes it."""
    out: list[str] = []
    for w in query.split():
        if out and out[-1] == "يا":
            out[-1] += w
        else:
            out.append(w)
    return out


def modern_hits(entry: dict, ayat: list[tuple[int, int, str]]) -> tuple[list[str], list[str]]:
    """(refs, distinct verbatim words matched, sorted) of a modern-spelling entry: consecutive whole words."""
    regs = [modern_word_regex(w, entry["flags"]) for w in modern_words(entry["query"])]
    vocabulary = {w for _, _, t in ayat for w in t.split(" ")}  # each distinct word is tried once
    ok = [{w for w in vocabulary if r.fullmatch(w)} for r in regs]
    refs, forms = [], set()
    for s, a, t in ayat:
        words = [w for w in t.split(" ") if not is_mark_token(w)]
        found = {" ".join(words[i:i + len(ok)]) for i in range(len(words) - len(ok) + 1)
                 if all(words[i + k] in ok[k] for k in range(len(ok)))}
        if found:
            refs.append(f"{s}:{a}")
            forms |= found
    return refs, sorted(forms)


PATTERN_LETTER = {"A": "ا", "Y": "ي", "W": "و", "Z": "ء", "H": ""}


LEVEL_LABEL = {"strict": "hamza-preserving", "loose": "hamza-insensitive", "verbatim": "verbatim", "mixed": "mixed"}


def summary_level(levels: list[str]) -> str:
    return levels[0] if len(set(levels)) == 1 else "mixed"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class _IndexCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="engine-quality-"))
        build_index.build(cls.tmp / "quran-index.sqlite", REPO)
        cls.con = search.open_index(cls.tmp / "quran-index.sqlite")
        cls.ayat = xml_ayat()

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)


class GoldenSearchTests(_IndexCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.golden = load(GOLDEN)
        cls.by_id = {q["id"]: q for q in cls.golden["queries"]}

    def test_golden_file_is_well_formed(self):
        self.assertEqual(self.golden["schema"], 1)
        self.assertEqual(len(self.by_id), len(self.golden["queries"]), "duplicate ids")
        cats = {q["category"] for q in self.golden["queries"]}
        for c in ("reference", "diacritics", "alef-hamza", "alef-maksura", "hamza", "hamza-level", "tatweel-dagger-alef",
                  "shadda", "phrase", "uthmani-spelling-limit", "teh-marbuta", "prefix"):
            self.assertIn(c, cats)
        for q in self.golden["queries"]:
            self.assertIn(q["mode"], search.MODES, q["id"])
            self.assertTrue(q.get("note"), q["id"])
            if q["mode"] == "exact":
                self.assertEqual(q["level"], "verbatim", q["id"])
            else:
                self.assertEqual(q["word_levels"], word_levels(q["query"], q["mode"]), q["id"])
                self.assertEqual(q["level"], summary_level(q["word_levels"]), q["id"])
                self.assertEqual(len(q["pattern"]), len(q["word_levels"]), q["id"])
                self.assertEqual(len(q["pattern"]), sum(len(query_words(p, lv)) for p, lv in
                                                        zip(q["query"].split(), q["word_levels"])), q["id"])
            refs = q.get("expected_refs")
            if refs is None:
                self.assertTrue(q.get("refs_omitted_reason"), q["id"])
            else:
                self.assertEqual(len(refs), q["expected_ayat"], q["id"])
            if q.get("expected_miss"):
                self.assertEqual(q["expected_ayat"], 0, q["id"])
                self.assertGreater(self.by_id[q["found_instead_by"]]["expected_ayat"], 0, q["id"])

    def test_patterns_correspond_to_their_queries(self):
        """Each pattern, shorthands replaced by their base letter, equals the query word normalised by a
        second, independent normaliser (so a pattern cannot silently drift from its query)."""
        for q in self.golden["queries"]:
            if q["mode"] == "exact":
                continue
            for part, pat, lv in zip(q["query"].split(), q["pattern"], q["word_levels"]):
                with self.subTest(q["id"], word=part):
                    self.assertEqual("".join(PATTERN_LETTER.get(c, c) for c in pat), independent_norm(part, lv))

    def test_documents_name_the_current_normalisation_version(self):
        for name in ("QUALITY.md", "STATISTICS.md", "ARCHITECTURE.md", "BUILD.md"):
            text = (REPO / "engine" / name).read_text(encoding="utf-8")
            found = re.findall(r"(?i:normalisation)(?: rules)?,? \(?v?(\d+)", text)
            self.assertTrue(found, name)
            self.assertEqual(set(found), {str(NORMALIZATION_VERSION)}, name)

    def test_reference_counts_are_in_the_golden_set(self):
        got = {(q["query"], q["mode"]): q["expected_ayat"] for q in self.golden["queries"]}
        self.assertEqual(got[("يعقلون", "word")], 22)
        self.assertEqual(got[("تعقلون", "word")], 24)

    def test_independent_computation_equals_golden(self):
        for q in self.golden["queries"]:
            with self.subTest(q["id"], query=q["query"]):
                refs = independent_refs(q, self.ayat)
                self.assertEqual(len(refs), q["expected_ayat"])
                if q.get("expected_refs") is not None:
                    self.assertEqual(refs, q["expected_refs"])

    def test_engine_equals_golden(self):
        for q in self.golden["queries"]:
            with self.subTest(q["id"], query=q["query"]):
                res = search.search(self.con, q["query"], q["mode"])
                self.assertEqual(res["match_level"], LEVEL_LABEL[q["level"]])
                self.assertEqual([x["level"] for x in res["word_levels"]],
                                 [LEVEL_LABEL[lv] for lv in q.get("word_levels", [])])
                self.assertEqual(res["total_ayat"], q["expected_ayat"])
                if q.get("expected_refs") is not None:
                    self.assertEqual([r["ref"] for r in res["results"]], q["expected_refs"])

    def test_variant_groups_agree(self):
        """Queries that differ only in diacritics or letter variants return the same ayat."""
        groups: dict[str, list[dict]] = {}
        for q in self.golden["queries"]:
            if q.get("same_as"):
                groups.setdefault(q["same_as"], []).append(q)
        self.assertTrue(groups)
        for base, members in groups.items():
            want = [r["ref"] for r in search.search(self.con, self.by_id[base]["query"],
                                                    self.by_id[base]["mode"])["results"]]
            for q in members:
                got = [r["ref"] for r in search.search(self.con, q["query"], q["mode"])["results"]]
                self.assertEqual(got, want, f"{q['id']} vs {base}")

    def test_exact_mode_ignores_mark_order(self):
        """Tanzil stores shadda BEFORE the short vowel; the canonical Unicode order puts the vowel first."""
        tanzil = "\u0639\u064e\u0644\u0651\u064e\u0645\u064e"  # ain fatha lam SHADDA FATHA meem fatha
        canonical = unicodedata.normalize("NFC", tanzil)
        self.assertNotEqual(tanzil, canonical)
        self.assertGreater(search.search(self.con, tanzil, "exact")["total_ayat"], 0)
        self.assertEqual(search.search(self.con, canonical, "exact")["total_ayat"],
                         search.search(self.con, tanzil, "exact")["total_ayat"])
        self.assertEqual(search.search(self.con, canonical)["total_ayat"],
                         search.search(self.con, tanzil)["total_ayat"])


class ModernSpellingSetTests(unittest.TestCase):
    """The reference set against the independent reader above. The engine is not tested here."""

    @classmethod
    def setUpClass(cls):
        cls.data = load(MODERN)
        cls.queries = cls.data["queries"]
        cls.by_id = {q["id"]: q for q in cls.queries}
        cls.ayat = xml_ayat()

    def test_file_is_well_formed(self):
        self.assertEqual(self.data["schema"], 1)
        self.assertEqual(self.data["source"], {"path": QURAN_XML, "sha256": QURAN_XML_SHA256})
        self.assertIn("awaiting human review", self.data["status"])
        self.assertIn("CC BY 3.0", self.data["licence"])
        self.assertGreaterEqual(len(self.queries), 40)
        self.assertEqual(len(self.by_id), len(self.queries), "duplicate ids")
        self.assertEqual(len({q["query"] for q in self.queries}), len(self.queries), "duplicate queries")
        for q in self.queries:
            with self.subTest(q["id"]):
                self.assertTrue(q["reason"])
                self.assertLessEqual(set(q["flags"]), set(MODERN_FLAGS))
                self.assertEqual(q["mode"], "phrase" if " " in q["query"] else "word")
                self.assertEqual(q["expected_ayat"], len(q["expected_refs"]))
                self.assertEqual(q["category"] == "negative", not q["expected_refs"])
        self.assertGreaterEqual(sum(q["category"] == "negative" for q in self.queries), 5)

    def test_ambiguous_pairs_share_no_word(self):
        pairs = [q for q in self.queries if q["category"] == "ambiguous-pair"]
        self.assertGreaterEqual(len(pairs), 10)
        for q in pairs:
            other = self.by_id[q["pair_with"]]
            self.assertEqual(other["pair_with"], q["id"])
            self.assertFalse(set(q["forms"]) & set(other["forms"]), q["id"])

    def test_rederivation_from_the_verbatim_text(self):
        for q in self.queries:
            with self.subTest(q["id"], query=q["query"]):
                refs, forms = modern_hits(q, self.ayat)
                self.assertEqual(refs, q["expected_refs"])
                self.assertEqual(forms, q["forms"])

    def test_agrees_with_the_golden_set_on_shared_queries(self):
        """Two matchers written differently (explicit patterns there, general rules here) give the same ayat."""
        golden = load(GOLDEN)["queries"]
        by_id = {q["id"]: q for q in golden}
        wanted = {q["query"]: by_id[q["found_instead_by"]] if q.get("expected_miss") else q
                  for q in golden if q["mode"] in ("word", "phrase")}
        # Known differences: the open teh of رحمة is a separate golden query, and the golden entry for
        # إبراهيم names a query that cannot see the 15 words written with the small high yeh.
        differ = {"رحمة", "إبراهيم"}
        shared = 0
        for q in self.queries:
            g = wanted.get(q["query"])
            if g is None or g.get("expected_refs") is None:
                continue
            shared += 1
            with self.subTest(q["id"], query=q["query"]):
                if q["query"] in differ:
                    self.assertLess(set(g["expected_refs"]), set(q["expected_refs"]))
                else:
                    self.assertEqual(g["expected_refs"], q["expected_refs"])
        self.assertGreaterEqual(shared, 10)

    def test_reader_rules_on_single_words(self):
        yes = [("الصلاة", "ٱلصَّلَوٰةَ", ()), ("الليل", "ٱلَّيْلِ", ()), ("مئة", "مِا۟ئَةَ", ()), ("هدى", "هُدًى", ()),
               ("آيات", "ءَايَـٰتٍ", ()), ("هذا", "هَـٰذَا", ("omitted-alef",)), ("رحمة", "رَحْمَتَ", ("open-teh",))]
        no = [("كتب", "كِتَـٰبٌ", ()), ("هذا", "هَـٰذَا", ()), ("رحمة", "رَحْمَتَ", ()), ("هدا", "هُدًى", ()),
              ("هدي", "هُدًى", ()), ("علي", "عَلَىٰ", ()), ("على", "عَلَىَّ", ()), ("الصلوة", "ٱلصَّلَوٰةَ", ())]
        words = {w for _, _, t in self.ayat for w in t.split(" ")}
        for want, cases in ((True, yes), (False, no)):
            for q, w, flags in cases:
                with self.subTest(q, word=w):
                    self.assertIn(w, words)  # the example is a verbatim word of the text
                    self.assertEqual(bool(modern_word_regex(q, flags).fullmatch(w)), want)


class ModernSpellingSet2Tests(unittest.TestCase):
    """The second reference set: the reader above plus places listed by hand. The engine is not tested here."""

    @classmethod
    def setUpClass(cls):
        cls.data = load(MODERN_2)
        cls.queries = cls.data["queries"]
        cls.ayat = xml_ayat()

    def test_file_is_well_formed(self):
        self.assertEqual(self.data["schema"], 1)
        self.assertEqual(self.data["source"], {"path": QURAN_XML, "sha256": QURAN_XML_SHA256})
        self.assertIn("awaiting human review", self.data["status"])
        self.assertIn("CC BY 3.0", self.data["licence"])
        first = load(MODERN)["queries"]
        self.assertEqual(len({q["id"] for q in first + self.queries}), len(first) + len(self.queries), "duplicate ids")
        self.assertEqual(len({q["query"] for q in first + self.queries}), len(first) + len(self.queries), "duplicate queries")
        for q in self.queries:
            with self.subTest(q["id"]):
                self.assertTrue(q["reason"])
                self.assertLessEqual(set(q["flags"]), set(MODERN_FLAGS))
                self.assertEqual(q["mode"], "phrase" if " " in q["query"] else "word")
                self.assertEqual(q["expected_ayat"], len(q["expected_refs"]))
                self.assertEqual(q["category"] == "negative", not q["expected_refs"])

    def test_rederivation_from_the_verbatim_text(self):
        """Expected = what the reader finds + the hand-listed places, whose form must stand there verbatim."""
        order = {f"{s}:{a}": n for n, (s, a, _) in enumerate(self.ayat)}
        text = {f"{s}:{a}": " ".join(w for w in t.split(" ") if not is_mark_token(w)) for s, a, t in self.ayat}
        for q in self.queries:
            with self.subTest(q["id"], query=q["query"]):
                refs, forms = modern_hits(q, self.ayat)
                for extra in q["also"]:
                    self.assertTrue(extra["refs"])
                    self.assertNotIn(extra["form"], forms, "the reader finds it already")
                    for ref in extra["refs"]:
                        self.assertIn(f" {extra['form']} ", f" {text[ref]} ")
                    refs, forms = refs + extra["refs"], forms + [extra["form"]]
                self.assertEqual(sorted(set(refs), key=order.get), q["expected_refs"])
                self.assertEqual(sorted(forms), q["forms"])


class AffixHeuristicTests(_IndexCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.labels = load(AFFIX_LABELS)

    def test_default_modes_unchanged(self):
        self.assertEqual(search.MODES, ("word", "phrase", "prefix", "exact"))
        self.assertNotIn("affix", search.MODES)

    def test_results_are_labelled_heuristic_and_kept_apart_from_exact_counts(self):
        res = affix.affix_search(self.con, "رحمة")
        self.assertIs(res["heuristic"], True)
        self.assertEqual(res["mode"], "affix")
        self.assertIn("HEURISTIC", res["heuristic_notice"])
        self.assertEqual(res["exact_word_total_ayat"], search.search(self.con, "رحمة")["total_ayat"])
        self.assertGreater(res["total_ayat"], res["exact_word_total_ayat"])
        self.assertTrue(res["results"])
        self.assertTrue(all(r["heuristic"] is True for r in res["results"]))  # each row keeps the label

    def test_decompositions(self):
        d = affix.decompositions
        self.assertIn(("وب", "رحمة", "ه"), d("وبرحمته"))
        self.assertIn(("ل", "الله", ""), d("لله"))
        self.assertIn(("لل", "ناس", ""), d("للناس"))
        self.assertIn(("", "هدي", "ه"), d("هداه"))
        self.assertEqual(d("رب"), [("", "رب", "")])  # nothing shorter than min_stem
        self.assertNotIn(("ب", "", ""), d("ب"))

    def test_affix_is_a_superset_of_exact_word_mode(self):
        for q in load(GOLDEN)["queries"]:
            if q["mode"] != "word" or len(q["pattern"]) != 1:
                continue
            exact = {r["ref"] for r in search.search(self.con, q["query"])["results"]}
            heur = {r["ref"] for r in affix.affix_search(self.con, q["query"])["results"]}
            self.assertLessEqual(exact, heur, q["id"])

    def test_measured_over_and_under_matching(self):
        """The forms the heuristic matches equal the labelled forms; the measured rates are recorded."""
        totals = {"true_forms": 0, "false_forms": 0, "missed_forms": 0}
        for item in self.labels["cores"]:
            with self.subTest(item["core"]):
                res = affix.affix_search(self.con, item["core"])
                self.assertEqual(res["match_level"], "hamza-insensitive")  # labelled cores have no hamza
                matched = {f["form"] for f in res["matched_forms"][query_words(item["core"], "loose")[0]]}
                labelled = set(item["true_forms"]) | set(item["false_forms"])
                self.assertEqual(matched, labelled)
                missed_hits = [f for f in item["missed_forms"]
                               if self.con.execute("SELECT 1 FROM token WHERE form_loose = ?", (f,)).fetchone()]
                self.assertEqual(missed_hits, item["missed_forms"], "missed forms must occur in the text")
                self.assertFalse(set(item["missed_forms"]) & matched)
                m = measure(self.con, res, item)
                self.assertEqual(m, item["measured"])
                totals["true_forms"] += len(item["true_forms"])
                totals["false_forms"] += len(item["false_forms"])
                totals["missed_forms"] += len(item["missed_forms"])
        self.assertEqual(totals, self.labels["totals"])


def measure(con, res: dict, item: dict) -> dict:
    """Ayah-level over/under-matching of one labelled core."""
    def ayat_of(forms):
        out = set()
        for f in forms:
            out.update(r[0] for r in con.execute("SELECT ayah_id FROM token WHERE form_loose = ?", (f,)))
        return out
    heur = {r["ref"] for r in res["results"]}
    ids_true, ids_false, ids_missed = (ayat_of(item[k]) for k in ("true_forms", "false_forms", "missed_forms"))
    return {"heuristic_ayat": len(heur), "exact_word_ayat": res["exact_word_total_ayat"],
            "ayat_only_via_false_forms": len(ids_false - ids_true),
            "ayat_only_via_missed_forms": len(ids_missed - ids_true - ids_false)}


if __name__ == "__main__":
    unittest.main()
