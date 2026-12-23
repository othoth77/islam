#!/usr/bin/env python3
"""Re-derive every published imported text from its pinned upstream file.

For each published OpenITI work: fetch the file at its pinned commit (or take it
from --cache DIR when the sha256 matches), check the sha256, run the importer
into a scratch directory and require the result to equal the committed files
byte for byte (every file in the work folder, README included). Also re-download
the Tanzil sources with the recorded options and compare them with the lock.

For quarantined works it checks that the pinned upstream file still resolves to
the recorded sha256, so the preserved evidence stays reproducible.

This catches hand edits, invented passages or grades, truncation and text moved
between works, even when the register hashes were regenerated afterwards.

Usage: python3 scripts/verify_upstream.py [--cache DIR] [--offline]
  --offline  skip all downloads (only works found in --cache are verified;
             anything not verifiable is reported as an error)
"""
from __future__ import annotations

import filecmp
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "islam-repo-verify/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> int:
    argv = sys.argv[1:]
    cache = Path(argv[argv.index("--cache") + 1]) if "--cache" in argv else None
    offline = "--offline" in argv
    errors: list[str] = []
    reg = {w["id"]: w for w in json.loads((ROOT / "sources/source-register.json").read_text(encoding="utf-8"))["works"]}
    works = json.loads((ROOT / "sources/openiti-works.json").read_text(encoding="utf-8"))
    published = [w for w in works if reg.get(w["id"], {}).get("publication") == "published"]
    tmp = Path(tempfile.mkdtemp(prefix="islam-verify-"))
    try:
        src = tmp / "src"
        src.mkdir()
        (tmp / "sources").mkdir()
        for n in ("openiti-works.json", "rights-assessments.json"):
            shutil.copy(ROOT / "sources" / n, tmp / "sources" / n)
        for w in published:
            want = w["upstream_sha256"]
            data = None
            if cache and (cache / w["openiti_file"]).is_file():
                b = (cache / w["openiti_file"]).read_bytes()
                data = b if sha(b) == want else None
            if data is None and not offline:
                url = reg[w["id"]]["provenance_detail"]["pinned_url"]
                try:
                    data = fetch(url)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{w['id']}: download failed: {exc}")
                    continue
            if data is None:
                errors.append(f"{w['id']}: upstream file not available (offline, not in cache)")
                continue
            if sha(data) != want:
                errors.append(f"{w['id']}: pinned upstream sha256 {sha(data)} != recorded {want}")
                continue
            (src / w["openiti_file"]).write_bytes(data)
        ids = [w["id"] for w in published if (src / w["openiti_file"]).exists()]
        if ids:
            r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "import_openiti.py"), str(src), "--only", *ids],
                               env=dict(os.environ, ISLAM_ROOT=str(tmp)), capture_output=True, text=True)
            if r.returncode:
                errors.append("importer failed: " + (r.stdout + r.stderr)[-500:])
        for w in published:
            if w["id"] not in ids:
                continue
            a, b = tmp / w["dest"], ROOT / w["dest"]
            fa = {p.relative_to(a) for p in a.rglob("*") if p.is_file()} if a.exists() else set()
            fb = {p.relative_to(b) for p in b.rglob("*") if p.is_file()} if b.exists() else set()
            for rel in sorted(fa ^ fb):
                errors.append(f"{w['id']}: file {'missing from repo' if rel in fa else 'not produced by importer'}: {rel}")
            for rel in sorted(fa & fb):
                if not filecmp.cmp(a / rel, b / rel, shallow=False):
                    errors.append(f"{w['id']}: {w['dest']}/{rel} differs from re-import of the pinned upstream file")
        verified = len(ids)
        # Quarantined works: the preserved evidence must still resolve (pinned file == recorded sha256).
        evidence_ok = 0
        quarantined = [w for w in works if reg.get(w["id"], {}).get("publication") == "quarantined"]
        for w in quarantined:
            want = w["upstream_sha256"]
            ok = bool(cache and (cache / w["openiti_file"]).is_file()
                      and sha((cache / w["openiti_file"]).read_bytes()) == want)
            if not ok and not offline:
                try:
                    ok = sha(fetch(reg[w["id"]]["provenance_detail"]["pinned_url"])) == want
                    if not ok:
                        errors.append(f"{w['id']} (quarantined): pinned upstream file no longer matches recorded sha256")
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{w['id']} (quarantined): download failed: {exc}")
            if not ok and offline:
                errors.append(f"{w['id']} (quarantined): pinned evidence not verifiable (offline, not in cache)")
            evidence_ok += ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if offline:
        print("tanzil: skipped (--offline)")
    else:
        lock = json.loads((ROOT / "quran/metadata/source-lock.json").read_text(encoding="utf-8"))
        for name, url in lock["download"].items():
            try:
                got = sha(fetch(url))
            except Exception as exc:  # noqa: BLE001
                errors.append(f"tanzil {name}: download failed: {exc}")
                continue
            if got != lock["files"][name]:
                errors.append(f"tanzil {name}: tanzil.net serves {got}, lock says {lock['files'][name]}")
            local = sha((ROOT / "quran/metadata/source" / name).read_bytes())
            if local != got:
                errors.append(f"tanzil {name}: repository file {local} != tanzil.net {got}")
    for e in errors:
        print("ERROR:", e)
    print(f"verify_upstream: {verified}/{len(published)} published works re-derived from pinned upstream; "
          f"{evidence_ok}/{len(quarantined)} quarantined works' pinned evidence resolves; {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
