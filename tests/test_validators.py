"""Negative and positive tests for the repository validators.

Each test builds a small throw-away copy of the relevant part of the repository,
optionally damages it, and runs the real script against it with ISLAM_ROOT set.
A validator that does not fail on damage is itself a failure.
Run: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"


def run(script: str, root: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, ISLAM_ROOT=str(root))
    return subprocess.run([sys.executable, str(SCRIPTS / script)], env=env,
                          capture_output=True, text=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class QuranValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="islam-quran-"))
        shutil.copytree(REPO / "quran", cls.base / "quran")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def copy(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="islam-q-"))
        shutil.copytree(self.base / "quran", d / "quran")
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def test_pristine_passes(self):
        r = run("validate_quran.py", self.base)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("6236 ayat", r.stdout)

    def test_one_character_change_fails(self):
        d = self.copy()
        f = d / "quran/surahs/002.md"
        t = f.read_text(encoding="utf-8")
        i = t.index('<a id="ayah-2-255"></a>') + len('<a id="ayah-2-255"></a>')
        f.write_text(t[:i] + t[i + 1:], encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("2:255", r.stdout)

    def test_diacritic_change_in_full_file_fails(self):
        d = self.copy()
        f = d / "quran/quran-full.md"
        t = f.read_text(encoding="utf-8")
        i = t.index('<a id="ayah-112-1"></a>')
        j = t.index("َ", i)  # first fatha after the anchor
        f.write_text(t[:j] + "ُ" + t[j + 1:], encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("112:1", r.stdout)

    def test_missing_ayah_fails(self):
        d = self.copy()
        f = d / "quran/surahs/108.md"
        lines = [ln for ln in f.read_text(encoding="utf-8").splitlines()
                 if not ln.startswith('<a id="ayah-108-3"></a>')]
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing ayah 108:3", r.stdout)

    def test_duplicate_ayah_fails(self):
        d = self.copy()
        f = d / "quran/surahs/112.md"
        t = f.read_text(encoding="utf-8")
        line = next(ln for ln in t.splitlines() if ln.startswith('<a id="ayah-112-2"></a>'))
        f.write_text(t + "\n" + line + "\n", encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicate ayah id 112:2", r.stdout)

    def test_altered_copyright_block_fails(self):
        d = self.copy()
        f = d / "quran/surahs/001.md"
        t = f.read_text(encoding="utf-8")
        f.write_text(t.replace("Creative Commons Attribution 3.0", "Public Domain", 1), encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("copyright block", r.stdout)

    def test_modified_source_fails_lock(self):
        d = self.copy()
        f = d / "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml"
        f.write_bytes(f.read_bytes() + b"\n")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("source modified", r.stdout)

    def _fails(self, d: Path, needle: str):
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stdout)

    def test_added_line_fails(self):
        d = self.copy()
        f = d / "quran/surahs/103.md"
        f.write_text(f.read_text(encoding="utf-8") + "\nوَٱلۡعَصۡرِ\n", encoding="utf-8")
        self._fails(d, "differs from generator output")

    def test_altered_basmala_fails(self):
        d = self.copy()
        f = d / "quran/surahs/002.md"
        t = f.read_text(encoding="utf-8")
        i = t.index('<p class="basmala">') + len('<p class="basmala">')
        f.write_text(t[:i] + t[i + 1:], encoding="utf-8")
        self._fails(d, "differs from generator output")

    def test_edited_structure_metadata_fails(self):
        d = self.copy()
        f = d / "quran/metadata/structure.json"
        f.write_text(f.read_text(encoding="utf-8").replace('"juzs"', '"juz"', 1), encoding="utf-8")
        self._fails(d, "structure.json differs")

    def test_extra_copy_fails(self):
        d = self.copy()
        shutil.copy(d / "quran/surahs/002.md", d / "quran/surahs/002-alt.md")
        self._fails(d, "unexpected file under quran/: quran/surahs/002-alt.md")

    def test_text_in_not_imported_riwaya_fails(self):
        d = self.copy()
        (d / "quran/riwayat/warsh/surahs").mkdir()
        (d / "quran/riwayat/warsh/surahs/001.md").write_text("x\n", encoding="utf-8")
        self._fails(d, "unexpected file under quran/: quran/riwayat/warsh/surahs/001.md")

    def test_build_refuses_changed_source(self):
        d = self.copy()
        shutil.copytree(SCRIPTS, d / "scripts")
        f = d / "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml"
        f.write_bytes(f.read_bytes().replace(b'<aya index="1" text="', b'<aya index="1" text=" ', 1))
        r = subprocess.run([sys.executable, str(d / "scripts/build_quran.py")],
                           env=dict(os.environ, ISLAM_ROOT=str(d)), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("REFUSED", r.stdout + r.stderr)
        self._fails(d, "source modified")

    def test_build_is_deterministic(self):
        d = self.copy()
        shutil.copytree(SCRIPTS, d / "scripts")
        before = {p: sha(p) for p in sorted((d / "quran").rglob("*")) if p.is_file()}
        env = dict(os.environ, ISLAM_ROOT=str(d))
        for _ in range(2):
            subprocess.run([sys.executable, str(d / "scripts/build_quran.py")], env=env,
                           check=True, capture_output=True)
            after = {p: sha(p) for p in sorted((d / "quran").rglob("*")) if p.is_file()}
            self.assertEqual(before, after, "build_quran.py output differs from the committed files")


def entry(**over) -> dict:
    e = {
        "id": "w1", "title_ar": "كتاب", "title_en": "Book", "author": "A (d. 300 AH)",
        "category": "fiqh", "work_type": "original", "source_name": "Upstream",
        "source_url": "https://example.org/w1", "license": "CC BY-NC-SA 4.0",
        "redistribution": "allowed-noncommercial", "publication": "published",
        "dimensions": {"provenance": "pinned", "licence": "assessed-pending-legal-review",
                       "integrity": "upstream-hash-verified", "human_comparison": "not-done",
                       "scholarly_review": "not-done"},
        "licence_evidence": {"basis": "test", "evidence_urls": ["https://example.org/licence"],
                             "legal_review": "not-done"},
        "provenance_detail": {"upstream_id": "U1", "pinned_commit": "a" * 40,
                              "pinned_url": "https://example.org/" + "a" * 40 + "/w1",
                              "upstream_sha256": "0" * 64},
        "paths": ["fiqh/w1"],
    }
    e.update(over)
    return e


class SourceRegisterTests(unittest.TestCase):
    def make(self, entries, files=None) -> Path:
        d = Path(tempfile.mkdtemp(prefix="islam-src-"))
        self.addCleanup(shutil.rmtree, d, True)
        files = {"fiqh/w1/vol-01.md": "نص\n"} if files is None else files
        for rel, txt in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(txt, encoding="utf-8")
        for e in entries:
            if e.get("publication") == "published" and "sha256" not in e:
                e["sha256"] = {rel: sha(d / rel) for rel in files if rel.startswith(e["paths"][0])}
        (d / "sources").mkdir(exist_ok=True)
        (d / "sources/source-register.json").write_text(
            json.dumps({"schema_version": 2, "works": entries}), encoding="utf-8")
        return d

    def assertFails(self, d: Path, needle: str):
        r = run("check_sources.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stdout)

    def test_valid_published_passes(self):
        r = run("check_sources.py", self.make([entry()]))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_published_with_uncertain_licence_fails(self):
        self.assertFails(self.make([entry(redistribution="uncertain")]), "published but redistribution")

    def test_published_without_evidence_urls_fails(self):
        e = entry()
        e["licence_evidence"]["evidence_urls"] = []
        self.assertFails(self.make([e]), "evidence_urls is empty")

    def test_published_unpinned_fails(self):
        e = entry()
        e["dimensions"]["provenance"] = "documented"
        self.assertFails(self.make([e]), "must be pinned")

    def test_pinned_url_without_commit_fails(self):
        e = entry()
        e["provenance_detail"]["pinned_url"] = "https://example.org/master/w1"
        self.assertFails(self.make([e]), "does not contain pinned_commit")

    def test_quarantined_with_files_in_tree_fails(self):
        e = entry(publication="quarantined",
                  quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        self.assertFails(self.make([e]), "files are present in the tree")

    def test_quarantined_without_evidence_fails(self):
        e = entry(publication="quarantined", provenance_detail={},
                  quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        self.assertFails(self.make([e], files={}), "upstream evidence")

    def make_quarantined(self, **lp_over):
        """A quarantined work with real git history: committed once, then removed."""
        e = entry(publication="quarantined", redistribution="uncertain",
                  quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        e["dimensions"]["licence"] = "uncertain"
        d = self.make([], files={"fiqh/w1/vol-01.md": "نص\n", "fiqh/w1/vol-02.md": "نص ثان\n"})
        g = lambda *a: subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                      check=True, capture_output=True, text=True).stdout.strip()
        g("init", "-q"); g("add", "-A"); g("commit", "-qm", "import")
        c = g("rev-parse", "HEAD")
        lp = {"commit": c, "sha256": {f"fiqh/w1/vol-0{i}.md": sha(d / f"fiqh/w1/vol-0{i}.md") for i in (1, 2)}}
        lp.update(lp_over)
        g("rm", "-rq", "fiqh/w1"); g("commit", "-qm", "quarantine")
        e["last_published"] = lp
        (d / "sources/source-register.json").write_text(
            json.dumps({"schema_version": 2, "works": [e]}), encoding="utf-8")
        return d, lp

    def test_valid_quarantine_passes(self):
        d, _ = self.make_quarantined()
        r = run("check_sources.py", d)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_quarantine_without_last_published_fails(self):
        e = entry(publication="quarantined", redistribution="uncertain",
                  quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        self.assertFails(self.make([e], files={}), "last_published")

    def test_last_published_altered_hash_fails(self):
        d, lp = self.make_quarantined()
        reg = json.loads((d / "sources/source-register.json").read_text(encoding="utf-8"))
        reg["works"][0]["last_published"]["sha256"]["fiqh/w1/vol-01.md"] = "0" * 64
        (d / "sources/source-register.json").write_text(json.dumps(reg), encoding="utf-8")
        self.assertFails(d, "last_published sha256 wrong")

    def test_last_published_incomplete_or_renamed_fails(self):
        d, lp = self.make_quarantined()
        reg = json.loads((d / "sources/source-register.json").read_text(encoding="utf-8"))
        h = reg["works"][0]["last_published"]["sha256"]
        h["fiqh/w1/vol-99.md"] = h.pop("fiqh/w1/vol-02.md")
        (d / "sources/source-register.json").write_text(json.dumps(reg), encoding="utf-8")
        self.assertFails(d, "file set differs")

    def test_last_published_wrong_commit_fails(self):
        d, lp = self.make_quarantined()
        head = subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        reg = json.loads((d / "sources/source-register.json").read_text(encoding="utf-8"))
        reg["works"][0]["last_published"]["commit"] = head
        (d / "sources/source-register.json").write_text(json.dumps(reg), encoding="utf-8")
        self.assertFails(d, "is not the last commit containing")

    def test_legal_review_done_without_record_fails(self):
        e = entry()
        e["licence_evidence"]["legal_review"] = "done"
        self.assertFails(self.make([e]), "review_records.legal_review")

    def test_published_with_quarantine_fields_fails(self):
        e = entry(quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        self.assertFails(self.make([e]), "still carries quarantine")

    def test_text_in_unregistered_first_level_folder_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "نص\n", "hadith/extra/README.md": "نص\n"})
        self.assertFails(d, "unregistered folder: hadith/extra")

    def test_arabic_budget_on_editorial_page_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "نص\n", "fiqh/README.md": "كتب " * 800})
        self.assertFails(d, "Arabic letters")

    def test_undecodable_file_fails_closed(self):
        """F2-R1: a file that is not UTF-8 is an error, not 0 letters."""
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "نص\n"})
        (d / "audits").mkdir()
        (d / "audits/notes.txt").write_bytes("كتاب ".encode("utf-16"))
        self.assertFails(d, "not readable as UTF-8")

    def test_presentation_forms_are_counted(self):
        """F2-R2: Arabic presentation forms (U+FB50-U+FEFF) count as letters."""
        import unicodedata
        forms = {unicodedata.normalize("NFKC", chr(c)): chr(c) for c in range(0xFE80, 0xFEFC)
                 if len(unicodedata.normalize("NFKC", chr(c))) == 1}
        text = "".join(forms.get(ch, ch) for ch in "كتب العلم " * 300)
        self.assertNotRegex(text, "[\u0621-\u064A]")
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "نص\n", "fiqh/README.md": text})
        self.assertFails(d, "Arabic letters")

    def test_review_record_must_be_confined_and_structured(self):
        """F4-R1."""
        for rec, needle in (("../../../../etc/hostname", "must be a .md file inside"),
                            ("README.md", "must be a .md file inside"),
                            ("sources/reviews/../../README.md", "must be a .md file inside"),
                            ("sources/reviews/w1-legal.md", "no review record file")):
            e = entry(review_records={"legal_review": rec})
            e["licence_evidence"]["legal_review"] = "done"
            self.assertFails(self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "README.md": "x\n"}), needle)
        e = entry(review_records={"legal_review": "sources/reviews/w1-legal.md"})
        e["licence_evidence"]["legal_review"] = "done"
        self.assertFails(self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "sources/reviews/w1-legal.md": ""}),
                         "front matter missing")
        short = "---\nwork_id: w1\nreview: legal_review\nreviewer: x\ndate: 2027-01-05\nconclusion: ok\n---\n"
        self.assertFails(self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "sources/reviews/w1-legal.md": short}),
                         "too short")
        good = ("---\nwork_id: w1\nreview: legal_review\nreviewer: A. Person (counsel)\ndate: 2027-01-05\n"
                "conclusion: redistribution permitted under CC BY-NC-SA 4.0\n---\n\n" + "Reasoning. " * 20)
        r = run("check_sources.py", self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "sources/reviews/w1-legal.md": good}))
        self.assertEqual(r.returncode, 0, r.stdout)
        wrong = good.replace("work_id: w1", "work_id: w2")
        self.assertFails(self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "sources/reviews/w1-legal.md": wrong}),
                         "front matter must say work_id: w1")

    def leak_repo(self):
        """A quarantined work of about 3,000 distinct-looking words, committed then removed."""
        import random
        rnd = random.Random(7)
        letters = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"
        body = " ".join("".join(rnd.choice(letters) for _ in range(rnd.randint(3, 7))) for _ in range(3000))
        d, _ = self.make_quarantined_with({"fiqh/w1/vol-01.md": "---\nwork_id: w1\n---\n\n" + body + "\n"})
        return d, body.split()

    def make_quarantined_with(self, files):
        e = entry(publication="quarantined", redistribution="uncertain",
                  quarantine={"reason": "r", "required_action": "a", "reproduce": "cmd"})
        e["dimensions"]["licence"] = "uncertain"
        d = self.make([], files=files)
        g = lambda *a: subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                      check=True, capture_output=True, text=True).stdout.strip()
        g("init", "-q"); g("add", "-A"); g("commit", "-qm", "import")
        lp = {"commit": g("rev-parse", "HEAD"), "sha256": {rel: sha(d / rel) for rel in files}}
        g("rm", "-rq", "fiqh/w1"); g("commit", "-qm", "quarantine")
        e["last_published"] = lp
        (d / "sources/source-register.json").write_text(json.dumps({"schema_version": 2, "works": [e]}), encoding="utf-8")
        return d, lp

    def test_leak_with_html_entities_fails(self):
        """N1: HTML character references render as Arabic, so they are decoded before matching."""
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/page.md").write_text("".join(f"&#{ord(c)};" for c in " ".join(words[:400])) + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works (limit")

    def test_leak_with_invisible_characters_split_across_files_fails(self):
        """N2: ZWNJ/ZWJ/RLM inside words, spread over files under the letter budget."""
        d, words = self.leak_repo()
        (d / "audits/notes").mkdir(parents=True)
        inv = ["\u200c", "\u200d", "\u200f", "\ufeff"]
        for i in range(0, 1200, 60):
            chunk = " ".join(w[:2] + inv[(i + k) % 4] + w[2:] for k, w in enumerate(words[i:i + 60]))
            (d / f"audits/notes/n{i:04d}.md").write_text(chunk + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works across")

    def test_leak_with_invisible_characters_beyond_bmp_fails(self):
        """N2b: tag characters, variation selectors 17-256, musical format controls, Hangul fillers and
        visible non-Arabic letters inside words, spread over files under the letter budget."""
        d, words = self.leak_repo()
        (d / "audits/notes").mkdir(parents=True)
        inv = ["\U000E0020", "\U000E0100", "\U0001D173", "\u3164", "\u043e", "\U000E0001"]
        for i in range(0, 1200, 60):
            chunk = " ".join(w[:2] + inv[(i + k) % len(inv)] + w[2:] for k, w in enumerate(words[i:i + 60]))
            (d / f"audits/notes/n{i:04d}.md").write_text(chunk + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works across")

    def test_leak_with_separators_inside_words_fails(self):
        """N8: hair space, no-break space, control characters and spacing accents inside words (they
        render as nothing or nearly nothing); only ASCII whitespace separates words. Entity-encoded
        ASCII spaces still separate words."""
        d, words = self.leak_repo()
        (d / "audits/notes").mkdir(parents=True)
        seps = ["\u200a", "\u00a0", "\x1f", "\x0b", "\x85", "\u3000", "\u00a8"]
        for i in range(0, 1200, 60):
            chunk = " ".join(w[:2] + seps[(i + k) % len(seps)] + w[2:] for k, w in enumerate(words[i:i + 60]))
            (d / f"audits/notes/n{i:04d}.md").write_text(chunk + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works across")
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/entities.md").write_text("&#32;".join(words[:400]) + "\n", encoding="utf-8")
        self.assertFails(d, "audits/entities.md:")
        for sep in ("&nbsp;", "\u00a0", "\u2003", " \u200b "):
            d, words = self.leak_repo()
            (d / "audits").mkdir(exist_ok=True)
            (d / "audits/joined.md").write_text(sep.join(words[:400]) + "\n", encoding="utf-8")
            self.assertFails(d, "audits/joined.md:")

    def test_leak_with_letters_hidden_in_markup_fails(self):
        """N11: an Arabic letter inside an HTML comment or tag every few letters renders as nothing."""
        d, words = self.leak_repo()
        (d / "audits/notes").mkdir(parents=True)
        noise = ["<!--ء-->", '<i title="ب"></i>', "<!-- ت -->"]
        for i in range(0, 1200, 60):
            chunk = " ".join(w[:2] + noise[(i + k) % 3] + w[2:] for k, w in enumerate(words[i:i + 60]))
            (d / f"audits/notes/n{i:04d}.md").write_text(chunk + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works across")

    def test_leak_with_invisible_or_lookalike_changes_fails(self):
        """One change in every word that a reader of the page does not see."""
        noise = {"multi-line tag": '<i\ntitle="ب"></i>', "quoted >": '<i title=">ب"></i>',
                 "link target": "[](x/ب)", "nested target": "[](x(a(ب)))", "link title": '[](x "ب)")',
                 "angle target": "[](<ب )>)", "image": "![ب](x)", "reference": "[][ب]", "instruction": "<?ب?>",
                 "declaration": "<!X ب>"}
        edits = {k: (lambda w, v=v: w[:2] + v + w[2:]) for k, v in noise.items()}
        edits["definition"] = lambda w: w + "\n\n[ب]: x 'ب'\n\n"
        edits["reversed"] = None
        edits["stray comment"] = edits["link target"]
        for name, edit in edits.items():
            d, words = self.leak_repo()
            (d / "audits/notes").mkdir(parents=True)
            for i in range(0, 1200, 60):
                ws = words[i:i + 60]
                chunk = " ".join(map(edit, ws)) if edit else " ".join(ws)[::-1]
                if name == "stray comment":     # visible inside a paragraph; hides nothing
                    chunk = 'x <!-- <a "\n' + chunk
                (d / f"audits/notes/n{i:04d}.md").write_text(chunk + "\n", encoding="utf-8")
            with self.subTest(name):
                self.assertFails(d, "letter passages from quarantined works across")
        for name, old, new in (("U+06D5", "ه", "\u06D5"), ("noon ghunna", "ن", "\u06BA")):
            d, words = self.leak_repo()
            (d / "audits").mkdir(exist_ok=True)
            (d / "audits/page.md").write_text(" ".join(words[:400]).replace(old, new) + "\n", encoding="utf-8")
            with self.subTest(name):
                self.assertFails(d, "letter passages from quarantined works (limit")
        body = " ".join(["كتاب مؤمن سئل"] + ["قال المؤلف رحمه الله وسئل المؤمن"] * 200)
        d, _ = self.make_quarantined_with({"fiqh/w1/vol-01.md": body + "\n"})
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/page.md").write_text(body[:4000].replace("ؤ", "و\u034F\u0654").replace("ئ", "ي\u034F\u0654"),
                                          encoding="utf-8")
        with self.subTest("split hamza"):
            self.assertFails(d, "letter passages from quarantined works (limit")

    def test_hostile_markup_does_not_stall_the_leak_check(self):
        """Review finding L2: 32 KB of these took 1 to 7 s, growing with the square of the length."""
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import check_sources as cs
        for bad in ("](" + " " * 32000, "[a]: " + " " * 32000 + "x y", "<!--" * 8000, "<?" * 16000, "<!a" * 11000,
                    "-->" + "<!--" * 8000, "](\n" * 11000):
            start = time.process_time()
            cs.rendered(bad)
            with self.subTest(bad[:8]):
                self.assertLess(time.process_time() - start, 1.0)
        self.assertEqual(cs.letter_run("ب<!-- ت -->ث <!-- ج](" + " " * 50 + "x)", cs.rendered), "بثج")

    def test_shortened_whitespace_hides_nothing(self):
        """Review finding N1: a shortened run turned a passage into a link definition, which was then dropped."""
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import check_sources as cs
        for tail in (" " * 9 + "\xa0", " " * 20 + "\u2028", "\\\n" + " " * 9 + "y", "\\\n\n\n\n\n\n\n\n\ny"):
            text = "[a]: xث" + tail
            with self.subTest(ascii(tail)):
                self.assertEqual(cs.letter_run(text, cs.rendered), cs.letter_run(text, lambda t: cs.UNRENDERED.sub("", t)))
        rnd = random.Random(1)
        parts = ["[a]: ", "](", "<b", ">", "<!--", "-->", "<?", "?>", "<!x", '"', "(", ")", "\\", "\n", " " * 9, "\n" * 9,
                 "\xa0", "\u2028", "\t" * 9, "    ", "x", "ب", "ت", "ث", "["]
        for _ in range(20000):
            text = "".join(rnd.choices(parts, k=rnd.randint(2, 12)))
            if cs.letter_run(text, cs.rendered) != cs.letter_run(text, lambda t: cs.UNRENDERED.sub("", t)):
                self.fail(ascii(text))
        d, words = self.leak_repo()
        for i, tail in enumerate((" " * 8 + "\xa0", "\\\n" + " " * 9 + "y")):
            (d / "audits").mkdir(exist_ok=True)
            page = " ".join(w + ('<b\ntitle="ب">' if k % 3 == 0 else "") for k, w in enumerate(words[:400]))
            (d / "audits/page.md").write_text(f"[{page}]: x{tail}\n", encoding="utf-8")
            with self.subTest(tail=i):
                self.assertFails(d, "letter passages from quarantined works (limit")

    def test_unreadable_letters_and_bidi_overrides_fail(self):
        for bad in ("\u0620", "\u08A0", "&#x755;", "\u202D", "\u2066", '<bdo dir="ltr">x</bdo>'):
            d, _ = self.leak_repo()
            (d / "audits").mkdir(exist_ok=True)
            (d / "audits/page.md").write_text(f"x {bad} y\n", encoding="utf-8")
            with self.subTest(ascii(bad)):
                self.assertFails(d, "the leak check cannot read")

    def test_leak_wrapped_in_hidden_markup_fails(self):
        """N13: text wrapped in HTML comments, an unclosed comment or tag attributes is hidden on the
        rendered page but present in the raw file; entity-escaped tags render as visible text."""
        cases = {"comment": lambda c: "<!--\n" + c + "\n-->",
                 "unclosed": lambda c: "<!--\n" + c,
                 "attr": lambda c: "\n".join(f'<span title="{line}"></span>' for line in c.split("\n")),
                 "escaped": lambda c: "&lt;b " + c + "&gt;"}
        for name, wrap in cases.items():
            d, words = self.leak_repo()
            (d / "audits/notes").mkdir(parents=True)
            for i in range(0, 1200, 60):
                chunk = " ".join(words[i:i + 30]) + "\n" + " ".join(words[i + 30:i + 60])
                (d / f"audits/notes/n{i:04d}.md").write_text(wrap(chunk) + "\n", encoding="utf-8")
            with self.subTest(name):
                self.assertFails(d, "letter passages from quarantined works across")

    def test_leak_with_letter_variants_and_latin_fails(self):
        """N3: Persian/Urdu letter variants and Latin letters wedged inside words."""
        d, words = self.leak_repo()
        swap = str.maketrans({"ه": "\u06C1", "ي": "\u06CC", "ك": "\u06A9"})
        text = " ".join((w[:1] + "x" + w[1:]).translate(swap) for w in words[:400])
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/page.md").write_text(text + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works (limit")

    def test_review_record_front_matter_must_be_well_formed(self):
        """N6: unclosed front matter, duplicate keys, impossible dates and a symlinked reviews dir."""
        e = entry(review_records={"legal_review": "sources/reviews/w1-legal.md"})
        e["licence_evidence"]["legal_review"] = "done"
        good = ("---\nwork_id: w1\nreview: legal_review\nreviewer: A. Person (counsel)\ndate: 2027-01-05\n"
                "conclusion: redistribution permitted under CC BY-NC-SA 4.0\n---\n\n" + "Reasoning. " * 20)
        for bad, needle in ((good.replace("\n---\n\n", "\n\n"), "unclosed"),
                            (good.replace("reviewer:", "work_id: w1\nreviewer:"), "duplicate keys"),
                            (good.replace("2027-01-05", "2027-13-45"), "date: YYYY-MM-DD")):
            self.assertFails(self.make([e], files={"fiqh/w1/vol-01.md": "نص\n", "sources/reviews/w1-legal.md": bad}),
                             needle)
        d = self.make([e], files={"fiqh/w1/vol-01.md": "نص\n"})
        outside = Path(tempfile.mkdtemp(prefix="islam-rev-"))
        self.addCleanup(shutil.rmtree, outside, True)
        (outside / "w1-legal.md").write_text(good, encoding="utf-8")
        (d / "sources/reviews").symlink_to(outside, target_is_directory=True)
        self.assertFails(d, "no review record file there")

    def test_leak_check_baseline_passes(self):
        d, _ = self.leak_repo()
        r = run("check_sources.py", d)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_leak_check_ignores_local_build_outputs(self):
        """F1 (2026-12-20): a derived local database that git ignores (like the engine's
        build/quran-index.sqlite) is not part of the tree and raises no alarm, even when it holds
        quarantined text. The same text in an untracked file git does not ignore fails, and so does the
        ignored database once force-added."""
        import sqlite3
        d, words = self.leak_repo()
        (d / ".gitignore").write_text("build/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(d), "add", ".gitignore"], check=True, capture_output=True)
        (d / "build").mkdir()
        db = sqlite3.connect(d / "build/quran-index.sqlite")
        db.execute("CREATE TABLE words (n INTEGER PRIMARY KEY, text TEXT)")
        db.executemany("INSERT INTO words (text) VALUES (?)", [(w,) for w in words[:1200]])
        db.execute("CREATE TABLE passages (text TEXT)")
        db.execute("INSERT INTO passages VALUES (?)", (" ".join(words[:1200]),))
        db.commit(); db.close()
        (d / "build/manifest.json").write_text(json.dumps({"text": " ".join(words[:1200])}, ensure_ascii=False),
                                               encoding="utf-8")
        r = run("check_sources.py", d)
        # The leak check stays silent. (On this branch other tree rules still reject an unknown top-level
        # build/ folder; the engine's PR registers build/ as a local output and tests the real index.)
        self.assertNotIn("letter passages", r.stdout)
        self.assertNotIn("leak check", r.stdout)
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/dump.md").write_text(" ".join(words[:1200]) + "\n", encoding="utf-8")
        r = run("check_sources.py", d)
        self.assertRegex(r.stdout, r"audits/dump\.md: \d+ letter passages from quarantined works")
        (d / "audits/dump.md").unlink()
        subprocess.run(["git", "-C", str(d), "add", "-f", "build/quran-index.sqlite"], check=True, capture_output=True)
        r = run("check_sources.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, r"build/quran-index\.sqlite: \d+ letter passages from quarantined works")

    def git(self, d: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def test_leak_hidden_by_working_tree_encoding_fails(self):
        """F1 review: with `working-tree-encoding=UTF-16LE`, git stores and publishes UTF-8 Arabic while
        the working copy holds bytes below 0x80. The committed blob is read, and the attribute is refused."""
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/.gitattributes").write_text("leak.md working-tree-encoding=UTF-16LE\n", encoding="utf-8")
        (d / "audits/leak.md").write_bytes((" ".join(words[:400]) + "\n").encode("utf-16-le"))
        self.git(d, "add", "audits/.gitattributes", "audits/leak.md")
        self.git(d, "commit", "-qm", "leak")
        shown = subprocess.run(["git", "-C", str(d), "show", "HEAD:audits/leak.md"], check=True,
                               capture_output=True).stdout.decode("utf-8")
        self.assertIn(words[0], shown)          # git holds UTF-8 Arabic
        r = run("check_sources.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, r"audits/leak\.md: \d+ letter passages from quarantined works")
        self.assertIn("audits/.gitattributes: attribute that rewrites file content", r.stdout)

    def test_leak_staged_but_gone_from_working_copy_fails(self):
        """F1 review: a leak staged for commit is found even when the working copy is deleted or cleaned,
        or the path is marked skip-worktree."""
        for how in ("deleted", "cleaned", "skip-worktree"):
            with self.subTest(how):
                d, words = self.leak_repo()
                (d / "audits").mkdir(exist_ok=True)
                (d / "audits/leak.md").write_text(" ".join(words[:400]) + "\n", encoding="utf-8")
                self.git(d, "add", "audits/leak.md")
                if how == "deleted":
                    (d / "audits/leak.md").unlink()
                elif how == "cleaned":
                    (d / "audits/leak.md").write_text("clean\n", encoding="utf-8")
                else:
                    self.git(d, "update-index", "--skip-worktree", "audits/leak.md")
                    (d / "audits/leak.md").write_text("clean\n", encoding="utf-8")
                self.assertFails(d, "audits/leak.md: ")

    def hide(self, d: Path, how: str, rel: str) -> None:
        """Commit rel, then make the working copy look harmless."""
        self.git(d, "add", rel)
        self.git(d, "commit", "-qm", "x")
        if how == "skip-worktree":
            self.git(d, "update-index", "--skip-worktree", rel)
            (d / rel).write_text("clean\n", encoding="utf-8")
        elif how == "deleted":
            self.git(d, "update-index", "--skip-worktree", rel)
            (d / rel).unlink()
        if how != "plain":
            st = subprocess.run(["git", "-C", str(d), "status", "--porcelain", "--", rel], check=True,
                                capture_output=True).stdout
            self.assertEqual(st, b"")          # nothing to see locally

    def test_non_utf8_or_control_character_blob_fails(self):
        """L1 (stack review 2026-12-21): text stored as UTF-16 is refused in what git stores, also behind a
        harmless working copy. Without a byte-order mark, UTF-16 Arabic is valid UTF-8 with control
        characters and used to pass even in a plain checkout."""
        for enc in ("utf-16", "utf-16-le", "utf-16-be", "utf-32-le"):
            for how in ("plain", "skip-worktree", "deleted"):
                with self.subTest(enc=enc, how=how):
                    d, words = self.leak_repo()
                    (d / "audits").mkdir(exist_ok=True)
                    (d / "audits/x.md").write_bytes(" ".join(words[:400]).encode(enc))
                    self.hide(d, how, "audits/x.md")
                    r = run("check_sources.py", d)
                    self.assertNotEqual(r.returncode, 0, r.stdout)
                    self.assertRegex(r.stdout, r"audits/x\.md: (not readable as UTF-8|control characters)")

    def test_letter_and_size_limits_hold_for_stored_blobs(self):
        """L1: Arabic text of no quarantined work, or an oversized file, behind a harmless working copy."""
        for text, msg in (("\u0628\u062a \u062b\u062c\n" * 2000, "Arabic letters (limit"),
                          ("x" * 200_000, "bytes outside the content directories")):
            with self.subTest(msg):
                d, _ = self.leak_repo()
                (d / "audits").mkdir(exist_ok=True)
                (d / "audits/x.md").write_text(text, encoding="utf-8")
                self.hide(d, "skip-worktree", "audits/x.md")
                r = run("check_sources.py", d)
                self.assertNotEqual(r.returncode, 0, r.stdout)
                self.assertRegex(r.stdout, r"audits/x\.md: \d+ " + re.escape(msg))

    def test_published_path_is_exempt_only_with_its_registered_bytes(self):
        """L1: other bytes stored at a published path, behind the true working copy, are refused."""
        d, words = self.leak_repo()
        rel = "fiqh/w2/vol-01.md"
        (d / rel).parent.mkdir(parents=True)
        true = ("\u0628\u062a \u062b\u062c\n" * 2000).encode("utf-8")      # over the budget for other files
        (d / rel).write_bytes(true)
        w2 = entry(id="w2", paths=["fiqh/w2"], sha256={rel: hashlib.sha256(true).hexdigest()})
        w2["provenance_detail"]["upstream_id"] = "U2"
        reg = json.loads((d / "sources/source-register.json").read_text(encoding="utf-8"))
        reg["works"].append(w2)
        (d / "sources/source-register.json").write_text(json.dumps(reg), encoding="utf-8")
        self.git(d, "add", "-A")
        self.git(d, "commit", "-qm", "publish w2")
        r = run("check_sources.py", d)
        self.assertEqual(r.returncode, 0, r.stdout)          # registered bytes are exempt from the budget
        (d / rel).write_bytes(" ".join(words[:400]).encode("utf-16-le"))
        self.git(d, "add", rel)
        self.git(d, "commit", "-qm", "x")
        self.git(d, "update-index", "--skip-worktree", rel)
        (d / rel).write_bytes(true)
        r = run("check_sources.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, re.escape(rel) + r": control characters .*bytes from HEAD or the index")

    def test_replace_ref_does_not_hide_a_blob(self):
        """L1: `git replace` swaps the object locally; the original is what gets pushed."""
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/x.md").write_text(" ".join(words[:400]) + "\n", encoding="utf-8")
        self.git(d, "add", "audits/x.md")
        self.git(d, "commit", "-qm", "x")
        def out(*a, **kw):
            return subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, **kw).stdout.decode().strip()
        self.git(d, "replace", out("rev-parse", "HEAD:audits/x.md"), out("hash-object", "-w", "--stdin", input=b"clean\n"))
        (d / "audits/x.md").write_text("clean\n", encoding="utf-8")
        self.assertEqual(out("show", "HEAD:audits/x.md"), "clean")
        self.assertFails(d, "audits/x.md: ")

    def test_text_in_path_names_fails(self):
        """L2: file and folder names are plain ASCII, so text cannot be split over them."""
        names = ["audits/\u0628\u062a.md", "audits/\u0628\u062a/x.md", "audits/%D8%A8.md", "audits/&#1576;.md",
                 "audits/a b.md", "audits/a\nb.md"]
        for name in names:
            for state in ("untracked", "staged", "committed, then removed from the index"):
                with self.subTest(name=ascii(name), state=state):
                    d, _ = self.leak_repo()
                    (d / name).parent.mkdir(parents=True, exist_ok=True)
                    (d / name).write_text("x\n", encoding="utf-8")
                    if state != "untracked":
                        self.git(d, "add", name)
                    if state.startswith("committed"):
                        self.git(d, "commit", "-qm", "x")
                        self.git(d, "rm", "-q", name)
                    r = run("check_sources.py", d)
                    self.assertNotEqual(r.returncode, 0, r.stdout)
                    self.assertIn(f"path {ascii(name)}: only", r.stdout)

    def test_leak_committed_then_unstaged_fails(self):
        """F1 review: a leak in HEAD is read from the commit even after `git rm --cached`."""
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/leak.md").write_text(" ".join(words[:400]) + "\n", encoding="utf-8")
        self.git(d, "add", "audits/leak.md")
        self.git(d, "commit", "-qm", "leak")
        self.git(d, "rm", "-q", "--cached", "audits/leak.md")
        (d / ".gitignore").write_text("audits/leak.md\n", encoding="utf-8")
        self.assertFails(d, "audits/leak.md: ")

    def test_leak_check_with_empty_index_fails(self):
        """F1 review: nothing tracked means nothing was checked; that is an error, not a pass."""
        d, _ = self.leak_repo()
        self.git(d, "rm", "-r", "-q", "--cached", ".")
        self.assertFails(d, "leak check: git tracks no files here")

    def test_leak_check_refuses_submodules(self):
        """F1 review: a gitlink's content is outside this repository and cannot be checked."""
        d, _ = self.leak_repo()
        self.git(d, "update-index", "--add", "--cacheinfo", "160000," + "1" * 40 + ",vendor")
        self.assertFails(d, "vendor: submodule (gitlink)")
        self.git(d, "commit", "-qm", "gitlink")
        self.git(d, "rm", "-q", "--cached", "vendor")
        r = run("check_sources.py", d)
        self.assertIn("vendor: submodule (gitlink) in HEAD", r.stdout)
        self.assertNotIn("vendor: submodule (gitlink);", r.stdout)

    def test_tracked_symlink_fails(self):
        """A committed link such as quran/surahs/001.md -> ~/file makes build_quran.py overwrite the target."""
        d, _ = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/link.md").symlink_to("/etc/hostname")
        self.git(d, "add", "audits/link.md")
        self.assertFails(d, "audits/link.md: symbolic link;")
        self.git(d, "commit", "-qm", "link")
        self.git(d, "rm", "-q", "--cached", "audits/link.md")
        self.assertFails(d, "audits/link.md: symbolic link in HEAD")

    def test_attribute_check_reads_attributes_not_path_patterns(self):
        """F1 review nit: only attributes after the path pattern count."""
        sys.path.insert(0, str(SCRIPTS))
        try:
            import check_sources as cs
        finally:
            sys.path.remove(str(SCRIPTS))
        for line in ("filter.md -text", "docs/ident.md text", "notes/filter linguist-documentation", "# x filter=y",
                     "*.md text eol=lf"):
            self.assertEqual(cs.content_attrs(line), [], line)
        for line in ("leak.md working-tree-encoding=UTF-16LE", "*.md filter=lfs", "* ident", "x -filter",
                     "x !ident", "[attr]bin filter=y", "a.md export-subst", "LICENSES.md export-ignore"):
            self.assertTrue(cs.content_attrs(line), line)

    def test_export_subst_and_line_separator_in_attributes_fail(self):
        """I2: export-subst puts commit-message text into `git archive` output, and export-ignore drops files
        from it. A U+2028 inside a bracket pattern must not hide the rest of the rule as a comment."""
        d, words = self.leak_repo()
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/.gitattributes").write_text("[n\u2028#]ote.md export-subst\n", encoding="utf-8")
        (d / "audits/note.md").write_text("$Format:%B$\n", encoding="utf-8")
        self.git(d, "add", "audits")
        self.git(d, "commit", "-qm", " ".join(words[:400]))
        tar = subprocess.run(["git", "-C", str(d), "archive", "HEAD", "audits/note.md"], check=True,
                             capture_output=True).stdout
        self.assertIn(words[0].encode("utf-8"), tar)      # git does publish the message
        self.assertFails(d, "audits/.gitattributes: attribute that rewrites file content")
        for attr in ("export-subst", "export-ignore"):
            d, _ = self.leak_repo()
            (d / ".git/info").mkdir(exist_ok=True)
            (d / ".git/info/attributes").write_text(f"*.md {attr}\n", encoding="utf-8")
            self.assertFails(d, "$GIT_DIR/info/attributes: attribute that rewrites file content")

    def test_quarantined_text_in_a_tracked_file_fails(self):
        """F1 negative test on the real repository: an excerpt of each of the 27 quarantined works,
        as last published, pasted into its own tracked file, is reported, whatever the folder."""
        sys.path.insert(0, str(SCRIPTS))
        try:
            import check_sources as cs
        finally:
            sys.path.remove(str(SCRIPTS))
        works = [w for w in json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))["works"]
                 if w.get("publication") == "quarantined"]
        self.assertEqual(len(works), 27)
        d = Path(tempfile.mkdtemp(prefix="islam-leak-real-"))
        self.addCleanup(shutil.rmtree, d, True)
        clone = subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(d)],
                               capture_output=True, text=True)
        if clone.returncode:
            self.fail("cannot clone the repository for the test: " + clone.stderr)
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True, capture_output=True,
                              text=True).stdout.strip()
        subprocess.run(["git", "-C", str(d), "checkout", "-q", head], check=True, capture_output=True)
        folders = ["audits", "docs", "engine", "quran", "sources", "build", "."]
        expected = []
        for i, w in enumerate(works):
            lp = w["last_published"]
            path = sorted(lp["sha256"])[0]
            body = cs.quarantined_body(subprocess.run(["git", "-C", str(REPO), "show", f"{lp['commit']}:{path}"],
                                                      check=True, capture_output=True).stdout.decode("utf-8"))
            mid = len(body) // 2
            excerpt = body[mid:mid + 6000]
            rel = f"{folders[i % len(folders)]}/excerpt-{w['id']}.md".lstrip("./")
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(excerpt + "\n", encoding="utf-8")
            expected.append(rel)
        subprocess.run(["git", "-C", str(d), "add", "-f", *expected], check=True, capture_output=True)
        r = run("check_sources.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for rel in expected:
            self.assertRegex(r.stdout, re.escape(rel) + r": \d+ letter passages from quarantined works", rel)
        self.assertIn("letter passages from quarantined works across", r.stdout)

    def test_leak_split_across_small_files_fails(self):
        """F2-R3: pieces each under the letter budget still add up to a leak."""
        d, words = self.leak_repo()
        (d / "audits/notes").mkdir(parents=True)
        for i in range(0, 1200, 60):
            (d / f"audits/notes/n{i:04d}.md").write_text(" ".join(words[i:i + 60]) + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works across")

    def test_leak_in_one_file_with_reshaped_letters_fails(self):
        """F2-R2: diacritics, tatweel and presentation forms do not hide a pasted passage."""
        import unicodedata
        d, words = self.leak_repo()
        forms = {unicodedata.normalize("NFKC", chr(c)): chr(c) for c in range(0xFE80, 0xFEFC)
                 if len(unicodedata.normalize("NFKC", chr(c))) == 1}
        text = " ".join("\u0640".join(forms.get(ch, ch) for ch in w) + "\u064e" for w in words[:400])
        (d / "audits").mkdir(exist_ok=True)
        (d / "audits/page.md").write_text(text + "\n", encoding="utf-8")
        self.assertFails(d, "letter passages from quarantined works (limit")

    def test_review_done_without_record_fails(self):
        e = entry()
        e["dimensions"]["scholarly_review"] = "done"
        self.assertFails(self.make([e]), "no review record")

    def test_unknown_dimension_value_fails(self):
        e = entry()
        e["dimensions"]["integrity"] = "VERIFIED"
        self.assertFails(self.make([e]), "dimension integrity")

    def test_unregistered_file_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "hadith/stray.md": "y\n"})
        self.assertFails(d, "unregistered content file: hadith/stray.md")

    def test_silent_edit_fails(self):
        d = self.make([entry()])
        (d / "fiqh/w1/vol-01.md").write_text("نص معدل\n", encoding="utf-8")
        self.assertFails(d, "sha256 mismatch")

    def test_duplicate_upstream_fails(self):
        a, b = entry(), entry(id="w2", paths=["fiqh/w2"])
        files = {"fiqh/w1/vol-01.md": "a\n", "fiqh/w2/vol-01.md": "b\n"}
        self.assertFails(self.make([a, b], files=files), "duplicate upstream_id")

    def test_missing_legal_review_field_fails(self):
        e = entry()
        del e["licence_evidence"]["legal_review"]
        self.assertFails(self.make([e]), "legal_review")


    def test_oversized_readme_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "tafsir/README.md": "ن" * 9000})
        self.assertFails(d, "README.md larger than")

    def test_unexpected_top_level_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "extra/vol-01.md": "y\n"})
        self.assertFails(d, "unexpected top-level entry: extra")

    def test_large_file_outside_content_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "audits/x.md": "ن" * 70000})
        self.assertFails(d, "outside the content directories")

    def test_front_matter_disagreeing_with_register_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "---\nscholarly_review: done\n---\nنص\n"})
        self.assertFails(d, "front matter scholarly_review=done")

    def test_clearance_wording_without_review_fails(self):
        e = entry()
        e["licence_evidence"]["basis"] = "Legally cleared by counsel"
        self.assertFails(self.make([e]), "claims clearance")

    def test_clearance_wording_in_docs_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "README.md": "All texts are fully verified.\n"})
        self.assertFails(d, "wording claims clearance")


    def test_openiti_pin_outside_openiti_fails(self):
        e = entry(source_name="OpenITI corpus, version U1 (pri)")
        self.assertFails(self.make([e]), "not an OpenITI repository file")

    def test_openiti_pin_inside_openiti_passes(self):
        c = "c" * 40
        e = entry(source_name="OpenITI corpus, version U1 (pri)")
        e["provenance_detail"].update(pinned_commit=c, upstream_id="0300A.B.C-ara1",
                                      pinned_url=f"https://raw.githubusercontent.com/OpenITI/0300AH/{c}/data/0300A/0300A.B/0300A.B.C-ara1")
        r = run("check_sources.py", self.make([e]))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_readme_in_unregistered_folder_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "fiqh/other/part/README.md": "نص\n"})
        self.assertFails(d, "unregistered folder: fiqh/other")

    def test_wider_clearance_wording_fails(self):
        d = self.make([entry()], files={"fiqh/w1/vol-01.md": "x\n", "README.md": "Public domain and approved by scholars.\n"})
        self.assertFails(d, "wording claims clearance")


