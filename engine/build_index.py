# SPDX-License-Identifier: MIT
"""Build the derived SQLite search index from the canonical Quran source.

    python3 -m engine.build_index                 # build build/quran-index.sqlite (+ .manifest.json)
    python3 -m engine.build_index --check         # build to a temp dir, compare with engine/index-lock.json
    python3 -m engine.build_index --out PATH      # build elsewhere (outside the repository or under build/)
    python3 -m engine.build_index --update-lock   # rewrite engine/index-lock.json (only after review)

Guarantees:
* The canonical XML is only read. Its sha256 must equal both the value pinned in the engine and
  quran/metadata/source-lock.json, or the build stops before reading it.
* 114 surahs and 6,236 ayat, each surah's ayah count equal to Tanzil's quran-data.xml, ayah numbers
  contiguous from 1, no duplicates.
* Each ayah is stored verbatim (text_original) with its sha256; each token stores its character span
  in the verbatim ayah, so every hit maps back to the original text.
* The build is deterministic: the same inputs give the same content_sha256 (and, with the same SQLite
  version, the same file bytes). Output goes to a temporary file and is moved into place atomically.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from . import (AYAH_COUNT, DEFAULT_INDEX, INDEX_SCHEMA_VERSION, METADATA_XML, QURAN_XML,  # noqa: E402
               QURAN_XML_SHA256, ROOT, SOURCE_LOCK, SURAH_COUNT, __version__)
from .normalize import NORMALIZATION_VERSION, exact_form, tokens  # noqa: E402

LOCK_FILE = "engine/index-lock.json"
WORDCHARS = re.compile(r"[^\W_]+")

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE surah (
    number INTEGER PRIMARY KEY, name_ar TEXT NOT NULL, name_translit TEXT NOT NULL, name_en TEXT NOT NULL,
    revelation TEXT NOT NULL, revelation_order INTEGER NOT NULL, ayah_count INTEGER NOT NULL,
    bismillah_original TEXT  -- verbatim 'bismillah' attribute of ayah 1 in the source XML (not an ayah)
);
CREATE TABLE ayah (
    id INTEGER PRIMARY KEY,               -- 1..6236 in mushaf order
    surah INTEGER NOT NULL REFERENCES surah(number),
    ayah INTEGER NOT NULL,
    text_original TEXT NOT NULL,          -- verbatim from the canonical XML; never normalised
    text_sha256 TEXT NOT NULL,            -- sha256 of text_original (UTF-8)
    UNIQUE (surah, ayah)
);
CREATE TABLE token (                      -- DERIVED: whitespace tokens of text_original
    ayah_id INTEGER NOT NULL REFERENCES ayah(id),
    idx INTEGER NOT NULL,                 -- 0-based token position in the ayah
    start INTEGER NOT NULL, end INTEGER NOT NULL,   -- text_original[start:end] == form_original
    form_original TEXT NOT NULL,
    form_strict TEXT NOT NULL,            -- engine.normalize level 'strict' (hamza kept); '' for marks
    form_loose TEXT NOT NULL,             -- engine.normalize level 'loose' (hamza ignored); '' for marks
    kind TEXT NOT NULL CHECK (kind IN ('word', 'mark')),
    PRIMARY KEY (ayah_id, idx)
);
CREATE INDEX token_strict ON token(form_strict);
CREATE INDEX token_loose ON token(form_loose);
CREATE TABLE ayah_norm (                  -- DERIVED: normalised words of each ayah, space-joined
    ayah_id INTEGER PRIMARY KEY REFERENCES ayah(id),
    text_strict TEXT NOT NULL,
    text_loose TEXT NOT NULL,
    text_marks TEXT NOT NULL              -- text_original in NFD with canonical mark order (exact search)
);
CREATE VIRTUAL TABLE ayah_fts USING fts5(
    text_strict, text_loose, text_marks UNINDEXED, content='ayah_norm', content_rowid='ayah_id',
    tokenize='unicode61 remove_diacritics 0'
);
"""


