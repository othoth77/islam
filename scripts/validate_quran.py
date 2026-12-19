#!/usr/bin/env python3
"""Validate the Quran Markdown against its authoritative source files.

Hafs (quran/surahs/*.md, quran/quran-full.md) is checked against
quran/metadata/source/tanzil-quran-uthmani-v1.1.xml:
  * source files match the sha256 pinned in source-lock.json
  * exactly 114 surahs and 6,236 ayat (Kufi count)
  * no missing, duplicate or out-of-order ayah identifiers
  * every ayah's text is byte-identical to the source
  * the Tanzil copyright notice is present in every derived file

Other riwayat (quran/riwayat/<name>/) are checked against their own source
listed in quran/riwayat/<name>/manifest.json, with their own expected counts.
Exit code 1 on any failure.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "quran" / "metadata" / "source"
LINE_RE = re.compile(r'^<a id="ayah-(\d+)-(\d+)"></a>(.*) ﴿([٠-٩]+)﴾$')
AR = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
NOTICE_MARK = "Tanzil Quran Text (Uthmani, Version 1.1)"

errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_md(path: Path) -> list[tuple[int, int, str]]:
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith('<a id="ayah-'):
            m = LINE_RE.match(line)
            if not m:
                err(f"{path}:{n}: malformed ayah line")
                continue
            s, a, text, num = int(m[1]), int(m[2]), m[3], int(m[4].translate(AR))
            if num != a:
                err(f"{path}:{n}: ayah marker {num} != id {a}")
            out.append((s, a, text))
    return out


def check_sequence(items, expected_counts: dict[int, int], label: str) -> None:
    seen = set()
    for s, a, _ in items:
        if (s, a) in seen:
            err(f"{label}: duplicate ayah id {s}:{a}")
        seen.add((s, a))
    for s, cnt in expected_counts.items():
        for a in range(1, cnt + 1):
            if (s, a) not in seen:
                err(f"{label}: missing ayah {s}:{a}")
    extra = {k for k in seen if k[0] not in expected_counts or k[1] > expected_counts[k[0]]}
    for s, a in sorted(extra):
        err(f"{label}: unexpected ayah {s}:{a}")


def validate_hafs() -> None:
    lock = json.loads((ROOT / "quran/metadata/source-lock.json").read_text())
    for name, digest in lock.items():
        p = SRC / name
        if not p.exists():
            err(f"source missing: {p}")
        elif sha(p) != digest:
            err(f"source modified: {p} sha256 != source-lock.json")
    root = ET.parse(SRC / "tanzil-quran-uthmani-v1.1.xml").getroot()
    ref = {}
    counts = {}
    for sura in root.findall("sura"):
        s = int(sura.get("index"))
        ayat = sura.findall("aya")
        counts[s] = len(ayat)
        for aya in ayat:
            ref[(s, int(aya.get("index")))] = aya.get("text")
    if len(counts) != 114:
        err(f"source has {len(counts)} surahs, expected 114")
    if len(ref) != 6236:
        err(f"source has {len(ref)} ayat, expected 6236")

    surah_files = sorted((ROOT / "quran/surahs").glob("[0-9][0-9][0-9].md"))
    if len(surah_files) != 114:
        err(f"quran/surahs has {len(surah_files)} surah files, expected 114")
    all_items = []
    for f in surah_files:
        s_expected = int(f.stem)
        items = parse_md(f)
        if any(s != s_expected for s, _, _ in items):
            err(f"{f}: contains ayat of another surah")
        if NOTICE_MARK not in f.read_text(encoding="utf-8"):
            err(f"{f}: Tanzil copyright notice missing")
        all_items += items
    check_sequence(all_items, counts, "quran/surahs")
    for s, a, text in all_items:
        if ref.get((s, a)) != text:
            err(f"quran/surahs: text of {s}:{a} differs from Tanzil source")

    full = ROOT / "quran/quran-full.md"
    full_items = parse_md(full)
    if NOTICE_MARK not in full.read_text(encoding="utf-8"):
        err(f"{full}: Tanzil copyright notice missing")
    check_sequence(full_items, counts, "quran-full.md")
    if [(s, a) for s, a, _ in full_items] != sorted(ref):
        err("quran-full.md: ayat not in canonical order")
    for s, a, text in full_items:
        if ref.get((s, a)) != text:
            err(f"quran-full.md: text of {s}:{a} differs from Tanzil source")
    print(f"hafs: {len(surah_files)} surah files, {len(all_items)} ayat checked against source")


def validate_riwayat() -> None:
    base = ROOT / "quran/riwayat"
    for manifest in sorted(base.glob("*/manifest.json")):
        d = manifest.parent
        m = json.loads(manifest.read_text(encoding="utf-8"))
        if m.get("status") == "not-imported" or m.get("alias_of"):
            print(f"{d.name}: {m.get('status', 'alias')} — skipped")
            continue
        src = d / m["source_file"]
        if not src.exists() or sha(src) != m["source_sha256"]:
            err(f"{d.name}: source file missing or sha256 mismatch")
            continue
        ref = {(int(r["surah"]), int(r["ayah"])): r["text"]
               for r in json.loads(src.read_text(encoding="utf-8"))}
        counts: dict[int, int] = {}
        for s, a in ref:
            counts[s] = max(counts.get(s, 0), a)
        if len(counts) != 114:
            err(f"{d.name}: {len(counts)} surahs, expected 114")
        if len(ref) != m["expected_ayah_count"]:
            err(f"{d.name}: {len(ref)} ayat, expected {m['expected_ayah_count']}")
        items = []
        files = sorted((d / "surahs").glob("[0-9][0-9][0-9].md"))
        if len(files) != 114:
            err(f"{d.name}: {len(files)} surah files, expected 114")
        for f in files:
            items += parse_md(f)
        check_sequence(items, counts, d.name)
        for s, a, text in items:
            if ref.get((s, a)) != text:
                err(f"{d.name}: text of {s}:{a} differs from its source")
        print(f"{d.name}: {len(files)} surah files, {len(items)} ayat checked against its source")


def main() -> int:
    validate_hafs()
    validate_riwayat()
    for e in errors[:200]:
        print("ERROR:", e)
    if errors:
        print(f"{len(errors)} error(s)")
        return 1
    print("validate_quran: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