class RiwayaAndPinTests(unittest.TestCase):
    TANZIL = {  # second, independent pin of the Tanzil sources (also in source-lock.json)
        "tanzil-quran-uthmani-v1.1.xml": "8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417",
        "tanzil-quran-data-v1.0.xml": "8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a",
    }

    def test_tanzil_sources_match_independent_pin(self):
        for name, digest in self.TANZIL.items():
            self.assertEqual(sha(REPO / "quran/metadata/source" / name), digest, name)
        lock = json.loads((REPO / "quran/metadata/source-lock.json").read_text())
        self.assertEqual(lock["files"], self.TANZIL)

    def test_unlicensed_riwaya_text_fails(self):
        d = Path(tempfile.mkdtemp(prefix="islam-riw-"))
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copytree(REPO / "quran", d / "quran")
        shutil.copytree(REPO / "sources", d / "sources")
        q = d / "quran/riwayat/qalun"
        (q / "source").mkdir()
        (q / "source/qalun.json").write_text("[]", encoding="utf-8")
        (q / "manifest.json").write_text(json.dumps({
            "riwaya": "qalun-an-nafi", "status": "imported", "expected_ayah_count": 6214,
            "source_file": "source/qalun.json", "source_sha256": sha(q / "source/qalun.json")}), encoding="utf-8")
        r = run("validate_quran.py", d)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("not published with an explicit licence", r.stdout)


