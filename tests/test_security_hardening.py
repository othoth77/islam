"""Downloads, paths and deletions of the maintenance scripts. No network: every opener here is a fake."""
import contextlib
import http.client
import io
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import backup  # noqa: E402
import import_openiti  # noqa: E402
import verify_upstream as vu  # noqa: E402
from engine import stats  # noqa: E402

URL = "https://example.org/f"


def response(body=b"data", length=None, head="HTTP/1.1 200 OK"):
    """A real http.client response, read from memory, so that its handling of short bodies is the real one."""
    raw = f"{head}\r\nContent-Length: {len(body) if length is None else length}\r\n\r\n".encode() + body

    class Sock:
        def makefile(self, *a, **k):
            return io.BytesIO(raw)
    r = http.client.HTTPResponse(Sock())
    r.begin()
    return r


def http_error(code):
    return urllib.error.HTTPError(URL, code, "reason", {}, io.BytesIO())


class FakeOpener:
    """Gives the next outcome per URL: an exception is raised, anything else is the response."""
    def __init__(self, *outcomes, by_url=None):
        self.outcomes, self.by_url, self.calls = list(outcomes), by_url or {}, []

    def open(self, req, timeout=None):
        assert timeout, "every request needs a timeout"
        self.calls.append(req.full_url)
        out = self.by_url[req.full_url].pop(0) if self.by_url else self.outcomes.pop(0)
        if isinstance(out, BaseException):
            raise out
        return out


class DownloadTests(unittest.TestCase):
    def fetch(self, *outcomes, url=URL, clock=None):
        self.opener, self.pauses, self.out = FakeOpener(*outcomes), [], io.StringIO()
        d = vu.Downloader(self.opener, self.pauses.append, **({"clock": clock} if clock else {}))
        with contextlib.redirect_stdout(self.out):
            return d.fetch("w1", url)

    def test_transient_errors_are_retried_and_printed(self):
        for exc in (TimeoutError("The read operation timed out"), ConnectionResetError(104, "reset"),
                    urllib.error.URLError(ConnectionRefusedError(111, "refused")),
                    http.client.RemoteDisconnected("closed"), urllib.error.URLError(TimeoutError("timed out")),
                    urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "try again")),
                    urllib.error.URLError(OSError(101, "Network is unreachable")),
                    ssl.SSLEOFError(8, "EOF"), http.client.IncompleteRead(b"x"), http_error(502), http_error(503),
                    http_error(504), response(b"da", length=4)):
            with self.subTest(exc=repr(exc)):
                self.assertEqual(self.fetch(exc, response()), b"data")
                self.assertEqual(self.pauses, [2.0])
                self.assertEqual(self.out.getvalue().count("RETRY w1: attempt 1 of 3 failed ("), 1)

    def test_retries_are_bounded_and_the_last_error_is_raised(self):
        with self.assertRaisesRegex(TimeoutError, "third"):
            self.fetch(TimeoutError("first"), TimeoutError("second"), TimeoutError("third"), response())
        self.assertEqual((len(self.opener.calls), self.pauses), (3, [2.0, 8.0]))
        self.assertEqual(self.out.getvalue().count("RETRY"), 2)

    def test_retries_are_bounded_over_the_whole_run(self):
        opener = FakeOpener(*[TimeoutError("down") for _ in range(100)])
        d = vu.Downloader(opener, lambda s: None)
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(27):
                with self.assertRaises(TimeoutError):
                    d.fetch("w", URL)
        self.assertEqual(len(opener.calls), 27 + vu.RETRIES_PER_RUN)

    def test_other_errors_fail_at_once(self):
        for exc in (*(http_error(c) for c in (400, 403, 404, 408, 410, 429, 500)),
                    urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed")),
                    urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "unknown name")),
                    urllib.error.URLError("unknown url type"), http.client.BadStatusLine("x"), ValueError("x")):
            with self.subTest(exc=repr(exc)):
                with self.assertRaises(type(exc)):
                    self.fetch(exc, response())
                self.assertEqual((len(self.opener.calls), self.pauses, self.out.getvalue()), (1, [], ""))

    def test_size_overrun_fails_at_once(self):
        with unittest.mock.patch.object(vu, "MAX_BYTES", 3):
            unannounced = response()
            del unannounced.headers["Content-Length"]
            for r in (response(), unannounced):
                with self.assertRaises(vu.Refused):
                    self.fetch(r, response(b"ok"))
                self.assertEqual(len(self.opener.calls), 1)

    def test_a_trickle_ends_at_the_attempt_limit(self):
        ticks = iter([0.0, vu.ATTEMPT_SECONDS + 1, 1000.0, 1001.0])
        self.assertEqual(self.fetch(response(), response(), clock=lambda: next(ticks)), b"data")
        self.assertIn("not complete after 300 s", self.out.getvalue())

    def test_an_attempt_that_never_answers_is_given_up(self):
        """Also covers headers sent byte by byte, which no check inside _once would see."""
        release = threading.Event()
        self.addCleanup(release.set)

        class Stalled(FakeOpener):
            def open(self, req, timeout=None):
                if not self.calls:
                    self.calls.append(req.full_url)
                    release.wait(30)
                    raise ConnectionError("released")
                return super().open(req, timeout)
        out = io.StringIO()
        others = set(threading.enumerate())
        with unittest.mock.patch.object(vu, "ATTEMPT_SECONDS", 0.2), contextlib.redirect_stdout(out):
            self.assertEqual(vu.Downloader(Stalled(response()), lambda s: None).fetch("w1", URL), b"data")
        self.assertIn("no complete answer after 0.2 s", out.getvalue())
        abandoned = [t for t in threading.enumerate() if t not in others]
        self.assertEqual([t.daemon for t in abandoned], [True], "a stalled server must not keep the script from exiting")

    def test_the_body_of_a_redirect_is_not_read(self):
        read = []

        class Body(io.BytesIO):
            def read(self, *a):
                read.append(a)
                return super().read(*a)
        redirect = vu.HttpsRedirects()
        redirect.parent = unittest.mock.Mock()
        for code in (301, 302, 303, 307):
            req = urllib.request.Request(URL)
            req.timeout = 1
            getattr(redirect, f"http_error_{code}")(req, Body(b"x" * 100), code, "m", {"location": URL + "2"})
        self.assertEqual(redirect.parent.open.call_count, 4)
        self.assertEqual(redirect.parent.open.call_args.args[0].full_url, URL + "2")
        self.assertEqual(read, [])

    def test_only_https(self):
        for url in ("http://example.org/f", "file:///etc/hostname", "ftp://example.org/f", "data:,x", "https:///f", "f"):
            with self.subTest(url=url), self.assertRaises(vu.Refused):
                self.fetch(response(), url=url)
            self.assertEqual(self.opener.calls, [])
        redirect, req, fp = vu.HttpsRedirects(), urllib.request.Request(URL), unittest.mock.Mock()
        with self.assertRaises(vu.Refused):
            redirect.redirect_request(req, fp, 302, "Found", {}, "http://example.org/f")
        self.assertEqual(redirect.redirect_request(req, fp, 302, "Found", {}, URL + "2").full_url, URL + "2")
        self.assertTrue(any(isinstance(h, vu.HttpsRedirects) for h in vu.Downloader().opener.handlers))

    def test_server_text_cannot_write_control_characters(self):
        self.assertEqual(vu.describe(OSError("a\x1b[2J\r\nb")), r"OSError: a\x1b[2J\r\nb")


