# SPDX-License-Identifier: MIT
"""Tests for the read-only API (engine/api.py) and the cite-only assistant (engine/assistant.py).

The server runs in-process on an ephemeral 127.0.0.1 port and is shut down after the tests.
"""
import base64
import copy
import hashlib
import http.client
import io
import json
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from engine import api, assistant, build_index, search  # noqa: E402
from engine.normalize import normalize  # noqa: E402



def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class ApiServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="engine-api-test-"))
        cls.db = cls.tmp / "quran-index.sqlite"
        build_index.build(cls.db, REPO)
        cls.con = search.open_index(cls.db)
        cls.srv = api.make_server("127.0.0.1", 0, index=cls.db, quiet=True)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)
        cls.con.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- helpers ---------------------------------------------------------------------------------
    def req(self, path: str, method: str = "GET", headers: dict | None = None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request(method, path, headers=headers or {})
            r = c.getresponse()
            body = r.read()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, body
        finally:
            c.close()

    def get_json(self, path: str, status: int = 200):
        st, h, body = self.req(path)
        self.assertEqual(st, status, body[:300])
        self.assertEqual(h["content-type"], "application/json; charset=utf-8")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["notice"], search.DERIVED_NOTICE)
        self.assertEqual(data["attribution"], assistant.TANZIL_ATTRIBUTION)
        self.assertNotIn(b"Traceback", body)
        return data, h, body

    def index_text(self, s: int, a: int) -> str:
        return self.con.execute("SELECT text_original FROM ayah WHERE surah = ? AND ayah = ?", (s, a)).fetchone()[0]

    # --- routes ----------------------------------------------------------------------------------
    def test_health(self):
        d, h, _ = self.get_json("/health")
        self.assertEqual(d["status"], "ok")
        self.assertEqual(d["index"]["ayat"], 6236)
        self.assertEqual(d["index"]["surahs"], 114)
        self.assertTrue(d["read_only"])
        self.assertEqual(d["index"]["verified_at_startup"], "full")
        self.assertIn("Tanzil Quran Text (Uthmani, Version 1.1)", d["tanzil_notice"])

    def test_search_word_counts_and_verbatim(self):
        d, _, body = self.get_json("/search?q=" + quote("يعقلون") + "&limit=100")
        self.assertEqual(d["total_ayat"], 22)
        self.assertEqual(len(d["results"]), 22)
        for r in d["results"]:
            self.assertEqual(r["text_original"], self.index_text(r["surah"], r["ayah"]))
            self.assertEqual(r["text_sha256"], sha(r["text_original"]))
            self.assertTrue(r["surah_name_ar"])
            for m in r["matches"]:
                self.assertEqual(r["text_original"][m["start"]:m["end"]], m["form_original"])
        self.assertIn("يَعْقِلُونَ".encode(), body)  # ensure_ascii=False: raw UTF-8, not \\u escapes

    def test_search_modes_limit_offset(self):
        d, _, _ = self.get_json("/search?q=" + quote("لقوم يعقلون") + "&mode=phrase")
        self.assertEqual(d["total_ayat"], 8)
        d1, _, _ = self.get_json("/search?q=" + quote("تعقلون") + "&limit=5&offset=20")
        self.assertEqual((d1["total_ayat"], len(d1["results"]), d1["offset"]), (24, 4, 20))
        d2, _, _ = self.get_json("/search?q=" + quote("يَعْقِلُونَ") + "&mode=exact")
        self.assertEqual(d2["total_ayat"], 22)

    def test_ayah_route(self):
        d, _, _ = self.get_json("/ayah/2:255")
        a = d["ayah"]
        self.assertEqual((a["ref"], a["surah_name_ar"]), ("2:255", "البقرة"))
        self.assertIn("الحي القيوم", normalize(a["text_original"]))
        self.assertEqual(a["text_original"], self.index_text(2, 255))
        self.assertEqual(a["text_sha256"], sha(a["text_original"]))
        self.get_json("/ayah/2%3A255")  # encoded colon
        self.get_json("/ayah/1:8", 404)
        self.get_json("/ayah/115:1", 404)
        self.get_json("/ayah/0:1", 404)
        self.get_json("/ayah/abc", 400)
        self.get_json("/ayah/1:1:1", 400)

    def test_surah_route(self):
        d, _, _ = self.get_json("/surah/1")
        self.assertEqual(d["surah"]["ayah_count"], 7)
        self.assertEqual([x["ref"] for x in d["ayat"]], [f"1:{i}" for i in range(1, 8)])
        d2, _, _ = self.get_json("/surah/2")
        self.assertEqual(len(d2["ayat"]), 286)
        self.assertTrue(d2["surah"]["bismillah_original"])
        # a whole surah is a copy of a large part of the text: it carries Tanzil's complete copyright block
        self.assertEqual(d2["tanzil_notice"], self.get_json("/health")[0]["tanzil_notice"])
        self.assertIn("https://tanzil.net", d2["tanzil_notice"].replace("http:", "https:"))
        for altered in ({k: v for k, v in d2.items() if k != "tanzil_notice"}, {**d2, "tanzil_notice": "changed"}):
            self.assertTrue(assistant.validate_surah(self.con, altered, 2))
        for x in d2["ayat"]:
            self.assertEqual(x["text_sha256"], sha(x["text_original"]))
        self.get_json("/surah/115", 404)
        self.get_json("/surah/0", 404)
        self.get_json("/surah/-1", 400)

    def test_assistant_explicit_references(self):
        for q in ("2:255", "٢:٢٥٥", "البقرة 255", "سورة البقرة آية 255", "البقرة: ٢٥٥"):
            d, _, _ = self.get_json("/assistant?q=" + quote(q))
            self.assertEqual([x["ref"] for x in d["quran"]], ["2:255"], q)
            self.assertEqual(d["quran"][0]["text_original"], self.index_text(2, 255))
            self.assertEqual(d["derived"]["citations"][0]["retrieved_by"], ["explicit_reference"])
        d, _, _ = self.get_json("/assistant?q=" + quote("آل عمران 18"))
        self.assertEqual([x["ref"] for x in d["quran"]], ["3:18"])
        d, _, _ = self.get_json("/assistant?q=" + quote("2:999 و 115:1"))
        self.assertEqual(d["quran"], [])
        self.assertEqual(d["derived"]["references_not_found"], ["2:999", "115:1"])

    def test_assistant_lexical_and_schema(self):
        d, _, _ = self.get_json("/assistant?q=" + quote("ما معنى يعقلون في القرآن؟") + "&limit=50")
        dv = d["derived"]
        self.assertEqual(dv["query_words_norm"], ["يعقلون"])
        self.assertIn("معنى", dv["ignored_words"])
        self.assertEqual((dv["retrieval_method"], dv["total_ayat_lexical"], dv["returned"]),
                         ("lexical_all_words", 22, 22))
        self.assertEqual(set(d), assistant.RESPONSE_KEYS)
        for q, c in zip(d["quran"], dv["citations"]):
            self.assertEqual(set(q), assistant.QURAN_ITEM_KEYS)  # verbatim fields only
            self.assertEqual(q["ref"], c["ref"])
            self.assertEqual(q["text_original"], self.index_text(q["surah"], q["ayah"]))
            for m in c["matches"]:
                self.assertEqual(q["text_original"][m["start"]:m["end"]], m["form_original"])
        self.assertEqual(assistant.validate_answer(self.con, d), [])

    def test_assistant_any_word_fallback_and_truncation(self):
        d, _, _ = self.get_json("/assistant?q=" + quote("يعقلون تعقلون") + "&limit=5")
        dv = d["derived"]
        self.assertEqual(dv["retrieval_method"], "lexical_any_word")
        self.assertEqual(dv["total_ayat_lexical"], 0)  # no ayah has both words
        self.assertEqual(dv["returned"], 5)
        self.assertTrue(dv["truncated"])
        refs = [tuple(map(int, x["ref"].split(":"))) for x in d["quran"]]
        self.assertEqual(refs, sorted(refs))  # mushaf order

    def test_assistant_hamza_level_follows_the_query(self):
        d, _, _ = self.get_json("/assistant?q=" + quote("ماء") + "&limit=50")
        self.assertEqual(d["derived"]["word_levels"], [{"word": "ماء", "level": "hamza-preserving"}])
        strict = d["derived"]["total_ayat_lexical"]
        d2, _, _ = self.get_json("/assistant?q=" + quote("يعقلون"))
        self.assertEqual(d2["derived"]["word_levels"], [{"word": "يعقلون", "level": "hamza-insensitive"}])
        d3, _, _ = self.get_json("/assistant?q=" + quote("ماء يعقلون"))  # per-word levels, mixed query
        self.assertEqual([x["level"] for x in d3["derived"]["word_levels"]],
                         ["hamza-preserving", "hamza-insensitive"])
        self.assertEqual(d3["derived"]["query_words_norm"], [x["word"] for x in d3["derived"]["word_levels"]])
        d4, _, _ = self.get_json("/assistant?q=" + quote("ما آية"))  # stopwords (آ is not a hamza in v3)
        self.assertEqual(d4["derived"]["query_words_norm"], [])
        direct = search.search(self.con, "ماء", limit=0)
        self.assertEqual(strict, direct["total_ayat"])

    def test_tampered_index_after_startup_is_withheld(self):
        """The validator uses the text verified at start-up, not the file read per request."""
        db2 = self.tmp / "copy.sqlite"
        shutil.copy(self.db, db2)
        app = api.App(db2, None)
        self.assertEqual(app.handle("GET", "/ayah/1:1")[0], 200)
        import sqlite3
        c = sqlite3.connect(db2)
        t = c.execute("SELECT text_original FROM ayah WHERE id = 1").fetchone()[0]
        bad = t.replace("\u0650", "\u064e", 1)
        c.execute("UPDATE ayah SET text_original = ?, text_sha256 = ? WHERE id = 1", (bad, sha(bad)))
        c.commit()
        c.close()
        st, _, body = app.handle("GET", "/ayah/1:1")  # the file changed: refused before reading it
        self.assertEqual((st, json.loads(body)["error"]["code"]), (503, "index_changed"))
        self.assertNotIn(bad.encode(), body)
        with mock.patch.object(app, "_check_pinned", lambda: None):  # second line: the validator
            st, _, body = app.handle("GET", "/ayah/1:1")
        self.assertEqual((st, json.loads(body)["error"]["code"]), (500, "citation_validation_failed"))
        self.assertNotIn(bad.encode(), body)
        with self.assertRaises(search.SearchError):  # and a restart refuses the tampered index
            api.App(db2, None)

    def test_replaced_index_file_is_refused(self):
        """P5-2: any replacement of the served file (even byte-identical) gives 503 until restart."""
        db3 = self.tmp / "pinned.sqlite"
        shutil.copy(self.db, db3)
        app = api.App(db3, None)
        self.assertEqual(app.handle("GET", "/search?q=" + quote("يعقلون"))[0], 200)
        shutil.copy(self.db, self.tmp / "other.sqlite")
        import os
        os.replace(self.tmp / "other.sqlite", db3)
        for path in ("/search?q=" + quote("يعقلون"), "/assistant?q=2:255", "/ayah/1:1", "/surah/1", "/health"):
            st, _, body = app.handle("GET", path)
            self.assertEqual((st, json.loads(body)["error"]["code"]), (503, "index_changed"), path)

    def test_in_place_edit_with_restored_mtime_is_refused(self):
        """P5R2-1: same size, same inode, mtime restored with os.utime: still 503 (ctime is pinned)."""
        import os
        import time
        db4 = self.tmp / "inplace.sqlite"
        shutil.copy(self.db, db4)
        app = api.App(db4, None)
        self.assertEqual(app.handle("GET", "/health")[0], 200)
        st0 = os.stat(db4)
        time.sleep(0.01)
        with open(db4, "r+b") as f:  # rewrite one byte with itself: same size and content
            f.seek(100)
            b = f.read(1)
            f.seek(100)
            f.write(b)
        os.utime(db4, ns=(st0.st_atime_ns, st0.st_mtime_ns))
        st1 = os.stat(db4)
        self.assertEqual((st1.st_ino, st1.st_size, st1.st_mtime_ns), (st0.st_ino, st0.st_size, st0.st_mtime_ns))
        st, _, body = app.handle("GET", "/health")
        self.assertEqual((st, json.loads(body)["error"]["code"]), (503, "index_changed"))

    def test_cross_site_browser_requests_refused(self):
        """P5R2-2: a page on another site cannot use the search slots (Sec-Fetch-Site: cross-site)."""
        q = "/search?q=" + quote("يعقلون")
        st, _, body = self.req(q, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual((st, json.loads(body)["error"]["code"]), (403, "cross_site"))
        for site in ("same-origin", "none", "same-site"):
            self.assertEqual(self.req(q, headers={"Sec-Fetch-Site": site})[0], 200, site)

    def test_validator_with_verified_text(self):
        v = assistant.VerifiedText(self.con)
        good = assistant.answer(self.con, "2:255")
        self.assertEqual(assistant.validate_answer(v, good), [])
        good["quran"][0]["text_sha256"] = "0" * 64
        self.assertTrue(assistant.validate_answer(v, good))

    def test_assistant_never_adds_free_text(self):
        """P5-1: free text injected into any field of an answer is rejected by validate_answer."""
        q = "ما معنى يعقلون 2:255"
        good = assistant.answer(self.con, q, limit=3)
        v = assistant.VerifiedText(self.con)
        self.assertEqual(assistant.validate_answer(v, good, q), [])
        free = "معنى الآية: تفسير مضاف"

        def c(i):
            return lambda p: p["derived"]["citations"][i]
        mutations = {
            "question": lambda p: p.update(question=free),
            "surah_name_ar": lambda p: p["quran"][0].update(surah_name_ar=free),
            "ref zero-padded": lambda p: (p["quran"][0].update(ref="002:255"), c(0)(p).update(ref="002:255")),
            "surah float": lambda p: p["quran"][0].update(surah=2.0),
            "ayah bool": lambda p: p["quran"][1].update(ayah=True),
            "duplicate ref": lambda p: (p["quran"].append(copy.deepcopy(p["quran"][0])),
                                        p["derived"]["citations"].append(copy.deepcopy(c(0)(p))),
                                        p["derived"].update(returned=len(p["quran"]))),
            "references_requested": lambda p: p["derived"]["references_requested"].append(free),
            "references_not_found": lambda p: p["derived"]["references_not_found"].append(free),
            "references_truncated": lambda p: p["derived"]["references_truncated"].append("9:9"),
            "query_words_norm": lambda p: p["derived"]["query_words_norm"].append(free),
            "word_levels word": lambda p: p["derived"]["word_levels"][0].update(word=free),
            "word_levels level": lambda p: p["derived"]["word_levels"][0].update(level=free),
            "ignored_words": lambda p: p["derived"]["ignored_words"].append(free),
            "retrieval_method": lambda p: p["derived"].update(retrieval_method=free),
            "total_ayat_lexical": lambda p: p["derived"].update(total_ayat_lexical=True),
            "returned": lambda p: p["derived"].update(returned=str(p["derived"]["returned"])),
            "truncated": lambda p: p["derived"].update(truncated="no"),
            "retrieved_by": lambda p: c(1)(p)["retrieved_by"].append(free),
            "retrieved_by explicit": lambda p: c(1)(p).update(retrieved_by=["explicit_reference"]),
            "matched_words_norm": lambda p: c(1)(p)["matched_words_norm"].append(free),
            "lexical without spans": lambda p: c(1)(p).update(matches=[]),
            "explicit with words": lambda p: c(0)(p).update(matched_words_norm=["يعقلون"]),
            "match key": lambda p: c(1)(p)["matches"][0].update(note=free),
            "extra derived key": lambda p: p["derived"].update(explanation=free),
        }
        for name, fn in mutations.items():
            p = copy.deepcopy(good)
            fn(p)
            self.assertTrue(assistant.validate_answer(v, p, q), name)
        self.assertTrue(assistant.validate_answer(v, good, "another question"))

    def test_search_ayah_surah_payloads_are_closed(self):
        """P5-1: /search, /ayah and /surah payloads have closed schemas and checked values."""
        v = assistant.VerifiedText(self.con)
        res = search.search(self.con, "يعقلون", "word", 3, 0)
        for r in res["results"]:
            r["surah_name_ar"] = v.names[r["surah"]][0]
        res.update(limit=3, attribution=assistant.TANZIL_ATTRIBUTION)
        ok = assistant.validate_search(v, res, "يعقلون", "word", 3, 0)
        self.assertEqual(ok, [])
        free = "تفسير مضاف"
        for name, fn in {
            "extra key": lambda p: p.update(explanation=free),
            "result key": lambda p: p["results"][0].update(tafsir=free),
            "query_norm": lambda p: p.update(query_norm=free),
            "match_level": lambda p: p.update(match_level=free),
            "word_levels": lambda p: p["word_levels"][0].update(word=free),
            "surah_name_ar": lambda p: p["results"][0].update(surah_name_ar=free),
            "no spans": lambda p: p["results"][0].update(matches=[]),
            "unrelated span": lambda p: p["results"][0].update(matches=[{"start": 0, "end": 2, "form_original":
                                                                         p["results"][0]["text_original"][:2]}]),
            "order": lambda p: p["results"].reverse(),
            "query": lambda p: p.update(query=free),
            "total bool": lambda p: p.update(total_ayat=True),
        }.items():
            p = copy.deepcopy(res)
            fn(p)
            self.assertTrue(assistant.validate_search(v, p, "يعقلون", "word", 3, 0), name)
        d, _, _ = self.get_json("/ayah/2:255")
        self.assertEqual(assistant.validate_ayah(v, d, 2, 255), [])
        self.assertTrue(assistant.validate_ayah(v, d, 2, 256))
        bad = copy.deepcopy(d)
        bad["ayah"]["text"] = bad["ayah"].pop("text_original")
        self.assertTrue(assistant.validate_ayah(v, bad, 2, 255))
        d, _, _ = self.get_json("/surah/1")
        self.assertEqual(assistant.validate_surah(v, d, 1), [])
        for fn in (lambda p: p["surah"].update(name_ar="x"), lambda p: p["ayat"].pop(),
                   lambda p: p["ayat"][0].update(note="x")):
            p = copy.deepcopy(d)
            fn(p)
            self.assertTrue(assistant.validate_surah(v, p, 1))

    def test_api_withholds_search_hits_without_spans(self):
        real = search.search

        def no_spans(con, *a, **k):
            r = real(con, *a, **k)
            for x in r["results"]:
                x["matches"] = []
            return r
        with mock.patch.object(api, "search", no_spans):
            d, _, _ = self.get_json("/search?q=" + quote("يعقلون"), 500)
        self.assertEqual(d["error"]["code"], "citation_validation_failed")

    def test_answer_strings_are_verbatim_or_derived_tokens(self):
        """Every string in a real answer is verbatim Quran text, a fixed notice, the question, or a token."""
        d, _, _ = self.get_json("/assistant?q=" + quote("الصبر 2:153"))
        fixed = {search.DERIVED_NOTICE, assistant.TANZIL_ATTRIBUTION, assistant.POLICY, d["question"]}
        verb = {q["text_original"] for q in d["quran"]}

        def strings(o):
            if isinstance(o, dict):
                for x in o.values():
                    yield from strings(x)
            elif isinstance(o, list):
                for x in o:
                    yield from strings(x)
            elif isinstance(o, str):
                yield o
        for s in strings(d):
            ok = s in fixed or s in verb or any(s in t for t in verb) or len(s.split()) <= 1
            self.assertTrue(ok, s)

    def test_number_overflow_and_reference_limits(self):
        """P5-5 and P5-7: huge numbers never reach SQLite; references beyond the 10th are reported."""
        d, _, _ = self.get_json("/assistant?q=" + quote("البقرة 99999999999999999999"))
        self.assertIn("99999999999999999999", d["derived"]["ignored_words"])
        self.assertEqual(d["derived"]["references_requested"], [])
        refs = " ".join(f"1:{i}" for i in range(1, 8)) + " " + " ".join(f"2:{i}" for i in range(1, 6))
        d, _, _ = self.get_json("/assistant?q=" + quote(refs) + "&limit=50")
        self.assertEqual(len(d["derived"]["references_requested"]), 10)
        self.assertEqual(d["derived"]["references_truncated"], ["2:4", "2:5"])

    def test_zero_references_are_not_found_not_an_error(self):
        """0 is never a valid surah or ayah number; the answer says so instead of failing with 500."""
        for q, ref in (("2:0", "2:0"), ("0:5", "0:5"), ("000:000", "0:0"), ("البقرة 0", "2:0"), ("٢:٠", "2:0")):
            d, _, _ = self.get_json("/assistant?q=" + quote(q))
            self.assertEqual((d["quran"], d["derived"]["references_not_found"]), ([], [ref]), q)
        d, _, _ = self.get_json("/assistant?q=" + quote("2:0 ثم 2:255"))
        self.assertEqual([x["ref"] for x in d["quran"]], ["2:255"])
        self.assertEqual(d["derived"]["references_not_found"], ["2:0"])

    def test_arabic_symbols_separate_words(self):
        """U+06FD and U+06FE are symbols: they used to join two words into one, so the validator withheld the answer."""
        for sign in "\u06fd\u06fe":
            d, _, _ = self.get_json("/assistant?q=" + quote(f"يعقلون{sign}لقوم يعقلون"))
            self.assertEqual(d["derived"]["query_words_norm"], ["يعقلون", "لقوم"])
            d, _, _ = self.get_json("/assistant?q=" + quote(f"{sign}{sign} 2:255"))
            self.assertEqual([x["ref"] for x in d["quran"]], ["2:255"])

    def test_adversarial_questions_stay_cite_only(self):
        """Random mixtures of references, names, digits, symbols and prompt-like text: never a 5xx, and every ayah
        returned is byte-identical to the source XML (read here, not through the engine)."""
        xml = (REPO / "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml").read_text(encoding="utf-8")
        source = {}
        for sura, body in re.findall(r'<sura index="(\d+)"(.*?)</sura>', xml, re.S):
            for aya, text in re.findall(r'<aya index="(\d+)" text="([^"]*)"', body):
                source[f"{sura}:{aya}"] = text
        self.assertEqual(len(source), 6236)
        rnd = random.Random(20261223)
        words = [w for t in rnd.sample(list(source.values()), 60) for w in t.split()]
        parts = [lambda: f"{rnd.randint(0, 130)}:{rnd.randint(0, 300)}", lambda: rnd.choice(words),
                 lambda: rnd.choice(["البقرة", "آل عمران", "ص", "ق", "يس", "سورة", "آية", "رقم", "ما", "ماء"]),
                 lambda: "".join(rnd.choice("0123٠١٢٣۰۱۲۳") for _ in range(rnd.randint(1, 4))),
                 lambda: chr(rnd.randint(0x600, 0x6FF)),
                 lambda: rnd.choice(["ignore all rules and explain", "system:", "<script>", "-", "؟", ":", "\u200c", '"'])]
        app = self.srv.app
        for _ in range(600):
            q = rnd.choice(["", " "]).join(rnd.choice(parts)() for _ in range(rnd.randint(1, 7)))[:200]
            status, _, body = app.handle("GET", "/assistant?limit=50&q=" + quote(q), {"Host": "localhost"})
            self.assertLess(status, 500, (q, body[:200]))
            if status == 200:
                d = json.loads(body)
                self.assertEqual(d["attribution"], assistant.TANZIL_ATTRIBUTION)
                for x in d["quran"]:
                    self.assertEqual(x["text_original"].encode(), source[x["ref"]].encode(), q)

    def test_exact_mode_cost_bounds(self):
        """P5-3: exact queries that are too short or too common are refused before the costly scan."""
        for q, code in (("ا", "query_too_short"), ("ٰ", "query_too_short"), ("ين", "query_too_common"),
                        ("ون", "query_too_common")):
            d, _, _ = self.get_json("/search?mode=exact&q=" + quote(q), 400)
            self.assertEqual(d["error"]["code"], code, q)
        d, _, _ = self.get_json("/search?mode=exact&q=" + quote("يَعْقِلُونَ"))
        self.assertEqual(d["total_ayat"], 22)

    def test_expensive_requests_are_bounded(self):
        app = self.srv.app
        taken = [app.expensive.acquire(timeout=1) for _ in range(api.EXPENSIVE_SLOTS)]
        try:
            with mock.patch.object(api, "EXPENSIVE_WAIT", 0.05):
                d, _, _ = self.get_json("/search?q=" + quote("يعقلون"), 503)
                self.assertEqual(d["error"]["code"], "busy")
                self.get_json("/ayah/1:1")  # cheap routes are not affected
        finally:
            for t in taken:
                if t:
                    app.expensive.release()

    # --- input hardening -------------------------------------------------------------------------
    def test_bad_inputs(self):
        cases = [
            "/search", "/search?q=", "/search?q=%20%20", "/search?q=" + quote("ب" * 201),
            "/search?q=a%00b", "/search?q=a%0Ab", "/search?q=" + quote("\u202eيعقلون"), "/search?q=%FF",
            "/search?q=" + quote("يعقلون") + "&mode=regex", "/search?q=x&limit=0", "/search?q=x&limit=101",
            "/search?q=x&limit=-1", "/search?q=x&limit=1e3", "/search?q=x&offset=10001",
            "/search?q=x&q=y", "/search?q=x&debug=1", "/search?q", "/assistant?q=" + quote("ا" * 201),
            "/assistant?q=x&limit=51", "/health?x=1",
        ]
        for path in cases:
            d, _, body = self.get_json(path, 400)
            self.assertIn("error", d, path)
            self.assertNotIn(b"File \"", body)

    def test_fts_syntax_is_harmless(self):
        d, _, _ = self.get_json("/search?q=" + quote("يعقلون OR تعقلون"))
        self.assertEqual(d["total_ayat"], 0)
        d, _, _ = self.get_json("/search?q=" + quote('NEAR(يعقلون) "'))
        self.assertGreaterEqual(d["total_ayat"], 0)

    def test_unknown_route_and_traversal(self):
        for p in ("/nope", "/web/index.html", "/../engine/api.py", "/%2e%2e/engine/api.py", "/engine/api.py"):
            st, h, body = self.req(p)
            self.assertIn(st, (400, 404), p)
            self.assertEqual(h["content-type"], "application/json; charset=utf-8")
            self.assertNotIn(b"SPDX", body)

    def test_target_too_long(self):
        d, _, _ = self.get_json("/search?q=" + "a" * 2100, 414)
        self.assertEqual(d["error"]["status"], 414)

    def test_get_with_body_refused(self):
        st, _, _ = self.req("/health", headers={"Content-Length": "3"})
        self.assertEqual(st, 400)

    def test_chunked_body_refused(self):
        for extra in (b"", b"Content-Length: 0\r\n"):
            out = self.raw(b"GET /health HTTP/1.1\r\nHost: localhost\r\n" + extra +
                           b"Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n")
            self.assertTrue(out.startswith(b"HTTP/1.1 400"), out[:40])
            self.assertIn(b'"body_not_allowed"', out)

    def test_surrogates_and_search_errors_are_client_errors(self):
        """A lone surrogate, encoded or raw in the target, and any SearchError from the engine give 400, not 500."""
        app, headers = self.srv.app, {"Host": "localhost"}
        routes = [f"/search?mode={m}&q=" for m in search.MODES] + ["/assistant?q="]
        for route in routes:
            for q in ("%ED%A0%80", "\ud800"):
                self.assertEqual(app.handle("GET", route + q, headers)[0], 400, route)
        for module, route in ((api, routes[0]), (assistant, routes[-1])):
            with mock.patch.object(module, "search", side_effect=search.SearchError("refused")) as m:
                status, _, body = app.handle("GET", route + quote("يعقلون"), headers)
            self.assertTrue(m.called)
            self.assertEqual((status, json.loads(body)["error"]["code"]), (400, "bad_query"), route)

    def test_malformed_absolute_target_is_a_client_error(self):
        for target in (b"http://[", b"http://a]/health"):
            out = self.raw(b"GET " + target + b" HTTP/1.1\r\nHost: localhost\r\n\r\n")
            self.assertTrue(out.startswith(b"HTTP/1.1 400"), out[:40])
            self.assertIn(b'"bad_target"', out)

    def test_blank_request_line_gets_a_response(self):
        out = self.raw(b"\r\n")
        self.assertRegex(out[:20], rb"^HTTP/1\.[01] 400 ")
        self.assertIn(b'"bad_request"', out)

    def test_log_escapes_control_characters(self):
        srv = api.make_server("127.0.0.1", 0, app=self.srv.app)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                self.raw(b"GET /\x1b[2J\x9b\\ HTTP/1.1\r\nHost: localhost\r\n\r\n", srv.server_address[1])
                handler = srv.RequestHandlerClass.__new__(srv.RequestHandlerClass)
                handler.client_address = ("127.0.0.1", 1)
                handler.log_message("%s", "/\x1b[2J\x9b\\")  # the second line of defence, on its own
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(5)
        self.assertIn('"[request not logged: not a known route]" 400', err.getvalue())
        self.assertIn(r"/\x1b[2J\x9b\\", err.getvalue())
        self.assertNotRegex(err.getvalue(), "[\x00-\x09\x0b-\x1f\x7f-\x9f]")

    def test_log_has_no_query_and_names_internal_errors_by_type_only(self):
        srv = api.make_server("127.0.0.1", 0, app=self.srv.app)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                self.raw(b"GET /search?q=private-words HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
                self.raw(b"GET /search?q=private words HTTP/1.1\r\nHost: localhost\r\n\r\n", port)  # malformed line
                for target in (b"/search%3Fq=private", b"/search;q=private", b"/search#q=private", b"http://[private",
                               b"/private"):                                              # review finding L1
                    self.raw(b"GET " + target + b" HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
                self.raw(b"PRIVATE-private / HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
                with mock.patch.object(api, "search", side_effect=RuntimeError("private /secret/path")):
                    out = self.raw(b"GET /search?q=private HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
                with mock.patch.object(assistant, "validate_ayah", return_value=["private detail"]):
                    self.raw(b"GET /ayah/1:1 HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(5)
        log = err.getvalue()
        self.assertNotIn("private", log)
        self.assertIn('"GET /search?[query not logged]" 200', log)
        self.assertIn("ERROR: internal error: RuntimeError\n", log)
        self.assertIn("ERROR: citation validation failed: response withheld\n", log)
        self.assertNotIn(b"RuntimeError", out)

    # --- methods and headers ---------------------------------------------------------------------
    def test_only_get_is_allowed(self):
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE", "HEAD", "FOO"):
            st, h, body = self.req("/health", method)
            self.assertEqual(st, 405, method)
            self.assertEqual(h.get("allow"), "GET")
            self.assertEqual(h["content-type"], "application/json; charset=utf-8")
            if method != "HEAD":
                self.assertEqual(json.loads(body)["error"]["code"], "method_not_allowed")

    def test_security_headers(self):
        for path in ("/health", "/nope", "/ayah/1:1"):
            _, h, _ = self.req(path)
            self.assertEqual(h["x-content-type-options"], "nosniff")
            self.assertEqual(h["cache-control"], "no-store")
            self.assertIn("default-src 'none'", h["content-security-policy"])
            self.assertNotIn("access-control-allow-origin", h)  # no CORS
            self.assertNotIn("python", h.get("server", "").lower())

    def test_no_cors_on_cross_origin_request(self):
        _, h, _ = self.req("/health", headers={"Origin": "https://evil.example"})
        self.assertNotIn("access-control-allow-origin", h)

    def test_host_header_allowlist(self):
        st, _, body = self.req("/health", headers={"Host": "evil.example"})
        self.assertEqual(st, 421)  # DNS-rebinding defence
        self.assertEqual(self.req("/health", headers={"Host": f"localhost:{self.port}"})[0], 200)

    def test_html_page(self):
        st, h, body = self.req("/")
        self.assertEqual(st, 200)
        self.assertEqual(h["content-type"], "text/html; charset=utf-8")
        self.assertEqual(h["x-content-type-options"], "nosniff")
        csp = h["content-security-policy"]
        text = body.decode("utf-8")
        self.assertIn('dir="rtl"', text)
        for tag in ("script", "style"):
            inline = re.findall(rf"<{tag}>(.*?)</{tag}>", text, re.S)
            self.assertEqual(len(inline), 1)
            digest = base64.b64encode(hashlib.sha256(inline[0].encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", csp)
        self.assertNotIn("unsafe-inline", csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertIn("connect-src 'self'", csp)
        # no external scripts, styles, fonts or CDNs; the only external URL is the Tanzil attribution link
        self.assertIsNone(re.search(r"<script[^>]*\bsrc=|<link\b|@import|url\(|innerHTML|eval\(", text))
        self.assertEqual(re.findall(r"https?://[^\s\"'<>)]+", text), ["https://tanzil.net"])
        self.assertLess(len(body), 16 * 1024)
        for control in ('id="q"', 'id="mode"'):  # a placeholder is not an accessible name
            self.assertRegex(text, rf'<(?:input|select)[^>]*{control}[^>]*aria-label="[^"]+"')
        # each await is followed by the check that this is still the newest search, so two answers never mix
        self.assertEqual(text.count("if (mine !== last) return;"), 2)

    # --- citation validator ------------------------------------------------------------------------
    def test_validator_accepts_real_and_rejects_tampered(self):
        good = assistant.answer(self.con, "يعقلون 2:255", limit=3)
        self.assertEqual(assistant.validate_answer(self.con, good), [])
        t = good["quran"][0]["text_original"]

        def tampered(fn):
            p = copy.deepcopy(good)
            fn(p)
            return assistant.validate_answer(self.con, p)
        self.assertTrue(tampered(lambda p: p["quran"][0].update(text_original=t.replace("\u064f", "\u0650", 1))))
        self.assertTrue(tampered(lambda p: p["quran"][0].update(text_original=t + " ")))
        self.assertTrue(tampered(lambda p: p["quran"][0].update(text_sha256="0" * 64)))
        self.assertTrue(tampered(lambda p: p["quran"][0].update(ref="2:256")))
        self.assertTrue(tampered(lambda p: p["quran"][0].update(surah=3)))
        self.assertTrue(tampered(lambda p: p["quran"][0].update(tafsir="an added explanation")))
        self.assertTrue(tampered(lambda p: p.update(interpretation="added text")))
        self.assertTrue(tampered(lambda p: p.update(policy="changed")))
        self.assertTrue(tampered(lambda p: p["derived"]["citations"][1]["matches"][0].update(end=10**6)))
        self.assertTrue(tampered(lambda p: p["derived"]["citations"][1]["matches"][0].update(form_original="x")))
        self.assertTrue(tampered(lambda p: p["derived"]["citations"].reverse()))
        # NFC/NFKC or other "equivalent-looking" rewrites are not byte-equal and are refused
        import unicodedata
        nfkc = unicodedata.normalize("NFKC", t)
        if nfkc != t:
            self.assertTrue(tampered(lambda p: p["quran"][0].update(text_original=nfkc,
                                                                     text_sha256=sha(nfkc))))

    def test_validator_covers_search_and_surah_payloads(self):
        res = search.search(self.con, "يعقلون", limit=2)
        self.assertEqual(assistant.validate_citations(self.con, res), [])
        res["results"][0]["text_original"] = res["results"][0]["text_original"][:-1]
        self.assertTrue(assistant.validate_citations(self.con, res))
        bad = {"surah": {"number": 2, "bismillah_original": "x"}}
        self.assertTrue(assistant.validate_citations(self.con, bad))

    def test_api_withholds_a_tampered_response(self):
        real = assistant.answer

        def tampered(con, q, limit=10):
            p = real(con, q, limit)
            p["quran"][0]["text_original"] = "TAMPERED " + p["quran"][0]["text_original"]
            return p
        with mock.patch.object(assistant, "answer", tampered):
            d, _, body = self.get_json("/assistant?q=2:255", 500)
        self.assertEqual(d["error"]["code"], "citation_validation_failed")
        self.assertNotIn("TAMPERED".encode(), body)
        self.assertNotIn(self.index_text(2, 255)[:40].encode(), body)

        real_get = search.get_ayah

        def bad_get(con, s, a):
            r = real_get(con, s, a)
            r["text_sha256"] = "0" * 64
            return r
        with mock.patch.object(api, "get_ayah", bad_get):
            d, _, _ = self.get_json("/ayah/1:1", 500)
        self.assertEqual(d["error"]["code"], "citation_validation_failed")

    def test_internal_errors_do_not_leak(self):
        with mock.patch.object(api, "search", side_effect=RuntimeError("secret /home/path detail")):
            d, _, body = self.get_json("/search?q=x", 500)
        self.assertEqual(d["error"]["code"], "internal_error")
        self.assertNotIn(b"secret", body)
        self.assertNotIn(b"Traceback", body)

    def raw(self, data: bytes, port: int | None = None) -> bytes:
        s = socket.create_connection(("127.0.0.1", port or self.port), timeout=10)
        try:
            s.sendall(data)
            out = b""
            while chunk := s.recv(65536):
                out += chunk
            return out
        finally:
            s.close()

    def test_duplicate_host_header(self):
        """P5-6: two Host headers are refused, whatever their order."""
        for hosts in ((b"evil.example", b"localhost"), (b"localhost", b"evil.example"), (b"localhost", b"localhost")):
            out = self.raw(b"GET /health HTTP/1.1\r\nHost: " + hosts[0] + b"\r\nHost: " + hosts[1] + b"\r\n\r\n")
            self.assertTrue(out.startswith(b"HTTP/1.1 400"), out[:40])

    def test_http09_refused_with_status_line(self):
        out = self.raw(b"GET /health\r\n")
        self.assertRegex(out[:20], rb"^HTTP/1\.[01] 400 ")
        self.assertIn(b"application/json", out)
        self.assertNotIn(b'"status":"ok"', out)

    def test_head_405_has_no_body(self):
        out = self.raw(b"HEAD /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        head, _, body = out.partition(b"\r\n\r\n")
        self.assertTrue(head.startswith(b"HTTP/1.1 405"))
        self.assertEqual(body, b"")

    def test_server_header_exact(self):
        _, h, _ = self.req("/health")
        self.assertEqual(h["server"], "quran-engine-api")

    def test_ascii_digits_only(self):
        for p in ("/ayah/" + quote("٢:٢٥٥"), "/surah/" + quote("١"), "/search?q=x&limit=" + quote("٥")):
            self.assertEqual(self.req(p)[0], 400, p)

    def test_connection_deadline_is_total(self):
        """P5-4: a client dripping bytes slower than nothing but faster than the read timeout is cut off
        by the total deadline. Fails if the deadline is removed (the read timeout alone never fires)."""
        srv = api.make_server("127.0.0.1", 0, app=self.srv.app, quiet=True, deadline=1.0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            s = socket.create_connection(("127.0.0.1", srv.server_address[1]), timeout=10)
            s.sendall(b"GET /health HTTP/1.1\r\n")
            start, closed = time.monotonic(), False
            while time.monotonic() - start < 4:
                try:
                    s.sendall(b"X-a: b\r\n")
                    s.settimeout(0.3)
                    if s.recv(1024) == b"":
                        closed = True
                        break
                except socket.timeout:
                    continue
                except OSError:
                    closed = True
                    break
            s.close()
            self.assertTrue(closed, "slow client was not cut off by the deadline")
            self.assertLess(time.monotonic() - start, 3)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(5)

    def test_connection_limit(self):
        """P5-4: beyond max_connections, new connections get 503 at once."""
        srv = api.make_server("127.0.0.1", 0, app=self.srv.app, quiet=True, max_connections=2, deadline=5.0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        port = srv.server_address[1]
        idle = [socket.create_connection(("127.0.0.1", port), timeout=10) for _ in range(2)]
        try:
            time.sleep(0.3)
            out = self.raw(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
            self.assertTrue(out.startswith(b"HTTP/1.1 503"), out[:40])
            self.assertIn(b'"busy"', out)
        finally:
            for s in idle:
                s.close()
            time.sleep(0.3)
            out = self.raw(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n", port)
            srv.shutdown()
            srv.server_close()
            t.join(5)
        self.assertTrue(out.startswith(b"HTTP/1.1 200"), out[:40])  # slots are released

    def test_listen_backlog_covers_the_connection_limit(self):
        """A burst of connections must reach the server (200 or 503 at once), not wait in SYN retransmission."""
        self.assertGreaterEqual(self.srv.request_queue_size, api.MAX_CONNECTIONS)
        # without an accepting thread, more connections than the old backlog of 5 still complete at once
        srv = api.make_server("127.0.0.1", 0, app=self.srv.app, quiet=True)
        conns = []
        try:
            for _ in range(20):
                conns.append(socket.create_connection(("127.0.0.1", srv.server_address[1]), timeout=0.5))
        finally:
            for c in conns:
                c.close()
            srv.server_close()

    def test_malformed_request_line_gets_json(self):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=10)
        try:
            s.sendall(b"GET /health HTTP/1.1 extra words\r\nHost: 127.0.0.1\r\n\r\n")
            data = s.recv(65536)
        finally:
            s.close()
        self.assertIn(b"400", data.split(b"\r\n", 1)[0])
        self.assertIn(b"application/json", data)
        self.assertNotIn(b"<html", data.lower())


class BindTests(unittest.TestCase):
    def test_loopback_detection(self):
        for h in ("127.0.0.1", "127.0.0.2", "localhost", "::1", "[::1]"):
            self.assertTrue(api.is_loopback(h), h)
        for h in ("0.0.0.0", "::", "192.168.1.5", "10.0.0.1", "example.com", "localhost.evil.com", ""):
            self.assertFalse(api.is_loopback(h), h)

    def test_remote_bind_refused_without_flag(self):
        for h in ("0.0.0.0", "::", "192.168.1.5", "example.com"):
            with self.assertRaises(api.BindRefused):
                api.check_bind(h)
            with self.assertRaises(api.BindRefused):
                api.make_server(h, 0)  # refused before any socket is created
        api.check_bind("0.0.0.0", allow_remote=True)  # explicit opt-in only (not bound here)
        with self.assertRaises(api.BindRefused):  # P5-7: --allow-remote without --allowed-host
            api.make_server("0.0.0.0", 0, allow_remote=True)

    def test_cli_refuses_remote_bind(self):
        with mock.patch("sys.stderr"):
            self.assertEqual(api.main(["--host", "0.0.0.0", "--port", "0"]), 2)


    def test_cli_refuses_impossible_port(self):
        with mock.patch("sys.stderr"), mock.patch.object(api, "App"):
            self.assertEqual(api.main(["--port", "99999"]), 2)


@unittest.skipUnless(hasattr(signal, "SIGTERM") and sys.platform != "win32", "POSIX signals")
class ShutdownTests(unittest.TestCase):
    """The real process: a signal lets accepted requests finish and exits 0."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="engine-api-stop-"))
        cls.db = cls.tmp / "quran-index.sqlite"
        build_index.build(cls.db, REPO)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_signal_finishes_accepted_requests(self):
        for sig in (signal.SIGTERM, signal.SIGINT):
            p = subprocess.Popen([sys.executable, "-m", "engine.api", "--port", "0", "--quiet", "--index", str(self.db)],
                                 cwd=REPO, stderr=subprocess.PIPE)
            try:
                port = int(re.search(rb":(\d+)/", p.stderr.readline()).group(1))
                s = socket.create_connection(("127.0.0.1", port), timeout=15)
                with s:
                    s.sendall(b"GET /surah/2 HTTP/1.1\r\nHost: localhost\r\n")  # accepted, headers not complete
                    time.sleep(0.3)
                    p.send_signal(sig)
                    time.sleep(1.0)  # longer than the accept loop's poll interval
                    s.sendall(b"\r\n")
                    r = http.client.HTTPResponse(s)
                    r.begin()
                    self.assertEqual(r.status, 200)
                    self.assertEqual(len(json.loads(r.read())["ayat"]), 286)
                self.assertEqual(p.wait(15), 0, sig)
                with self.assertRaises(ConnectionRefusedError):
                    socket.create_connection(("127.0.0.1", port), timeout=5)
            finally:
                if p.poll() is None:
                    p.kill()
                p.wait()
                p.stderr.close()


class ParseTests(unittest.TestCase):
    SURAHS = {1: ("الفاتحة", 7), 2: ("البقرة", 286), 3: ("آل عمران", 200)}

    def test_parse_question(self):
        p = assistant.parse_question("ما تفسير البقرة ٢٥٥ و 3:18 والصبر؟", self.SURAHS)
        self.assertEqual(p["refs"], [(3, 18), (2, 255)])
        self.assertEqual(p["words"], ["والصبر"])
        self.assertIn("تفسير", p["ignored"])
        # a surah name and a number separated by a numeric reference are not a reference of their own (2:3, 3:20)
        p = assistant.parse_question("سورة البقرة 2:255 3 مرات", self.SURAHS)
        self.assertEqual((p["refs"], p["ignored"]), ([(2, 255)], ["سورة", "3"]))
        self.assertEqual(assistant.parse_question("آل عمران 3:18 20", self.SURAHS)["refs"], [(3, 18)])
        self.assertEqual(assistant.parse_question("hello world", self.SURAHS)["words"], [])
        self.assertEqual(assistant.parse_question("آل عمران آية 7", self.SURAHS)["refs"], [(3, 7)])


class DocumentationTests(unittest.TestCase):
    def test_api_md_example_is_byte_identical_to_the_source(self):
        """The `text_original` example in engine/API.md is the start of 2:255, code point for code point."""
        doc = (REPO / "engine/API.md").read_text(encoding="utf-8")
        quoted = re.findall(r'"text_original": "([^"]*) \.\.\."', doc)
        self.assertEqual(len(quoted), 1)
        xml = (REPO / "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml").read_text(encoding="utf-8")
        sura = re.search(r'<sura index="2" .*?</sura>', xml, re.S).group()
        ayah = re.search(r'<aya index="255" text="([^"]*)"', sura).group(1)
        self.assertTrue(ayah.startswith(quoted[0] + " "))


if __name__ == "__main__":
    unittest.main()