class UpstreamRederivationTests(unittest.TestCase):
    """verify_upstream.py must detect edits even when register hashes were regenerated."""

    SOURCE = ("######OpenITI#\n#META# 000.BookTitle :: test\n#META#Header#End#\n\n"
              "### | باب الاختبار\n# قال المصنف رحمه الله هذا نص قديم للاختبار PageV01P001\n"
              "# وهذا سطر ثان من المتن PageV01P002\n")

    def test_importer_refuses_paths_outside_the_work_folders(self):
        """The importer deletes and refills dest, so a JSON edit must not point it elsewhere (audit A9)."""
        d = Path(tempfile.mkdtemp(prefix="islam-imp-"))
        self.addCleanup(shutil.rmtree, d, True)
        (d / "repo/sources").mkdir(parents=True)
        (d / "repo/fiqh").mkdir()
        (d / "src").mkdir()
        (d / "src/f").write_text(self.SOURCE, encoding="utf-8")
        victim = d / "victim"
        victim.mkdir()
        (victim / "keep.txt").write_text("keep", encoding="utf-8")
        (d / "repo/fiqh/link").symlink_to(victim)
        for dest, name in ((str(victim), "f"), ("fiqh/../../victim", "f"), ("fiqh/link", "f"), ("fiqh", "f"),
                           ("scripts/x", "f"), ("fiqh/w", "../src/f"), ("fiqh/w", str(d / "src/f"))):
            (d / "repo/sources/openiti-works.json").write_text(json.dumps([{
                "id": "t1", "dest": dest, "title_en": "T", "title_ar": "T", "author_ar": "A",
                "author_death_ah": 1, "openiti_version": "f", "openiti_file": name, "openiti_status": "pri",
                "edition": "e", "source_url": "https://example.org/f",
                "upstream_sha256": sha(d / "src/f")}]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(SCRIPTS / "import_openiti.py"), str(d / "src")],
                               env=dict(os.environ, ISLAM_ROOT=str(d / "repo")), capture_output=True, text=True)
            with self.subTest(dest=dest, name=name):
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("REFUSED t1", r.stdout)
                self.assertTrue((victim / "keep.txt").is_file())
                self.assertTrue((d / "repo/fiqh").is_dir())

    def test_rederivation(self):
        d = Path(tempfile.mkdtemp(prefix="islam-up-"))
        self.addCleanup(shutil.rmtree, d, True)
        src = d / "cache"
        src.mkdir()
        (src / "0300Test.Kitab.X-ara1").write_text(self.SOURCE, encoding="utf-8")
        digest = sha(src / "0300Test.Kitab.X-ara1")
        commit = "b" * 40
        url = f"https://example.org/{commit}/0300Test.Kitab.X-ara1"
        (d / "sources").mkdir()
        (d / "sources/openiti-works.json").write_text(json.dumps([{
            "id": "t1", "dest": "fiqh/t1", "category": "fiqh", "title_en": "Test", "title_ar": "اختبار",
            "author_ar": "مؤلف", "author_death_ah": 300, "openiti_version": "0300Test.Kitab.X-ara1",
            "openiti_file": "0300Test.Kitab.X-ara1", "openiti_status": "pri", "edition": "ed",
            "source_url": url, "upstream_sha256": digest}]), encoding="utf-8")
        (d / "sources/rights-assessments.json").write_text(json.dumps(
            {"works": {"t1": {"publication": "published", "pinned_url": url, "pinned_commit": commit}}}),
            encoding="utf-8")
        (d / "sources/source-register.json").write_text(json.dumps({"schema_version": 2, "works": [
            {"id": "t1", "publication": "published", "provenance_detail": {"pinned_url": url}}]}), encoding="utf-8")
        env = dict(os.environ, ISLAM_ROOT=str(d))
        subprocess.run([sys.executable, str(SCRIPTS / "import_openiti.py"), str(src)], env=env,
                       check=True, capture_output=True)
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "verify_upstream.py"), "--offline", "--cache", str(src)],
            env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        vol = d / "fiqh/t1/vol-01.md"
        vol.write_text(vol.read_text(encoding="utf-8").replace("نص قديم", "نص قديم صحيح"), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "verify_upstream.py"), "--offline", "--cache", str(src)],
                           env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("differs from re-import", r.stdout)