class VerifyRunTests(unittest.TestCase):
    """main() with a fake opener on a small synthetic repository: one quarantined work and the Tanzil files."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "repo"
        (self.root / "sources").mkdir(parents=True)
        (self.root / "quran/metadata/source").mkdir(parents=True)
        (self.root / "quran/metadata/source/q.xml").write_bytes(b"<q/>")
        (self.root / "quran/metadata/source-lock.json").write_text(json.dumps(
            {"files": {"q.xml": vu.sha(b"<q/>")}, "download": {"q.xml": "https://example.org/q"}}))
        (self.root / "sources/rights-assessments.json").write_text('{"works": {}}')
        self.work("w1", "quarantined")

    def work(self, file, publication):
        (self.root / "sources/openiti-works.json").write_text(json.dumps(
            [{"id": "w1", "dest": "fiqh/w1", "openiti_file": file, "upstream_sha256": vu.sha(b"data")}]))
        (self.root / "sources/source-register.json").write_text(json.dumps(
            {"works": [{"id": "w1", "publication": publication, "provenance_detail": {"pinned_url": URL}}]}))

    def run_main(self, *outcomes, argv=()):
        self.opener = FakeOpener(by_url={URL: list(outcomes), "https://example.org/q": [response(b"<q/>")]})
        out = io.StringIO()
        with unittest.mock.patch.object(vu, "ROOT", self.root), contextlib.redirect_stdout(out):
            rc = vu.main(list(argv), vu.Downloader(self.opener, lambda s: None))
        return rc, out.getvalue()

    def test_one_timeout_no_longer_fails_the_run(self):
        rc, out = self.run_main(TimeoutError("timed out"), response())
        self.assertEqual(rc, 0, out)
        self.assertIn("RETRY w1:", out)
        self.assertTrue(out.splitlines()[-1].startswith("verify_upstream: "), "release_gate.py quotes the last line")

    def test_a_wrong_hash_is_never_retried(self):
        rc, out = self.run_main(response(b"datb"), response())
        self.assertEqual(rc, 1, out)
        self.assertIn("no longer matches recorded sha256", out)
        self.assertEqual(self.opener.calls.count(URL), 1)
        self.assertNotIn("RETRY", out)

    def test_final_failure_exits_non_zero(self):
        for outcomes in ([TimeoutError("t")] * 3, [http_error(404)]):
            rc, out = self.run_main(*outcomes)
            self.assertEqual(rc, 1, out)
            self.assertIn("ERROR: w1 (quarantined): download failed: ", out)

    def test_openiti_file_cannot_leave_the_scratch_folder(self):
        victim = self.tmp / "victim"
        for name in (str(victim), "../../victim", "..", ""):
            for publication in ("published", "quarantined"):
                with self.subTest(name=name, publication=publication):
                    self.work(name, publication)
                    rc, out = self.run_main(response())
                    self.assertEqual(rc, 1, out)
                    self.assertIn("not a plain file name", out)
                    self.assertFalse(victim.exists())
                    self.assertNotIn(URL, self.opener.calls)

    def test_unknown_option_is_refused(self):
        for option in ("--ofline", "--off"):       # abbreviations are not accepted either
            with self.subTest(option=option), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as e:
                self.run_main(argv=[option])
            self.assertEqual(e.exception.code, 2)


class ImporterDeletionTests(unittest.TestCase):
    SOURCE = "#META#Header#End#\n# text PageV01P001\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("sources", "src"):
            (self.root / name).mkdir()
        (self.root / "src/f").write_text(self.SOURCE)

    def run_import(self, dest):
        (self.root / "sources/openiti-works.json").write_text(json.dumps([{
            "id": "t1", "dest": dest, "title_en": "T", "title_ar": "T", "author_ar": "A",
            "author_death_ah": 1, "openiti_version": "f", "openiti_file": "f", "openiti_status": "pri",
            "edition": "e", "source_url": URL, "upstream_sha256": vu.sha(self.SOURCE.encode())}]))
        out = io.StringIO()
        with unittest.mock.patch.multiple(import_openiti, ROOT=self.root,
                                          WORKS=self.root / "sources/openiti-works.json"), \
                unittest.mock.patch.object(sys, "argv", ["x", str(self.root / "src")]), contextlib.redirect_stdout(out):
            return import_openiti.main(), out.getvalue()

    def test_section_folders_are_refused(self):
        for dest in ("fiqh/hanafi", "fiqh/hanafi/", "fiqh/./hanafi", "aqeedah/texts", "tafsir/saadi"):
            with self.subTest(dest=dest):
                readme = self.root / dest / "README.md"
                readme.parent.mkdir(parents=True, exist_ok=True)
                readme.write_text("section page")
                rc, out = self.run_import(dest)
                self.assertEqual((rc, "dest is a section" in out), (1, True), out)
                self.assertEqual(readme.read_text(), "section page")

    def test_only_its_own_earlier_output_is_replaced(self):
        dest = self.root / "fiqh/w"
        dest.mkdir(parents=True)
        for _ in range(2):          # into an empty folder, then over its own output
            rc, out = self.run_import("fiqh/w")
            self.assertEqual(rc, 0, out)
        own = (dest / "vol-01.md").read_bytes()

        def symlink(p):
            (self.root / "elsewhere.md").write_bytes(own)
            p.symlink_to(self.root / "elsewhere.md")
        for name, make in (("other-work", Path.mkdir), ("vol-02.md", Path.mkdir), ("vol-02.md", symlink),
                           ("notes.md", lambda p: p.write_bytes(own)),
                           ("vol-02.md", lambda p: p.write_bytes(own.replace(b"work_id: t1", b"work_id: t2"))),
                           ("README.md", lambda p: p.write_text("written by a person"))):
            with self.subTest(name=name):
                p = dest / name
                p.unlink(missing_ok=True)
                make(p)
                rc, out = self.run_import("fiqh/w")
                self.assertEqual(rc, 1, out)
                self.assertIn(f"did not write ('{name}')", out)
                self.assertTrue(os.path.lexists(p))
                self.assertEqual((dest / "vol-01.md").read_bytes(), own)
                p.rmdir() if p.is_dir() and not p.is_symlink() else p.unlink()


class BackupPathTests(unittest.TestCase):
    def test_relative_folder_private_backup_and_odd_ref_name(self):
        env = {**backup.CLEAN_ENV, **{f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER")
                                      for k, v in (("NAME", "t"), ("EMAIL", "t@example.invalid"))}}
        real = tempfile.mkdtemp
        with tempfile.TemporaryDirectory() as d:
            repo, dest = Path(d) / "repo", Path(d) / "dest"
            src = repo / backup.SOURCE
            src.parent.mkdir(parents=True)
            dest.mkdir()
            src.write_bytes(b"<synthetic/>\n")
            (repo / backup.SOURCE_LOCK).write_text(json.dumps({"files": {src.name: backup.file_sha256(src)}}))

            def git(*args):
                subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-q", "-m", "x")
            git("branch", b"caf\xe9")      # not UTF-8

            def old_mkdtemp(suffix=None, prefix=None, dir=None):   # before 3.12 a relative dir stays relative
                made = real(suffix, prefix, dir)
                return made if os.path.isabs(str(dir)) else os.path.relpath(made)
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with unittest.mock.patch.object(backup, "ROOT", repo), contextlib.redirect_stdout(io.StringIO()), \
                        unittest.mock.patch.object(backup.tempfile, "mkdtemp", old_mkdtemp):
                    bundle = backup.create(Path("dest"))
                    self.assertEqual(len(backup.verify(bundle)["refs"]), 2)
            finally:
                os.chdir(cwd)
            self.assertEqual(bundle.parent.stat().st_mode & 0o077, 0, "it holds quarantined texts: owner only")


class StatsOutputTests(unittest.TestCase):
    def run_stats(self, out, *args):
        text = io.StringIO()
        with unittest.mock.patch.object(stats, "open_index"), contextlib.redirect_stdout(text), \
                unittest.mock.patch.object(stats, "compute", return_value={"a": 1}):
            return stats.main(["--out", str(out), *args]), text.getvalue()

    def test_out_keeps_the_mode_of_an_existing_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.json"
            out.write_text("old")
            out.chmod(0o600)
            self.assertEqual(self.run_stats(out)[0], 0)
            self.assertEqual((out.stat().st_mode & 0o777, json.loads(out.read_text())), (0o600, {"a": 1}))

    def test_out_refuses_what_is_not_a_regular_file(self):
        with tempfile.TemporaryDirectory() as d:
            fifo = Path(d) / "fifo"
            os.mkfifo(fifo)
            for out in (fifo, Path(d), Path(os.devnull)):
                with self.subTest(out=out), unittest.mock.patch.object(stats, "_atomic_write") as write:
                    rc, text = self.run_stats(out)
                    self.assertEqual((rc, "not a regular file" in text), (1, True), text)
                    write.assert_not_called()
            (Path(d) / "file").write_text("x")
            rc, text = self.run_stats(Path(d) / "file/out.json")
            self.assertEqual((rc, "cannot write" in text), (1, True), text)

    def test_out_refuses_the_index(self):
        with unittest.mock.patch.object(stats, "_atomic_write") as write:
            default = stats.ROOT / stats.DEFAULT_INDEX
            for out, args in ((default, ()), (default, ("--index", "/other.sqlite")),
                              ("/other.sqlite", ("--index", "/other.sqlite"))):
                with self.subTest(out=out, args=args):
                    rc, text = self.run_stats(out, *args)
                    self.assertEqual((rc, "refusing to replace the index" in text), (1, True), text)
        write.assert_not_called()

    def test_out_replaces_a_hard_link_and_leaves_its_target_alone(self):
        with tempfile.TemporaryDirectory() as d:
            kept, out = Path(d) / "kept", Path(d) / "out.json"
            kept.write_text("keep")
            os.link(kept, out)
            self.assertEqual(self.run_stats(out)[0], 0)
            self.assertEqual((kept.read_text(), json.loads(out.read_text())), ("keep", {"a": 1}))
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["kept", "out.json"])


class ExampleUnitTests(unittest.TestCase):
    def test_the_example_service_keeps_its_limits(self):
        text = (ROOT / "engine/deploy/quran-engine.service.example").read_text(encoding="utf-8")
        for line in ("LimitCORE=0", "NoNewPrivileges=yes", "DynamicUser=yes", "ProtectSystem=strict",
                     "IPAddressDeny=any", "CapabilityBoundingSet="):
            self.assertRegex(text, rf"(?m)^{re.escape(line)}$")
        self.assertRegex(text, r"(?m)^ExecStart=.* --host 127\.0\.0\.1 .*--quiet ")
        self.assertNotIn("--allow-remote", text)


if __name__ == "__main__":
    unittest.main()
