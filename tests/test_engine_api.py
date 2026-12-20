# SPDX-License-Identifier: MIT
"""Tests for the read-only API (engine/api.py) and the cite-only assistant (engine/assistant.py).

The server runs in-process on an ephemeral 127.0.0.1 port and is shut down after the tests.
"""
import base64
import copy
import hashlib
import http.client
import json
import re
import shutil
import socket
import sys
import tempfile
import threading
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
        st, _, body = app.handle("GET", "/ayah/1:1")
        self.assertEqual(st, 500)
        self.assertEqual(json.loads(body)["error"]["code"], "citation_validation_failed")
        self.assertNotIn(bad.encode(), body)
        with self.assertRaises(search.SearchError):  # and a restart refuses the tampered index
            api.App(db2, None)

    def test_validator_with_verified_text(self):
        v = assistant.VerifiedText(self.con)
        good = assistant.answer(self.con, "2:255")
        self.assertEqual(assistant.validate_answer(v, good), [])
        good["quran"][0]["text_sha256"] = "0" * 64
        self.assertTrue(assistant.validate_answer(v, good))

    def test_assistant_never_adds_free_text(self):
        """Every string in an answer is verbatim Quran text, a fixed notice, the question, or a short token."""
        d, _, _ = self.get_json("/assistant?q=" + quote("الصبر 2:153"))
        fixed = {search.DERIVED_NOTICE, assistant.TANZIL_ATTRIBUTION, assistant.POLICY, d["question"]}
        verb = {q["text_original"] for q in d["quran"]}

        def strings(o):
            if isinstance(o, dict):
                for v in o.values():
                    yield from strings(v)
            elif isinstance(o, list):
                for v in o:
                    yield from strings(v)
            elif isinstance(o, str):
                yield o
        for s in strings(d):
            ok = s in fixed or s in verb or any(s in t for t in verb) or len(s.split()) <= 1
            self.assertTrue(ok, s)

    # --- input hardening -------------------------------------------------------------------------
    def test_bad_inputs(self):
        cases = [
            "/search", "/search?q=", "/search?q=%20%20", "/search?q=" + quote("ب" * 201),
            "/search?q=a%00b", "/search?q=a%0Ab", "/search?q=" + quote("‮يعقلون"), "/search?q=%FF",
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

    def test_cli_refuses_remote_bind(self):
        with mock.patch("sys.stderr"):
            self.assertEqual(api.main(["--host", "0.0.0.0", "--port", "0"]), 2)


class ParseTests(unittest.TestCase):
    SURAHS = {1: ("الفاتحة", 7), 2: ("البقرة", 286), 3: ("آل عمران", 200)}

    def test_parse_question(self):
        p = assistant.parse_question("ما تفسير البقرة ٢٥٥ و 3:18 والصبر؟", self.SURAHS)
        self.assertEqual(p["refs"], [(3, 18), (2, 255)])
        self.assertEqual(p["words"], ["والصبر"])
        self.assertIn("تفسير", p["ignored"])
        self.assertEqual(assistant.parse_question("hello world", self.SURAHS)["words"], [])
        self.assertEqual(assistant.parse_question("آل عمران آية 7", self.SURAHS)["refs"], [(3, 7)])


if __name__ == "__main__":
    unittest.main()