class BuildError(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_sources(root: Path) -> tuple[bytes, bytes]:
    """Read and verify the canonical XML and the Tanzil metadata. Raises BuildError on any mismatch."""
    lock = json.loads((root / SOURCE_LOCK).read_text(encoding="utf-8"))["files"]
    qx = (root / QURAN_XML).read_bytes()
    mx = (root / METADATA_XML).read_bytes()
    got = sha256_bytes(qx)
    if got != QURAN_XML_SHA256:
        raise BuildError(f"{QURAN_XML}: sha256 {got} != pinned {QURAN_XML_SHA256}")
    if lock.get(Path(QURAN_XML).name) != got:
        raise BuildError(f"{QURAN_XML}: sha256 differs from {SOURCE_LOCK}")
    if lock.get(Path(METADATA_XML).name) != sha256_bytes(mx):
        raise BuildError(f"{METADATA_XML}: sha256 differs from {SOURCE_LOCK}")
    return qx, mx


def parse(qx: bytes, mx: bytes) -> tuple[list[dict], list[tuple[int, int, str]]]:
    meta = {}
    for s in ET.fromstring(mx).iter("sura"):
        meta[int(s.get("index"))] = s
    surahs, ayat = [], []
    for su in ET.fromstring(qx).iter("sura"):
        n = int(su.get("index"))
        if n in {s["number"] for s in surahs}:
            raise BuildError(f"duplicate surah {n}")
        m = meta.get(n)
        if m is None:
            raise BuildError(f"surah {n} missing from metadata")
        items = list(su.iter("aya"))
        nums = [int(a.get("index")) for a in items]
        if nums != list(range(1, len(nums) + 1)):
            raise BuildError(f"surah {n}: ayah numbers not contiguous from 1")
        if len(nums) != int(m.get("ayas")):
            raise BuildError(f"surah {n}: {len(nums)} ayat, metadata says {m.get('ayas')}")
        surahs.append({"number": n, "name_ar": su.get("name") or m.get("name"), "name_translit": m.get("tname"),
                       "name_en": m.get("ename"), "revelation": m.get("type"),
                       "revelation_order": int(m.get("order")), "ayah_count": len(nums),
                       "bismillah_original": items[0].get("bismillah") if items else None})
        for a in items:
            text = a.get("text")
            if not text or text != text.strip():
                raise BuildError(f"{n}:{a.get('index')}: empty text or surrounding whitespace")
            ayat.append((n, int(a.get("index")), text))
    if [s["number"] for s in surahs] != list(range(1, SURAH_COUNT + 1)):
        raise BuildError(f"expected surahs 1..{SURAH_COUNT}, got {len(surahs)}")
    if len(ayat) != AYAH_COUNT:
        raise BuildError(f"expected {AYAH_COUNT} ayat, got {len(ayat)}")
    return surahs, ayat


def tanzil_notice(qx: bytes) -> str:
    """The copyright block exactly as Tanzil ships it in the source XML (required in derived files)."""
    m = re.search(r"<!--(.*?)-->", qx.decode("utf-8"), re.S)
    if not m or "Tanzil" not in m.group(1):
        raise BuildError("Tanzil copyright block not found in the source")
    return m.group(1).strip("\n")


def ayah_text_digest(rows) -> str:
    """sha256 over (surah, ayah, verbatim text) of every ayah in mushaf order: "s:a<TAB>text<LF>" each."""
    h = hashlib.sha256()
    for s, a, t in rows:
        h.update(f"{s}:{a}\t{t}\n".encode("utf-8"))
    return h.hexdigest()


def content_digest(con: sqlite3.Connection) -> str:
    """sha256 over the schema (every CREATE statement, FTS definition included) and a canonical
    serialisation of every non-FTS table. Independent of SQLite's file layout."""
    h = hashlib.sha256()
    for (sql,) in con.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL "
                              "AND name NOT LIKE 'ayah_fts_%' ORDER BY type, name"):
        h.update(sql.encode())
        h.update(b"\n")
    for table, order in (("meta", "key"), ("surah", "number"), ("ayah", "id"),
                         ("token", "ayah_id, idx"), ("ayah_norm", "ayah_id")):
        for row in con.execute(f"SELECT * FROM {table} ORDER BY {order}"):  # noqa: S608 (fixed names)
            h.update(json.dumps([table, *row], ensure_ascii=False, separators=(",", ":")).encode())
            h.update(b"\n")
    return h.hexdigest()


