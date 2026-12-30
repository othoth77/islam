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

Downloads: https only (redirects too), at most MAX_BYTES per file. A transient network error (timeout, refused or
reset connection, unreachable, truncated body, HTTP 502/503/504) is tried again after a pause, at most ATTEMPTS times per file and
RETRIES_PER_RUN times per run, and every retry is printed. Everything else fails at once, HTTP 4xx, a file that
is too large and a wrong sha256 included: the hash is compared once, after the download, and never retried.

Usage: python3 scripts/verify_upstream.py [--cache DIR] [--offline]
  --offline  skip all downloads (only works found in --cache are verified;
             anything not verifiable is reported as an error)
"""
from __future__ import annotations

import argparse
import errno
import filecmp
import hashlib
import http.client
import json
import os
import queue
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)


MAX_BYTES = 64 * 1024 * 1024   # the largest pinned work is about 29 MB
TIMEOUT = 60.0                 # seconds without any data
ATTEMPT_SECONDS = 300.0        # one attempt at one file, everything included (DNS, redirects, headers, body)
ATTEMPTS = 3
PAUSES = (2.0, 8.0)            # seconds before attempts 2 and 3
RETRIES_PER_RUN = 10           # with the network down, the run must still end soon
TRANSIENT_HTTP = {502, 503, 504}
TRANSIENT_ERRNO = {errno.ETIMEDOUT, errno.ENETUNREACH, errno.ENETDOWN, errno.EHOSTUNREACH, errno.EHOSTDOWN}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Refused(Exception):
    """The download is not acceptable; trying again must not change that."""


class Truncated(Exception):
    """The connection ended before the announced number of bytes."""


def require_https(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise Refused(f"not an https URL: {url[:200]}")


class HttpsRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_https(newurl)
        fp.read = lambda *a: b""      # urllib would now read the whole body of the redirect, of any size
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def transient(exc: BaseException) -> bool:
    """True only for errors that say nothing about the file, only about the connection."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in TRANSIENT_HTTP
    if isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, BaseException):
        exc = exc.reason
    if isinstance(exc, socket.gaierror):
        return exc.errno == socket.EAI_AGAIN
    if isinstance(exc, ssl.SSLError):          # a bad certificate is not transient
        return isinstance(exc, ssl.SSLEOFError)
    return isinstance(exc, (TimeoutError, ConnectionError, http.client.IncompleteRead, Truncated)) \
        or (isinstance(exc, OSError) and exc.errno in TRANSIENT_ERRNO)


def describe(exc: BaseException) -> str:
    """One line; server-supplied text is escaped, so it cannot write control characters to a terminal or CI log."""
    return f"{type(exc).__name__}: {ascii(str(exc))[1:-1][:200]}"


