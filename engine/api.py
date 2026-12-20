# SPDX-License-Identifier: MIT
"""Read-only local HTTP API over the derived index (standard library only).

    python3 -m engine.api                      # http://127.0.0.1:8723/  (loopback only)
    python3 -m engine.api --port 0             # any free port
    python3 -m engine.api --host 0.0.0.0       # REFUSED: not a loopback address
    python3 -m engine.api --host 0.0.0.0 --allow-remote   # only after an independent security review

Routes (GET only; every other method gets 405):
    /                       static page (engine/web/index.html)
    /health                 engine and index status
    /search?q=&mode=&limit=&offset=
    /ayah/{surah}:{ayah}
    /surah/{n}
    /assistant?q=&limit=    cite-only assistant (engine/assistant.py)

Layers: ``App.handle(method, target, headers)`` is a pure function returning (status, headers, body) and
knows nothing about the HTTP server; ``_Handler`` adapts it to http.server. A FastAPI (or any ASGI/WSGI)
adapter can call ``App.handle`` the same way once its dependencies have been reviewed (see engine/API.md).

Every JSON response is UTF-8 (ensure_ascii=False) and carries the derived-data notice and the Tanzil
attribution. Every response that contains ayah text is checked by assistant.validate_citations before it
is sent; a response that fails is replaced by a 500 error and its content is not sent.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import ipaddress
import json
import re
import socket
import sys
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import __version__  # noqa: E402
from . import assistant  # noqa: E402
from .search import DERIVED_NOTICE, MODES, SearchError, get_ayah, open_index, search  # noqa: E402

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8723
MAX_TARGET = 2048            # request target (path + query), characters
MAX_QUERY = 200              # q parameter, characters
MAX_LIMIT = 100
MAX_OFFSET = 10000
WEB_PAGE = Path(__file__).resolve().parent / "web" / "index.html"
LOOPBACK_NAMES = ("localhost", "127.0.0.1", "[::1]")
_BIDI = set("‪‫‬‭‮⁦⁧⁨⁩‎‏")
_INT = re.compile(r"\d{1,5}")
ALLOWED_PARAMS = {"/search": {"q", "mode", "limit", "offset"}, "/assistant": {"q", "limit"},
                  "/health": set(), "/": set()}

BASE_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("Cache-Control", "no-store"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)
JSON_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class BindRefused(Exception):
    pass


def is_loopback(host: str) -> bool:
    """True for 'localhost' and loopback IP literals. Names are not resolved (no network lookups)."""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def check_bind(host: str, allow_remote: bool = False) -> None:
    """Refuse a non-loopback bind unless allow_remote is set explicitly."""
    if not is_loopback(host) and not allow_remote:
        raise BindRefused(f"refusing to bind {host!r}: not a loopback address. Public or LAN exposure requires an "
                          f"independent security review first (engine/API.md); pass --allow-remote only after it.")


def _clean_text(value: str, name: str, max_len: int = MAX_QUERY) -> str:
    if len(value) > max_len:
        raise ApiError(400, "too_long", f"{name} longer than {max_len} characters")
    for ch in value:
        if unicodedata.category(ch) in ("Cc", "Cs", "Co", "Cn") or ch in _BIDI:
            raise ApiError(400, "bad_character", f"{name} contains a control or unassigned character")
    value = value.strip()
    if not value:
        raise ApiError(400, "empty", f"{name} is empty")
    return value


def _int(params: dict, name: str, default: int, lo: int, hi: int) -> int:
    raw = params.get(name)
    if raw is None:
        return default
    if not _INT.fullmatch(raw) or not lo <= int(raw) <= hi:
        raise ApiError(400, "bad_parameter", f"{name} must be an integer from {lo} to {hi}")
    return int(raw)


def _page_and_csp(page: bytes) -> tuple[bytes, str]:
    """Strict CSP for the static page: no external origin; inline script/style allowed by sha256 only."""
    text = page.decode("utf-8")

    def hashes(tag: str) -> str:
        found = re.findall(rf"<{tag}>(.*?)</{tag}>", text, re.S)
        return " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()}'"
                        for s in found) or "'none'"

    csp = (f"default-src 'none'; script-src {hashes('script')}; style-src {hashes('style')}; "
           "connect-src 'self'; img-src 'none'; font-src 'none'; base-uri 'none'; form-action 'none'; "
           "frame-ancestors 'none'")
    return page, csp


class App:
    """Framework-independent request handling. No state is written; the index is opened read-only."""

    def __init__(self, index: Path | None = None, allowed_hosts: tuple[str, ...] | None = None):
        self.index = index
        # Connection policy (measured, see API.md): the full verification (every ayah vs its sha256, the
        # pinned ayah-text digest and content_sha256 from engine/index-lock.json) runs ONCE here, and the
        # verified ayah texts are kept in memory for the citation validator. Each request then opens its
        # own read-only connection with verify="none" (metadata check only, a few ms): sqlite3 connections
        # are not shared across the server's per-request threads.
        con = open_index(index, verify="full")
        try:
            self.verified = assistant.VerifiedText(con)
            self.tanzil_notice = dict(con.execute("SELECT key, value FROM meta")).get("tanzil_notice")
        finally:
            con.close()
        self.allowed_hosts = allowed_hosts  # None: no Host check; otherwise lower-case host names
        self.page, self.page_csp = _page_and_csp(WEB_PAGE.read_bytes())

    # -- response helpers -------------------------------------------------------------------------
    @staticmethod
    def _json(status: int, payload: dict) -> tuple[int, list[tuple[str, str]], bytes]:
        payload.setdefault("notice", DERIVED_NOTICE)
        payload.setdefault("attribution", assistant.TANZIL_ATTRIBUTION)
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return status, [("Content-Type", "application/json; charset=utf-8"), ("Content-Security-Policy", JSON_CSP),
                        *BASE_HEADERS], body

    def error(self, status: int, code: str, message: str) -> tuple[int, list[tuple[str, str]], bytes]:
        status_out, headers, body = self._json(status, {"error": {"status": status, "code": code,
                                                                  "message": message}})
        if status == 405:
            headers.append(("Allow", "GET"))
        return status_out, headers, body

    # -- entry point --------------------------------------------------------------------------------
    def handle(self, method: str, target: str, headers: dict | None = None):
        """Return (status, [(header, value)], body bytes). Never raises."""
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        try:
            if method != "GET":
                raise ApiError(405, "method_not_allowed", "this API is read-only: GET only")
            if self.allowed_hosts is not None:
                host = headers.get("host", "").lower()
                name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
                if name not in self.allowed_hosts:
                    raise ApiError(421, "bad_host", "Host header not allowed for this server")
            if headers.get("content-length", "0") not in ("", "0"):
                raise ApiError(400, "body_not_allowed", "GET requests must not carry a body")
            if len(target) > MAX_TARGET:
                raise ApiError(414, "target_too_long", f"request target longer than {MAX_TARGET} characters")
            return self._route(target)
        except ApiError as e:
            return self.error(e.status, e.code, e.message)
        except Exception:  # noqa: BLE001 - never leak internals or tracebacks
            return self.error(500, "internal_error", "internal error")

    def _route(self, target: str):
        parts = urlsplit(target)
        try:
            path = unquote(parts.path, errors="strict")
        except UnicodeDecodeError:
            raise ApiError(400, "bad_encoding", "path is not valid UTF-8") from None
        if "\x00" in path or any(unicodedata.category(c) == "Cc" for c in path):
            raise ApiError(400, "bad_character", "path contains a control character")
        allowed = ALLOWED_PARAMS.get(path, set())
        try:
            pairs = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=bool(parts.query),
                              encoding="utf-8", errors="strict", max_num_fields=8)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "bad_query", "query string is malformed or not valid UTF-8") from None
        params: dict[str, str] = {}
        for k, v in pairs:
            if k not in allowed:
                raise ApiError(400, "unknown_parameter", f"unknown parameter {k[:40]!r}")
            if k in params:
                raise ApiError(400, "duplicate_parameter", f"parameter {k!r} given twice")
            params[k] = v
        if path in ("/", "/index.html"):
            return 200, [("Content-Type", "text/html; charset=utf-8"), ("Content-Security-Policy", self.page_csp),
                         *BASE_HEADERS], self.page
        if path == "/health":
            return self._emit(self._health())
        if path == "/search":
            return self._emit(self._search(params))
        if path == "/assistant":
            return self._emit(self._assistant(params), answer=True)
        m = re.fullmatch(r"/ayah/(\d{1,3}):(\d{1,3})", path)
        if m:
            return self._emit(self._ayah(int(m.group(1)), int(m.group(2))))
        m = re.fullmatch(r"/surah/(\d{1,3})", path)
        if m:
            return self._emit(self._surah(int(m.group(1))))
        if path.startswith(("/ayah/", "/surah/")):
            raise ApiError(400, "bad_reference", "use /ayah/{surah}:{ayah} or /surah/{n} with decimal numbers")
        raise ApiError(404, "not_found", "no such route")

    def _emit(self, payload: dict, answer: bool = False):
        """Validate every citation against the start-up-verified text; refuse to send anything that fails."""
        v = self.verified
        problems = assistant.validate_answer(v, payload) if answer else assistant.validate_citations(v, payload)
        if problems:
            return self.error(500, "citation_validation_failed",
                              "response withheld: an ayah text or hash did not match the canonical index")
        return self._json(200, payload)

    # -- routes ---------------------------------------------------------------------------------------
    def _with_index(self, fn):
        con = open_index(self.index, verify="none")  # failure: internal error (500), never shown to the client
        try:
            return fn(con)
        except SearchError as e:
            raise ApiError(400, "bad_query", str(e)) from None
        finally:
            con.close()

    def _health(self) -> dict:
        def run(con):
            meta = dict(con.execute("SELECT key, value FROM meta"))
            ayat = con.execute("SELECT count(*) FROM ayah").fetchone()[0]
            surahs = con.execute("SELECT count(*) FROM surah").fetchone()[0]
            return {"status": "ok", "engine_version": __version__, "read_only": True,
                    "index": {"surahs": surahs, "ayat": ayat, "source_sha256": meta.get("source_sha256"),
                              "schema_version": meta.get("schema_version"),
                              "normalization_version": meta.get("normalization_version"),
                              "verified_at_startup": "full"},
                    "tanzil_notice": self.tanzil_notice}
        return self._with_index(run)

    def _search(self, params: dict) -> dict:
        q = _clean_text(params.get("q", ""), "q")
        mode = params.get("mode", "word")
        if mode not in MODES:
            raise ApiError(400, "bad_parameter", f"mode must be one of {', '.join(MODES)}")
        limit = _int(params, "limit", 20, 1, MAX_LIMIT)
        offset = _int(params, "offset", 0, 0, MAX_OFFSET)

        def run(con):
            res = search(con, q, mode, limit, offset)
            names = dict(con.execute("SELECT number, name_ar FROM surah"))
            for r in res["results"]:
                r["surah_name_ar"] = names[r["surah"]]
            res["limit"] = limit
            return res
        return self._with_index(run)

    def _ayah(self, s: int, a: int) -> dict:
        def run(con):
            r = get_ayah(con, s, a)
            if r is None:
                raise ApiError(404, "not_found", f"no ayah {s}:{a} in the canonical text")
            r["surah_name_ar"] = con.execute("SELECT name_ar FROM surah WHERE number = ?", (s,)).fetchone()[0]
            del r["matches"]
            return {"ayah": r}
        return self._with_index(run)

    def _surah(self, n: int) -> dict:
        def run(con):
            row = con.execute("SELECT number, name_ar, name_translit, name_en, revelation, revelation_order, "
                              "ayah_count, bismillah_original FROM surah WHERE number = ?", (n,)).fetchone()
            if row is None:
                raise ApiError(404, "not_found", f"no surah {n}; surahs are numbered 1 to 114")
            keys = ("number", "name_ar", "name_translit", "name_en", "revelation", "revelation_order",
                    "ayah_count", "bismillah_original")
            surah = dict(zip(keys, row))
            ayat = [{"ref": f"{n}:{a}", "surah": n, "ayah": a, "text_original": t, "text_sha256": h}
                    for a, t, h in con.execute("SELECT ayah, text_original, text_sha256 FROM ayah WHERE surah = ? "
                                               "ORDER BY ayah", (n,))]
            return {"surah": surah, "ayat": ayat}
        return self._with_index(run)

    def _assistant(self, params: dict) -> dict:
        q = _clean_text(params.get("q", ""), "q", assistant.MAX_QUESTION)
        limit = _int(params, "limit", assistant.DEFAULT_LIMIT, 1, assistant.MAX_LIMIT)
        return self._with_index(lambda con: assistant.answer(con, q, limit))


# --- http.server adapter -------------------------------------------------------------------------------
class _Handler(BaseHTTPRequestHandler):
    server_version = "quran-engine-api"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = 15  # seconds per connection read (slow clients are dropped)
    app: App
    quiet = False

    def _respond(self, status: int, headers: list[tuple[str, str]], body: bytes) -> None:
        self.send_response(status)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def _dispatch(self) -> None:
        self._respond(*self.app.handle(self.command, self.path, dict(self.headers.items())))

    def __getattr__(self, name: str):
        if name.startswith("do_"):  # every method other than GET reaches App.handle and gets 405
            return self._dispatch
        raise AttributeError(name)

    do_GET = _dispatch

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Malformed requests (bad request line, oversized headers): JSON error, no HTML, no details."""
        self.close_connection = True
        if self.request_version == "HTTP/0.9":  # unparsable request line: still send a status line and headers
            self.request_version = "HTTP/1.0"
        status, headers, body = self.app.error(code, "bad_request", "malformed request")
        try:
            self._respond(status, headers, body)
        except OSError:
            pass

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - signature from the base class
        if not self.quiet:
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _Server6(_Server):
    address_family = socket.AF_INET6


