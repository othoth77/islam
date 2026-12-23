# SPDX-License-Identifier: MIT
"""Tests for the Quran Research Engine (engine/): source integrity, index fidelity, reproducibility, search."""
import contextlib
import hashlib
import html
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import AYAH_COUNT, QURAN_XML, QURAN_XML_SHA256, SURAH_COUNT  # noqa: E402
from engine import affix, build_index, search  # noqa: E402
from engine.normalize import normalize, tokens  # noqa: E402

PINNED = "8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417"  # owner's mission brief


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def tree_digest(path: Path) -> dict:
    return {str(p.relative_to(path)): sha(p.read_bytes()) for p in sorted(path.rglob("*")) if p.is_file()}


def independent_ayat() -> list[tuple[int, int, str]]:
    """Parse the canonical XML with a regex (independent of ElementTree) to cross-check the index."""
    raw = (REPO / QURAN_XML).read_text(encoding="utf-8")
    out = []
    for sm in re.finditer(r'<sura index="(\d+)"[^>]*>(.*?)</sura>', raw, re.S):
        for am in re.finditer(r'<aya index="(\d+)" text="([^"]*)"', sm.group(2)):
            out.append((int(sm.group(1)), int(am.group(1)), html.unescape(am.group(2))))
    return out


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="engine-test-"))
        cls.quran_before = tree_digest(REPO / "quran")
        cls.manifest = build_index.build(cls.tmp / "a" / "quran-index.sqlite", REPO)
        cls.db = cls.tmp / "a" / "quran-index.sqlite"
        cls.con = search.open_index(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- source integrity -------------------------------------------------------------------------
    def test_source_sha256_is_the_pinned_value(self):
        self.assertEqual(QURAN_XML_SHA256, PINNED)
        self.assertEqual(sha((REPO / QURAN_XML).read_bytes()), PINNED)
        lock = json.loads((REPO / "quran/metadata/source-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["files"]["tanzil-quran-uthmani-v1.1.xml"], PINNED)

    def test_build_does_not_modify_sources(self):
        self.assertEqual(tree_digest(REPO / "quran"), self.quran_before)
        self.assertEqual(sorted(p.name for p in (self.tmp / "a").iterdir()),
                         ["quran-index.manifest.json", "quran-index.sqlite"])

    def test_refuses_to_write_into_repository_outside_build(self):
        with self.assertRaises(build_index.BuildError):
            build_index.build(REPO / "quran" / "x.sqlite", REPO)
        self.assertFalse((REPO / "quran" / "x.sqlite").exists())
        with self.assertRaises(build_index.BuildError):
            build_index.build(REPO / "build" / ".." / "quran" / "x.sqlite", REPO)

    def test_refuses_to_write_through_symlinks(self):
        """A symlinked manifest or index path must not redirect a write into the sources."""
        fake = self._fake_repo()
        lock = fake / "quran/metadata/source-lock.json"
        before = lock.read_bytes()
        out = fake / "build"
        out.mkdir()
        (out / "quran-index.manifest.json").symlink_to(lock)
        with self.assertRaises(build_index.BuildError):
            build_index.build(out / "quran-index.sqlite", fake)
        (out / "quran-index.manifest.json").unlink()
        (out / "quran-index.sqlite").symlink_to(lock)
        with self.assertRaises(build_index.BuildError):
            build_index.build(out / "quran-index.sqlite", fake)
        self.assertEqual(lock.read_bytes(), before)
        (out / "quran-index.sqlite").unlink()
        # a symlink pointing OUTSIDE the repository is refused too
        victim = self.tmp / "victim.txt"
        victim.write_text("keep")
        (out / "quran-index.manifest.json").symlink_to(victim)
        with self.assertRaises(build_index.BuildError):
            build_index.build(out / "quran-index.sqlite", fake)
        self.assertEqual(victim.read_text(), "keep")

    def test_hardlinked_outputs_are_replaced_not_written_through(self):
        d = self.tmp / "hl"
        d.mkdir()
        v1, v2 = self.tmp / "victim-index", self.tmp / "victim-manifest"
        v1.write_text("keep1")
        v2.write_text("keep2")
        os.link(v1, d / "quran-index.sqlite")
        os.link(v2, d / "quran-index.manifest.json")
        build_index.build(d / "quran-index.sqlite", REPO)
        self.assertEqual((v1.read_text(), v2.read_text()), ("keep1", "keep2"))

    def test_mid_build_error_is_not_masked_and_leaves_no_temp_dir(self):
        d = self.tmp / "err"
        orig = build_index.tokens
        build_index.tokens = lambda text: (_ for _ in ()).throw(build_index.BuildError("simulated"))
        try:
            with self.assertRaisesRegex(build_index.BuildError, "simulated"):
                build_index.build(d / "quran-index.sqlite", REPO)
        finally:
            build_index.tokens = orig
        self.assertEqual(list(d.iterdir()), [])

    def test_failed_build_keeps_previous_index(self):
        out = self.tmp / "keep" / "quran-index.sqlite"
        build_index.build(out, REPO)
        before = out.read_bytes()
        orig = build_index.content_digest
        build_index.content_digest = lambda con: (_ for _ in ()).throw(RuntimeError("simulated failure"))
        try:
            with self.assertRaises(RuntimeError):
                build_index.build(out, REPO)
        finally:
            build_index.content_digest = orig
        self.assertEqual(out.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()),
                         ["quran-index.manifest.json", "quran-index.sqlite"])

    def test_index_carries_full_tanzil_notice(self):
        notice = dict(self.con.execute("SELECT key, value FROM meta"))["tanzil_notice"]
        raw = (REPO / QURAN_XML).read_text(encoding="utf-8")
        self.assertIn(notice, raw)
        self.assertIn("Tanzil Project", notice)
        self.assertIn("tanzil.net", notice)
        self.assertIn("https://tanzil.net", search.DERIVED_NOTICE)

    def _fake_repo(self) -> Path:
        fake = Path(tempfile.mkdtemp(dir=self.tmp, prefix="fake-"))
        (fake / "quran/metadata/source").mkdir(parents=True)
        shutil.copy(REPO / "quran/metadata/source-lock.json", fake / "quran/metadata/source-lock.json")
        for f in ("tanzil-quran-uthmani-v1.1.xml", "tanzil-quran-data-v1.0.xml"):
            shutil.copy(REPO / "quran/metadata/source" / f, fake / "quran/metadata/source" / f)
        return fake

    def test_refuses_modified_source(self):
        fake = self._fake_repo()
        p = fake / QURAN_XML
        b = p.read_bytes()
        p.write_bytes(b.replace("ٱلْحَمْدُ".encode(), "ٱلْحَمْدِ".encode(), 1))
        with self.assertRaises(build_index.BuildError):
            build_index.build(self.tmp / "fake-out" / "i.sqlite", fake)
        self.assertFalse((self.tmp / "fake-out" / "i.sqlite").exists())

    # --- structure ----------------------------------------------------------------------------------
    def test_counts_114_and_6236(self):
        self.assertEqual(self.con.execute("SELECT count(*) FROM surah").fetchone()[0], SURAH_COUNT)
        self.assertEqual(self.con.execute("SELECT count(*) FROM ayah").fetchone()[0], AYAH_COUNT)
        self.assertEqual((SURAH_COUNT, AYAH_COUNT), (114, 6236))
        self.assertEqual(self.manifest["counts"]["ayat"], 6236)

    def test_no_duplicate_or_missing_ayah(self):
        rows = self.con.execute("SELECT surah, ayah FROM ayah ORDER BY id").fetchall()
        self.assertEqual(len(rows), len(set(rows)))
        per = {}
        for s, a in rows:
            per.setdefault(s, []).append(a)
        counts = dict(self.con.execute("SELECT number, ayah_count FROM surah"))
        for s, ayat in per.items():
            self.assertEqual(ayat, list(range(1, counts[s] + 1)), f"surah {s}")

    def test_every_ayah_verbatim_and_hashed(self):
        ref = independent_ayat()
        self.assertEqual(len(ref), AYAH_COUNT)
        got = self.con.execute("SELECT surah, ayah, text_original, text_sha256 FROM ayah ORDER BY id").fetchall()
        for (s, a, text), (s2, a2, t2, h2) in zip(ref, got):
            self.assertEqual((s, a, text), (s2, a2, t2))
            self.assertEqual(sha(t2.encode()), h2)

    # --- derived index: round trip ----------------------------------------------------------------
    def test_token_round_trip_rebuilds_every_ayah(self):
        texts = dict(self.con.execute("SELECT id, text_original FROM ayah"))
        toks = {}
        for aid, idx, st, en, raw in self.con.execute(
                "SELECT ayah_id, idx, start, end, form_original FROM token ORDER BY ayah_id, idx"):
            self.assertEqual(texts[aid][st:en], raw)
            toks.setdefault(aid, []).append(raw)
        for aid, text in texts.items():
            self.assertEqual(" ".join(toks[aid]), text, f"ayah id {aid}")

    def test_normalised_index_matches_tokens(self):
        for aid, ts, tl in self.con.execute("SELECT ayah_id, text_strict, text_loose FROM ayah_norm"):
            rows = self.con.execute("SELECT form_original, form_strict, form_loose FROM token "
                                    "WHERE ayah_id = ? AND kind = 'word' ORDER BY idx", (aid,)).fetchall()
            self.assertEqual(ts, " ".join(r[1] for r in rows))
            self.assertEqual(tl, " ".join(r[2] for r in rows))
            for raw, st, lo in rows:
                self.assertEqual((st, lo), (normalize(raw, "strict"), normalize(raw, "loose")))

    def test_search_hit_maps_back_to_original(self):
        res = search.search(self.con, "يعقلون")
        ref = {(s, a): t for s, a, t in independent_ayat()}
        for r in res["results"]:
            self.assertEqual(r["text_original"], ref[(r["surah"], r["ayah"])])
            self.assertEqual(r["text_sha256"], sha(r["text_original"].encode()))
            self.assertTrue(r["matches"])
            for m in r["matches"]:
                self.assertEqual(r["text_original"][m["start"]:m["end"]], m["form_original"])
                self.assertEqual(normalize(m["form_original"], "loose"), "يعقلون")

    # --- reproducibility ----------------------------------------------------------------------------
    def test_rebuild_is_identical_and_matches_lock(self):
        m2 = build_index.build(self.tmp / "b" / "quran-index.sqlite", REPO)
        self.assertEqual(m2["content_sha256"], self.manifest["content_sha256"])
        self.assertEqual((self.tmp / "b" / "quran-index.sqlite").read_bytes(), self.db.read_bytes())
        self.assertEqual(build_index.compare_lock(m2, REPO), [])

    def test_fts_definition_is_part_of_the_content_digest(self):
        """Changing the FTS tokenizer must change content_sha256 (so --check catches it)."""
        c = sqlite3.connect(":memory:")
        c.executescript(build_index.SCHEMA)
        d1 = build_index.content_digest(c)
        c2 = sqlite3.connect(":memory:")
        c2.executescript(build_index.SCHEMA.replace("unicode61 remove_diacritics 0", "trigram"))
        self.assertNotEqual(d1, build_index.content_digest(c2))
        c.close()
        c2.close()

    # --- search -------------------------------------------------------------------------------------
    def test_reference_counts(self):
        self.assertEqual(search.search(self.con, "يعقلون")["total_ayat"], 22)
        self.assertEqual(search.search(self.con, "تعقلون")["total_ayat"], 24)

    def test_raw_uthmani_is_not_searchable_without_normalisation(self):
        """Documents why the derived index exists: FTS5 over the verbatim text finds nothing."""
        c = sqlite3.connect(":memory:")
        c.execute("CREATE VIRTUAL TABLE t USING fts5(x, tokenize='unicode61 remove_diacritics 2')")
        c.executemany("INSERT INTO t VALUES (?)", [(t,) for *_, t in independent_ayat()])
        self.assertEqual(c.execute("SELECT count(*) FROM t WHERE t MATCH ?", ('"يعقلون"',)).fetchone()[0], 0)
        c.close()

    def test_diacritised_query_equals_plain_query(self):
        self.assertEqual(search.search(self.con, "يَعْقِلُونَ")["total_ayat"], 22)
        self.assertEqual(search.search(self.con, "يَعْقِلُونَ", mode="exact")["total_ayat"], 22)

    def test_exact_mode_ignores_only_mark_order(self):
        tanzil = "\u0639\u064e\u0644\u0651\u064e\u0645\u064e"  # as stored: shadda before fatha
        nfc = "\u0639\u064e\u0644\u064e\u0651\u0645\u064e"     # fatha before shadda (keyboard / NFC order)
        self.assertNotEqual(tanzil, nfc)
        a = search.search(self.con, tanzil, mode="exact")
        b = search.search(self.con, nfc, mode="exact")
        self.assertGreater(a["total_ayat"], 0)
        self.assertEqual([r["ref"] for r in a["results"]], [r["ref"] for r in b["results"]])
        for r in b["results"]:
            for m in r["matches"]:
                self.assertEqual(r["text_original"][m["start"]:m["end"]], m["form_original"])
        self.assertEqual(search.search(self.con, "عَلِمَ", mode="exact")["total_ayat"] > 0, True)
        self.assertNotEqual([r["ref"] for r in search.search(self.con, "عَلِمَ", mode="exact")["results"]],
                            [r["ref"] for r in a["results"]])

    def test_phrase_and_prefix(self):
        self.assertEqual(search.search(self.con, "لقوم يعقلون", mode="phrase")["total_ayat"], 8)
        # word order matters in phrase mode only
        self.assertEqual(search.search(self.con, "يعقلون لقوم", mode="phrase")["total_ayat"], 0)
        self.assertGreaterEqual(search.search(self.con, "يعقلون لقوم", mode="word")["total_ayat"], 8)
        r = search.search(self.con, "لقوم يعقلون", mode="phrase", limit=1)["results"][0]
        self.assertEqual([normalize(m["form_original"]) for m in r["matches"]], ["لقوم", "يعقلون"])
        pre = search.search(self.con, "يعقل", mode="prefix")
        self.assertGreater(pre["total_ayat"], 22)
        for r in pre["results"]:
            self.assertTrue(all(normalize(m["form_original"]).startswith("يعقل") for m in r["matches"]))

    def test_offset_and_limit(self):
        full = [r["ref"] for r in search.search(self.con, "تعقلون")["results"]]
        self.assertEqual(len(full), 24)
        page = [r["ref"] for r in search.search(self.con, "تعقلون", limit=5, offset=10)["results"]]
        self.assertEqual(page, full[10:15])
        self.assertEqual(search.search(self.con, "تعقلون", limit=5, offset=30)["results"], [])
        for bad in ({"limit": -1}, {"offset": -1}, {"limit": search.LIMIT_MAX + 1}):
            with self.assertRaises(search.SearchError):
                search.search(self.con, "تعقلون", **bad)

    def test_hamza_levels(self):
        """A query with hamza keeps hamza distinct (ماء is not ما); a query without hamza ignores it."""
        maa = search.search(self.con, "ماء")
        ma = search.search(self.con, "ما")
        self.assertEqual(maa["match_level"], "hamza-preserving")
        self.assertEqual(ma["match_level"], "hamza-insensitive")
        self.assertLess(maa["total_ayat"], ma["total_ayat"])
        for r in maa["results"]:
            for m in r["matches"]:
                self.assertIn("ء", normalize(m["form_original"], "strict"))
        # Modern spelling with madda meets Uthmani hamza + alef, with or without hamza in the query
        self.assertEqual(search.search(self.con, "الآخرة")["total_ayat"],
                         search.search(self.con, "الاخرة")["total_ayat"])
        self.assertGreater(search.search(self.con, "الآخرة")["total_ayat"], 0)

    def test_queries_in_nfc_and_nfd_give_the_same_results(self):
        for w in ("ٱلضَّآلِّينَ", "وَمَآ", "الأرض", "يَعْقِلُونَ", "مُؤْمِنِينَ"):
            for mode in ("word", "exact"):
                a = search.search(self.con, unicodedata.normalize("NFC", w), mode=mode)
                b = search.search(self.con, unicodedata.normalize("NFD", w), mode=mode)
                self.assertEqual([r["ref"] for r in a["results"]], [r["ref"] for r in b["results"]], (w, mode))
            self.assertGreater(search.search(self.con, unicodedata.normalize("NFC", w))["total_ayat"], 0, w)

    def test_exact_matches_whole_letters_only(self):
        """«عَلَ» must not match inside «عَلَّ» (the shadda belongs to the letter)."""
        r = search.search(self.con, "\u0639\u064e\u0644\u064e", mode="exact")
        self.assertGreater(r["total_ayat"], 0)
        for x in r["results"]:
            self.assertTrue(x["matches"])
            for m in x["matches"]:
                self.assertNotIn("\u0651", m["form_original"])
                self.assertEqual(x["text_original"][m["start"]:m["end"]], m["form_original"])

    def test_composed_hamza_queries_are_hamza_preserving(self):
        for q in ("إن", "سأل", "مؤمن", "شيئا", "ماء"):
            for form in ("NFC", "NFD"):
                r = search.search(self.con, unicodedata.normalize(form, q))
                self.assertEqual(r["match_level"], "hamza-preserving", (q, form))
        self.assertEqual(search.search(self.con, "آمنوا")["match_level"], "hamza-insensitive")  # madd only

    def test_strict_forms_never_keep_a_seat_before_a_hamza(self):
        """Every indexed strict form equals an independent derivation: keep base characters (combining
        class 0, tatweel included) and the hamza signs; a seat letter immediately followed by a hamza sign
        -> ء (a tatweel in between blocks it: «يَـٰٓـَٔادَمُ» is يا + آدم); other hamza signs -> ء; drop
        tatweel; ٱ -> ا, ى -> ي."""
        def independent(raw):
            kept = [c for c in unicodedata.normalize("NFD", raw)
                    if c in "\u0654\u0655" or (unicodedata.combining(c) == 0 and unicodedata.category(c) in ("Lo", "Lm"))]
            t = re.sub("[\u0627\u0648\u064A\u0649][\u0654\u0655]", "\u0621", "".join(kept))
            t = re.sub("[\u0654\u0655]", "\u0621", t)
            t = re.sub("[\u0640\u06E5\u06E6]", "", t)  # tatweel, small waw, small yeh (annotation signs)
            return t.replace("\u0671", "\u0627").replace("\u0649", "\u064A")
        bad = [(raw, st) for raw, st in self.con.execute(
            "SELECT form_original, form_strict FROM token WHERE kind = 'word'") if st != independent(raw)]
        self.assertEqual(bad, [])
        refs = [r["ref"] for r in search.search(self.con, "امرئ")["results"]]
        self.assertIn("52:21", refs)

    def test_word_levels_are_chosen_per_word(self):
        r = search.search(self.con, "ماء ما")
        self.assertEqual(r["match_level"], "mixed")
        self.assertEqual([w["level"] for w in r["word_levels"]], ["hamza-preserving", "hamza-insensitive"])
        both = ({x["ref"] for x in search.search(self.con, "ماء")["results"]}
                & {x["ref"] for x in search.search(self.con, "ما")["results"]})
        self.assertEqual({x["ref"] for x in r["results"]}, both)

    def test_separators_in_query_split_words_like_the_index(self):
        r = search.search(self.con, "لقوم-يعقلون", mode="phrase")
        self.assertEqual(r["total_ayat"], 8)
        self.assertTrue(all(x["matches"] for x in r["results"]))

    def test_fts_syntax_is_not_interpreted(self):
        for q in ['"', 'يعقلون OR تعقلون', 'NEAR(يعقلون)', '*', 'يعقلون"', "a:b"]:
            try:
                search.search(self.con, q)
            except search.SearchError:
                pass  # empty after normalisation is a clean refusal
        self.assertEqual(search.search(self.con, "يعقلون OR تعقلون")["total_ayat"], 0)

    def test_characters_unknown_to_the_fts_tokenizer_do_not_widen_a_query(self):
        """Python counts U+19B0 as a letter, FTS5's unicode61 does not and drops it: «ما» + U+19B0 used to
        return all 918 ayat of «ما», without a single match span."""
        for q in ("ما\u19b0", "ما \u19b0", "ما x", "ما 255"):
            for mode in ("word", "phrase", "prefix"):
                self.assertEqual(search.search(self.con, q, mode)["total_ayat"], 0, (q, mode))
        for col in ("form_strict", "form_loose"):  # the premise of search.INDEX_WORD
            forms = [f for (f,) in self.con.execute(f"SELECT DISTINCT {col} FROM token WHERE kind = 'word'")]
            self.assertEqual([f for f in forms if not search.INDEX_WORD.fullmatch(f)], [])

    def test_plain_text_output_names_the_source(self):
        for module in (search, affix):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(module.main(["رحمة", "--limit", "2", "--index", str(self.db)]), 0)
            lines = out.getvalue().splitlines()
            self.assertTrue(lines[-1].startswith("# "), module.__name__)
            self.assertIn("https://tanzil.net", lines[-1])

    def test_lone_surrogate_in_query_is_a_clean_error(self):
        for mode in search.MODES:
            with self.assertRaises(search.SearchError, msg=mode):
                search.search(self.con, "ما\ud800", mode)

    def test_get_ayah(self):
        r = search.get_ayah(self.con, 1, 1)
        self.assertEqual(r["text_original"], independent_ayat()[0][2])
        self.assertIsNone(search.get_ayah(self.con, 115, 1))

    def _tampered(self, sql: str, params=()) -> Path:
        bad = self.tmp / f"bad-{abs(hash(sql))}.sqlite"
        shutil.copy(self.db, bad)
        c = sqlite3.connect(bad)
        c.execute(sql, params)
        c.commit()
        c.close()
        return bad

    def test_index_from_other_source_or_version_is_refused(self):
        for key in ("source_sha256", "schema_version", "normalization_version"):
            with self.assertRaises(search.SearchError, msg=key):
                search.open_index(self._tampered("UPDATE meta SET value = 'x' WHERE key = ?", (key,)))

    def test_tampered_ayah_text_is_refused(self):
        text = self.con.execute("SELECT text_original FROM ayah WHERE id = 1").fetchone()[0]
        changed = text.replace("\u0650", "\u064F", 1)  # first kasra -> damma
        self.assertNotEqual(changed, text)
        # text changed, hash left alone
        with self.assertRaises(search.SearchError):
            search.open_index(self._tampered("UPDATE ayah SET text_original = ? WHERE id = 1", (changed,)))
        # text and its hash both changed: caught by the pinned digest of all ayat
        with self.assertRaises(search.SearchError):
            search.open_index(self._tampered("UPDATE ayah SET text_original = ?, text_sha256 = ? WHERE id = 1",
                                             (changed, sha(changed.encode()))))

    def test_view_in_place_of_a_table_is_refused(self):
        """A view can return the pinned text during the check and other text afterwards (audit A8)."""
        bad = self.tmp / "view.sqlite"
        shutil.copy(self.db, bad)
        c = sqlite3.connect(bad)
        c.executescript("PRAGMA legacy_alter_table=ON; ALTER TABLE ayah RENAME TO real_ayah;"
                        "CREATE VIEW ayah AS SELECT id, surah, ayah, CASE WHEN strftime('%s','now') > 0"
                        " THEN text_original ELSE 'x' END AS text_original, text_sha256 FROM real_ayah;")
        c.close()
        for level in ("text", "full"):
            with self.assertRaisesRegex(search.SearchError, "differ from the engine's schema"):
                search.open_index(bad, verify=level)
        with self.assertRaisesRegex(search.SearchError, "differ from the engine's schema"):
            search.open_index(self._tampered("CREATE TRIGGER t AFTER INSERT ON meta BEGIN SELECT 1; END"))

    def test_index_btree_of_other_rows_is_refused_by_full(self):
        """The (surah, ayah) b-tree pointed at a shifted copy returned 2:254 for 2:255 (review finding I1)."""
        bad = self.tmp / "btree.sqlite"
        shutil.copy(self.db, bad)
        c = sqlite3.connect(bad)
        c.executescript("CREATE TABLE s (id INTEGER PRIMARY KEY, surah INTEGER, ayah INTEGER, UNIQUE (surah, ayah));"
                        "INSERT INTO s SELECT id - 1, surah, ayah FROM ayah WHERE id > 1; PRAGMA writable_schema=ON;"
                        "UPDATE sqlite_master SET rootpage = (SELECT rootpage FROM sqlite_master WHERE name ="
                        " 'sqlite_autoindex_s_1') WHERE name = 'sqlite_autoindex_ayah_1';"
                        "DELETE FROM sqlite_master WHERE tbl_name = 's';")
        c.close()
        c = sqlite3.connect(bad)
        self.assertEqual(search.get_ayah(c, 2, 255)["ref"], "2:254")  # the crafted file does mislead a lookup
        c.close()
        with self.assertRaisesRegex(search.SearchError, "inconsistent"):
            search.open_index(bad, verify="full")

    def test_ayah_text_stored_as_blob_is_refused(self):
        with self.assertRaises(search.SearchError):
            search.open_index(self._tampered(
                "UPDATE ayah SET text_original = CAST(text_original AS BLOB) WHERE id = 1"))

    def test_swapped_references_are_refused(self):
        bad = self.tmp / "swap.sqlite"
        shutil.copy(self.db, bad)
        c = sqlite3.connect(bad)
        c.execute("UPDATE ayah SET ayah = -1 WHERE surah = 2 AND ayah = 164")
        c.execute("UPDATE ayah SET ayah = 164 WHERE surah = 2 AND ayah = 165")
        c.execute("UPDATE ayah SET ayah = 165 WHERE surah = 2 AND ayah = -1")
        c.commit()
        c.close()
        with self.assertRaises(search.SearchError):
            search.open_index(bad)

    def test_damaged_fts_index_is_refused_by_full_verification(self):
        bad = self.tmp / "fts.sqlite"
        shutil.copy(self.db, bad)
        c = sqlite3.connect(bad)
        row = c.execute("SELECT ayah_id, text_strict, text_loose FROM ayah_norm WHERE ayah_id = 3").fetchone()
        c.execute("INSERT INTO ayah_fts(ayah_fts, rowid, text_strict, text_loose) VALUES ('delete', ?, ?, ?)", row)
        c.commit()
        c.close()
        search.open_index(bad).close()
        with self.assertRaises(search.SearchError):
            search.open_index(bad, verify="full")

    def test_missing_lock_is_a_clean_error(self):
        with self.assertRaises(search.SearchError):
            search._lock(self.tmp / "no-repo-here")

    def test_tampered_derived_data_is_refused_by_full_verification(self):
        bad = self._tampered("UPDATE ayah_norm SET text_loose = 'x' WHERE ayah_id = 1")
        search.open_index(bad).close()  # default level checks the Quran text only
        with self.assertRaises(search.SearchError):
            search.open_index(bad, verify="full")
        search.open_index(self.db, verify="full").close()

    def test_index_is_opened_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.con.execute("UPDATE ayah SET ayah = ayah")

    def test_path_with_uri_characters(self):
        d = self.tmp / "we?ird#dir"
        d.mkdir()
        shutil.copy(self.db, d / "i.sqlite")
        c = search.open_index(d / "i.sqlite")
        self.assertEqual(search.search(c, "يعقلون")["total_ayat"], 22)
        c.close()
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["i.sqlite"])
        with self.assertRaises(search.SearchError):
            search.open_index(self.tmp / "we?ird#dir" / "missing.sqlite")


class NormalizeTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(normalize("ٱلْحَمْدُ لِلَّهِ"), "الحمد لله")
        self.assertEqual(normalize("أَإِآ"), "ااا")
        self.assertEqual(normalize("أَإِآ", "strict"), "ءءا")  # آ is a madd, not a hamza
        self.assertEqual(normalize("هُدًى"), "هدي")
        self.assertEqual(normalize("مُؤْمِنٌ"), "مومن")
        self.assertEqual(normalize("مُؤْمِنٌ", "strict"), "مءمن")
        self.assertEqual(normalize("شَىْءٍ"), "شي")
        self.assertEqual(normalize("شَىْءٍ", "strict"), "شيء")
        self.assertEqual(normalize("مَا\u0653ءً", "strict"), "ماء")  # canonical spelling: alef + maddah sign
        self.assertEqual(normalize("ٱلْـَٔاخِرَةِ", "loose"), normalize("الآخرة", "loose"))
        self.assertEqual(normalize("شَيْـًٔا", "strict"), normalize("شيئا", "strict"))  # seat ignored
        self.assertEqual(normalize("\u0625", "strict"), "ء")  # hamza below is a hamza too
        # 52:21: small low meem between the yeh seat and the hamza sign after NFD reordering
        self.assertEqual(normalize("ٱمْرِئٍۭ", "strict"), normalize("امرئ", "strict"))
        self.assertEqual(normalize("ٱمْرِئٍۭ", "strict"), "امرء")
        for w in ("ٱلضَّآلِّينَ", "الأرض", "مُؤْمِنٌ", "شَىْءٍ"):
            for lv in ("strict", "loose"):
                self.assertEqual(normalize(unicodedata.normalize("NFC", w), lv),
                                 normalize(unicodedata.normalize("NFD", w), lv), (w, lv))
        self.assertEqual(normalize("رَحْمَةً"), "رحمة")  # teh marbuta kept
        self.assertEqual(normalize("ٱلرَّحْمَـٰنِ"), "الرحمن")  # tatweel + dagger alef removed
        with self.assertRaises(ValueError):
            normalize("x", "other")

    def test_mark_only_tokens(self):
        t = tokens("كَذَٰلِكَ ۚ قَالَ")
        self.assertEqual([k for *_, k in t], ["word", "mark", "word"])


class LicenceTests(unittest.TestCase):
    def test_engine_licence_is_mit(self):
        text = (REPO / "engine/LICENSE").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("MIT License"))
        for f in sorted((REPO / "engine").rglob("*.py")):
            self.assertIn("SPDX-License-Identifier: MIT", f.read_text(encoding="utf-8")[:200], str(f))

    def test_no_gpl_or_qac_material_in_engine(self):
        bad = re.compile(r"GNU (?:Lesser |Affero )?General Public License|CHANGING IT IS NOT ALLOWED|"
                         r"Quranic Arabic Corpus \(morphology", re.I)
        # Documentation may quote the QAC header when explaining why it is excluded; it must not carry
        # a GPL licence text or SPDX identifier.
        bad_doc = re.compile(r"SPDX-License-Identifier:\s*[AL]?GPL|^\s*GNU (?:LESSER |AFFERO )?GENERAL PUBLIC "
                             r"LICENSE\s*$|Version 3, 29 June 2007", re.M)
        for f in sorted((REPO / "engine").rglob("*")):
            if not f.is_file() or "__pycache__" in f.parts:
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            if f.suffix == ".md":
                self.assertIsNone(bad_doc.search(text), str(f))
            else:
                self.assertIsNone(bad.search(text), str(f))

    def test_built_index_raises_no_leak_alarm(self):
        """F1 (2026-12-20): the real index built by `python3 -m engine.build_index` into the gitignored
        build/ folder holds the Quran in the engine's normalised spelling, which tafsir works quote.
        check_sources reads tracked files only, so a clone with a freshly built index still passes;
        the same index, once tracked, is an error."""
        import subprocess
        repo = Path(tempfile.mkdtemp(prefix="cs-built-index-"))
        try:
            subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(repo)], check=True)
            head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True,
                                  capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "-C", str(repo), "checkout", "-q", head], check=True)
            env = dict(os.environ, ISLAM_ROOT=str(repo), PYTHONDONTWRITEBYTECODE="1")
            subprocess.run([sys.executable, "-m", "engine.build_index", "--out", str(repo / "build/quran-index.sqlite")],
                           cwd=REPO, env=env, check=True, capture_output=True)
            self.assertTrue((repo / "build/quran-index.sqlite").is_file())
            cs = [sys.executable, str(REPO / "scripts/check_sources.py")]
            r = subprocess.run(cs, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("letter passages", r.stdout)
            subprocess.run(["git", "-C", str(repo), "add", "-f", "build/quran-index.sqlite"], check=True)
            r = subprocess.run(cs, env=env, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("build/quran-index.sqlite: ", r.stdout)
            self.assertIn("letter passages from quarantined works", r.stdout)
        finally:
            shutil.rmtree(repo, ignore_errors=True)

    def test_check_sources_reports_tracked_local_outputs(self):
        import subprocess
        sys.path.insert(0, str(REPO / "scripts"))
        import check_sources
        repo = Path(tempfile.mkdtemp(prefix="cs-git-"))
        try:
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "build").mkdir()
            (repo / "build" / "x.sqlite").write_bytes(b"x")
            (repo / "engine" / "__pycache__").mkdir(parents=True)
            (repo / "engine" / "__pycache__" / "y.pyc").write_bytes(b"y")
            subprocess.run(["git", "-C", str(repo), "add", "-f", "."], check=True)
            orig = check_sources.ROOT
            check_sources.ROOT = repo
            try:
                self.assertEqual(sorted(check_sources.git_tracked_ignored_local()),
                                 ["build/x.sqlite", "engine/__pycache__/y.pyc"])
                # a git failure inside a checkout is an error, not silence
                check_sources.ROOT = repo / "missing-subdir"
                with self.assertRaises(RuntimeError):
                    check_sources.git_tracked_ignored_local(require=True)
            finally:
                check_sources.ROOT = orig
        finally:
            shutil.rmtree(repo, ignore_errors=True)

    def test_build_output_is_never_committed(self):
        import subprocess
        self.assertIn("build/", (REPO / ".gitignore").read_text(encoding="utf-8").split())
        tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "build", "*.sqlite"],
                                 capture_output=True, text=True)
        if tracked.returncode == 0:  # skip silently only when git is unavailable
            self.assertEqual(tracked.stdout.strip(), "")

    def test_engine_uses_standard_library_only(self):
        allowed = set(sys.stdlib_module_names) | {"engine"}
        for f in sorted((REPO / "engine").rglob("*.py")):
            if (REPO / "engine" / "eval" / "container") in f.parents:
                continue  # P4 evaluation step run only inside a container; never imported by the engine
            for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", f.read_text(encoding="utf-8"), re.M):
                self.assertIn(m.group(1), allowed | {"__future__"}, f"{f}: imports {m.group(1)}")

    def test_nothing_outside_engine_eval_imports_the_evaluation_harness(self):
        # engine/eval/ (and its container step with third-party imports) is evaluation-only: no runtime
        # module, script or other test may reach it through the package (review P4 round 1, N1).
        pattern = re.compile(r"engine\s*\.\s*eval\b|from\s+\.+\s*eval\b|from\s+\.+\s+import\s+[^\n]*\beval\b")
        evaldir = REPO / "engine" / "eval"
        for f in sorted(REPO.rglob("*.py")):
            rel = f.relative_to(REPO)
            if rel.parts[0] in (".git", "build") or evaldir in f.parents:
                continue
            self.assertIsNone(pattern.search(f.read_text(encoding="utf-8")), f"{rel} references the engine evaluation package")


if __name__ == "__main__":
    unittest.main()