def build(out: Path, root: Path = ROOT) -> dict:
    """Build the index at ``out``. Returns the manifest (also written next to the index)."""
    out = Path(os.path.abspath(out))           # absolute, symbolic links not yet followed
    root = root.resolve()
    manifest_path = out.with_suffix(".manifest.json")
    for target in (out, manifest_path):
        if target.is_symlink():
            raise BuildError(f"refusing to write through a symbolic link: {target}")
        real = target.resolve()
        if real.is_relative_to(root) and not real.is_relative_to(root / "build"):
            raise BuildError(f"refusing to write inside the repository outside build/: {target}")
    out = out.parent.resolve() / out.name
    manifest_path = out.with_suffix(".manifest.json")
    qx, mx = read_sources(root)
    surahs, ayat = parse(qx, mx)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix=".quran-index-", dir=out.parent))  # private (0700) directory
    tmp = tmpdir / "index.sqlite"
    try:
        con = sqlite3.connect(tmp)
        con.execute("PRAGMA page_size = 4096")
        con.executescript(SCHEMA)
        meta = {"engine_version": __version__, "schema_version": str(INDEX_SCHEMA_VERSION),
                "normalization_version": str(NORMALIZATION_VERSION), "source_path": QURAN_XML,
                "source_sha256": QURAN_XML_SHA256, "metadata_path": METADATA_XML,
                "metadata_sha256": sha256_bytes(mx), "derived_notice": (
                    "Tables token, ayah_norm and ayah_fts are derived search data. Only ayah.text_original "
                    "is Quran text; it is a verbatim copy of the Tanzil Quran Text (Uthmani, Version 1.1), "
                    "CC BY 3.0, verbatim copies only, https://tanzil.net. The Tanzil copyright block is in "
                    "meta key tanzil_notice."), "tanzil_notice": tanzil_notice(qx),
                "ayah_text_sha256": ayah_text_digest(ayat)}
        con.executemany("INSERT INTO meta VALUES (?, ?)", sorted(meta.items()))
        con.executemany("INSERT INTO surah VALUES (:number, :name_ar, :name_translit, :name_en, :revelation, "
                        ":revelation_order, :ayah_count, :bismillah_original)", surahs)
        n_tokens = n_words = 0
        for i, (s, a, text) in enumerate(ayat, 1):
            con.execute("INSERT INTO ayah VALUES (?, ?, ?, ?, ?)", (i, s, a, text, sha256_bytes(text.encode())))
            toks = tokens(text)
            con.executemany("INSERT INTO token VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            [(i, j, *t) for j, t in enumerate(toks)])
            words = [(st, lo) for _, _, _, st, lo, kind in toks if kind == "word"]
            for st, lo in words:
                if not (WORDCHARS.fullmatch(st) and WORDCHARS.fullmatch(lo)):
                    raise BuildError(f"{s}:{a}: normalised word {st!r} contains a separator character")
            con.execute("INSERT INTO ayah_norm VALUES (?, ?, ?, ?)",
                        (i, " ".join(w[0] for w in words), " ".join(w[1] for w in words), exact_form(text)[0]))
            n_tokens += len(toks)
            n_words += len(words)
        con.execute("INSERT INTO ayah_fts(ayah_fts) VALUES ('rebuild')")
        con.commit()
        digest = content_digest(con)
        con.execute("VACUUM")
        con.close()
        os.chmod(tmp, 0o644)
        os.replace(tmp, out)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    manifest = {
        "engine_version": __version__, "schema_version": INDEX_SCHEMA_VERSION,
        "normalization_version": NORMALIZATION_VERSION,
        "source": {"path": QURAN_XML, "sha256": QURAN_XML_SHA256},
        "metadata": {"path": METADATA_XML, "sha256": sha256_bytes(mx)},
        "counts": {"surahs": len(surahs), "ayat": len(ayat), "tokens": n_tokens, "words": n_words,
                   "marks": n_tokens - n_words},
        "ayah_text_sha256": meta["ayah_text_sha256"],
        "content_sha256": digest,
        "file_sha256": sha256_bytes(out.read_bytes()),
        "sqlite_version": sqlite3.sqlite_version,
    }
    _atomic_write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    return manifest


def _atomic_write(path: Path, text: str) -> None:
    """Write via a new temporary file and os.replace (which replaces a link, never its target)."""
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(tmp, 0o666 & ~umask)  # same mode as a normally created file (mkstemp uses 0600)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


LOCK_KEYS = ("schema_version", "normalization_version", "source", "metadata", "counts", "ayah_text_sha256",
             "content_sha256")


def compare_lock(manifest: dict, root: Path = ROOT) -> list[str]:
    lock = json.loads((root / LOCK_FILE).read_text(encoding="utf-8"))
    return [f"{k}: built {manifest[k]!r} != lock {lock.get(k)!r}" for k in LOCK_KEYS if manifest[k] != lock.get(k)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=None, help=f"index path (default {DEFAULT_INDEX})")
    ap.add_argument("--check", action="store_true", help="build in a temp dir and compare with the lock")
    ap.add_argument("--update-lock", action="store_true", help="rewrite engine/index-lock.json")
    args = ap.parse_args(argv)
    try:
        if args.check:
            with tempfile.TemporaryDirectory() as d:
                m = build(Path(d) / "quran-index.sqlite")
            diffs = compare_lock(m)
            for x in diffs:
                print("ERROR:", x)
            print(f"build_index --check: content_sha256 {m['content_sha256'][:16]}..., "
                  f"{m['counts']['surahs']} surahs, {m['counts']['ayat']} ayat, {len(diffs)} difference(s)")
            return 1 if diffs else 0
        out = args.out or (ROOT / DEFAULT_INDEX)
        m = build(out)
        if args.update_lock:
            lock = {"note": "Expected result of engine/build_index.py. Change only together with a reviewed "
                            "change to the engine or its normalisation rules.", **{k: m[k] for k in LOCK_KEYS}}
            _atomic_write(ROOT / LOCK_FILE, json.dumps(lock, ensure_ascii=False, indent=1) + "\n")
        print(f"built {out}: {m['counts']}, content_sha256 {m['content_sha256'][:16]}...")
        return 0
    except BuildError as e:
        print("ERROR:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