def make_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, index: Path | None = None,
                allow_remote: bool = False, quiet: bool = False,
                extra_hosts: tuple[str, ...] = ()) -> ThreadingHTTPServer:
    """Create (bind) the server. Refuses non-loopback hosts unless allow_remote is True."""
    check_bind(host, allow_remote)
    allowed = None
    if is_loopback(host):
        allowed = tuple(h.lower() for h in (*LOOPBACK_NAMES, *extra_hosts))
    elif extra_hosts:
        allowed = tuple(h.lower() for h in extra_hosts)
    app = App(index, allowed)
    handler = type("Handler", (_Handler,), {"app": app, "quiet": quiet})
    bare = host.strip("[]")
    cls = _Server6 if ":" in bare else _Server
    return cls((bare, port), handler)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only local API over the Quran index (GET only).")
    ap.add_argument("--host", default=DEFAULT_HOST, help="bind address (default 127.0.0.1; loopback only)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--allow-remote", action="store_true",
                    help="allow a non-loopback bind; only after an independent security review")
    ap.add_argument("--allowed-host", action="append", default=[],
                    help="extra Host header name to accept (repeatable)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    try:
        srv = make_server(args.host, args.port, args.index, args.allow_remote, args.quiet, tuple(args.allowed_host))
    except (BindRefused, SearchError, OSError) as e:
        print("ERROR:", e, file=sys.stderr)
        return 2
    if args.allow_remote and not is_loopback(args.host):
        print("WARNING: non-loopback bind; this API has not had an independent security review.", file=sys.stderr)
    host, port = srv.server_address[:2]
    print(f"serving read-only on http://{'[' + host + ']' if ':' in host else host}:{port}/ (Ctrl-C to stop)",
          file=sys.stderr)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
