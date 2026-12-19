#!/usr/bin/env python3
"""Check source attribution and licence compliance against sources/source-register.json.

  * every register entry has the required fields and allowed values
  * imported works have a redistributable licence, an existing path, and
    files whose sha256 matches the register (detects silent edits)
  * every content file in the library is covered by exactly one register entry
    (no unattributed text)
Exit code 1 on any failure.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "sources" / "source-register.json"
CONTENT_DIRS = ["quran", "aqeedah", "fiqh", "hadith", "tafsir", "seerah",
                "islamic-history", "scholars", "glossary"]
REQUIRED = ["id", "title_ar", "title_en", "author", "category", "work_type",
            "source_name", "source_url", "license", "redistribution", "status", "paths"]
STATUS = {"imported-verified", "imported-pending-review", "editorial", "not-imported"}
REDIST_OK = {"allowed", "allowed-verbatim", "allowed-noncommercial"}
REDIST = REDIST_OK | {"not-allowed", "unknown"}
WORK_TYPES = {"original", "translation", "commentary", "edition", "dataset", "editorial"}
# Project-written navigation files; they carry no third-party text.
NAV_NAMES = {"README.md"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    errors: list[str] = []
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    entries = reg["works"]
    ids = set()
    covered: dict[Path, str] = {}
    imported = 0
    for e in entries:
        eid = e.get("id", "?")
        for k in REQUIRED:
            if k not in e or e[k] in ("", None):
                errors.append(f"{eid}: missing field '{k}'")
        if eid in ids:
            errors.append(f"{eid}: duplicate id")
        ids.add(eid)
        if e.get("status") not in STATUS:
            errors.append(f"{eid}: bad status {e.get('status')}")
        if e.get("redistribution") not in REDIST:
            errors.append(f"{eid}: bad redistribution {e.get('redistribution')}")
        if e.get("work_type") not in WORK_TYPES:
            errors.append(f"{eid}: bad work_type {e.get('work_type')}")
        if e.get("status") == "not-imported":
            continue
        if e.get("status") != "editorial":
            imported += 1
            if e.get("redistribution") not in REDIST_OK:
                errors.append(f"{eid}: imported but redistribution is {e.get('redistribution')}")
        for rel in e.get("paths", []):
            p = ROOT / rel
            if not p.exists():
                errors.append(f"{eid}: path does not exist: {rel}")
                continue
            files = [p] if p.is_file() else [x for x in p.rglob("*") if x.is_file()]
            for f in files:
                if f in covered and covered[f] != eid:
                    errors.append(f"{f.relative_to(ROOT)}: claimed by {covered[f]} and {eid}")
                covered[f] = eid
        for rel, digest in e.get("sha256", {}).items():
            p = ROOT / rel
            if not p.exists() or sha(p) != digest:
                errors.append(f"{eid}: sha256 mismatch or missing file {rel}")
    for d in CONTENT_DIRS:
        for f in (ROOT / d).rglob("*"):
            if f.is_file() and f.name not in NAV_NAMES and f not in covered:
                errors.append(f"unregistered content file: {f.relative_to(ROOT)}")
    for e in errors:
        print("ERROR:", e)
    print(f"check_sources: {len(entries)} register entries, {imported} imported works, "
          f"{len(covered)} files covered, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
