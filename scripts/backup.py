#!/usr/bin/env python3
"""Back up this repository to one full-history git bundle, and prove that it restores.

    python3 scripts/backup.py create <dir>          # -> <dir>/islam-<UTC time>/islam.bundle + islam.manifest.json
    python3 scripts/backup.py verify <bundle>       # manifest, sha256, ref list, no missing base commit (about 1 s)
    python3 scripts/backup.py restore-test <bundle> # restore into a temp dir, compare every ref, run the validators

What is saved: every branch, tag, refs/backup/* ref and remote-tracking ref of this clone, and HEAD, with
their full history. Not saved: uncommitted work, stashes, git settings, GitHub's pull requests, reviews and
branch protection, and the search index (it is derived: rebuild it with ``python3 -m engine.build_index``).

``create`` never overwrites: both files are written to a temporary folder that is renamed into place when
complete. The manifest holds ref names and hashes, no local path or remote URL. It detects damage and
mistakes, not a forger who can rewrite both files: note the printed bundle sha256 somewhere else.
``restore-test`` runs the validators stored in the bundle, so use it on your own backups only.

Exit codes: 0 done; 1 the backup is damaged, incomplete or does not restore; 2 wrong usage or cannot run.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
FORMAT = 1
BUNDLE = "islam.bundle"
SOURCE = "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml"
SOURCE_LOCK = "quran/metadata/source-lock.json"
REF_SPACES = ("refs/heads", "refs/tags", "refs/backup", "refs/remotes")
VALIDATORS = ("validate_quran.py", "check_sources.py")
SHA1 = re.compile(r"[0-9a-f]{40}")

# Variables such as GIT_DIR (set inside git hooks) would point git at another repository. Replace refs show
# other bytes than the stored object, so they are ignored, as in check_sources.py.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "ISLAM_ROOT"}
ENV["GIT_NO_REPLACE_OBJECTS"] = "1"
# In temporary repositories the user's own git settings (hooks, line endings, templates) must not matter.
CLEAN_ENV = {**ENV, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


class Bad(Exception):
    """The backup is damaged, incomplete or does not restore (exit 1)."""


class CannotRun(Exception):
    """Wrong usage, or nothing could be checked (exit 2)."""


def git(repo: Path, *args: str, env: dict = ENV, stdin: str | None = None, fail: type = CannotRun) -> bytes:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env,
                       input=stdin.encode("utf-8", "surrogateescape") if stdin is not None else None)
    if r.returncode:
        raise fail(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()[-500:]}")
    return r.stdout


def text(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogateescape").strip()


def file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") \
            else hashlib.sha256(f.read()).hexdigest()


def all_refs(repo: Path, env: dict = ENV, spaces: tuple[str, ...] = REF_SPACES) -> dict[str, str]:
    """ref -> object sha. Symbolic refs (origin/HEAD) are left out: they only name another ref."""
    out = text(git(repo, "for-each-ref", "--format=%(objectname) %(refname) %(symref)", *spaces, env=env))
    rows = [line.split(" ") for line in out.splitlines()]
    return {r[1]: r[0] for r in rows if len(r) == 2 or not r[2]}


def bundle_heads(repo: Path, bundle: Path) -> dict[str, str]:
    out = text(git(repo, "bundle", "list-heads", str(bundle), env=CLEAN_ENV, fail=Bad))
    return {name: sha for sha, name in (line.split(" ", 1) for line in out.splitlines())}


def source_sha256(repo: Path, commit: str, env: dict, fail: type) -> str:
    """sha256 of the pinned Quran source as committed; it must equal the commit's own source lock."""
    digest = hashlib.sha256(git(repo, "cat-file", "blob", f"{commit}:{SOURCE}", env=env, fail=fail)).hexdigest()
    lock = json.loads(git(repo, "cat-file", "blob", f"{commit}:{SOURCE_LOCK}", env=env, fail=fail))
    if lock.get("files", {}).get(SOURCE.rsplit("/", 1)[-1]) != digest:
        raise fail(f"the Quran source at {commit[:12]} does not match {SOURCE_LOCK}")
    return digest