class DuplicateAndMarkdownTests(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="islam-md-"))
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def test_identical_files_fail(self):
        d = self.tmp()
        for rel in ("hadith/a/vol-01.md", "tafsir/b/vol-01.md"):
            (d / rel).parent.mkdir(parents=True)
            (d / rel).write_text("same\n", encoding="utf-8")
        r = run("check_duplicates.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("identical files", r.stdout)

    def test_broken_link_fails(self):
        d = self.tmp()
        (d / "a.md").write_text("[x](missing.md)\n", encoding="utf-8")
        r = run("validate_markdown.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("broken link", r.stdout)

    def test_link_out_of_the_repository_fails(self):
        """A target that exists on this machine is still a broken link for everyone else."""
        d = self.tmp()
        for target in ("/etc/passwd", "../" * 12 + "etc/passwd"):
            (d / "a.md").write_text(f"[x]({target})\n", encoding="utf-8")
            r = run("validate_markdown.py", d)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("link leaves the repository", r.stdout)

    def test_missing_ayah_anchor_fails(self):
        d = self.tmp()
        (d / "t.md").write_text('<a id="ayah-1-1"></a>x\n', encoding="utf-8")
        (d / "a.md").write_text("[x](t.md#ayah-1-2)\n", encoding="utf-8")
        r = run("validate_markdown.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing anchor", r.stdout)

    def test_invalid_utf8_fails(self):
        d = self.tmp()
        (d / "a.md").write_bytes(b"\xff\xfe bad")
        r = run("validate_markdown.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not valid UTF-8", r.stdout)

    def test_unbalanced_fence_fails(self):
        d = self.tmp()
        (d / "a.md").write_text("```\ncode\n", encoding="utf-8")
        r = run("validate_markdown.py", d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("unbalanced code fence", r.stdout)


class CodeownersTests(unittest.TestCase):
    def test_every_path_has_an_owner(self):
        """I1: the first rule covers the whole tree and no later rule (the last match wins) drops the owner."""
        rules = [ln.split("#", 1)[0].split() for ln in
                 (REPO / ".github/CODEOWNERS").read_text(encoding="utf-8").splitlines()]
        rules = [r for r in rules if r]
        self.assertEqual(rules[0], ["*", "@othoth77"])
        for r in rules:
            self.assertIn("@othoth77", r[1:], r)


class WorkflowTests(unittest.TestCase):
    def test_actions_are_pinned_and_the_check_name_is_kept(self):
        text = (REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        uses = re.findall(r"uses:\s*(\S+)", text)
        self.assertTrue(uses)
        for u in uses:
            self.assertRegex(u, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
        self.assertRegex(text, r"(?m)^  validate:$")   # branch protection and gate G8 look for this name
        self.assertNotIn("pull_request_target", text)
        for expr in re.findall(r"\$\{\{(.*?)\}\}", text):   # no event data is expanded into a script
            self.assertEqual(expr.strip(), "github.token")


class RepositoryStateTests(unittest.TestCase):
    """The committed register must describe the committed tree."""

    def test_register_is_schema_2(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["schema_version"], 2)

    def test_no_single_verified_label(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        for w in reg["works"]:
            self.assertFalse("status" in w, f"{w['id']}: legacy single status label")
            for v in w["dimensions"].values():
                self.assertNotRegex(v, re.compile(r"^verified$", re.I))

    def test_published_scope_is_owner_decision(self):
        """Owner decision 2026-12-19: only the Hafs Quran is published. Republishing a work must change
        this test deliberately, together with a recorded legal review."""
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        published = {w["id"] for w in reg["works"] if w["publication"] == "published"}
        self.assertEqual(published, {"quran-hafs-uthmani"})

    def test_quarantined_works_keep_evidence_and_no_text(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        q = [w for w in reg["works"] if w["publication"] == "quarantined"]
        self.assertEqual(len(q), 27)
        for w in q:
            pd = w["provenance_detail"]
            self.assertRegex(pd["upstream_sha256"], r"^[0-9a-f]{64}$", w["id"])
            self.assertIn(pd["pinned_commit"], pd["pinned_url"], w["id"])
            self.assertTrue(w["quarantine"]["reason"] and w["quarantine"]["required_action"], w["id"])
            for p in w["paths"]:
                self.assertFalse((REPO / p).exists(), f"{w['id']}: {p} still in tree")

    def test_section_indexes_match_register(self):
        """Hand edits to generated section READMEs (e.g. marking a work as published) must fail."""
        sys.path.insert(0, str(SCRIPTS))
        try:
            import build_register
        finally:
            sys.path.pop(0)
        expected = build_register.section_indexes(build_register.build_works())
        self.assertGreater(len(expected), 5)
        for rel, text in expected.items():
            self.assertEqual((REPO / rel).read_text(encoding="utf-8"), text, f"{rel} differs from the register")

    def test_last_published_fingerprints_kept(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        q = [w for w in reg["works"] if w["publication"] == "quarantined"]
        total = 0
        for w in q:
            lp = w.get("last_published")
            self.assertTrue(lp and re.fullmatch(r"[0-9a-f]{40}", lp["commit"]) and lp["sha256"], w["id"])
            total += len(lp["sha256"])
        self.assertEqual(total, 113 + 53)

    # F1-R1: the commit each quarantined work was last published at is pinned here as well, so the
    # fingerprint record cannot be moved to a later re-import without changing this test.
    LAST_PUBLISHED_AT = {
        "23535ce": ["ibana-ashari", "lumat-itiqad", "maqalat-islamiyyin", "aqida-tahawiyya", "mukhtasar-quduri",
                    "zad-mustaqni", "durr-thamin-mayyara", "mudawwana", "mukhtasar-khalil", "risala-ibn-abi-zayd",
                    "matn-abi-shuja", "sunan-abi-dawud", "sahih-bukhari", "sunan-ibn-majah", "sahih-muslim",
                    "muwatta-malik", "sunan-nasai", "jami-tirmidhi", "bidaya-nihaya", "tarikh-tabari",
                    "siyar-alam-nubala", "sirat-ibn-hisham", "tafsir-jalalayn"],
        "f09c6d4": ["umdat-fiqh", "tafsir-qurtubi", "tafsir-tabari"],
        "02dad7f": ["tafsir-ibn-kathir"],
    }

    def test_last_published_commits_pinned(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        got = {w["id"]: w["last_published"]["commit"][:7] for w in reg["works"] if w["publication"] == "quarantined"}
        want = {i: c for c, ids in self.LAST_PUBLISHED_AT.items() for i in ids}
        self.assertEqual(got, want)

    def test_every_quarantine_requires_recorded_legal_review(self):
        """F7."""
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))["works"]
        ra_works = json.loads((REPO / "sources/rights-assessments.json").read_text(encoding="utf-8"))["works"]
        pairs = [("register", w["id"], w.get("publication"), (w.get("quarantine") or {}).get("required_action", ""))
                 for w in reg] + [("assessments", k, w.get("publication"), w.get("required_action", ""))
                                  for k, w in ra_works.items()]
        n = 0
        for name, wid, pub, ra in pairs:
            if pub == "quarantined":
                n += 1
                self.assertTrue("recorded legal review" in ra or "legal_review: done" in ra, (name, wid, ra))
        self.assertEqual(n, 54)

    def test_content_status_lists_every_work(self):
        reg = json.loads((REPO / "sources/source-register.json").read_text(encoding="utf-8"))
        cs = (REPO / "CONTENT_STATUS.md").read_text(encoding="utf-8")
        for w in reg["works"]:
            self.assertIn(f"`{w['id']}`", cs)


if __name__ == "__main__":
    unittest.main()


class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        import release_gate
        self.g = release_gate
        sys.path.pop(0)

    def test_g6_needs_a_heading(self):
        self.assertTrue(self.g.changelog_has("# C\n\n## [1.0.0] — x\n", "1.0.0"))
        self.assertFalse(self.g.changelog_has("Planned for a later [1.0.0].\n", "1.0.0"))
        self.assertFalse(self.g.changelog_has("## [1.0.01]\n", "1.0.0"))

    def test_g3_fails_when_a_build_fails(self):
        """A build that stops before writing leaves no diff; that is not reproducibility."""
        def fake(broken):
            return lambda cmd: (1, "Traceback\nKeyError: 'x'") if broken in cmd[-1] else (0, "")
        self.assertTrue(self.g.reproducible(fake("none"))[0])
        for broken in ("build_quran.py", "build_register.py"):
            ok, ev = self.g.reproducible(fake(broken))
            self.assertFalse(ok)
            self.assertIn(f"{broken} failed: KeyError", ev)
        self.assertFalse(self.g.reproducible(fake("--porcelain"))[0])

    SHA = "ab" * 20

    def test_g8_ignores_actions_environment(self):
        calls = []
        def fake(cmd):
            calls.append(cmd)
            return (0, self.SHA) if cmd[:2] == ["git", "rev-parse"] else (0, "")
        env = dict(os.environ, GITHUB_ACTIONS="true", GITHUB_WORKFLOW="validate", GITHUB_RUN_ID="1")
        with mock.patch.dict(os.environ, env):
            ok, ev = self.g.github_ci(False, runner=fake)
        self.assertFalse(ok, ev)
        self.assertIn("app_id=15368", " ".join(calls[-1]))

    def test_g8_latest_run_decides(self):
        fake = lambda out: (lambda cmd: (0, self.SHA) if cmd[0] == "git" else (0, out))
        self.assertFalse(self.g.github_ci(False, runner=fake("failure"))[0])
        self.assertTrue(self.g.github_ci(False, runner=fake("failure,success"))[0])
        self.assertFalse(self.g.github_ci(False, runner=fake("success,failure"))[0])
        self.assertFalse(self.g.github_ci(False, runner=fake(""))[0])
        self.assertFalse(self.g.github_ci(True, runner=fake("success"))[0])

    def test_g8_ignores_runs_in_progress(self):
        """N4: on a tag push the gate runs inside a 'validate' run that is still in progress; only
        completed runs may decide, so the query must filter on status=completed."""
        calls = []
        def fake(cmd):
            calls.append(cmd)
            return (0, self.SHA) if cmd[0] == "git" else (0, "success")
        self.assertTrue(self.g.github_ci(False, runner=fake)[0])
        self.assertIn('.status=="completed"', " ".join(calls[-1]))

    def test_g8_repository_is_pinned(self):
        """F3-R1: GH_REPO, GH_HOST or the clone's remote cannot point G8 at a fork."""
        calls = []
        def fake(cmd):
            calls.append(cmd)
            return (0, self.SHA) if cmd[0] == "git" else (0, "success")
        self.g.github_ci(False, runner=fake)
        cmd = calls[-1]
        self.assertIn("repos/othoth77/islam/commits/" + self.SHA + "/", " ".join(cmd))
        self.assertNotIn("{owner}", " ".join(cmd))
        self.assertEqual(cmd[cmd.index("--hostname") + 1], "github.com")
        seen = {}
        def capture(cmd, **kw):
            seen.update(kw.get("env") or {})
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch.dict(os.environ, {"GH_REPO": "someone/fork", "GH_HOST": "evil.example"}), \
                mock.patch.object(self.g.subprocess, "run", capture):
            self.g.gh_run(["gh", "api", "x"])
        self.assertNotIn("GH_REPO", seen)
        self.assertNotIn("GH_HOST", seen)

    def test_g6_ignores_hidden_headings(self):
        self.assertFalse(self.g.changelog_has("```\n## [1.0.0]\n```\n", "1.0.0"))
        self.assertFalse(self.g.changelog_has("<!--\n## [1.0.0]\n-->\n", "1.0.0"))
        self.assertTrue(self.g.changelog_has("```\nx\n```\n\n## [1.0.0] — d\n", "1.0.0"))
        self.assertFalse(self.g.changelog_has("  ```\n## [1.0.0]\n  ```\n", "1.0.0"))
        self.assertFalse(self.g.changelog_has("<pre>\n## [1.0.0]\n</pre>\n", "1.0.0"))
