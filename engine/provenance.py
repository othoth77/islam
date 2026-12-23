# SPDX-License-Identifier: MIT
"""Source evidence: where an ayah comes from, and whether every copy of it still agrees with the source.

    python3 -m engine.provenance 2:255            # evidence for one ayah
    python3 -m engine.provenance 2:255 --json
    python3 -m engine.provenance --all            # every ayah: XML = index = Markdown
    python3 -m engine.provenance --query TEXT     # search, then re-verify every result against the XML

Exit code: 0 everything verified, 1 a check failed or there was nothing to verify, 2 the evidence could not
be produced (bad reference, no index file, bad query).

The reference is the pinned Tanzil XML, never the index. The XML is parsed only when the sha256 of its bytes
equals the value pinned in the engine; otherwise no text is given and the comparisons are NOT_RUN. The status is
VERIFIED only when every check is PASS. A text that differs is reported by its sha256, not printed as Quran text.
See engine/PROVENANCE.md for what is compared and what is not.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import types
from pathlib import Path
from xml.parsers import expat

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import (AYAH_COUNT, DEFAULT_INDEX, INDEX_SCHEMA_VERSION, METADATA_XML, QURAN_XML, QURAN_XML_SHA256, ROOT,  # noqa: E402
               SOURCE_LOCK, SURAH_COUNT, __version__)
from .build_index import LOCK_FILE, BuildError, ayah_text_digest, build, content_digest  # noqa: E402
from .normalize import NORMALIZATION_VERSION  # noqa: E402
from .rank import RANK_NOTICE  # noqa: E402
from .search import DERIVED_NOTICE, LIMIT_MAX, MODES, SearchError, search  # noqa: E402
from .spelling import SPELLING_NOTICE  # noqa: E402

VERIFIED, FAILED, NOTHING = "VERIFIED", "FAILED", "NOTHING_TO_VERIFY"
PASS, FAIL, NOT_RUN = "PASS", "FAIL", "NOT_RUN"
REGISTER = "sources/source-register.json"
REGISTER_ID = "quran-hafs-uthmani"
LICENCES = "LICENSES.md"
LICENCE_ROW = "| Quran text (Hafs, Uthmani) |"
# The attribution as recorded in the repository when it was last pinned here. Only these copies are printed; a record that
# differs is a failure. Change them together with a reviewed change of LICENSES.md or the register.
PINNED_LICENCE_ROW = (
    "| Quran text (Hafs, Uthmani) | `quran/surahs/`, `quran/quran-full.md`, "
    "`quran/metadata/source/tanzil-quran-uthmani-v1.1.xml` | Tanzil Project, **Creative Commons "
    "Attribution 3.0**, with Tanzil terms of use | Verbatim copies only: **changing the text is not "
    "allowed**. Name Tanzil Project as the source, link to https://tanzil.net, and keep the Tanzil "
    "copyright block (embedded in every file that holds the text and checked byte-for-byte). |")
PINNED_REGISTER = {
    "source_name": "Tanzil Quran Text (Uthmani, Version 1.1) + Tanzil Quran Metadata v1.0",
    "source_url": "https://tanzil.net/download/",
    "license": "CC BY 3.0 — verbatim copies only, changing the text is not allowed",
    "license_url": "https://tanzil.net/docs/text_license",
}
FULL_MD = "quran/quran-full.md"
SURAH_DIR = "quran/surahs"
AYAH_TAG = re.compile(rb'<aya index="(\d+)" text="([^"<]*)"')
ANCHOR = re.compile(rb'<a id="ayah-([0-9]{1,3})-([0-9]{1,3})">')
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
SAFE = re.compile(r"[0-9a-f]{64}|[0-9]{1,6}(?:\.[0-9]{1,6}){0,3}|yes|no|unreadable: [A-Za-z]{1,40}", re.A)
MAX_LISTED = 50
METADATA_XML_SHA256 = "8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a"
RENDERER = "scripts/build_quran.py"
# The closed response shapes that can be reported on: (response keys, result keys, match keys). A response with any
# other field is refused, because a text in an unknown field would look verified.
_RESPONSE = frozenset({"query", "query_norm", "mode", "match_level", "word_levels", "total_ayat", "offset", "results",
                       "notice"})
_RESULT = frozenset({"ref", "surah", "ayah", "text_original", "text_sha256", "matches"})
_MATCH = frozenset({"start", "end", "form_original"})
SHAPES = {
    **{mode: (_RESPONSE, _RESULT, _MATCH) for mode in MODES},
    "ranked": (_RESPONSE | {"ranked", "rank_version", "ignored_words", "only_stopwords", "unmatchable_words",
                            "rank_notice"}, _RESULT | {"rank", "score", "matched_words_norm"}, _MATCH),
    "modern": (_RESPONSE | {"phrase", "derived", "spelling_version", "exact_word_total_ayat", "matched_forms",
                            "spelling_notice"}, _RESULT | {"rules", "derived"}, _MATCH | {"rules"}),
}
NOTICES = {"notice": DERIVED_NOTICE, "rank_notice": RANK_NOTICE, "spelling_notice": SPELLING_NOTICE}
CLAIMS_NOTE = "Copied from the response, not verified."
MODE_NOT_CHECKED = {
    "ranked": "mode ranked: the order, ranks, scores, matched_words_norm, ignored_words, unmatchable_words, "
              "only_stopwords and rank_version (engine.rank.validate_rank checks them)",
    "modern": "mode modern: matched_forms, rules, phrase, exact_word_total_ayat and spelling_version "
              "(engine.spelling.validate_spelling checks them)",
}
NOT_CHECKED = (
    "whether the pinned Tanzil file is itself free of errors (that review is Tanzil's, not this project's)",
    "whether a search returned every ayah it should, or whether its matches are relevant",
    "search reports: whether the results belong to the query and mode shown, whether total_ayat is right, and the fields "
    "derived from the query (query_norm, word_levels, match_level)",
    "one ayah or a search report: the index's derived words and surah data beyond their digest in engine/index-lock.json; "
    "if that record was changed to match, only --all, which rebuilds the index, shows it",
    "the SQLite full-text (FTS5) tables, which hold no verbatim text (engine.search verify level 'full' checks them)",
    "extra files under quran/ outside quran/surahs/ (scripts/validate_quran.py checks the folder)",
    "legal questions: attribution and licence are quoted as recorded in the repository",
)


class ProvenanceError(Exception):
    """The evidence cannot be produced at all (as opposed to evidence that shows a failure)."""


def _sha(data: bytes | None) -> str | None:
    return None if data is None else hashlib.sha256(data).hexdigest()


def _bytes(value) -> bytes | None:
    return value.encode("utf-8", "surrogatepass") if isinstance(value, str) else None


def _show(value):
    """A value read from an index, a file or a response, safe to print: only hashes, versions, numbers and fixed
    words pass. Anything else could be altered Quran text in the wrong field, so it is described, not quoted."""
    if value is None or type(value) in (bool, int):
        return value
    if isinstance(value, list):
        return [_show(v) for v in value]
    if isinstance(value, str) and SAFE.fullmatch(value):
        return value
    data = value if isinstance(value, bytes) else _bytes(value)
    return f"(not shown: {type(value).__name__}" + (f", sha256 {_sha(data)})" if data is not None else ")")


def _check(name: str, compared: str, expected, found, ran: bool = True) -> dict:
    """One comparison. PASS needs a known expected value: two missing values never agree."""
    result = NOT_RUN if not ran else PASS if expected is not None and expected == found else FAIL
    out = {"check": name, "result": result, "compared": compared}
    if result != PASS:
        out |= {"expected": _show(expected), "found": _show(found)}
    return out


def _status(checks: list[dict]) -> str:
    return VERIFIED if checks and all(c["result"] == PASS for c in checks) else FAILED


def parse_source(raw: bytes) -> dict[tuple[int, int], dict]:
    """Every ayah of the Tanzil XML with its text and exact place. A document type or entity declaration is
    refused, so nothing can be expanded or fetched."""
    ayat: dict[tuple[int, int], dict] = {}
    surah = 0
    parser = expat.ParserCreate()

    def refuse(*_):
        raise ProvenanceError("the XML has a document type or entity declaration")

    def start(tag, attrs):
        nonlocal surah
        if tag == "sura":
            surah = int(attrs["index"])
        elif tag == "aya":
            key = (surah, int(attrs["index"]))
            m = AYAH_TAG.match(raw, parser.CurrentByteIndex)
            if key in ayat or not m:
                raise ProvenanceError(f"unexpected markup at ayah {key[0]}:{key[1]}")
            ayat[key] = {"text": attrs["text"], "bismillah": attrs.get("bismillah"), "raw": m.group(2), "location": {
                "xpath": f'/quran/sura[@index="{key[0]}"]/aya[@index="{key[1]}"]/@text',
                "line": parser.CurrentLineNumber, "byte_start": m.start(2), "byte_end": m.end(2)}}

    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    parser.StartElementHandler = start
    try:
        parser.Parse(raw, True)
    except (expat.ExpatError, KeyError, ValueError) as e:
        raise ProvenanceError(f"the XML cannot be read: {e}") from e
    return ayat


def render_quran(root: Path) -> dict[str, str]:
    """sha256 of every generated file under quran/ as scripts/build_quran.py writes it from the XML files of ``root``.

    The script is always the one next to this engine, never one found under ``root``. validate_quran.py compares with
    the same function. Nothing is written.
    """
    path = Path(__file__).resolve().parent.parent / RENDERER
    module = types.ModuleType("quran_renderer")
    module.__file__ = str(path)
    try:
        exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)  # noqa: S102 (this repository's script)
    except OSError as e:
        raise ProvenanceError(f"cannot read {RENDERER}") from e
    module.TEXT_XML, module.DATA_XML = root / QURAN_XML, root / METADATA_XML
    return {rel: _sha(text.encode("utf-8")) for rel, text in module.render().items()}


class Evidence:
    """One reading of the source, the repository's records and the index, used for any number of ayat."""

    def __init__(self, con: sqlite3.Connection, root: Path = ROOT):
        self.root = Path(root)
        self._md: dict[str, dict] = {}
        self.raw = self._read(QURAN_XML)
        self.sha = _sha(self.raw)
        self.trusted = self.sha == QURAN_XML_SHA256
        self.meta_sha = _sha(self._read(METADATA_XML))
        self.renderable = self.trusted and self.meta_sha == METADATA_XML_SHA256
        self.rendered = render_quran(self.root) if self.renderable else {}
        self.ayat = parse_source(self.raw) if self.trusted else {}
        m = re.search(rb"<!--(.*?)-->", self.raw, re.S) if self.trusted else None
        self.notice = m.group(1).decode("utf-8").strip("\n") if m else None
        lock = self._json(LOCK_FILE)
        works = self._json(REGISTER).get("works")
        self.register = next((w for w in works if isinstance(w, dict) and w.get("id") == REGISTER_ID), {}) \
            if isinstance(works, list) else {}
        self.recorded = self._dict(self.register, "sha256")
        self._read_index(con)
        self.pins = {"engine": QURAN_XML_SHA256,
                     "source_lock": self._dict(self._json(SOURCE_LOCK), "files").get(Path(QURAN_XML).name),
                     "index_lock": self._dict(lock, "source").get("sha256"),
                     "register": self.recorded.get(QURAN_XML), "index": self.meta.get("source_sha256")}
        self.lock = lock
        self.licence_line = self._licence_line()
        self.checks = self._common_checks()

    # --- reading ----------------------------------------------------------------------------------
    def _read(self, rel: str) -> bytes | None:
        try:
            return (self.root / rel).read_bytes()
        except OSError:
            return None

    def _json(self, rel: str) -> dict:
        try:
            data = json.loads(self._read(rel) or b"{}")
        except ValueError:
            data = {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _dict(d: dict, key: str) -> dict:
        return d[key] if isinstance(d.get(key), dict) else {}

    def _read_index(self, con: sqlite3.Connection) -> None:
        self.meta, self.rows = {}, {}
        self.index_error = self.content = self.index_text = self.basmalas = None
        try:
            self.meta = dict(con.execute("SELECT key, value FROM meta"))
            ordered = con.execute("SELECT surah, ayah, CAST(text_original AS BLOB), text_sha256 FROM ayah "
                                  "ORDER BY id").fetchall()
            for s, a, text, digest in ordered:
                self.rows.setdefault((s, a), []).append((text, digest))
            self.index_text = ayah_text_digest((s, a, t.decode("utf-8")) for s, a, t, _ in ordered)
            self.basmalas = [[n, b.decode("utf-8") if isinstance(b, bytes) else b] for n, b in con.execute(
                "SELECT number, CAST(bismillah_original AS BLOB) FROM surah ORDER BY number")]
            self.content = content_digest(con)
        except (sqlite3.Error, AttributeError, TypeError, ValueError) as e:
            self.index_error = f"unreadable: {type(e).__name__}"  # the message may quote the damaged text

    def _licence_line(self) -> int | None:
        """Line of the pinned row in LICENSES.md; None unless it is the only row for the Quran text."""
        try:
            lines = (self._read(LICENCES) or b"").decode("utf-8").split("\n")
        except UnicodeDecodeError:
            return None
        hits = [(n, line) for n, line in enumerate(lines, 1) if line.startswith(LICENCE_ROW)]
        return hits[0][0] if len(hits) == 1 and hits[0][1] == PINNED_LICENCE_ROW else None

    def markdown(self, rel: str) -> dict:
        """A generated Markdown file: its sha256 and, per ayah anchor, the numbers and bytes of its lines."""
        if rel not in self._md:
            data = self._read(rel)
            lines: dict[tuple[int, int], list] = {}
            for n, line in enumerate((data or b"").split(b"\n"), 1):
                for m in ANCHOR.finditer(line):
                    lines.setdefault((int(m[1]), int(m[2])), []).append((n, line))
            self._md[rel] = {"sha256": _sha(data), "lines": lines}
        return self._md[rel]

    # --- checks -----------------------------------------------------------------------------------
    def _common_checks(self) -> list[dict]:
        ok = self.trusted
        out = [_check(f"source.sha256.{name}", f"sha256 of the bytes of {QURAN_XML} = the value in {where}",
                      self.pins[name], self.sha) for name, where in
               (("engine", "engine/__init__.py"), ("source_lock", SOURCE_LOCK), ("index_lock", LOCK_FILE),
                ("register", REGISTER), ("index", "the index (meta source_sha256)"))]
        out += [_check(f"metadata.sha256.{name}", f"sha256 of the bytes of {METADATA_XML} = the value in {where}",
                       value, self.meta_sha) for name, where, value in
                (("engine", "engine/provenance.py", METADATA_XML_SHA256), ("source_lock", SOURCE_LOCK,
                  self._dict(self._json(SOURCE_LOCK), "files").get(Path(METADATA_XML).name)),
                 ("index_lock", LOCK_FILE, self._dict(self.lock, "metadata").get("sha256")),
                 ("register", REGISTER, self.recorded.get(METADATA_XML)),
                 ("index", "the index (meta metadata_sha256)", self.meta.get("metadata_sha256")))]
        out += [
            _check("source.count", "number of surahs and ayat in the XML = the engine's constants",
                   [SURAH_COUNT, AYAH_COUNT], [len({s for s, _ in self.ayat}), len(self.ayat)], ok),
            _check("source.ayah_text_sha256", f"digest of all references and texts in the XML = {LOCK_FILE}",
                   self.lock.get("ayah_text_sha256"),
                   ayah_text_digest((s, a, v["text"]) for (s, a), v in self.ayat.items()) if ok else None, ok),
            _check("index.readable", "the index's tables can be read", "yes", self.index_error or "yes"),
            _check("index.ayah_text_sha256", f"digest of all references and texts in the index = {LOCK_FILE}",
                   self.lock.get("ayah_text_sha256"), self.index_text),
            _check("index.content_sha256", "digest recomputed over the index's schema and all tables except the "
                   f"full-text ones = {LOCK_FILE}", self.lock.get("content_sha256"), self.content),
            _check("index.basmalas", "the unnumbered basmala stored for each surah (or its absence) = the XML's (compared "
                   "by sha256)", _sha(repr([[s, v["bismillah"]] for (s, a), v in self.ayat.items() if a == 1]).encode()),
                   _sha(repr(self.basmalas).encode()), ok),
            _check("index.tanzil_notice", "copyright block stored in the index = the block in the XML",
                   _sha(_bytes(self.notice)), _sha(_bytes(self.meta.get("tanzil_notice"))), ok),
            _check("versions.engine", "engine version recorded in the index = this engine",
                   __version__, self.meta.get("engine_version")),
        ]
        for name, ours in (("schema", INDEX_SCHEMA_VERSION), ("normalization", NORMALIZATION_VERSION)):
            out += [_check(f"versions.{name}.index", f"{name} version recorded in the index = this engine",
                           str(ours), self.meta.get(f"{name}_version")),
                    _check(f"versions.{name}.lock", f"{name} version in {LOCK_FILE} = this engine",
                           ours, self.lock.get(f"{name}_version"))]
        same = all(self.register.get(k) == v for k, v in PINNED_REGISTER.items())
        out += [_check("licence.licenses_md", f"the only row for the Quran text in {LICENCES} = the row pinned in "
                       "engine/provenance.py", "yes", "yes" if self.licence_line else "no"),
                _check("licence.register", f"{', '.join(PINNED_REGISTER)} in {REGISTER} = the values pinned in "
                       "engine/provenance.py", "yes", "yes" if same else "no")]
        return out

    def _ayah(self, surah: int, ayah: int) -> tuple[dict, list[dict]]:
        """Copies of one ayah and the checks on them. The ayah must exist if the source is trusted."""
        key, ok = (surah, ayah), self.trusted
        src = self.ayat[key] if ok else None
        text = src["text"].encode("utf-8") if src else None
        want = _sha(text)
        checks = [_check("source.text", "text given by the XML parser = the raw bytes at byte_start:byte_end",
                         want, _sha(src["raw"]) if src else None, ok)]
        rows = self.rows.get(key, [])
        blob, digest = rows[0] if len(rows) == 1 else (None, None)
        blob = blob if isinstance(blob, bytes) else None
        checks += [
            _check("index.text", "UTF-8 bytes of ayah.text_original = text in the XML (compared by sha256; exactly "
                   "one row for the reference)", want, _sha(blob), ok),
            _check("index.text_sha256", "the index's stored ayah.text_sha256 = sha256 of the text in the XML",
                   want, digest, ok)]
        copies = {"index": {"rows": len(rows), "text_sha256": _sha(blob), "stored_sha256": _show(digest)}}
        line = (f'<a id="ayah-{surah}-{ayah}"></a>{src["text"]} ﴿{str(ayah).translate(ARABIC_DIGITS)}﴾'
                .encode("utf-8")) if src else None
        for name, rel in (("surah_file", f"quran/surahs/{surah:03d}.md"), ("full_file", FULL_MD)):
            md = self.markdown(rel)
            hits = md["lines"].get(key, [])
            n, found = hits[0] if len(hits) == 1 else (None, None)
            checks += [
                _check(f"markdown.{name}.line", f"the whole line in {rel} (anchor, ayah text, ayah number) = the "
                       "same line written from the XML (compared by sha256; exactly one line with this anchor)",
                       _sha(line), _sha(found), ok),
                _check(f"markdown.{name}.sha256", f"sha256 of the bytes of {rel} = the value in {REGISTER}",
                       self.recorded.get(rel), md["sha256"]),
                _check(f"markdown.{name}.file", f"every byte of {rel} (basmala, copyright block and comments included) = "
                       f"the file {RENDERER} writes from the pinned XML files (compared by sha256)",
                       self.rendered.get(rel), md["sha256"], self.renderable)]
            copies[name] = {"path": rel, "line": n, "lines_with_anchor": len(hits), "line_sha256": _sha(found),
                            "file_sha256": md["sha256"]}
        return copies, checks

    # --- records ----------------------------------------------------------------------------------
    def base(self) -> dict:
        """The part of the evidence that does not depend on the ayah."""
        title = re.search(r"Tanzil Quran Text \(.*?, Version ([\d.]+)\)", self.notice or "")
        return {
            "source": {"file": QURAN_XML, "title": title and title.group(0), "version": title and title.group(1),
                       "sha256_computed": self.sha,
                       "sha256_pinned": {k: _show(v) for k, v in self.pins.items()}},
            "index": {"content_sha256_computed": self.content,
                      "content_sha256_lock": _show(self.lock.get("content_sha256")), "lock_file": LOCK_FILE},
            "versions": {"engine": __version__, "schema": INDEX_SCHEMA_VERSION,
                         "normalization": NORMALIZATION_VERSION},
            "attribution": {"note": "Quoted from the repository; no legal conclusion.", "tanzil_notice": self.notice,
                            "licenses_md": {"file": LICENCES, "line": self.licence_line, "text": PINNED_LICENCE_ROW},
                            "register": {"file": REGISTER, "id": REGISTER_ID, **PINNED_REGISTER}},
            "not_checked": list(NOT_CHECKED),
        }

    def exists(self, surah, ayah) -> bool:
        """False for a reference that cannot be, or is not in the source (unknown if the source is refused)."""
        if type(surah) is not int or type(ayah) is not int or not 1 <= surah <= SURAH_COUNT or ayah < 1:
            return False
        return not self.trusted or (surah, ayah) in self.ayat

    def ayah(self, surah: int, ayah: int) -> dict:
        """Text, place, copies and checks of one ayah, without the common part."""
        copies, checks = self._ayah(surah, ayah)
        src = self.ayat.get((surah, ayah))
        return {"ref": f"{surah}:{ayah}", "status": _status(self.checks + checks),
                "text_original": src and src["text"], "text_sha256": src and _sha(src["text"].encode("utf-8")),
                "location": src and src["location"], "copies": copies, "checks": checks}

    def record(self, surah: int, ayah: int) -> dict:
        if not self.exists(surah, ayah):
            raise ProvenanceError(f"no such ayah: {surah}:{ayah}")
        rec = self.ayah(surah, ayah)
        return {**rec, **self.base(), "checks": self.checks + rec["checks"]}

    def _rebuilt(self) -> str:
        """content_sha256 of an index built now, in a temporary folder, from the XML files under root. They and their
        source lock were verified before, so a failure here is one of the machine, not of the evidence."""
        try:
            temp = Path(tempfile.gettempdir()).resolve()
            for tree in (self.root.resolve(), Path(__file__).resolve().parent.parent):
                if temp.is_relative_to(tree):
                    raise ProvenanceError("the folder for temporary files is inside the repository; set TMPDIR to a "
                                          "folder outside it")
            with tempfile.TemporaryDirectory(prefix="quran-provenance-", dir=temp) as d:
                return build(Path(d) / "index.sqlite", self.root)["content_sha256"]
        except (BuildError, OSError, sqlite3.Error) as e:
            raise ProvenanceError(f"cannot build the temporary index for the comparison ({type(e).__name__}); is there "
                                  "free space for temporary files?") from e

    def verify_all(self) -> dict:
        """Every ayah of the source, plus: no ayah more or less in the index and in the Markdown files."""
        keys = list(self.ayat)
        checks = list(self.checks)
        surah_files = [f"quran/surahs/{s:03d}.md" for s in range(1, SURAH_COUNT + 1)]
        for name, found in (
                ("index", [k for k, rows in self.rows.items() for _ in rows]),
                ("markdown.surah_files", [k for rel in surah_files for k, hits in self.markdown(rel)["lines"].items()
                                          for _ in hits]),
                ("markdown.full_file", [k for k, hits in self.markdown(FULL_MD)["lines"].items() for _ in hits])):
            checks.append(_check(f"{name}.references", "the references, in order, = those of the XML (compared by "
                                 "sha256)", _sha(repr(keys).encode()), _sha(repr(found).encode()), self.trusted))
        locked = self._dict(self._json(SOURCE_LOCK), "files")  # the build refuses other values
        buildable = self.renderable and self.pins["source_lock"] == self.sha and \
            locked.get(Path(METADATA_XML).name) == self.meta_sha
        checks.append(_check("index.rebuilt", "digest of the index (words, normalised text, surah data, metadata; not the "
                             "full-text tables) = the digest of an index built now from the pinned XML files",
                             self._rebuilt() if buildable else None, self.content, buildable))
        differing = [rel for rel, digest in self.rendered.items() if _sha(self._read(rel)) != digest]
        checks.append(_check("generated.files", f"every file {RENDERER} writes under quran/ = the file in the tree, byte "
                             "for byte (number of files that differ)", 0, len(differing), self.renderable))
        extra = {p.relative_to(self.root).as_posix() for p in (self.root / SURAH_DIR).rglob("*")} - set(self.rendered)
        checks.append(_check("generated.no_extra_files", f"nothing else is in {SURAH_DIR}/ (number of other files, links "
                             "and folders)", 0, len(extra), self.renderable))
        failed, verified = [], 0
        for s, a in keys:
            bad = [c for c in self._ayah(s, a)[1] if c["result"] != PASS]
            verified += not bad
            if bad:
                failed.append({"ref": f"{s}:{a}", "checks": bad})
        # A changed file fails all its ayat; list the ayat whose own text or line differs first.
        failed.sort(key=lambda f: all(c["check"].startswith("markdown.") and not c["check"].endswith(".line")
                                      for c in f["checks"]))
        return {"status": FAILED if failed or not keys else _status(checks), "ayat_expected": AYAH_COUNT,
                "ayat_checked": len(keys), "ayat_with_all_copies_equal": verified, "ayat_failed": len(failed),
                "failures": failed[:MAX_LISTED], "failures_not_listed": max(0, len(failed) - MAX_LISTED),
                "checks": checks, **self.base()}

    def broken_search(self, error: Exception) -> dict:
        """The record when the search itself broke down on a damaged index."""
        checks = [*self.checks, _check("search.completed", "the search ran to its end on this index", "yes",
                                       f"unreadable: {type(error).__name__}")]
        return {"status": FAILED, "results_checked": 0, "results_verified": 0, "results_failed": 0,
                "checks": checks, "results": [], **self.base()}

    def report(self, response: dict) -> dict:
        """Re-verify every result of a search response (a mode of SHAPES) against the XML."""
        results = response.get("results") if isinstance(response, dict) else None
        if not isinstance(results, list):
            raise ProvenanceError("not a search response: no list of results")
        mode = response.get("mode")
        if not isinstance(mode, str) or mode not in SHAPES:
            raise ProvenanceError(f"this search mode is not covered; covered: {', '.join(SHAPES)}")
        keys, result_keys, match_keys = SHAPES[mode]
        total, offset = response.get("total_ayat"), response.get("offset")
        plausible = type(total) is int and type(offset) is int and offset >= 0 and \
            (offset + len(results) if results else 0) <= total <= AYAH_COUNT
        checks = [*self.checks, _check("response.total", "total_ayat is between offset + number of results "
                                       f"and {AYAH_COUNT} (whether it is right is not checked)", "yes",
                                       "yes" if plausible else "no"),
                  _check("response.fields", f"the response has exactly the fields of mode {mode}, a text as query, and "
                         "the engine's own notices, word for word", "yes",
                         "yes" if set(response) == keys and isinstance(response["query"], str)
                         and all(response[k] == v for k, v in NOTICES.items() if k in keys) else "no")]
        seen: set = set()
        out = [self._result(r, seen, result_keys, match_keys) for r in results]
        good = sum(r["status"] == VERIFIED for r in out)
        status = FAILED if _status(checks) != VERIFIED or good != len(out) else VERIFIED if out else NOTHING
        base = self.base()
        if mode in MODE_NOT_CHECKED:
            base["not_checked"].append(MODE_NOT_CHECKED[mode])
        query = response.get("query")
        return {"status": status, "claims": {"note": CLAIMS_NOTE, "mode": mode, "total_ayat": _show(total),
                                             "query": query if isinstance(query, str) else _show(query)},
                "results_checked": len(out), "results_verified": good, "results_failed": len(out) - good,
                "checks": checks, "results": out, **base}

    def _result(self, r, seen: set, keys: frozenset, match_keys: frozenset) -> dict:
        r = r if isinstance(r, dict) else {}
        s, a = r.get("surah"), r.get("ayah")
        exists = self.exists(s, a)
        checks = [_check("result.reference", "surah and ayah exist in the XML and ref says the same; no result twice",
                         "yes", "yes" if exists and r.get("ref") == f"{s}:{a}" and (s, a) not in seen else "no"),
                  _check("result.fields", "the result has exactly the fields of its mode", "yes",
                         "yes" if set(r) == keys else "no")]
        if not exists:
            return {"ref": f"{s}:{a}" if type(s) is int and type(a) is int else "(no reference)", "status": FAILED, "text_original": None, "checks": checks}
        seen.add((s, a))
        rec = self.ayah(s, a)
        text, ok = rec["text_original"], self.trusted
        checks += [
            _check("result.text", "UTF-8 bytes of the result's text_original = text in the XML (compared by sha256)",
                   rec["text_sha256"], _sha(_bytes(r.get("text_original"))), ok),
            _check("result.text_sha256", "the result's text_sha256 = sha256 of the text in the XML",
                   rec["text_sha256"], r.get("text_sha256"), ok),
            _check("result.matches", "at least one match, each with exactly the fields of its mode, and each "
                   "form_original = the XML text at start:end", "yes",
                   "yes" if ok and self._spans_ok(text, r.get("matches"), match_keys) else "no", ok)]
        checks += rec["checks"]
        return {**rec, "status": _status(self.checks + checks), "checks": checks}

    @staticmethod
    def _spans_ok(text: str, matches, keys: frozenset) -> bool:
        return isinstance(matches, list) and bool(matches) and all(
            isinstance(m, dict) and set(m) == keys and type(m.get("start")) is int and type(m.get("end")) is int
            and 0 <= m["start"] < m["end"] <= len(text) and m.get("form_original") == text[m["start"]:m["end"]]
            for m in matches)


def provenance(con: sqlite3.Connection, surah: int, ayah: int, root: Path = ROOT) -> dict:
    """The evidence record of one ayah. For many ayat, make one Evidence(con, root) and call record()."""
    return Evidence(con, root).record(surah, ayah)


def evidence_report(con: sqlite3.Connection, response: dict, root: Path = ROOT) -> dict:
    """Re-verify every result of a response of search.search, rank.rank_search or spelling.spelling_search, as returned
    and without added fields. Reference, text, sha256 and spans are compared with the XML. The rest is listed under
    ``not_checked``: above all, that the results belong to the query and that none is missing. Any other mode raises
    ProvenanceError."""
    return Evidence(con, root).report(response)


def _open(path: Path | None) -> sqlite3.Connection:
    """The index, read-only and unverified: a damaged or outdated one must give a FAILED record, not a refusal."""
    path = Path(path or ROOT / DEFAULT_INDEX).resolve()
    if not path.is_file():
        raise ProvenanceError("index not found (run: python3 -m engine.build_index)")
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def _search_report(con: sqlite3.Connection, query: str, mode: str, limit: int) -> dict:
    ev = Evidence(con)
    try:
        response = search(con, query, mode, limit)
    except SearchError:
        raise
    except (sqlite3.Error, TypeError, ValueError, LookupError, AttributeError) as e:
        return ev.broken_search(e)
    return ev.report(response)


def _print_checks(checks: list[dict]) -> None:
    for c in checks:
        print(f"  {c['result']:<7} {c['check']}: {c['compared']}")
        if c["result"] != PASS:
            print(f"          expected {c['expected']}\n          found    {c['found']}")


def _print(rep: dict) -> None:
    if "ayat_checked" in rep:
        print(f"{rep['status']}: {rep['ayat_with_all_copies_equal']} of {rep['ayat_expected']} ayat have equal "
              f"copies in the XML, the index and the Markdown files; {rep['ayat_failed']} failed")
        entries = rep["failures"]
    elif "results" in rep:
        print(f"{rep['status']}: {rep['results_verified']} of {rep['results_checked']} results verified "
              "(reference, text and match positions; not whether they answer the query)")
        entries = rep["results"]
    else:
        print(f"{rep['ref']} {rep['status']}")
        entries = []
        if rep["text_original"] is None:
            print("no text given: the source file is not the pinned one")
        else:
            loc = rep["location"]
            print(f"{rep['text_original']}\nsha256 {rep['text_sha256']}\n{rep['source']['file']} line {loc['line']}, "
                  f"bytes {loc['byte_start']}:{loc['byte_end']}, {loc['xpath']}")
    _print_checks(rep["checks"])
    for e in entries:
        print(f"{e['ref']} {e.get('status', FAILED)}")
        if e.get("text_original"):
            print(e["text_original"])
        _print_checks([c for c in e["checks"] if c["result"] != PASS])
    if rep.get("failures_not_listed"):
        print(f"... and {rep['failures_not_listed']} more failed ayat")
    reg = rep["attribution"]["register"]
    print(f"# Source: {reg['source_name']}, {reg['source_url']}; licence as pinned from {reg['file']}: "
          f"{reg['license']} ({reg['license_url']})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Source evidence for the Quran text returned by the engine.")
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("ref", nargs="?", help="surah:ayah, e.g. 2:255")
    what.add_argument("--all", action="store_true", help="verify every ayah")
    what.add_argument("--query", help="search, then re-verify every result")
    ap.add_argument("--mode", choices=MODES, default="word", help="search mode for --query")
    ap.add_argument("--limit", type=int, default=20, help=f"results for --query (0-{LIMIT_MAX})")
    ap.add_argument("--index", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    con = None
    try:
        m = re.fullmatch(r"([0-9]{1,3}):([0-9]{1,3})", args.ref or "")
        if args.ref is not None and not m:
            raise ProvenanceError("the reference must be surah:ayah, e.g. 2:255")
        con = _open(args.index)
        if args.all:
            rep = Evidence(con).verify_all()
        elif args.query is not None:
            rep = _search_report(con, args.query, args.mode, args.limit)
        else:
            rep = provenance(con, int(m[1]), int(m[2]))
    except (ProvenanceError, SearchError, sqlite3.Error) as e:
        print("ERROR:", e, file=sys.stderr)
        return 2
    finally:
        if con is not None:
            con.close()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        _print(rep)
    return 0 if rep["status"] == VERIFIED else 1


if __name__ == "__main__":
    sys.exit(main())