class Downloader:
    def __init__(self, opener=None, sleep=time.sleep, clock=time.monotonic):
        self.opener = opener or urllib.request.build_opener(HttpsRedirects)
        self.sleep, self.clock = sleep, clock
        self.retries_left = RETRIES_PER_RUN

    def _once(self, url: str) -> bytes:
        end = self.clock() + ATTEMPT_SECONDS
        req = urllib.request.Request(url, headers={"User-Agent": "islam-repo-verify/1.0"})
        with self.opener.open(req, timeout=TIMEOUT) as r:
            announced = r.headers.get("Content-Length") or ""
            want = int(announced) if announced.isascii() and announced.isdigit() else None
            if want is not None and want > MAX_BYTES:
                raise Refused(f"{want} bytes announced, limit {MAX_BYTES}")
            data = bytearray()
            while chunk := r.read1(1 << 16):     # read1: returns after one socket read, so the clock is checked
                data += chunk
                if len(data) > MAX_BYTES:
                    raise Refused(f"more than {MAX_BYTES} bytes")
                if self.clock() > end:
                    raise TimeoutError(f"not complete after {ATTEMPT_SECONDS:.0f} s")
        if want is not None and len(data) < want:   # read1() does not report this by itself
            raise Truncated(f"{len(data)} of {want} bytes")
        return bytes(data)

    def _bounded(self, url: str) -> bytes:
        """_once in a thread, given up after ATTEMPT_SECONDS: a socket timeout restarts with every byte, so a server
        that trickles its headers would otherwise not end. A thread given up holds one connection until the server
        stops or the script exits."""
        done: queue.SimpleQueue = queue.SimpleQueue()

        def work() -> None:
            try:
                done.put((self._once(url), None))
            except BaseException as exc:  # noqa: BLE001 - raised again below, in the caller's thread
                done.put((None, exc))
        threading.Thread(target=work, daemon=True).start()
        try:
            data, exc = done.get(timeout=ATTEMPT_SECONDS)
        except queue.Empty:
            raise TimeoutError(f"no complete answer after {ATTEMPT_SECONDS:g} s") from None
        if exc is not None:
            raise exc
        return data

    def fetch(self, name: str, url: str) -> bytes:
        require_https(url)
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return self._bounded(url)
            except Exception as exc:  # noqa: BLE001
                if isinstance(exc, urllib.error.HTTPError):
                    exc.close()     # it holds the connection
                if attempt == ATTEMPTS or self.retries_left <= 0 or not transient(exc):
                    raise
                self.retries_left -= 1
                pause = PAUSES[attempt - 1]
                print(f"RETRY {name}: attempt {attempt} of {ATTEMPTS} failed ({describe(exc)}); "
                      f"next in {pause:.0f} s", flush=True)
            self.sleep(pause)
        raise AssertionError("unreachable")


def plain_name(name: object) -> bool:
    """openiti_file is joined to the cache and to a scratch folder and must not lead out of them."""
    return isinstance(name, str) and name not in ("", ".", "..") and "\0" not in name and Path(name).name == name


def main(argv: list[str] | None = None, downloader: Downloader | None = None) -> int:
    ap = argparse.ArgumentParser(description="Re-derive every published imported text from its pinned upstream file.",
                                 allow_abbrev=False)
    ap.add_argument("--cache", type=Path, default=None, metavar="DIR")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)
    cache, offline = args.cache, args.offline
    fetch = (downloader or Downloader()).fetch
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
        ids = []
        for w in published:
            want = w["upstream_sha256"]
            data = None
            if not plain_name(w["openiti_file"]):
                errors.append(f"{w['id']}: openiti_file is not a plain file name: {w['openiti_file']!r}")
                continue
            if cache and (cache / w["openiti_file"]).is_file():
                b = (cache / w["openiti_file"]).read_bytes()
                data = b if sha(b) == want else None
            if data is None and not offline:
                url = reg[w["id"]]["provenance_detail"]["pinned_url"]
                try:
                    data = fetch(w["id"], url)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{w['id']}: download failed: {describe(exc)}")
                    continue
            if data is None:
                errors.append(f"{w['id']}: upstream file not available (offline, not in cache)")
                continue
            if sha(data) != want:
                errors.append(f"{w['id']}: pinned upstream sha256 {sha(data)} != recorded {want}")
                continue
            (src / w["openiti_file"]).write_bytes(data)
            ids.append(w["id"])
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
            if not plain_name(w["openiti_file"]):
                errors.append(f"{w['id']} (quarantined): openiti_file is not a plain file name: {w['openiti_file']!r}")
                continue
            ok = bool(cache and (cache / w["openiti_file"]).is_file()
                      and sha((cache / w["openiti_file"]).read_bytes()) == want)
            if not ok and not offline:
                try:
                    ok = sha(fetch(w["id"], reg[w["id"]]["provenance_detail"]["pinned_url"])) == want
                    if not ok:
                        errors.append(f"{w['id']} (quarantined): pinned upstream file no longer matches recorded sha256")
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{w['id']} (quarantined): download failed: {describe(exc)}")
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
                got = sha(fetch(f"tanzil {name}", url))
            except Exception as exc:  # noqa: BLE001
                errors.append(f"tanzil {name}: download failed: {describe(exc)}")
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
