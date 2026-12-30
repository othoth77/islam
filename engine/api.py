# SPDX-License-Identifier: MIT
"""Read-only local HTTP API over the derived index (standard library only).

    python3 -m engine.api                      # http://127.0.0.1:8723/  (loopback only)
    python3 -m engine.api --port 0             # any free port
    python3 -m engine.api --host 0.0.0.0       # REFUSED: not a loopback address
    python3 -m engine.api --host 0.0.0.0 --allow-remote --allowed-host NAME   # only after a security review

Routes (GET only; every other method gets 405):
    /                       static page (engine/web/index.html)
    /health                 engine and index status
    /search?q=&mode=&limit=&offset=
    /ayah/{surah}:{ayah}
    /surahs                 metadata of the 114 surahs, no Quran text
    /surah/{n}?from=&to=    a surah, or a range of its ayat
    /stats                  counts of ayat, words, marks and letters (engine/stats.py)
    /assistant?q=&limit=    cite-only assistant (engine/assistant.py)
    /openapi.json           OpenAPI 3.1 description, generated from ROUTES, SEARCH_MODES and ERRORS below

Layers: ``App.handle(method, target, headers)`` is a pure function returning (status, headers, body) and
knows nothing about the HTTP server; ``_Handler`` adapts it to http.server. A FastAPI (or any ASGI/WSGI)
adapter can call ``App.handle`` the same way once its dependencies have been reviewed (see engine/API.md).

Every JSON response is UTF-8 (ensure_ascii=False) and carries the derived-data notice and the Tanzil
attribution. Every response is checked by its route's validator (assistant.validate_answer, validate_search,
validate_ayah, validate_surah, validate_surahs, validate_stats, validate_health: closed schemas with checked values, verbatim text against the start-up copy)
before it is sent; a response that fails is replaced by a 500 error and its content is not sent. The index
file is pinned at start-up (503 if it changes); connections have a total deadline and a bounded count.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import ipaddress
import json
import re
import socket
import os
import sys
import signal
import threading
import time
import unicodedata
from collections.abc import Callable, Container, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qsl, unquote, urlsplit

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import DEFAULT_INDEX, ROOT, SURAH_COUNT, __version__  # noqa: E402
from . import assistant, family, openapi, rank, spelling, stats  # noqa: E402
from .normalize import exact_form, query_words  # noqa: E402
from .search import DERIVED_NOTICE, SearchError, _plan, get_ayah, open_index, search  # noqa: E402

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8723
MAX_TARGET = 2048            # request target (path + query), characters
MAX_QUERY = 200              # q parameter, characters
MAX_LIMIT = 100
MAX_OFFSET = 10000
WEB_PAGE = Path(__file__).resolve().parent / "web" / "index.html"
LOOPBACK_NAMES = ("localhost", "127.0.0.1", "[::1]")
_BIDI = set("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f")
MAX_AYAH = 286               # ayat of the longest surah (upper bound of from= and to=; tested)
_INT = re.compile(r"[0-9]{1,5}")
_AYAH_NUMBER = re.compile(r"[1-9][0-9]{0,2}")  # from= and to=: no zero padding
EXACT_MIN_LETTERS = 2        # exact mode: base letters required after removing marks
EXACT_MAX_CANDIDATES = 1000  # exact mode: refuse queries whose substring occurs in more ayat (cost bound)
EXPENSIVE_SLOTS = 2          # concurrent /search and /assistant requests; more wait up to EXPENSIVE_WAIT
EXPENSIVE_WAIT = 2.0         # seconds, then 503
STATS_WAIT = 5.0             # seconds a first /stats request waits for another one's computation, then 503
DEADLINE = 10.0              # seconds: total lifetime of one connection (headers, handling, response)
READ_TIMEOUT = 5.0           # seconds: one socket read
MAX_CONNECTIONS = 32         # concurrent connections (handler threads); more get 503 at once
BASE_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("Cache-Control", "no-store"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)
JSON_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


# The request line is client data: control characters (terminal escape sequences) never reach the log raw.
_LOG_ESCAPES = {c: f"\\x{c:02x}" for c in (*range(0x20), *range(0x7F, 0xA0))} | {ord("\\"): "\\\\"}


def _log_failure(what: str) -> None:
    """Server-side failures are always logged (also with --quiet): the kind only, never a message, path or query."""
    try:
        sys.stderr.write(f"ERROR: {what}\n")
    except (OSError, ValueError, AttributeError):  # no usable stderr must not break the response
        pass


# Every error this server can send: code -> (statuses, meaning). ApiError refuses a code that is not here, and
# /openapi.json and the table in engine/API.md are generated from it or tested against it.
ERRORS: dict[str, tuple[tuple[int, ...], str]] = {
    "bad_request": ((400, 414, 431, 505), "malformed HTTP: request line, headers or version"),
    "bad_target": ((400,), "the request target cannot be parsed"),
    "bad_encoding": ((400,), "the path is not valid UTF-8"),
    "bad_query": ((400,), "the query string is malformed, or the engine cannot search the text"),
    "bad_character": ((400,), "a control, unassigned, private-use or bidirectional-override character"),
    "body_not_allowed": ((400,), "a GET request with a body"),
    "duplicate_header": ((400,), "Host or Content-Length given more than once"),
    "unknown_parameter": ((400,), "a parameter this route does not have"),
    "duplicate_parameter": ((400,), "a parameter given twice"),
    "bad_parameter": ((400,), "a parameter value outside its allowed values"),
    "bad_range": ((400,), "from/to are not a range inside the surah"),
    "bad_reference": ((400,), "the path is not a surah or ayah reference in ASCII digits"),
    "empty": ((400,), "q is missing or blank"),
    "too_long": ((400,), "q is longer than allowed"),
    "query_too_short": ((400,), "exact mode: too few letters"),
    "no_searchable_word": ((400,), "q has no word left after normalisation, in any mode but exact"),
    "too_many_words": ((400,), "ranked, family or modern mode: more words than the mode accepts"),
    "query_too_common": ((400,), "exact mode: the text occurs in too many ayat"),
    "cross_site": ((403,), "a browser request from another site, or from another origin (port) of this one"),
    "not_found": ((404,), "no such route, surah or ayah"),
    "method_not_allowed": ((405,), "a method other than GET"),
    "target_too_long": ((414,), "the request target is longer than allowed"),
    "bad_host": ((421,), "the Host header is not allowed"),
    "internal_error": ((500,), "unexpected failure; no detail is given"),
    "citation_validation_failed": ((500,), "the response failed validation and was withheld"),
    "busy": ((503,), "too many connections or concurrent searches; retry"),
    "index_changed": ((503,), "the index file changed since start-up; restart the server"),
}


class ApiError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = ERRORS[code][0][0], code, message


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
        raise ApiError("too_long", f"{name} longer than {max_len} characters")
    for ch in value:
        if unicodedata.category(ch) in ("Cc", "Cs", "Co", "Cn") or ch in _BIDI:
            raise ApiError("bad_character", f"{name} contains a control or unassigned character")
    value = value.strip()
    if not value:
        raise ApiError("empty", f"{name} is empty")
    return value


# --- parameters, search modes and routes: the handlers and /openapi.json read the same tables ---------------
class Param(NamedTuple):
    name: str
    kind: str                                  # "text", "integer" or "choice"
    about: str
    default: object = None                     # None: required for text, "not given" for an integer
    lo: int = 1                                # integer: smallest value
    hi: int = 0                                # integer: largest value; text: most characters
    choices: Container[str] | Mapping = ()     # choice: the allowed values, in order
    pattern: re.Pattern = _INT

    def parse(self, raw: str | None):
        if self.kind == "text":
            return _clean_text(raw or "", self.name, self.hi)
        if raw is None:
            return self.default
        if self.kind == "choice":
            if raw not in self.choices:
                raise ApiError("bad_parameter", f"{self.name} must be one of {', '.join(self.choices)}")
            return raw
        if not self.pattern.fullmatch(raw) or not self.lo <= int(raw) <= self.hi:
            raise ApiError("bad_parameter", f"{self.name} must be an integer from {self.lo} to {self.hi}")
        return int(raw)


class SearchMode(NamedTuple):
    """One value of /search?mode=. ``run`` returns the shape of engine.search.search.

    A mode of engine.search leaves ``validate`` None and is checked by assistant.validate_search. An optional mode
    lives in its own module and names its own closed validator, which gets the response as ``run`` returned it, and
    names every field it adds or changes, with its JSON schema: /openapi.json shows them, and a response with any
    other field is withheld (assistant.validate_optional_mode)."""
    about: str
    run: Callable[[object, str, int, int], dict]             # (con, query, limit, offset)
    check: Callable[[str], None] | None = None               # refuse a query before it takes a search slot
    validate: Callable[[object, dict, str, int, int], list[str]] | None = None  # (src, payload, query, limit, offset)
    schema: Mapping[str, dict] = {}                          # top-level fields
    result_schema: Mapping[str, dict] = {}                   # fields of each result
    match_schema: Mapping[str, dict] = {}                    # fields of each match
    prepare: Callable[[object, object], None] | None = None  # (con, src) at start-up: build what the first call needs


def _check_exact(q: str) -> None:
    if sum(1 for c in exact_form(q)[0] if c.isalpha() and not unicodedata.combining(c)) < EXACT_MIN_LETTERS:
        raise ApiError("query_too_short", f"exact mode needs at least {EXACT_MIN_LETTERS} letters")


def _check_words(q: str) -> None:
    if not _plan(q, "word"):
        raise ApiError("no_searchable_word", "query has no searchable letters after normalisation")


def _check_modern(q: str) -> None:
    _check_words(q)
    if max(len(q.split()), len(query_words(q, "loose"))) > spelling.MAX_WORDS:
        raise ApiError("too_many_words", f"modern mode takes at most {spelling.MAX_WORDS} words")


def _check_ranked(q: str) -> None:
    _check_words(q)
    if len(set(_plan(q, "word"))) > rank.MAX_WORDS:  # counts ignored words too, so rank_search never refuses later
        raise ApiError("too_many_words", f"ranked mode takes at most {rank.MAX_WORDS} different words")


def _check_family(q: str) -> None:
    _check_words(q)
    words = set(query_words(q, "loose"))
    if not words:      # a hamza alone
        raise ApiError("no_searchable_word", "query has no word to search for")
    if len(words) > family.MAX_WORDS:
        raise ApiError("too_many_words", f"family mode takes at most {family.MAX_WORDS} different words")


def _prepare_family(con, src) -> None:
    """Build both word tables (the index's and the verified text's), and check one real answer with them."""
    q = "\u0635\u0628\u0631"
    res = family.family_search(con, q, 1, 0)
    if not res["results"] or family.validate_family(src, res, q, 1, 0):
        raise SearchError("family mode does not agree with the verified text")


def _prepare_modern(con, src) -> None:
    """Build both word tables (the index's and the verified text's), and check one real answer with them."""
    q = "\u0627\u0644\u0635\u0644\u0627\u0629"  # a word only the spelling rules find
    res = spelling.spelling_search(con, q, 1, 0)
    if not res["results"] or spelling.validate_spelling(src, res, q, False, 1, 0):
        raise SearchError("modern mode does not agree with the verified text")


def _run_exact(con, q: str, limit: int, offset: int) -> dict:
    # cost bound: count candidate ayat first (cheap substring scan of the derived column)
    n = con.execute("SELECT count(*) FROM ayah_norm WHERE instr(text_marks, ?) > 0", (exact_form(q)[0],)).fetchone()[0]
    if n > EXACT_MAX_CANDIDATES:
        raise ApiError("query_too_common", "exact query occurs in too many ayat; add letters "
                       "or use word, phrase or prefix mode")
    return search(con, q, "exact", limit, offset)


# A new mode is one entry here (see "Adding a search mode" in engine/API.md).
SEARCH_MODES: dict[str, SearchMode] = {
    "word": SearchMode("ayat containing every word", lambda con, q, n, o: search(con, q, "word", n, o),
                       _check_words),
    "phrase": SearchMode("the words next to each other, in order", lambda con, q, n, o: search(con, q, "phrase", n, o),
                         _check_words),
    "prefix": SearchMode("words starting with each query word", lambda con, q, n, o: search(con, q, "prefix", n, o),
                         _check_words),
    "exact": SearchMode("the text as typed, marks included", _run_exact, _check_exact),
    "ranked": SearchMode(
        "ayat with any of the words, by lexical closeness (not relevance)",
        lambda con, q, n, o: rank.rank_search(con, q, n, o), _check_ranked,
        lambda src, p, q, n, o: rank.validate_rank(src, p, q, n, o),
        **openapi.RANKED, prepare=lambda con, src: rank.prepare_validation(src)),
    "family": SearchMode(
        "ayat with any of the words or a related form, by lexical closeness (not relevance), by rules an AI agent wrote",
        lambda con, q, n, o: family.family_search(con, q, n, o), _check_family,
        lambda src, p, q, n, o: family.validate_family(src, p, q, n, o),
        **openapi.FAMILY, prepare=_prepare_family),
    "modern": SearchMode(
        "every word, also in modern spelling, by rules an AI agent wrote and no linguist has reviewed",
        lambda con, q, n, o: spelling.spelling_search(con, q, n, o), _check_modern,
        lambda src, p, q, n, o: spelling.validate_spelling(src, p, q, False, n, o),
        **openapi.MODERN, prepare=_prepare_modern),
}


class Route(NamedTuple):
    path: str                                  # OpenAPI template
    pattern: str                               # regular expression of the whole path, also what the log may quote
    handler: str                               # method of App
    about: str
    response: str | None                       # schema name in engine/openapi.py; None: the HTML page
    params: tuple[Param, ...] = ()
    path_params: tuple[Param, ...] = ()        # described only: the pattern reads them, a wrong number is a 404
    errors: tuple[str, ...] = ()               # besides openapi.COMMON_ERRORS


_INDEX_ERRORS = ("citation_validation_failed", "index_changed")
_TEXT_ERRORS = ("empty", "too_long", "bad_parameter", *_INDEX_ERRORS)
_SURAH = Param("surah", "integer", "surah number", hi=SURAH_COUNT)
ROUTES = (
    Route("/", r"/(?:index\.html)?", "_page", "The search page (also /index.html)", None),
    Route("/health", r"/health", "_health", "Engine and index status", "Health", errors=_INDEX_ERRORS),
    Route("/search", r"/search", "_search", "Search the verbatim text", "Search", (
        Param("q", "text", "the text to search for", hi=MAX_QUERY),
        Param("mode", "choice", "how to match", "word", choices=SEARCH_MODES),
        Param("limit", "integer", "most results to return", 20, 1, MAX_LIMIT),
        Param("offset", "integer", "results to skip", 0, 0, MAX_OFFSET)),
        errors=("query_too_short", "query_too_common", "no_searchable_word", "too_many_words", *_TEXT_ERRORS)),
    Route("/assistant", r"/assistant", "_assistant", "Cite-only assistant: verbatim ayat for a question", "Answer", (
        Param("q", "text", "references and words", hi=assistant.MAX_QUESTION),
        Param("limit", "integer", "most ayat to return", assistant.DEFAULT_LIMIT, 1, assistant.MAX_LIMIT)),
        errors=_TEXT_ERRORS),
    Route("/ayah/{surah}:{ayah}", r"/ayah/([0-9]{1,3}):([0-9]{1,3})", "_ayah", "One ayah", "Ayah",
          path_params=(_SURAH, Param("ayah", "integer", "ayah number in the surah", hi=MAX_AYAH)),
          errors=("bad_reference", "not_found", *_INDEX_ERRORS)),
    Route("/surahs", r"/surahs", "_surahs", "Metadata of all surahs, without Quran text", "Surahs",
          errors=_INDEX_ERRORS),
    Route("/surah/{surah}", r"/surah/([0-9]{1,3})", "_surah", "A surah, or a range of its ayat", "Surah", (
        Param("from", "integer", "first ayah (default: 1)", hi=MAX_AYAH, pattern=_AYAH_NUMBER),
        Param("to", "integer", "last ayah (default: the last of the surah)", hi=MAX_AYAH, pattern=_AYAH_NUMBER)),
        (_SURAH,), ("bad_reference", "bad_parameter", "bad_range", "not_found", *_INDEX_ERRORS)),
    Route("/stats", r"/stats", "_stats", "Counts of ayat, words, marks and letters", "Stats", errors=_INDEX_ERRORS),
    Route("/openapi.json", r"/openapi\.json", "_openapi", "This description", "OpenApi"),
)
_LOGGABLE = re.compile(rf"[A-Z]{{1,10}} (?:{'|'.join(r.pattern for r in ROUTES)})(?: HTTP/[0-9.]{{1,4}})?")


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
        self.index = Path(index or ROOT / DEFAULT_INDEX).resolve()
        self.expensive = threading.BoundedSemaphore(EXPENSIVE_SLOTS)
        # Connection policy (measured, see API.md): the full verification (every ayah vs its sha256, the
        # pinned ayah-text digest and content_sha256 from engine/index-lock.json) runs ONCE here, and the
        # verified ayah texts are kept in memory for the citation validator. Each request then opens its
        # own read-only connection with verify="none" (metadata check only, a few ms): sqlite3 connections
        # are not shared across the server's per-request threads.
        # The file is pinned by identity: requests are refused (503) if it is replaced or modified later,
        # so derived data (tokens, FTS) cannot be swapped under the verified start-up copy.
        try:
            before = self._identity()
        except FileNotFoundError:  # the same words as open_index, instead of a bare "[Errno 2]"
            raise SearchError(f"index not found: {self.index} (run: python3 -m engine.build_index)") from None
        con = open_index(self.index, verify="full")
        try:
            self.verified = assistant.VerifiedText(con)
            self.tanzil_notice = self.verified.tanzil_notice
            # Word tables of the optional modes (about 1.5 s): built here, before any request can race for them.
            for mode in SEARCH_MODES.values():
                if mode.prepare:
                    mode.prepare(con, self.verified)
        finally:
            con.close()
        if self._identity() != before:
            raise SearchError("index file changed during start-up verification")
        self.pinned = before
        self.allowed_hosts = allowed_hosts  # None: no Host check; otherwise lower-case host names
        self.page, self.page_csp = _page_and_csp(WEB_PAGE.read_bytes())
        self.description = json.dumps(openapi.document(ROUTES, SEARCH_MODES, ERRORS), ensure_ascii=False,
                                      separators=(",", ":")).encode("utf-8")
        self.stats_lock = threading.Lock()
        self.stats: dict | None = None  # computed by the first /stats request (about a second), then kept

    def _identity(self) -> tuple:
        st = os.stat(self.index)
        # st_ctime_ns cannot be set back by the writer (os.utime restores mtime only), so an in-place
        # edit of the same size with the mtime restored still changes the identity
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

    def _check_pinned(self) -> None:
        try:
            same = self._identity() == self.pinned
        except OSError:
            same = False
        if not same:
            raise ApiError("index_changed", "the index file changed since start-up; restart the server")

    # -- response helpers -------------------------------------------------------------------------
    @staticmethod
    def _json(status: int, payload: dict) -> tuple[int, list[tuple[str, str]], bytes]:
        payload.setdefault("notice", DERIVED_NOTICE)
        payload.setdefault("attribution", assistant.TANZIL_ATTRIBUTION)
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return status, App._json_headers(), body

    @staticmethod
    def _json_headers() -> list[tuple[str, str]]:
        return [("Content-Type", "application/json; charset=utf-8"), ("Content-Security-Policy", JSON_CSP),
                *BASE_HEADERS]

    def error(self, status: int, code: str, message: str) -> tuple[int, list[tuple[str, str]], bytes]:
        status_out, headers, body = self._json(status, {"error": {"status": status, "code": code,
                                                                  "message": message}})
        if status == 405:
            headers.append(("Allow", "GET"))
        return status_out, headers, body

    # -- entry point --------------------------------------------------------------------------------
    def handle(self, method: str, target: str, headers=None):
        """Return (status, [(header, value)], body bytes). Never raises.

        ``headers`` is a dict or a list of (name, value) pairs (the latter lets duplicates be detected)."""
        pairs = list(headers.items()) if isinstance(headers, dict) else list(headers or [])
        names = [k.lower() for k, _ in pairs]
        headers = {k.lower(): v for k, v in pairs}
        try:
            if method != "GET":
                raise ApiError("method_not_allowed", "this API is read-only: GET only")
            for h in ("host", "content-length"):
                if names.count(h) > 1:
                    raise ApiError("duplicate_header", f"{h} header given more than once")
            if self.allowed_hosts is not None:
                host = headers.get("host", "").lower()
                name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
                if name not in self.allowed_hosts:
                    raise ApiError("bad_host", "Host header not allowed for this server")
            if headers.get("sec-fetch-site", "").strip().lower() in ("cross-site", "same-site"):
                # a page on another site (browser fetch, even no-cors) must not use the local API's slots
                raise ApiError("cross_site", "browser requests from another site or origin are refused")
            if headers.get("content-length", "0") not in ("", "0") or "transfer-encoding" in headers:
                raise ApiError("body_not_allowed", "GET requests must not carry a body")
            if len(target) > MAX_TARGET:
                raise ApiError("target_too_long", f"request target longer than {MAX_TARGET} characters")
            return self._route(target)
        except ApiError as e:
            return self.error(e.status, e.code, e.message)
        except Exception as e:  # noqa: BLE001 - never leak internals or tracebacks
            _log_failure(f"internal error: {type(e).__name__}")
            return self.error(500, "internal_error", "internal error")

    def _route(self, target: str):
        try:
            parts = urlsplit(target)  # raises for an absolute-form target with a malformed authority ("http://[")
        except ValueError:
            raise ApiError("bad_target", "request target is malformed") from None
        try:
            path = unquote(parts.path, errors="strict")
        except UnicodeDecodeError:
            raise ApiError("bad_encoding", "path is not valid UTF-8") from None
        if "\x00" in path or any(unicodedata.category(c) == "Cc" for c in path):
            raise ApiError("bad_character", "path contains a control character")
        route, m = next(((r, m) for r in ROUTES if (m := re.fullmatch(r.pattern, path))), (None, None))
        allowed = {p.name for p in route.params} if route else set()
        try:
            pairs = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=bool(parts.query),
                              encoding="utf-8", errors="strict", max_num_fields=8)
        except (ValueError, UnicodeDecodeError):
            raise ApiError("bad_query", "query string is malformed or not valid UTF-8") from None
        params: dict[str, str] = {}
        for k, v in pairs:
            if k not in allowed:
                raise ApiError("unknown_parameter", f"unknown parameter {k[:40]!r}")
            if k in params:
                raise ApiError("duplicate_parameter", f"parameter {k!r} given twice")
            params[k] = v
        if route is None:
            if path.startswith(("/ayah/", "/surah/")):
                raise ApiError("bad_reference", "use /ayah/{surah}:{ayah} or /surah/{n} with decimal numbers")
            raise ApiError("not_found", "no such route")
        values = [int(g) for g in m.groups()] + [p.parse(params.get(p.name)) for p in route.params]
        return getattr(self, route.handler)(*values)

    def _emit(self, payload: dict, validator):
        """Validate the complete payload against the start-up-verified text; refuse to send anything that fails."""
        payload.setdefault("notice", DERIVED_NOTICE)
        payload.setdefault("attribution", assistant.TANZIL_ATTRIBUTION)
        problems = validator(self.verified, payload)
        if problems:
            _log_failure("citation validation failed: response withheld")
            return self.error(500, "citation_validation_failed",
                              "response withheld: an ayah text or hash did not match the canonical index")
        return self._json(200, payload)

    # -- routes ---------------------------------------------------------------------------------------
    def _with_index(self, fn):
        self._check_pinned()
        con = open_index(self.index, verify="none")  # failure: internal error (500), never shown to the client
        try:
            out = fn(con)
        except SearchError as e:
            raise ApiError("bad_query", str(e)) from None
        finally:
            con.close()
        self._check_pinned()  # also after: a swap during the request is refused, not served
        return out

    def _expensive(self, fn):
        """Bound concurrent search/assistant work (each holds the GIL for up to a few hundred ms)."""
        if not self.expensive.acquire(timeout=EXPENSIVE_WAIT):
            raise ApiError("busy", "too many concurrent search requests; retry")
        try:
            return fn()
        finally:
            self.expensive.release()

    def _page(self):
        return 200, [("Content-Type", "text/html; charset=utf-8"), ("Content-Security-Policy", self.page_csp),
                     *BASE_HEADERS], self.page

    def _openapi(self):
        return 200, self._json_headers(), self.description  # fixed at start-up; holds no Quran text

    def _health(self):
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
        return self._emit(self._with_index(run), assistant.validate_health)

    def _search(self, q: str, mode: str, limit: int, offset: int):
        m = SEARCH_MODES[mode]
        if m.check:
            try:
                m.check(q)
            except SearchError as e:
                raise ApiError("bad_query", str(e)) from None

        def run(con):
            res = m.run(con, q, limit, offset)
            names = dict(con.execute("SELECT number, name_ar FROM surah"))
            for r in res["results"]:
                r["surah_name_ar"] = names[r["surah"]]
            res["limit"] = limit
            return res
        payload = self._expensive(lambda: self._with_index(run))
        if m.validate is None:
            return self._emit(payload, lambda v, p: assistant.validate_search(v, p, q, mode, limit, offset))
        return self._emit(payload, lambda v, p: assistant.validate_optional_mode(
            v, p, q, mode, limit, offset, (m.schema, m.result_schema, m.match_schema),
            lambda src, own: m.validate(src, own, q, limit, offset)))

    def _ayah(self, s: int, a: int):
        def run(con):
            r = get_ayah(con, s, a)
            if r is None:
                raise ApiError("not_found", f"no ayah {s}:{a} in the canonical text")
            r["surah_name_ar"] = con.execute("SELECT name_ar FROM surah WHERE number = ?", (s,)).fetchone()[0]
            del r["matches"]
            return {"ayah": r}
        return self._emit(self._with_index(run), lambda v, p: assistant.validate_ayah(v, p, s, a))

    def _surahs(self):
        def run(con):
            keys = assistant.SURAH_LIST_KEYS
            rows = con.execute(f"SELECT {', '.join(keys)} FROM surah ORDER BY number")  # noqa: S608 (fixed names)
            return {"surahs": [dict(zip(keys, row)) for row in rows], "metadata_source": assistant.METADATA_SOURCE}
        return self._emit(self._with_index(run), assistant.validate_surahs)

    def _surah(self, n: int, first: int | None, last: int | None):
        def run(con):
            keys = assistant.SURAH_KEYS
            row = con.execute(f"SELECT {', '.join(keys)} FROM surah WHERE number = ?", (n,)).fetchone()  # noqa: S608
            if row is None:
                raise ApiError("not_found", f"no surah {n}; surahs are numbered 1 to {SURAH_COUNT}")
            surah = dict(zip(keys, row))
            lo, hi = 1 if first is None else first, surah["ayah_count"] if last is None else last
            if not lo <= hi <= surah["ayah_count"]:
                raise ApiError("bad_range", f"surah {n} needs 1 <= from <= to <= {surah['ayah_count']}")
            ayat = [{"ref": f"{n}:{a}", "surah": n, "ayah": a, "text_original": t, "text_sha256": h}
                    for a, t, h in con.execute("SELECT ayah, text_original, text_sha256 FROM ayah WHERE surah = ? "
                                               "AND ayah BETWEEN ? AND ? ORDER BY ayah", (n, lo, hi))]
            out = {"surah": surah, "ayat": ayat, "tanzil_notice": self.tanzil_notice}
            if first is not None or last is not None:
                out["range"] = {"from": lo, "to": hi}
            return out
        return self._emit(self._with_index(run), lambda v, p: assistant.validate_surah(v, p, n, first, last))

    def _stats(self):
        """The counts of engine.stats that validate_stats can count again from the verified text. The word-form
        frequencies are left out: they could not be checked that way at a small cost (python3 -m engine.stats)."""
        def run(con):
            full = stats.compute(con, top=0)
            return {"stats_version": full["stats_version"], "engine_version": full["engine_version"],
                    "index": {k: full["index"][k] for k in assistant.STATS_INDEX_KEYS},
                    "definitions": assistant.STATS_DEFINITIONS,
                    "totals": {k: full["totals"][k] for k in assistant.STATS_TOTALS},
                    "revelation": full["revelation"],
                    "surahs": [{k: x[k] for k in assistant.STATS_SURAH_KEYS} for x in full["surahs"]]}

        if self.stats is None:  # the lock before the slot: requests that only wait do not keep a search out
            if not self.stats_lock.acquire(timeout=STATS_WAIT):
                raise ApiError("busy", "the counts are being computed; retry")
            try:
                if self.stats is None:
                    self.stats = self._expensive(lambda: self._with_index(run))
            finally:
                self.stats_lock.release()
        self._check_pinned()
        return self._emit(dict(self.stats), assistant.validate_stats)

    def _assistant(self, q: str, limit: int):
        payload = self._expensive(lambda: self._with_index(lambda con: assistant.answer(con, q, limit)))
        return self._emit(payload, lambda v, p: assistant.validate_answer(v, p, q, limit))


# --- http.server adapter -------------------------------------------------------------------------------
class _Handler(BaseHTTPRequestHandler):
    server_version = "quran-engine-api"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = READ_TIMEOUT    # one socket read
    deadline = DEADLINE       # whole connection: the socket is shut down when it expires
    app: App
    quiet = False

    def setup(self) -> None:
        super().setup()
        self._timer = threading.Timer(self.deadline, self._expire)
        self._timer.daemon = True
        self._timer.start()

    def _expire(self) -> None:
        try:
            self.connection.shutdown(socket.SHUT_RDWR)  # unblocks any pending read or write
        except OSError:
            pass

    def finish(self) -> None:
        self._timer.cancel()
        del self._timer  # it refers back to this handler: without the cycle, both are freed at once, not by the collector
        try:
            super().finish()
        except OSError:
            pass

    def version_string(self) -> str:
        return self.server_version  # no Python version, no trailing space

    def parse_request(self) -> bool:
        # HTTP/0.9 ("GET /path" without a version) is refused before any header is read (Python 3.12 would
        # otherwise wait for headers a 0.9 client never sends).
        if len(self.raw_requestline.split()) == 2:
            self.command, self.request_version, self.close_connection = None, "HTTP/1.0", True
            self.requestline = self.raw_requestline.decode("iso-8859-1").rstrip("\r\n")
            self.send_error(400)
            return False
        if not self.raw_requestline.split():  # blank line: the base class would close without any response
            self.command, self.request_version, self.requestline = None, "HTTP/1.0", ""
            self.send_error(400)
            return False
        if not super().parse_request():
            return False
        if self.request_version == "HTTP/0.9":
            self.send_error(400)
            return False
        return True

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
        self._respond(*self.app.handle(self.command, self.path, list(self.headers.items())))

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

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        """Log method, path and status. What people search for is not recorded: the query string never is, and a
        request line that is not exactly one of the routes (such as '/search%3Fq=...') is not quoted at all."""
        line, query, _ = self.requestline.partition("?")
        if not _LOGGABLE.fullmatch(line):
            line, query = "[request not logged: not a known route]", ""
        self.log_message('"%s" %s', line + ("?[query not logged]" if query else ""), str(int(code)))

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - signature from the base class
        if not self.quiet:
            sys.stderr.write("%s - %s\n" % (self.address_string(), (format % args).translate(_LOG_ESCAPES)))


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128  # listen backlog; the default of 5 made bursts wait 1-3 s for a SYN retransmission
    max_connections = MAX_CONNECTIONS
    app: App

    def server_activate(self) -> None:
        super().server_activate()
        self.slots = threading.BoundedSemaphore(self.max_connections)

    def process_request(self, request, client_address) -> None:
        """At most max_connections handler threads; beyond that, answer 503 at once and close."""
        if not self.slots.acquire(blocking=False):
            status, headers, body = self.app.error(503, "busy", "too many connections; retry")
            head = "".join(f"{k}: {v}\r\n" for k, v in headers)
            try:
                request.settimeout(1.0)
                request.sendall(f"HTTP/1.1 503 Service Unavailable\r\n{head}Content-Length: {len(body)}\r\n"
                                f"Connection: close\r\n\r\n".encode() + body)
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def drain(self, timeout: float) -> bool:
        """After server_close(): wait until every accepted connection has been answered (all slots free)."""
        end = time.monotonic() + timeout
        return all(self.slots.acquire(timeout=max(0.0, end - time.monotonic())) for _ in range(self.max_connections))

    def handle_error(self, request, client_address) -> None:
        e = sys.exc_info()[1]
        if e is not None and not isinstance(e, OSError):  # resets and expired deadlines are normal, not failures
            _log_failure(f"connection handler: {type(e).__name__}")


class _Server6(_Server):
    address_family = socket.AF_INET6


def make_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, index: Path | None = None,
                allow_remote: bool = False, quiet: bool = False, extra_hosts: tuple[str, ...] = (),
                app: App | None = None, deadline: float = DEADLINE,
                max_connections: int = MAX_CONNECTIONS) -> ThreadingHTTPServer:
    """Create (bind) the server. Refuses non-loopback hosts unless allow_remote is True and at least one
    allowed Host name is given (the Host check is never disabled)."""
    check_bind(host, allow_remote)
    if is_loopback(host):
        allowed = tuple(h.lower() for h in (*LOOPBACK_NAMES, *extra_hosts))
    elif extra_hosts:
        allowed = tuple(h.lower() for h in extra_hosts)
    else:
        raise BindRefused("--allow-remote requires at least one --allowed-host (the Host check stays on)")
    if app is None:
        app = App(index, allowed)
    else:
        app.allowed_hosts = allowed
    handler = type("Handler", (_Handler,), {"app": app, "quiet": quiet, "deadline": deadline})
    bare = host.strip("[]")
    base = _Server6 if ":" in bare else _Server
    cls = type("Server", (base,), {"app": app, "max_connections": max_connections})
    return cls((bare, port), handler)


def _stop_on_signals(srv: ThreadingHTTPServer) -> None:
    """SIGTERM and SIGINT stop accepting and let main() finish the accepted requests; a second one ends at once."""
    def stop(signum, frame):
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, signal.SIG_DFL)
        threading.Thread(target=srv.shutdown, daemon=True).start()  # shutdown() blocks until serve_forever ends

    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, stop)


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
    except (BindRefused, SearchError, OSError, OverflowError) as e:  # OverflowError: port above 65535
        print("ERROR:", e, file=sys.stderr)
        return 2
    except KeyboardInterrupt:  # Ctrl-C during the start-up verification
        return 130
    if args.allow_remote and not is_loopback(args.host):
        print("WARNING: non-loopback bind; this API has not had an independent security review.", file=sys.stderr)
    _stop_on_signals(srv)
    host, port = srv.server_address[:2]
    print(f"serving read-only on http://{'[' + host + ']' if ':' in host else host}:{port}/ (Ctrl-C to stop)",
          file=sys.stderr)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
    srv.drain(DEADLINE)  # no connection lives longer than its deadline
    return 0


if __name__ == "__main__":
    sys.exit(main())