def fsync(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(dest: Path, now: datetime.datetime | None = None) -> Path:
    if not dest.is_dir():
        raise CannotRun(f"{dest} is not an existing folder")
    # git runs with -C ROOT, so a relative path would name another place (mkdtemp keeps it before Python 3.12)
    dest = dest.resolve()
    if dest.is_relative_to(ROOT.resolve()):
        raise CannotRun("the backup folder must be outside the repository")
    if text(git(ROOT, "rev-parse", "--is-shallow-repository")) != "false":
        raise CannotRun("this is a shallow clone; a backup needs the full history (git fetch --unshallow)")
    if (ROOT / text(git(ROOT, "rev-parse", "--git-path", "info/grafts"))).exists():
        raise CannotRun("info/grafts hides part of the history; remove it (git replace --convert-graft-file)")
    now = now or datetime.datetime.now(datetime.timezone.utc)
    final = dest / now.strftime("islam-%Y%m%dT%H%M%SZ")
    if os.path.lexists(final):
        raise CannotRun(f"{final} already exists; nothing was written")
    head, refs = text(git(ROOT, "rev-parse", "HEAD^{commit}")), all_refs(ROOT)
    if not refs:
        raise CannotRun("no branch, tag or other ref to back up")
    source = source_sha256(ROOT, head, ENV, CannotRun)
    dirty = len(text(git(ROOT, "status", "--porcelain")).splitlines())
    if dirty:
        print(f"WARNING: {dirty} uncommitted change(s) are not part of the backup", file=sys.stderr)
    tmp = Path(tempfile.mkdtemp(prefix=".partial-", dir=dest))
    try:
        bundle = tmp / BUNDLE
        git(ROOT, "bundle", "create", "--quiet", str(bundle), "--stdin", stdin="\n".join(["HEAD", *refs]) + "\n")
        if bundle_heads(ROOT, bundle) != {**refs, "HEAD": head}:
            raise CannotRun("the refs changed while the backup was made; run it again")
        manifest = {"format": FORMAT, "created_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "bundle": {"file": BUNDLE, "bytes": bundle.stat().st_size, "sha256": file_sha256(bundle)},
                    "head": head, "quran_source": {"path": SOURCE, "sha256": source}, "refs": refs}
        path = manifest_path(bundle)
        path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        for p in (bundle, path, tmp):
            fsync(p)
        os.rename(tmp, final)  # fails if a non-empty folder appeared there meanwhile
        fsync(dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"created {final / BUNDLE}\n  {len(refs)} refs, {manifest['bundle']['bytes']} bytes, "
          f"sha256 {manifest['bundle']['sha256']}\n  Quran source sha256 {source}")
    return final / BUNDLE


def manifest_path(bundle: Path) -> Path:
    return bundle.with_name(bundle.stem + ".manifest.json")


def verify(bundle: Path) -> dict:
    if not bundle.is_file():
        raise CannotRun(f"no such bundle: {bundle}")
    path = manifest_path(bundle)
    if not path.is_file():
        raise Bad(f"no manifest beside the bundle ({path.name})")
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
        refs, head, info, source = m["refs"], m["head"], m["bundle"], m["quran_source"]
        ok = (m["format"] == FORMAT and refs and source["path"] == SOURCE
              and all(isinstance(s, str) and SHA1.fullmatch(s) for s in (head, *refs.values()))
              and re.fullmatch(r"[0-9a-f]{64}", source["sha256"]))
        size, digest = info["bytes"], info["sha256"]
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise Bad(f"the manifest is not readable: {type(e).__name__}") from None
    if not ok:
        raise Bad("the manifest has a wrong format or invalid values")
    if bundle.stat().st_size != size or file_sha256(bundle) != digest:
        raise Bad("the bundle differs from the size or sha256 in the manifest")
    with tempfile.TemporaryDirectory(prefix="islam-verify-") as d:
        git(Path(d), "init", "--quiet", "--bare", env=CLEAN_ENV)
        # In an empty repository this passes only if the bundle needs no commit it does not contain.
        git(Path(d), "bundle", "verify", "--quiet", str(bundle.resolve()), env=CLEAN_ENV, fail=Bad)
        have, want = bundle_heads(Path(d), bundle.resolve()), {**refs, "HEAD": head}
    diff = sorted(r for r in have.keys() | want.keys() if have.get(r) != want.get(r))
    if diff:
        raise Bad(f"{len(diff)} ref(s) differ between manifest and bundle: {', '.join(diff[:5])}")
    print(f"verified: {len(refs)} refs, sha256 {digest}")
    return m


def restore_test(bundle: Path) -> None:
    m = verify(bundle)
    with tempfile.TemporaryDirectory(prefix="islam-restore-") as d:
        repo = Path(d) / "islam"
        git(Path(d), "init", "--quiet", str(repo), env=CLEAN_ENV)
        # No background maintenance: it would still be writing while the temporary folder is removed.
        git(repo, "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "fetch.fsckObjects=true", "fetch",
            "--quiet", "--no-tags", "--update-head-ok", str(bundle.resolve()), "+refs/*:refs/*", "HEAD",
            env=CLEAN_ENV, fail=Bad)
        got = all_refs(repo, CLEAN_ENV, ("refs",))
        if got != m["refs"]:
            raise Bad("the restored refs differ from the manifest")
        git(repo, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", m["head"],
            env=CLEAN_ENV, fail=Bad)
        if source_sha256(repo, m["head"], CLEAN_ENV, Bad) != m["quran_source"]["sha256"]:
            raise Bad("the restored Quran source differs from the manifest")
        print(f"restored: {len(got)} refs equal the manifest, HEAD {m['head'][:12]}")
        for name in VALIDATORS:
            r = subprocess.run([sys.executable, "-B", f"scripts/{name}"], cwd=repo, env=CLEAN_ENV,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            last = ((r.stdout + r.stderr).strip().splitlines() or ["no output"])[-1]
            print(f"  {name}: exit {r.returncode}: {last}")
            if r.returncode:
                raise Bad(f"{name} fails on the restored repository")
    print("restore test passed; the temporary copy was removed")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    for name, arg in (("create", "dir"), ("verify", "bundle"), ("restore-test", "bundle")):
        sub.add_parser(name).add_argument(arg, type=Path)
    args = ap.parse_args(argv)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that temporary folders are removed
    try:
        if args.command == "create":
            create(args.dir)
        elif args.command == "verify":
            verify(args.bundle)
        else:
            restore_test(args.bundle)
    except Bad as e:
        print("FAIL:", e, file=sys.stderr)
        return 1
    except (CannotRun, OSError) as e:
        print("ERROR:", e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
