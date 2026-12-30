# SPDX-License-Identifier: MIT
"""Tests for engine/provenance.py. Every tampered file is a temporary copy; the repository is only read.

No Quran text is written here: the tests take it from the pinned Tanzil XML (Tanzil Project, CC BY 3.0).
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
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import AYAH_COUNT, QURAN_XML, QURAN_XML_SHA256, build_index, provenance, rank, search, spelling  # noqa: E402

FATHA, DAMMA = "\u064E", "\u064F"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def failed(rep: dict) -> set[str]:
    return {c["check"] for c in rep["checks"] if c["result"] == "FAIL"}


class ProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="provenance-test-"))
        cls.db = cls.tmp / "quran-index.sqlite"
        build_index.build(cls.db, REPO)
        cls.con = search.open_index(cls.db)
        # The untouched index is digested once; a changed copy is always digested anew.
        digest = provenance.content_digest(cls.con)
        real = provenance.content_digest
        patch = mock.patch.object(provenance, "content_digest", lambda c: digest if c is cls.con else real(c))
        patch.start()
        cls.addClassCleanup(patch.stop)
        # So is the rebuilt index (3 s); test_all_ayat really rebuilds it.
        cls.real_rebuilt = provenance.Evidence._rebuilt
        patch = mock.patch.object(provenance.Evidence, "_rebuilt", lambda ev: digest)
        patch.start()
        cls.addClassCleanup(patch.stop)
        raw = (REPO / QURAN_XML).read_text(encoding="utf-8")  # read without the engine's parser
        cls.ref = {(int(s[1]), int(a[1])): html.unescape(a[2])
                   for s in re.finditer(r'<sura index="(\d+)"[^>]*>(.*?)</sura>', raw, re.S)
                   for a in re.finditer(r'<aya index="(\d+)" text="([^"]*)"', s[2])}

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- helpers ----------------------------------------------------------------------------------
    def tree(self) -> Path:
        """A temporary copy of the files the module reads."""
        root = Path(tempfile.mkdtemp(dir=self.tmp))
        self.addCleanup(shutil.rmtree, root)  # after each test: all copies together filled the 512 MB /tmp of the CI job
        shutil.copytree(REPO / "quran", root / "quran")
        for rel in ("engine/index-lock.json", "sources/source-register.json", "LICENSES.md"):
            (root / rel).parent.mkdir(exist_ok=True)
            shutil.copy(REPO / rel, root / rel)
        return root

    def index(self, *statements) -> sqlite3.Connection:
        """A temporary copy of the index, changed by the given (sql, parameters)."""
        path = Path(tempfile.mkdtemp(dir=self.tmp)) / "i.sqlite"
        self.addCleanup(shutil.rmtree, path.parent)  # runs after con.close
        shutil.copy(self.db, path)
        con = sqlite3.connect(path)
        self.addCleanup(con.close)
        con.execute("PRAGMA synchronous = OFF")  # a throw-away copy
        for sql, params in statements:
            self.assertGreater(con.execute(sql, params).rowcount, 0)
        con.commit()
        return con

    def edit(self, root: Path, rel: str, old: str, new: str) -> None:
        p = root / rel
        text = p.read_bytes().decode("utf-8")
        self.assertIn(old, text)
        p.write_bytes(text.replace(old, new, 1).encode("utf-8"))

    def record_hash(self, root: Path, rel: str) -> None:
        """Make the register of the copy agree with a changed file."""
        self.edit(root, "sources/source-register.json", sha((REPO / rel).read_bytes()), sha((root / rel).read_bytes()))

    def altered(self, s: int, a: int) -> str:
        """The ayah with one vowel mark changed."""
        out = self.ref[s, a].replace(FATHA, DAMMA, 1)
        self.assertNotEqual(out, self.ref[s, a])
        return out

    def assertFailed(self, rep: dict, *checks: str) -> None:
        self.assertEqual(rep["status"], "FAILED")
        self.assertLessEqual(set(checks), failed(rep))

    # --- the untouched repository -------------------------------------------------------------------
    def test_one_ayah(self):
        rec = provenance.provenance(self.con, 2, 255)
        self.assertEqual(rec["status"], "VERIFIED")
        self.assertEqual({c["result"] for c in rec["checks"]}, {"PASS"})
        self.assertEqual(rec["text_original"], self.ref[2, 255])
        self.assertEqual(rec["text_sha256"], sha(self.ref[2, 255].encode()))
        self.assertEqual(rec["source"]["sha256_computed"], QURAN_XML_SHA256)
        self.assertEqual(set(rec["source"]["sha256_pinned"].values()), {QURAN_XML_SHA256})
        self.assertEqual(rec["source"]["version"], "1.1")
        json.dumps(rec)

    def test_location_points_at_the_text(self):
        data = (REPO / QURAN_XML).read_bytes()
        ev = provenance.Evidence(self.con)
        for (s, a), text in self.ref.items():
            loc = ev.ayat[s, a]["location"]
            self.assertEqual(data[loc["byte_start"]:loc["byte_end"]], text.encode())
        for s, a in ((1, 1), (2, 1), (114, 6)):
            loc = ev.ayat[s, a]["location"]
            self.assertIn(self.ref[s, a], data.decode().split("\n")[loc["line"] - 1])
            copy_ = ev.ayah(s, a)["copies"]["surah_file"]
            self.assertIn(self.ref[s, a], (REPO / copy_["path"]).read_text(encoding="utf-8")
                          .split("\n")[copy_["line"] - 1])

    def test_all_ayat(self):
        with self.real_rebuild():
            rep = provenance.Evidence(self.con).verify_all()
        self.assertEqual(rep["status"], "VERIFIED")
        self.assertEqual(rep["ayat_checked"], AYAH_COUNT)
        self.assertEqual(rep["ayat_with_all_copies_equal"], AYAH_COUNT)

    def test_attribution_is_quoted_verbatim(self):
        att = provenance.provenance(self.con, 1, 1)["attribution"]
        self.assertIn(att["tanzil_notice"], (REPO / QURAN_XML).read_text(encoding="utf-8"))
        self.assertIn("CHANGING IT IS NOT ALLOWED", att["tanzil_notice"])
        row = att["licenses_md"]
        self.assertEqual((REPO / "LICENSES.md").read_text(encoding="utf-8").split("\n")[row["line"] - 1], row["text"])

    def test_bad_reference(self):
        for s, a in ((1, 8), (0, 1), (115, 1), (2, 0), (2, -1), (True, 1), ("2", 255)):
            with self.assertRaises(provenance.ProvenanceError):
                provenance.provenance(self.con, s, a)

    # --- tampered index -----------------------------------------------------------------------------
    def test_changed_index_text_with_a_matching_hash(self):
        bad = self.altered(2, 255)
        con = self.index(("UPDATE ayah SET text_original = ?, text_sha256 = ? WHERE surah = 2 AND ayah = 255",
                          (bad, sha(bad.encode()))))
        rec = provenance.provenance(con, 2, 255)
        self.assertFailed(rec, "index.text", "index.text_sha256", "index.ayah_text_sha256", "index.content_sha256")
        self.assertEqual(rec["text_original"], self.ref[2, 255])
        self.assertNotIn(bad, json.dumps(rec, ensure_ascii=False))
        rep = provenance.Evidence(con).verify_all()
        self.assertEqual((rep["status"], [f["ref"] for f in rep["failures"]]), ("FAILED", ["2:255"]))

    def test_changed_index_hash(self):
        con = self.index(("UPDATE ayah SET text_sha256 = ? WHERE surah = 2 AND ayah = 255", ("0" * 64,)))
        rec = provenance.provenance(con, 2, 255)
        self.assertFailed(rec, "index.text_sha256", "index.content_sha256")
        self.assertNotIn("index.text", failed(rec))

    def test_missing_ayah_and_changed_derived_data(self):
        con = self.index(("DELETE FROM ayah WHERE surah = 114 AND ayah = 6", ()))
        self.assertFailed(provenance.provenance(con, 114, 6), "index.text", "index.ayah_text_sha256")
        self.assertFailed(provenance.Evidence(con).verify_all(), "index.references")
        con = self.index(("UPDATE token SET form_loose = 'x' WHERE ayah_id = 1 AND idx = 0", ()))
        self.assertFailed(provenance.provenance(con, 1, 1), "index.content_sha256")

    def test_changed_version_and_unreadable_index(self):
        con = self.index(("UPDATE meta SET value = '1' WHERE key = 'normalization_version'", ()))
        self.assertFailed(provenance.provenance(con, 1, 1), "versions.normalization.index")
        for con in (sqlite3.connect(":memory:"),
                    self.index(("UPDATE ayah SET text_original = CAST(x'FF' AS TEXT) WHERE id = 1", ())),
                    self.index(("UPDATE ayah SET text_original = 7 WHERE id = 1", ()))):
            self.assertFailed(provenance.provenance(con, 1, 1), "index.text")
            con.close()

    def test_altered_text_in_a_hash_or_version_field_is_not_printed(self):
        bad = self.altered(2, 255)
        cases = (("UPDATE ayah SET text_sha256 = ? WHERE surah = 2 AND ayah = 255", "index.text_sha256"),
                 ("UPDATE meta SET value = ? WHERE key = 'source_sha256'", "source.sha256.index"),
                 ("UPDATE meta SET value = ? WHERE key = 'engine_version'", "versions.engine"),
                 ("UPDATE meta SET value = ? WHERE key = 'tanzil_notice'", "index.tanzil_notice"))
        for sql, check in cases:
            con = self.index((sql, (bad,)))
            rec = provenance.provenance(con, 2, 255)
            self.assertFailed(rec, check)
            self.assertNotIn(bad, json.dumps(rec, ensure_ascii=False))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                provenance._print(rec)
            self.assertIn("FAILED", out.getvalue())
            self.assertNotIn(bad, out.getvalue())
        res = copy.deepcopy(search.search(self.con, self.ref[112, 1], "exact"))
        res["results"][0]["text_sha256"] = res["results"][0]["ref"] = bad
        rep = provenance.evidence_report(self.con, res)
        self.assertEqual(rep["status"], "FAILED")
        self.assertNotIn(bad, json.dumps(rep, ensure_ascii=False))
        # SQLite's own message for undecodable text quotes that text; it must not be passed on.
        con = self.index(("UPDATE token SET form_original = CAST(? || x'FF' AS TEXT) WHERE ayah_id = 1 AND idx = 0",
                          (bad,)))
        self.assertNotIn(bad, json.dumps(provenance.provenance(con, 1, 1), ensure_ascii=False))

    def test_damaged_index_gives_a_failed_record_on_the_command_line(self):
        word = self.ref[112, 1].split()[-1]
        where = "WHERE surah = 112 AND ayah = 1"
        for sql, arg in ((f"UPDATE ayah SET text_sha256 = x'00FF' {where}", ()), (f"DELETE FROM ayah {where}", ()),
                         (f"UPDATE ayah SET text_original = x'00FF' {where}", ()),
                         ("UPDATE meta SET value = '1' WHERE key = 'normalization_version'", ()),
                         ("UPDATE meta SET value = ? WHERE key = 'source_sha256'", ("0" * 64,))):
            path = self.index((sql, arg)).execute("PRAGMA database_list").fetchone()[2]
            for args in (("112:1", "--json"), ("--query", word, "--limit", "1000", "--json")):
                code, out, err = self.run_cli(*args, "--index", path)
                self.assertEqual((code, json.loads(out)["status"], err), (1, "FAILED", ""), (sql, args))
        junk = self.tmp / "junk.sqlite"
        junk.write_bytes(b"not a database" * 100)
        self.assertEqual(self.run_cli("--query", word, "--index", str(junk))[0], 1)

    def test_very_long_anchor_number(self):
        root = self.tree()
        self.edit(root, "quran/surahs/002.md", '<a id="ayah-2-255">', f'<a id="ayah-{"9" * 5000}-1"></a><a id="ayah-2-255">')
        self.assertFailed(provenance.provenance(self.con, 2, 255, root), "markdown.surah_file.file")

    def test_derived_data_changed_together_with_its_record(self):
        old = build_index.content_digest(self.con)
        for sql, args, names in (
                ("UPDATE token SET form_loose = 'x' WHERE ayah_id = 1 AND idx = 0", (), {"index.rebuilt"}),
                ("UPDATE surah SET bismillah_original = ? WHERE number = 2", (self.altered(1, 1),),
                 {"index.rebuilt", "index.basmalas"})):
            con, root = self.index((sql, args)), self.tree()
            self.edit(root, "engine/index-lock.json", old, build_index.content_digest(con))
            ev = provenance.Evidence(con, root)
            self.assertEqual(failed(ev.verify_all()), names)
            self.assertEqual(failed(ev.record(2, 1)), names - {"index.rebuilt"})
        self.assertIn("only --all", " ".join(provenance.provenance(self.con, 1, 1)["not_checked"]))

    def real_rebuild(self):
        return mock.patch.object(provenance.Evidence, "_rebuilt", type(self).real_rebuilt)

    def test_source_lock_of_a_wrong_shape(self):
        for text in ("[]", '{"files": []}', "{}", '{"files": {}}'):
            root = self.tree()
            (root / "quran/metadata/source-lock.json").write_text(text, encoding="utf-8")
            with self.real_rebuild():
                rep = provenance.Evidence(self.con, root).verify_all()
            self.assertFailed(rep, "source.sha256.source_lock", "metadata.sha256.source_lock")
            self.assertEqual([c["check"] for c in rep["checks"] if c["result"] == "NOT_RUN"], ["index.rebuilt"])

    def test_temporary_index_cannot_be_built(self):
        for error in (sqlite3.OperationalError("database or disk is full"), OSError(28, "No space left on device")):
            with self.real_rebuild(), mock.patch.object(provenance, "build", side_effect=error):
                code, out, err = self.run_cli("--all", "--index", str(self.db))
            self.assertEqual((code, out), (2, ""))
            self.assertIn("cannot build the temporary index", err)

    def test_temporary_folder_inside_the_examined_tree_is_refused(self):
        root = self.tree()
        inside = root / "quran" / "tmp"
        for temp, tree in ((inside, root), (REPO / "engine", root)):
            before = sorted(tree.rglob("*"))
            with self.real_rebuild(), mock.patch.object(provenance.tempfile, "gettempdir", return_value=str(temp)):
                with self.assertRaisesRegex(provenance.ProvenanceError, "set TMPDIR"):
                    provenance.Evidence(self.con, root).verify_all()
            self.assertEqual(sorted(tree.rglob("*")), before)

    def test_metadata_xml_changed_together_with_its_records(self):
        rel = "quran/metadata/source/tanzil-quran-data-v1.0.xml"
        root = self.tree()
        self.edit(root, rel, 'ename="The Cow"', 'ename="The Bee"')
        old, new = sha((REPO / rel).read_bytes()), sha((root / rel).read_bytes())
        for name in ("quran/metadata/source-lock.json", "engine/index-lock.json", "sources/source-register.json"):
            p = root / name
            p.write_text(p.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        con = self.index(("UPDATE meta SET value = ? WHERE key = 'metadata_sha256'", (new,)))
        self.edit(root, "engine/index-lock.json", build_index.content_digest(self.con), build_index.content_digest(con))
        self.assertEqual(failed(provenance.provenance(con, 2, 1, root)), {"metadata.sha256.engine"})

    def test_single_records_changed(self):
        """Each of these is caught by its own check."""
        for rel, key in (("quran/metadata/source-lock.json", "source_lock"), ("engine/index-lock.json", "index_lock"),
                         ("sources/source-register.json", "register")):
            root = self.tree()
            p = root / rel
            p.write_text(p.read_text(encoding="utf-8").replace(provenance.METADATA_XML_SHA256, "0" * 64), encoding="utf-8")
            self.assertEqual(failed(provenance.provenance(self.con, 1, 1, root)), {f"metadata.sha256.{key}"})
        for key, check in (("metadata_sha256", "metadata.sha256.index"), ("tanzil_notice", "index.tanzil_notice")):
            con = self.index(("UPDATE meta SET value = '0' WHERE key = ?", (key,)))
            self.assertEqual(failed(provenance.provenance(con, 1, 1)), {check, "index.content_sha256"})
        for rel, old, new, check in (
                ("LICENSES.md", provenance.LICENCE_ROW, "| Quran |", "licence.licenses_md"),
                ("sources/source-register.json", '"license": "CC BY 3.0', '"no_license": "CC BY 3.0',
                 "licence.register")):
            root = self.tree()
            self.edit(root, rel, old, new)
            self.assertEqual(failed(provenance.provenance(self.con, 1, 1, root)), {check})

    def test_text_in_the_attribution_fields_is_not_printed(self):
        bad = self.altered(2, 255)
        rel = "sources/source-register.json"
        cases = [(rel, f'"{k}": {json.dumps(v, ensure_ascii=False)}', f'"{k}": "{v} {bad}"', "licence.register")
                 for k, v in provenance.PINNED_REGISTER.items()]
        row = provenance.PINNED_LICENCE_ROW
        cases += [("LICENSES.md", row, f"{row[:-1]}{bad} |", "licence.licenses_md"),
                  ("LICENSES.md", row, f"{row}\n{provenance.LICENCE_ROW} {bad} |", "licence.licenses_md")]
        for rel, old, new, check in cases:
            root = self.tree()
            self.edit(root, rel, old, new)
            rec = provenance.provenance(self.con, 2, 255, root)
            self.assertEqual(failed(rec), {check})
            with contextlib.redirect_stdout(io.StringIO()) as out:
                provenance._print(rec)
            self.assertNotIn(bad, out.getvalue() + json.dumps(rec, ensure_ascii=False))

    # --- tampered records and Markdown --------------------------------------------------------------
    def test_changed_recorded_hashes(self):
        for rel, check in (("quran/metadata/source-lock.json", "source.sha256.source_lock"),
                           ("engine/index-lock.json", "source.sha256.index_lock"),
                           ("sources/source-register.json", "source.sha256.register")):
            root = self.tree()
            p = root / rel
            p.write_text(p.read_text(encoding="utf-8").replace(QURAN_XML_SHA256, "0" * 64), encoding="utf-8")
            self.assertFailed(provenance.provenance(self.con, 1, 1, root), check)
            p.write_text("not json", encoding="utf-8")
            self.assertFailed(provenance.provenance(self.con, 1, 1, root), check)

    def test_changed_markdown(self):
        for name, rel in (("surah_file", "quran/surahs/002.md"), ("full_file", "quran/quran-full.md")):
            root = self.tree()
            self.edit(root, rel, self.ref[2, 255], self.altered(2, 255))
            rec = provenance.provenance(self.con, 2, 255, root)
            self.assertFailed(rec, f"markdown.{name}.line", f"markdown.{name}.sha256", f"markdown.{name}.file")
            # The recorded file hash changed to match: the line still betrays it.
            self.record_hash(root, rel)
            rec = provenance.provenance(self.con, 2, 255, root)
            self.assertEqual(failed(rec), {f"markdown.{name}.line", f"markdown.{name}.file"})
            rep = provenance.Evidence(self.con, root).verify_all()
            self.assertEqual((rep["status"], rep["failures"][0]["ref"]), ("FAILED", "2:255"))

    def test_text_shown_differs_although_the_true_line_is_present(self):
        """With the recorded file hash changed to match, only the comparison of the whole file can see these."""
        rel = "quran/surahs/002.md"
        true = f'<a id="ayah-2-255"></a>{self.ref[2, 255]} ﴿٢٥٥﴾'
        shown = f'<a id="ayah-2-255" ></a>{self.altered(2, 255)} ﴿٢٥٥﴾'
        cases = ((true, f"<!--\n{true}\n-->\n{shown}"),             # the true line hidden, an altered one shown
                 (true, f"{true}\n\n{self.altered(2, 255)} ﴿٢٥٦﴾"),  # an added line without an anchor
                 (f'<p class="basmala">{self.ref[1, 1]}', f'<p class="basmala">{self.altered(1, 1)}'))
        for old, new in cases:
            root = self.tree()
            self.edit(root, rel, old, new)
            self.record_hash(root, rel)
            ev = provenance.Evidence(self.con, root)
            self.assertEqual(failed(ev.record(2, 255)), {"markdown.surah_file.file"})
            rep = ev.verify_all()
            self.assertFailed(rep, "generated.files")
            self.assertEqual(rep["ayat_failed"], 286)

    def test_other_generated_file_changed(self):
        root = self.tree()
        self.edit(root, "quran/metadata/surahs.json", '"ayah_count": 286', '"ayah_count": 287')
        self.assertEqual(failed(provenance.Evidence(self.con, root).verify_all()), {"generated.files"})

    def test_added_file_among_the_surahs(self):
        root = self.tree()
        shutil.copy(root / "quran/surahs/114.md", root / "quran/surahs/115.md")
        self.assertEqual(failed(provenance.Evidence(self.con, root).verify_all()), {"generated.no_extra_files"})

    def test_renderer_is_never_taken_from_the_examined_tree(self):
        root = self.tree()
        (root / "scripts").mkdir()
        (root / "scripts/build_quran.py").write_text("raise SystemExit('ran')", encoding="utf-8")
        self.assertEqual(provenance.provenance(self.con, 1, 1, root)["status"], "VERIFIED")

    def test_second_copy_wrong_number_and_notice_in_markdown(self):
        rel = "quran/surahs/112.md"
        line = f'<a id="ayah-112-1"></a>{self.ref[112, 1]} ﴿١﴾'
        for old, new, check in ((line, f"{line}\n\n{line}", "markdown.surah_file.line"),
                                (line, line.replace("١", "٢"), "markdown.surah_file.line"),
                                ("CHANGING IT IS NOT ALLOWED", "changing it is allowed", "markdown.surah_file.file")):
            root = self.tree()
            self.edit(root, rel, old, new)
            self.assertFailed(provenance.provenance(self.con, 112, 1, root), check)
        (root / rel).unlink()
        self.assertFailed(provenance.provenance(self.con, 112, 1, root), "markdown.surah_file.line",
                          "markdown.surah_file.sha256")

    # --- tampered XML -------------------------------------------------------------------------------
    def test_changed_xml_gives_no_text(self):
        root = self.tree()
        self.edit(root, QURAN_XML, self.ref[2, 255], self.altered(2, 255))
        new = sha((root / QURAN_XML).read_bytes())
        for rel in ("quran/metadata/source-lock.json", "engine/index-lock.json", "sources/source-register.json"):
            p = root / rel  # every recorded hash in the tree is changed to match; the engine's constant is not
            p.write_text(p.read_text(encoding="utf-8").replace(QURAN_XML_SHA256, new), encoding="utf-8")
        rec = provenance.provenance(self.con, 2, 255, root)
        self.assertFailed(rec, "source.sha256.engine")
        self.assertIsNone(rec["text_original"])
        self.assertIsNone(rec["attribution"]["tanzil_notice"])
        self.assertIn("NOT_RUN", {c["result"] for c in rec["checks"]})
        self.assertNotIn(self.altered(2, 255), json.dumps(rec, ensure_ascii=False))
        rep = provenance.Evidence(self.con, root).verify_all()
        self.assertEqual((rep["status"], rep["ayat_checked"]), ("FAILED", 0))
        rep = provenance.evidence_report(self.con, search.search(self.con, self.ref[112, 1], "exact"), root)
        self.assertEqual((rep["status"], rep["results_verified"]), ("FAILED", 0))
        (root / QURAN_XML).unlink()
        self.assertFailed(provenance.provenance(self.con, 2, 255, root), "source.sha256.engine")

    def test_parser_refuses_declarations_and_bad_markup(self):
        body = '<quran><sura index="1"><aya index="1" text="x" /></sura></quran>'
        self.assertEqual(provenance.parse_source(body.encode())[1, 1]["text"], "x")
        for bad in ('<!DOCTYPE quran [<!ENTITY a "b">]>' + body, '<!DOCTYPE quran SYSTEM "file:///x">' + body,
                    body.replace('index="1" text', 'text'), body[:-3], "", body.replace(' text="x"', " text='x'"),
                    body.replace("</sura>", '<aya index="1" text="y" /></sura>')):
            with self.assertRaises(provenance.ProvenanceError, msg=bad):
                provenance.parse_source(bad.encode())

    # --- search responses ---------------------------------------------------------------------------
    def test_report_on_real_searches(self):
        word = self.ref[1, 6].split()[1]
        for mode in search.MODES:
            res = search.search(self.con, word, mode)
            self.assertTrue(res["results"])
            rep = provenance.evidence_report(self.con, res)
            self.assertEqual(rep["status"], "VERIFIED", mode)
            self.assertEqual(rep["results_verified"], len(res["results"]))
        rep = provenance.evidence_report(self.con, search.search(self.con, word, limit=0))
        self.assertEqual(rep["status"], "NOTHING_TO_VERIFY")

    def test_changed_response(self):
        good = search.search(self.con, self.ref[1, 6].split()[1])
        ev = provenance.Evidence(self.con)
        first = good["results"][0]
        s, a = first["surah"], first["ayah"]
        bad = self.altered(s, a)
        cases = (({"text_original": bad, "text_sha256": sha(bad.encode())}, "result.text"),
                 ({"text_original": None}, "result.text"), ({"text_original": "\ud800"}, "result.text"),
                 ({"text_sha256": "0" * 64}, "result.text_sha256"), ({"ref": "2:255"}, "result.reference"),
                 ({"ayah": 999, "ref": f"{s}:999"}, "result.reference"), ({"surah": True}, "result.reference"),
                 ({"matches": [{"start": 0, "end": 1, "form_original": "x"}]}, "result.matches"),
                 ({"matches": [{"start": -1, "end": 10 ** 9, "form_original": ""}]}, "result.matches"),
                 ({"matches": None}, "result.matches"), ({"matches": []}, "result.matches"),
                 ({"matches": [{**first["matches"][0], "note": bad}]}, "result.matches"),
                 ({"note": bad}, "result.fields"))
        for change, check in cases:
            res = copy.deepcopy(good)
            res["results"][0].update(change)
            rep = ev.report(res)
            self.assertEqual((rep["status"], rep["results_failed"]), ("FAILED", 1), check)
            self.assertIn(check, failed(rep["results"][0]))
            self.assertNotIn(bad, json.dumps(rep, ensure_ascii=False))
        rep = ev.report({**good, "results": [first, first]})
        self.assertIn("result.reference", failed(rep["results"][1]))
        for total in (0, AYAH_COUNT + 1, True, "5"):
            self.assertFailed(ev.report({**good, "total_ayat": total}), "response.total")
        for change in ({"note": bad}, {"notice": bad}, {"query": None}):
            rep = ev.report({**good, **change})
            self.assertFailed(rep, "response.fields")
            self.assertNotIn(bad, json.dumps(rep, ensure_ascii=False))
        rep = ev.report({**good, "query": "x"})  # not detected, so it must be disclosed
        self.assertEqual(rep["claims"], {"note": provenance.CLAIMS_NOTE, "mode": "word", "query": "x",
                                         "total_ayat": good["total_ayat"]})
        self.assertIn("belong to the query", " ".join(rep["not_checked"]))
        self.assertEqual(ev.report({**good, "results": ["x"]})["status"], "FAILED")
        for junk in ({}, None, {"results": None}, {**good, "mode": "affix"}, {**good, "mode": None},
                     {**good, "mode": ["word"]}):
            with self.assertRaises(provenance.ProvenanceError):
                ev.report(junk)

    def test_shapes_are_those_of_the_real_responses(self):
        """SHAPES is a second list of the response keys: a field added to a mode must be added there too."""
        con = self.con
        real = {m: search.search(con, "الله", m, 3) for m in search.MODES}
        real["ranked"] = rank.rank_search(con, "الله نور", 3)
        real["modern"] = spelling.spelling_search(con, "الصلاة", 3)
        self.assertEqual(set(real), set(provenance.SHAPES))
        for mode, res in real.items():
            with self.subTest(mode):
                if mode == "exact":  # needs the text as written
                    res = search.search(con, search.get_ayah(con, 112, 1)["text_original"], mode, 3)
                self.assertTrue(res["results"])
                row = res["results"][0]
                self.assertEqual((set(res), set(row), set(row["matches"][0])), provenance.SHAPES[mode])
                self.assertEqual(provenance.evidence_report(con, res)["status"], "VERIFIED")

    def test_ranked_and_modern_shapes(self):
        """Responses built here in the shape of engine.rank and engine.spelling."""
        good = search.search(self.con, self.ref[1, 6].split()[1])
        ranked = {**good, "mode": "ranked", "ranked": True, "rank_version": 1, "ignored_words": [],
                  "only_stopwords": False, "unmatchable_words": [], "rank_notice": rank.RANK_NOTICE,
                  "results": [{**r, "rank": n, "score": 1.0, "matched_words_norm": []}
                              for n, r in enumerate(reversed(good["results"]), 1)]}
        modern = {**good, "mode": "modern", "phrase": False, "derived": True, "spelling_version": 1,
                  "exact_word_total_ayat": 1, "matched_forms": {}, "spelling_notice": spelling.SPELLING_NOTICE,
                  "results": [{**r, "rules": [], "derived": True, "matches": [{**m, "rules": []} for m in r["matches"]]}
                              for r in good["results"]]}
        ev = provenance.Evidence(self.con)
        for res in (ranked, modern):
            rep = ev.report(res)
            self.assertEqual(rep["status"], "VERIFIED", res["mode"])
            self.assertIn(f"mode {res['mode']}:", rep["not_checked"][-1])
            bad = copy.deepcopy(res)
            bad["results"][0]["text_original"] = self.altered(res["results"][0]["surah"], res["results"][0]["ayah"])
            self.assertEqual(ev.report(bad)["results_failed"], 1)
            self.assertFailed(ev.report({**res, "mode": "word"}), "response.fields")
            notice = {"ranked": "rank_notice", "modern": "spelling_notice"}[res["mode"]]
            for key in (notice, "notice"):
                self.assertFailed(ev.report({**res, key: res[key] + " " + self.ref[1, 1]}), "response.fields")
        # The fields that are not verified are named.
        for mode, keys in (("ranked", ("ignored_words", "unmatchable_words", "only_stopwords", "matched_words_norm",
                                       "rank_version", "scores")),
                           ("modern", ("matched_forms", "rules", "phrase", "exact_word_total_ayat", "spelling_version"))):
            for key in keys:
                self.assertIn(key, provenance.MODE_NOT_CHECKED[mode])

    def test_report_does_not_trust_a_changed_index(self):
        bad = self.altered(112, 1)
        con = self.index(("UPDATE ayah SET text_original = ?, text_sha256 = ? WHERE surah = 112 AND ayah = 1",
                          (bad, sha(bad.encode()))))
        res = search.search(con, self.ref[112, 1], "phrase")
        self.assertIn(bad, [r["text_original"] for r in res["results"]])
        rep = provenance.evidence_report(con, res)
        self.assertEqual(rep["status"], "FAILED")
        self.assertIn("result.text", {n for r in rep["results"] for n in failed(r)})

    # --- command line -------------------------------------------------------------------------------
    def run_cli(self, *args) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = provenance.main([*args])
        return code, out.getvalue(), err.getvalue()

    def test_command_line(self):
        index = ("--index", str(self.db))
        code, out, _ = self.run_cli("2:255", "--json", *index)
        self.assertEqual((code, json.loads(out)["status"]), (0, "VERIFIED"))
        code, out, _ = self.run_cli("2:255", *index)
        self.assertEqual(code, 0)
        self.assertIn(self.ref[2, 255], out)
        self.assertIn("https://tanzil.net", out)
        self.assertEqual(self.run_cli("--all", *index)[0], 0)
        self.assertEqual(self.run_cli("--query", self.ref[112, 1], "--mode", "exact", *index)[0], 0)
        for args in (("2:999",), ("abc",), ("--query", " ")):
            code, out, err = self.run_cli(*args, *index)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("ERROR", err)
        self.assertEqual(self.run_cli("1:1", "--index", str(self.tmp / "none.sqlite"))[0], 2)

    def test_command_line_reports_a_changed_index(self):
        con = self.index(("UPDATE ayah SET text_original = ? WHERE surah = 1 AND ayah = 1", (self.altered(1, 1),)))
        path = con.execute("PRAGMA database_list").fetchone()[2]
        for args in (("1:1",), ("--all",)):
            code, out, _ = self.run_cli(*args, "--index", path)
            self.assertEqual(code, 1)
            self.assertIn("FAILED", out)
            self.assertNotIn(self.altered(1, 1), out)


if __name__ == "__main__":
    unittest.main()
