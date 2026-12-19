#!/usr/bin/env python3
"""Detect duplicate copies in the library.

  * two content files with identical bytes (sha256) are an error: the same text
    must not be stored twice;
  * two OpenITI work definitions pointing at the same upstream version or the
    same destination are an error.
Exit code 1 on any duplicate.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
CONTENT_DIRS = ["quran", "aqeedah", "fiqh", "hadith", "tafsir", "seerah",
                "islamic-history", "scholars", "glossary"]
SKIP_NAMES = {"README.md"}  # navigation pages may legitimately share boilerplate


def main() -> int:
    errors: list[str] = []
    by_hash: dict[str, list[str]] = defaultdict(list)
    n = 0
    for d in CONTENT_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for f in sorted(base.rglob("*")):
            if f.is_file() and f.name not in SKIP_NAMES:
                n += 1
                by_hash[hashlib.sha256(f.read_bytes()).hexdigest()].append(str(f.relative_to(ROOT)))
    for digest, paths in by_hash.items():
        if len(paths) > 1:
            errors.append(f"identical files ({digest[:12]}): {', '.join(paths)}")
    works_file = ROOT / "sources" / "openiti-works.json"
    if works_file.exists():
        works = json.loads(works_file.read_text(encoding="utf-8"))
        for key in ("id", "openiti_version", "dest"):
            seen: dict[str, str] = {}
            for w in works:
                v = w.get(key)
                if v in seen:
                    errors.append(f"openiti-works.json: duplicate {key} {v!r} ({seen[v]} and {w.get('id')})")
                seen[v] = w.get("id")
    for e in errors:
        print("ERROR:", e)
    print(f"check_duplicates: {n} content files, {len(errors)} duplicate(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
