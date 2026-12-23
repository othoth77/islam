#!/usr/bin/env python3
"""Check source attribution, licence evidence and publication rules (register schema 2).

What this script can and cannot do
----------------------------------
It checks that the *recorded* evidence is complete and internally consistent and
that the files in the tree are exactly the files the register describes.  It
cannot determine who owns the rights in a text: licence fields are human
assessments, and ``legal_review`` says whether a qualified person reviewed them.

Rules enforced (exit code 1 on any violation):
  * every entry has the required fields and allowed values, including the five
    separate status dimensions (provenance, licence, integrity,
    human_comparison, scholarly_review) and a publication state;
  * a ``published`` work must have pinned provenance, licence evidence URLs, a
    redistributable licence, machine-verified integrity and existing files whose
    sha256 matches the register;
  * a ``quarantined`` work must have no files in the tree, but must keep its
    evidence: upstream URL pinned to a commit, upstream sha256, reason, the
    action required to lift the quarantine and the command that reproduces it;
  * ``human_comparison`` / ``scholarly_review`` may only be ``done`` or
    ``partial`` when a review record file exists (no silent upgrades);
  * pinned URLs contain the 40-hex commit they claim;
  * every content file is covered by exactly one entry (no unattributed text);
  * no two entries share an id, upstream identifier or destination;
  * only known top-level entries exist; README.md files stay small (8 KB) and
    files outside the content directories stay under 128 KB, so third-party
    text cannot be parked outside the register;
  * the status fields in the front matter of published volume files agree with
    the register;
  * no register text or document claims legal clearance or scholarly
    verification that the register does not record.
"""
from __future__ import annotations

import hashlib
import html
import datetime
import json
import os
import re
import subprocess
import unicodedata
import sys
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
REGISTER = ROOT / "sources" / "source-register.json"
CONTENT_DIRS = ["quran", "aqeedah", "fiqh", "hadith", "tafsir", "seerah",
                "islamic-history", "scholars", "glossary"]
NAV_NAMES = {"README.md"}  # project-written navigation pages, no third-party text

REQUIRED = ["id", "title_ar", "title_en", "author", "category", "work_type",
            "source_name", "source_url", "license", "redistribution",
            "publication", "dimensions", "licence_evidence", "paths"]
PUBLICATION = {"published", "quarantined", "not-imported", "editorial"}
WORK_TYPES = {"original", "translation", "commentary", "edition", "dataset", "editorial"}
REDIST_OK = {"allowed", "allowed-verbatim", "allowed-noncommercial"}
REDIST = REDIST_OK | {"not-allowed", "uncertain", "unknown"}
DIMENSIONS = {
    "provenance": {"pinned", "documented", "unpinned", "unknown", "not-applicable"},
    "licence": {"explicit-licence", "assessed-pending-legal-review", "uncertain",
                "restricted", "unknown", "project-own"},
    "integrity": {"byte-identical-to-pinned-source", "upstream-hash-verified",
                  "not-checked", "not-applicable"},
    "human_comparison": {"not-done", "partial", "done", "not-applicable"},
    "scholarly_review": {"not-done", "partial", "done", "upstream-only"},
}
LEGAL_REVIEW = {"not-done", "done"}
TOP_LEVEL = {".git", ".github", "CHANGELOG.md", "CONTENT_STATUS.md", "CONTRIBUTING.md", "LICENSES.md",
             "QUALITY_POLICY.md", "README.md", "RESEARCH_BACKLOG.md", "ROADMAP.md", "SOURCES.md",
             "audits", "scripts", "sources", "tests", ".gitignore", "engine", *CONTENT_DIRS}
# Git-ignored local outputs (derived search index, bytecode). Never committed; skipped by the size check.
IGNORED_LOCAL = {"build", "__pycache__"}
README_MAX = 8 * 1024
# Folders inside the content directories that are sections, not works. Any other folder must be
# (or contain) a published work, so text cannot be parked in an unregistered folder.
SECTION_DIRS = {"aqeedah", "aqeedah/texts", "fiqh", "fiqh/hanafi", "fiqh/hanbali", "fiqh/maliki", "fiqh/shafii",
                "hadith", "tafsir", "tafsir/saadi", "seerah", "islamic-history", "scholars", "glossary",
                "quran", "quran/metadata", "quran/metadata/source", "quran/surahs", "quran/riwayat",
                "quran/riwayat/hafs", "quran/riwayat/qalun", "quran/riwayat/warsh"}
# Arabic-letter budget for every file that is not part of a published, hash-locked work.
# The largest such file had 3,230 letters on 2026-12-20; one quarantined volume has well over 100,000.
# Counted after NFKC (presentation forms U+FB50-U+FEFF fold to base letters) with diacritics and
# tatweel removed, over the basic and extended Arabic letter ranges.
LETTERS = r"\u0621-\u063A\u0641-\u064A\u0671-\u06D3\u06D5\u06EE\u06EF\u06FA-\u06FF"
ARABIC_LETTER = re.compile(f"[{LETTERS}]")
NOT_ARABIC_LETTER = re.compile(f"[^{LETTERS}]+")
# Arabic letters outside LETTERS (dotless and African forms, Supplement, Extended blocks). The leak check
# drops them, and several look the same as a common letter inside a word (U+0620 as yeh). Nothing here
# needs them, nor bidi overrides or <bdo>, which show letters stored in reverse as normal text. Code
# (.py) may name a few.
UNREADABLE = re.compile("[\u0620\u063B-\u063F\u066E\u066F\u0750-\u077F\u0870-\u0887\u0889-\u088F\u08A0-\u08C9"
                        "\U00010EC0-\U00010EC7\U0001EE00-\U0001EEFF"
                        "\u202A-\u202E\u2066-\u2069]|<bdo\\s[^>]*dir", re.I)
UNREADABLE_MAX_PY = 20
FOLD = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0629": "\u0647", "\u06C3": "\u0647", "\u06C1": "\u0647", "\u06BE": "\u0647",
                      "\u06D5": "\u0647", "\u0649": "\u064A", "\u06CC": "\u064A", "\u06D2": "\u064A",
                      "\u06CD": "\u064A", "\u06D0": "\u064A", "\u06A9": "\u0643", "\u06AA": "\u0643",
                      # noon ghunna looks like noon inside a word; a hamza kept apart from its seat
                      # (waw + U+034F + U+0654) looks composed but loses the hamza here
                      "\u06BA": "\u0646", "\u0624": "\u0648", "\u0626": "\u064A"})
# Leak check: every file in the tree is compared with the 166 files of the quarantined works as
# they were last published (read from git). Both sides are reduced to their run of Arabic letters with
# every separator and every other character removed, so spaces of any kind, invisible or control
# characters, marks, punctuation and entities cannot hide a passage. A passage is WINDOW consecutive
# letters (about ten words); the tree is indexed at every position and the quarantined texts are probed
# every STRIDE letters. Windows that occur in the published Hafs files are ignored, so quoting the
# Quran is not a leak.
WINDOW = 48
STRIDE = 16
LEAK_MAX_FILE = 40    # matched probes allowed in one file (about 150 words; the tree had 2 on 2026-12-20)
LEAK_MAX_TOTAL = 150  # matched probes allowed across the whole tree (splitting a text over files)
REVIEW_DIR = "sources/reviews"
REVIEW_MIN_BYTES = 200
REVIEW_FIELDS = ("work_id", "review", "reviewer", "date", "conclusion")
ARABIC_MAX_CONTENT = 2000   # navigation and editorial pages in the content directories
ARABIC_MAX_OTHER = 5000     # docs, audits, sources, scripts
NONCONTENT_MAX = 128 * 1024
LARGE_OK = {"sources/source-register.json"}  # generated and itself validated here
# Claims that only a recorded review may support.
CLAIM_RE = re.compile(
    r"legally\s+(?:cleared|approved)|legal\s+clearance\s+(?:granted|obtained|confirmed)|"
    r"cleared\s+for\s+(?:redistribution|publication)|(?:scholarly|scholar)[\s-]+(?:verified|approved|reviewed)|"
    r"approved\s+by\s+(?:scholars|the\s+ulama|a\s+scholar)|fully\s+verified|100\s*%\s+verified|"
    r"rights\s+(?:cleared|secured)|مجاز\s*قانون|مراجع(?:ة)?\s+علمي(?:ًا|ا)?\s+بالكامل|"
    r"راجعه\s+العلماء|معتمد\s+من\s+العلماء|خالية?\s+من\s+الحقوق", re.I)
FM_FIELDS = {"licence_status": "licence", "provenance": "provenance", "integrity": "integrity",
             "human_comparison": "human_comparison", "scholarly_review": "scholarly_review"}
SHA40 = re.compile(r"[0-9a-f]{40}")


def git_tracked_ignored_local(require: bool | None = None) -> list[str]:
    """Tracked files under build/ or any __pycache__/.

    If ROOT is a git checkout (``.git`` present) or ``require`` is true, a git failure raises RuntimeError
    (reported as an error), so the check never passes silently. Without git metadata (e.g. a source
    tarball) there is nothing tracked and the check is skipped.
    """
    if require is None:
        require = (ROOT / ".git").exists()
    if not require:
        return []
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", *sorted(IGNORED_LOCAL),
                              ":(glob)**/__pycache__/**"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise RuntimeError(f"git ls-files failed: {e}") from e
    if out.returncode != 0:
        raise RuntimeError(f"git ls-files failed: {out.stderr.decode('utf-8', 'replace').strip()}")
    return [p for p in out.stdout.decode("utf-8", "replace").split("\0") if p]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def unescape(text: str) -> str:
    return html.unescape(html.unescape(text)) if "&" in text else text


def normalise(text: str) -> str:
    return unicodedata.normalize("NFKC", unescape(text))


# HTML comments and tags render as nothing, so letters inside them are not part of the visible text.
# Only real tags (ASCII name) are removed: '<كتاب>' is not a tag and renders as text.
HIDDEN_MARKUP = re.compile(r"<!--.*?(?:-->|\Z)|</?[A-Za-z][^<>\n]*>", re.S)


# The same and more, for a third reading: tags that span lines or hold '>' in a quoted value, <? ?> and
# <! > constructs, link and image targets with their titles, image descriptions, reference labels and
# link reference definitions. Only closed, well-formed constructs count: a stray '<!--' inside a
# paragraph is visible text and must not swallow the rest of the file. It can remove visible text, so it
# does not replace HIDDEN_MARKUP: as an additional reading it can never hide a passage the others find.
_DEST = r"(?:[^\s()\\]|\\.)*"
for _ in range(3):  # balanced parentheses in a link target
    _DEST = rf"(?:[^\s()\\]|\\.|\({_DEST}\))*"
_TITLE = r"""(?:\s+(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\((?:[^()\\]|\\.)*\)))?"""
_TARGET = rf"(?:<[^<>\n]*>|{_DEST}){_TITLE}"
UNRENDERED = re.compile(
    r"<!--.*?-->|<\?.*?\?>|<![A-Za-z\[][^>]*>|"
    r"""</?[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+))?)*\s*/?>|"""
    rf"(?:!\[[^\[\]]*\]|\])(?:\(\s*{_TARGET}\s*\)|\[[^\[\]]*\])|"
    rf"^ {{0,3}}\[(?!\^)[^\[\]]+\]:\s*{_TARGET}[ \t]*$", re.S | re.M)


def _shorten(m: re.Match) -> str:
    """A long run of whitespace, shortened without changing what UNRENDERED makes of it: each line keeps its first
    characters and its first character that is not a space or tab, and one line break stays one."""
    def segment(line: str, n: int = 4) -> str:
        odd = re.search(r"[^ \t]", line[n:])
        return line[:n] + (odd.group() if odd else "")
    lines = m.group().split("\n")
    if len(lines) == 1:
        return segment(lines[0], 8)
    return "\n".join(map(segment, lines if len(lines) < 4 else [lines[0], lines[1], lines[-1]]))


def rendered(text: str) -> str:
    """The text without UNRENDERED, in roughly linear time. Long whitespace runs are shortened, and an opener
    after the last closer, which can never match, is broken up, so that hostile input (many '<!--', or a
    link target of blanks) does not make the search quadratic. Neither step changes which
    letters UNRENDERED removes (compared with the plain pattern on random markup)."""
    text = re.sub(r"\s{8,}", _shorten, text)
    for opener, closer in (("<!--", "-->"), ("<?", "?>"), ("<!", ">")):
        end = text.rfind(closer) + 1
        text = text[:end] + text[end:].replace(opener, "<\uE000" + opener[1:])
    return UNRENDERED.sub("", text)


def letter_run(text: str, strip=None) -> str:
    """The text's Arabic letters only, entities decoded, NFKC-normalised and folded, with nothing
    between. ``strip`` is applied to the source first (before entities are decoded, so
    '&lt;b&gt;' stays visible text)."""
    if strip:
        text = strip(text)
    return NOT_ARABIC_LETTER.sub("", normalise(text)).translate(FOLD)


def windows(text: str) -> set[int]:
    """Every WINDOW-letter passage of the text, read as it is (raw files and clones carry text
    hidden in comments) and as rendered (markup removed, narrowly and widely, so letters hidden in
    comments, tags or link targets cannot break up visible text)."""
    out: set[int] = set()
    for run in {letter_run(text), letter_run(text, lambda t: HIDDEN_MARKUP.sub("", t)), letter_run(text, rendered)}:
        out.update(hash(run[i:i + WINDOW]) for i in range(len(run) - WINDOW + 1))
    return out


def arabic_letters(text: str) -> int:
    return len(ARABIC_LETTER.findall(normalise(text)))


# Every tracked or addable path must be plain ASCII, so no text can be stored in file names.
PLAIN_PATH = re.compile(r"[A-Za-z0-9._/-]+")


def content_problems(rel: str, data: bytes) -> list[str]:
    """Why these bytes may not stand at this path, unless they are a file of a published work: they
    must be plain UTF-8 text without control characters (UTF-16 Arabic without a byte-order mark is
    also valid UTF-8, but full of them) and hold few Arabic letters."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"{rel}: not readable as UTF-8 text ({type(exc).__name__}); "
                "every file outside a published work must be plain UTF-8"]
    out = []
    bad = sorted({f"U+{ord(c):04X}" for c in text if unicodedata.category(c) == "Cc" and c not in "\t\n\r"})
    if bad:
        out.append(f"{rel}: control characters {', '.join(bad[:5])}; "
                   "every file outside a published work must be plain UTF-8 text (UTF-16 or binary?)")
    odd = UNREADABLE.findall(normalise(text))
    if len(odd) > (UNREADABLE_MAX_PY if rel.endswith(".py") else 0):
        out.append(f"{rel}: {len(odd)} rare Arabic letters, bidi overrides or <bdo> tags the leak check cannot "
                   f"read ({', '.join(sorted({ascii(c) for c in odd})[:5])})")
    n = arabic_letters(text)
    limit = ARABIC_MAX_CONTENT if rel.split("/", 1)[0] in CONTENT_DIRS else ARABIC_MAX_OTHER
    if n > limit:
        out.append(f"{rel}: {n} Arabic letters (limit {limit} for a file that is not a published, "
                   "hash-locked work; long text belongs in a registered work)")
    return out


def size_problem(rel: str, size: int) -> str | None:
    if rel.endswith("/README.md") and size > README_MAX:
        return f"{rel}: README.md larger than {README_MAX} bytes (text belongs in a registered work)"
    if rel.split("/", 1)[0] not in CONTENT_DIRS and rel not in LARGE_OK and size > NONCONTENT_MAX:
        return f"{rel}: {size} bytes outside the content directories (limit {NONCONTENT_MAX})"
    return None


def quarantined_body(text: str) -> str:
    """Body text of a quarantined file as committed: no OpenITI header, front matter or note."""
    text = text.split("#META#Header#End#", 1)[-1]
    if text.startswith("---\n"):
        text = text.split("\n---\n", 1)[-1]
    return "\n".join(line for line in text.split("\n") if not line.startswith("> "))


def check_review_record(e: dict, kind: str, err) -> None:
    """A review marked done or partial needs a real record: a non-empty Markdown file inside
    sources/reviews/ (no absolute path, '..', symlink or directory) whose front matter names this
    work, the review kind, the reviewer, the date and the conclusion."""
    rec = (e.get("review_records") or {}).get(kind)
    if not rec or not isinstance(rec, str):
        err(f"{kind} recorded but no review record file in review_records.{kind}")
        return
    rp = Path(rec)
    if rp.is_absolute() or ".." in rp.parts or not rec.startswith(REVIEW_DIR + "/") or rp.suffix != ".md":
        err(f"review_records.{kind}={rec!r} must be a .md file inside {REVIEW_DIR}/")
        return
    p = ROOT / rp
    if any((ROOT / Path(*rp.parts[:i])).is_symlink() for i in range(1, len(rp.parts) + 1)) \
            or not p.is_file() or not p.resolve().is_relative_to(ROOT.resolve() / REVIEW_DIR):
        err(f"review_records.{kind}={rec!r}: no review record file there (or a symlink/directory)")
        return
    try:
        text = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        err(f"review_records.{kind}={rec!r} is not UTF-8 text")
        return
    text = text.replace("\r\n", "\n")
    head = text[4:].split("\n---\n", 1)[0] if text.startswith("---\n") and "\n---\n" in text[3:] else ""
    keys = re.findall(r"^([A-Za-z_]+):", head, re.M)
    if not head or len(keys) != len(set(keys)):
        err(f"review_records.{kind}={rec!r}: front matter missing, unclosed or with duplicate keys")
        return
    got = {k: (m.group(1).strip() if (m := re.search(rf"^{k}:[ \t]*(.*)$", head, re.M)) else "") for k in REVIEW_FIELDS}
    try:
        datetime.date.fromisoformat(got["date"])
    except ValueError:
        got["date"] = "invalid"
    missing = [k for k in REVIEW_FIELDS if not got[k]]
    if len(text.encode("utf-8")) < REVIEW_MIN_BYTES or missing:
        err(f"review_records.{kind}={rec!r}: record too short or front matter missing {missing}")
    elif got["work_id"] != e.get("id") or got["review"] != kind or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", got["date"]):
        err(f"review_records.{kind}={rec!r}: front matter must say work_id: {e.get('id')}, review: {kind}, date: YYYY-MM-DD")


# Attributes that make the working tree or a `git archive` (GitHub's source downloads) differ from what git
# stores: export-subst writes commit messages into files, export-ignore leaves files (a licence) out.
CONTENT_ATTRS = {"working-tree-encoding", "filter", "ident", "export-subst", "export-ignore"}


def content_attrs(line: str) -> list[str]:
    """The content-rewriting attributes a .gitattributes line sets or unsets (its first token is the
    path pattern, or '[attr]name' for a macro, and is not an attribute)."""
    if line.lstrip(" \t\r").startswith("#"):
        return []
    tokens = line.split()[1:]
    return [t for t in tokens if t.lstrip("-!").split("=", 1)[0] in CONTENT_ATTRS]


def leak_check_files(errors: list[str]) -> list[tuple[str, bytes]]:
    """What the leak check reads, as (path, bytes); a path can appear more than once.

    - every blob git would publish or commit: the HEAD tree and the index (stage 0-3), read from the
      object store, so attributes, filters, skip-worktree or a deleted working copy cannot hide them;
    - the working copy of every indexed path, and every untracked file git does not ignore (one
      `git add` away from a commit).
    Local outputs that git ignores, such as an index built under build/, are not part of the tree and
    are not read: they hold derived copies of the Quran in other spellings and would only raise false
    alarms. No tracked or addable path is skipped, whatever its folder or name. Paths themselves must be
    plain ASCII. Local `git replace` refs are ignored (see git()). Any git failure, an empty index, a submodule, a symbolic link (the
    build scripts would write through it, outside the repository) or an attribute that rewrites content is
    an error (fail closed)."""
    def run(*args: str) -> bytes | None:
        r = git(*args)
        if r.returncode:
            errors.append(f"leak check: git {args[0]} failed: " + r.stderr.decode("utf-8", "replace").strip())
            return None
        return r.stdout
    def paths(raw: bytes) -> list[str]:
        return [p for p in raw.decode("utf-8", "surrogateescape").split("\0") if p]
    index, head, others = run("ls-files", "-s", "-z"), run("ls-tree", "-r", "-z", "HEAD"), \
        run("ls-files", "-z", "--others", "--exclude-standard")
    if index is None or head is None or others is None:
        return []
    blobs: dict[str, list[str]] = {}
    indexed: list[str] = []
    for rec in paths(index):                      # "<mode> <oid> <stage>\t<path>"
        meta, rel = rec.split("\t", 1)
        mode, oid, _ = meta.split(" ")
        indexed.append(rel)
        if mode == "160000":
            errors.append(f"{rel}: submodule (gitlink); its content cannot be checked")
        elif mode == "120000":
            errors.append(f"{rel}: symbolic link; only regular files are allowed")
        else:
            blobs.setdefault(oid, []).append(rel)
    for rec in paths(head):                       # "<mode> <type> <oid>\t<path>"
        meta, rel = rec.split("\t", 1)
        mode, kind, oid = meta.split(" ")
        if kind == "commit":
            errors.append(f"{rel}: submodule (gitlink) in HEAD; its content cannot be checked")
        elif mode == "120000":
            errors.append(f"{rel}: symbolic link in HEAD; only regular files are allowed")
        else:
            blobs.setdefault(oid, []).append(rel)
    if not indexed:
        errors.append("leak check: git tracks no files here; nothing could be checked")
        return []
    for rel in sorted({r for rels in blobs.values() for r in rels} | set(indexed) | set(paths(others))):
        if not PLAIN_PATH.fullmatch(rel):
            errors.append(f"path {ascii(rel)}: only A-Z a-z 0-9 . _ / - are allowed in file and folder names")
    out: list[tuple[str, bytes]] = []
    if blobs:
        oids = sorted(blobs)
        r = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"], input="".join(o + "\n" for o in oids).encode(),
                           capture_output=True, env=GIT_ENV)
        if r.returncode:
            errors.append("leak check: git cat-file failed: " + r.stderr.decode("utf-8", "replace").strip())
            return []
        buf, pos = r.stdout, 0
        for oid in oids:
            nl = buf.index(b"\n", pos)
            header = buf[pos:nl].split(b" ")
            if len(header) != 3 or header[1] != b"blob":
                errors.append(f"leak check: cannot read object {oid} ({' / '.join(sorted(set(blobs[oid])))})")
                pos = nl + 1
                continue
            size = int(header[2])
            data = buf[nl + 1:nl + 1 + size]
            pos = nl + 1 + size + 1
            for rel in sorted(set(blobs[oid])):
                out.append((rel, data))
    have = {(rel, hashlib.sha256(data).digest()) for rel, data in out}
    for rel in sorted(set(indexed) | set(paths(others))):
        f = ROOT / rel
        if f.is_file():
            data = f.read_bytes()
            if (rel, hashlib.sha256(data).digest()) not in have:   # usually the same bytes as the blob
                out.append((rel, data))
    attr_files = [(rel, data) for rel, data in out if rel.rsplit("/", 1)[-1] == ".gitattributes"]
    info = git("rev-parse", "--git-path", "info/attributes")
    if info.returncode == 0:
        p = Path(info.stdout.decode("utf-8", "surrogateescape").strip())
        p = p if p.is_absolute() else ROOT / p
        if p.is_file():
            attr_files.append(("$GIT_DIR/info/attributes", p.read_bytes()))
    for rel, data in attr_files:
        # Split at LF only, as git does: splitlines() also splits at U+2028, which could turn the rest of
        # a rule into an apparent comment.
        for line in data.decode("utf-8", errors="replace").split("\n"):
            if content_attrs(line):
                errors.append(f"{rel}: attribute that rewrites file content between git and the working tree or "
                              f"an archive ({', '.join(sorted(CONTENT_ATTRS))}) is not allowed: {line.strip()}")
    return out


def check_leaks(entries: list[dict], errors: list[str]) -> None:
    """F2: no quarantined text may come back in what git tracks, stores or would add (see
    leak_check_files), whole, split across files, re-encoded or re-shaped. The rules on encoding, size
    and Arabic letters hold for the same bytes, not only for the working copies main() reads."""
    quarantined = [e for e in entries if e.get("publication") == "quarantined" and e.get("last_published")]
    if not quarantined:
        return
    files = leak_check_files(errors)
    locked = {(rel, digest) for e in entries if e.get("publication") == "published"
              for rel, digest in (e.get("sha256") or {}).items()}
    locked_paths = {rel for rel, _ in locked}
    for rel, data in files:
        found = [size_problem(rel, len(data))]
        if (rel, hashlib.sha256(data).hexdigest()) not in locked:
            note = " [published path, bytes from HEAD or the index: commit an intended change first]" \
                if rel in locked_paths else ""
            found += [m + note for m in content_problems(rel, data)]
        errors.extend(m for m in found if m and m not in errors)
    quran: set[int] = set()
    for e in entries:
        if e.get("publication") == "published" and e.get("id", "").startswith("quran-"):
            for rel in e.get("sha256") or {}:
                p = ROOT / rel
                if p.is_file():
                    quran |= windows(p.read_bytes().decode("utf-8", errors="replace"))
    where: dict[int, list[str]] = {}
    for rel, data in files:
        for h in windows(data.decode("utf-8", errors="replace")) - quran:
            seen = where.setdefault(h, [])
            if rel not in seen:
                seen.append(rel)
    per_file: dict[str, int] = {}
    total = 0
    for e in quarantined:
        lp = e["last_published"]
        for path in lp.get("sha256") or {}:
            blob = git("show", f"{lp.get('commit')}:{path}")
            if blob.returncode:
                errors.append(f"{e.get('id')}: cannot read {path} at last_published commit for the leak check")
                continue
            run = letter_run(quarantined_body(blob.stdout.decode("utf-8", errors="replace")))
            for i in range(0, len(run) - WINDOW + 1, STRIDE):
                probe = run[i:i + WINDOW]   # also backwards: a bidi override shows reversed letters as text
                hit = where.get(hash(probe)) or where.get(hash(probe[::-1]))
                if hit:
                    total += 1
                    for rel in hit:
                        per_file[rel] = per_file.get(rel, 0) + 1
    for rel, n in sorted(per_file.items()):
        if n > LEAK_MAX_FILE:
            errors.append(f"{rel}: {n} letter passages from quarantined works (limit {LEAK_MAX_FILE})")
    if total > LEAK_MAX_TOTAL:
        errors.append(f"tree holds {total} letter passages from quarantined works across {len(per_file)} files "
                      f"(limit {LEAK_MAX_TOTAL})")


def files_under(rel: str) -> list[Path]:
    p = ROOT / rel
    if p.is_file():
        return [p]
    return sorted(x for x in p.rglob("*") if x.is_file()) if p.exists() else []


# A local replacement ref (`git replace`) shows other bytes than the object that is pushed.
GIT_ENV = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, env=GIT_ENV)


def check_last_published(e: dict, err) -> None:
    """The per-file sha256 of a quarantined work at the last commit that contained it must be
    recorded, complete and true: the commit is the parent of the commit that removed the work's
    folder, every hash equals the git object, and the file set equals that commit's tree
    (README files excepted). Needs full git history (CI: fetch-depth 0)."""
    lp = e.get("last_published")
    if not lp:
        err("quarantined but last_published (commit + per-file sha256) is missing")
        return
    commit, hashes = lp.get("commit", ""), lp.get("sha256") or {}
    if not SHA40.fullmatch(commit) or not hashes:
        err("last_published needs a 40-hex commit and per-file sha256 values")
        return
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == b"true":
        err("last_published cannot be verified in a shallow clone (fetch full history)")
        return
    if git("cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
        err(f"last_published.commit {commit[:12]} is not in this repository's history")
        return
    paths = e.get("paths", [])
    removed = git("log", "--format=%H", "-1", "--diff-filter=D", "--", *paths).stdout.decode().strip()
    parent = git("rev-parse", f"{removed}^").stdout.decode().strip() if removed else ""
    if parent != commit:
        err(f"last_published.commit {commit[:12]} is not the last commit containing {paths} "
            f"(expected {parent[:12] or 'none found'})")
    listed = git("ls-tree", "-r", "--name-only", commit, "--", *paths).stdout.decode().split("\n")
    want = {f for f in listed if f and not f.endswith("README.md")}
    if want != set(hashes):
        err(f"last_published file set differs from the tree at {commit[:12]}: "
            f"{len(want - set(hashes))} missing, {len(set(hashes) - want)} extra")
    for path, digest in hashes.items():
        blob = git("show", f"{commit}:{path}")
        if blob.returncode != 0 or hashlib.sha256(blob.stdout).hexdigest() != digest:
            err(f"last_published sha256 wrong or file absent at {commit[:12]}: {path}")


def check_entry(e: dict, errors: list[str]) -> None:
    eid = e.get("id", "?")

    def err(m: str) -> None:
        errors.append(f"{eid}: {m}")

    for k in REQUIRED:
        if k not in e or e[k] in ("", None):
            err(f"missing field '{k}'")
    pub = e.get("publication")
    if pub not in PUBLICATION:
        err(f"bad publication state {pub!r}")
    if e.get("redistribution") not in REDIST:
        err(f"bad redistribution {e.get('redistribution')!r}")
    if e.get("work_type") not in WORK_TYPES:
        err(f"bad work_type {e.get('work_type')!r}")
    dims = e.get("dimensions") or {}
    for d, allowed in DIMENSIONS.items():
        if dims.get(d) not in allowed:
            err(f"dimension {d}={dims.get(d)!r} not in {sorted(allowed)}")
    for d in ("human_comparison", "scholarly_review"):
        if dims.get(d) in {"done", "partial"}:
            check_review_record(e, d, err)
    ev = e.get("licence_evidence") or {}
    if ev.get("legal_review") not in LEGAL_REVIEW:
        err(f"licence_evidence.legal_review={ev.get('legal_review')!r} not in {sorted(LEGAL_REVIEW)}")
    if ev.get("legal_review") == "done":
        check_review_record(e, "legal_review", err)
    if not ev.get("basis"):
        err("licence_evidence.basis is empty")
    prov = e.get("provenance_detail") or {}
    if prov.get("pinned_url"):
        commit = prov.get("pinned_commit") or ""
        if not SHA40.fullmatch(commit):
            err("provenance_detail.pinned_commit is not a 40-hex commit")
        elif commit not in prov["pinned_url"]:
            err("provenance_detail.pinned_url does not contain pinned_commit")
        elif e.get("source_name", "").startswith("OpenITI") and not re.fullmatch(
                rf"https://raw\.githubusercontent\.com/OpenITI/\d{{4}}AH/{commit}/data/[^\s]+/"
                rf"{re.escape(prov.get('upstream_id', ''))}[^/\s]*", prov["pinned_url"]):
            err("provenance_detail.pinned_url is not an OpenITI repository file at the pinned commit "
                "matching upstream_id")
    if dims.get("provenance") == "pinned" and not (prov.get("pinned_url") or prov.get("pinned_sha256")):
        err("provenance=pinned but neither pinned_url nor pinned_sha256 is recorded")

    if pub == "published":
        if e.get("redistribution") not in REDIST_OK:
            err(f"published but redistribution is {e.get('redistribution')}")
        if not ev.get("evidence_urls"):
            err("published but licence_evidence.evidence_urls is empty")
        if dims.get("licence") not in {"explicit-licence", "assessed-pending-legal-review"}:
            err(f"published but licence dimension is {dims.get('licence')}")
        if dims.get("provenance") != "pinned":
            err(f"published but provenance is {dims.get('provenance')} (must be pinned)")
        if dims.get("integrity") not in {"byte-identical-to-pinned-source", "upstream-hash-verified"}:
            err(f"published but integrity is {dims.get('integrity')}")
        if not e.get("sha256"):
            err("published but no per-file sha256 recorded")
        if e.get("quarantine") or e.get("last_published"):
            err("published but still carries quarantine / last_published fields (lift a quarantine deliberately)")
    if pub == "quarantined":
        q = e.get("quarantine") or {}
        for k in ("reason", "required_action", "reproduce"):
            if not q.get(k):
                err(f"quarantined but quarantine.{k} is empty")
        if not prov.get("pinned_url") or not prov.get("upstream_sha256"):
            err("quarantined but upstream evidence (pinned_url, upstream_sha256) is missing")
        for rel in e.get("paths", []):
            if files_under(rel):
                err(f"quarantined but files are present in the tree under {rel}")
        if e.get("sha256"):
            err("quarantined entries must not list in-tree sha256 values")
        check_last_published(e, err)


def main() -> int:
    errors: list[str] = []
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    if reg.get("schema_version") != 2:
        errors.append(f"register schema_version must be 2, got {reg.get('schema_version')}")
    entries = reg.get("works", [])
    seen: dict[str, set] = {"id": set(), "upstream_id": set(), "paths": set()}
    covered: dict[Path, str] = {}
    counts: dict[str, int] = {}
    for e in entries:
        eid = e.get("id", "?")
        check_entry(e, errors)
        pub = e.get("publication", "?")
        counts[pub] = counts.get(pub, 0) + 1
        keys = {"id": eid,
                "upstream_id": (e.get("provenance_detail") or {}).get("upstream_id"),
                "paths": tuple(e.get("paths", [])) or None}
        for key, val in keys.items():
            if val is None:
                continue
            if val in seen[key]:
                errors.append(f"{eid}: duplicate {key} {val}")
            seen[key].add(val)
        if pub in {"published", "editorial"}:
            for rel in e.get("paths", []):
                fs = files_under(rel)
                if not fs:
                    errors.append(f"{eid}: path missing or empty: {rel}")
                for f in fs:
                    if f in covered and covered[f] != eid:
                        errors.append(f"{f.relative_to(ROOT)}: claimed by {covered[f]} and {eid}")
                    covered[f] = eid
        for rel, digest in (e.get("sha256") or {}).items():
            p = ROOT / rel
            if not p.is_file() or sha(p) != digest:
                errors.append(f"{eid}: sha256 mismatch or missing file {rel}")
    for d in CONTENT_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for f in base.rglob("*"):
            if f.is_file() and f.name not in NAV_NAMES and f not in covered:
                errors.append(f"unregistered content file: {f.relative_to(ROOT)}")
    pub_dirs = {ROOT / p for e in entries for p in e.get("paths", [])
                if e.get("publication") == "published" and (ROOT / p).is_dir()}
    for d in CONTENT_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for sub in base.rglob("*"):
            if not sub.is_dir():
                continue
            ok = (any(sub == w or w.is_relative_to(sub) or sub.is_relative_to(w) for w in pub_dirs)
                  or str(sub.relative_to(ROOT)) in SECTION_DIRS)
            if not ok:
                errors.append(f"unregistered folder: {sub.relative_to(ROOT)} (not a work folder or its parent)")
    for top in ROOT.iterdir():
        if top.name not in TOP_LEVEL and top.name not in IGNORED_LOCAL:
            errors.append(f"unexpected top-level entry: {top.name}")
    for f in ROOT.rglob("*"):
        if not f.is_file() or ".git" in f.relative_to(ROOT).parts:
            continue
        rel = f.relative_to(ROOT)
        if rel.parts[0] in IGNORED_LOCAL or "__pycache__" in rel.parts:
            continue  # local, git-ignored outputs; that they are not tracked is checked below
        size = f.stat().st_size
        problem = size_problem(rel.as_posix(), size)
        if problem:
            errors.append(problem)
        if f not in covered or covered[f] == "project-editorial":
            try:
                errors.extend(content_problems(rel.as_posix(), f.read_bytes()))
            except OSError as exc:
                errors.append(f"{rel}: cannot be read ({type(exc).__name__})")
    try:
        tracked = git_tracked_ignored_local()
    except RuntimeError as e:
        errors.append(f"cannot check for tracked files in build/ and __pycache__/: {e}")
        tracked = []
    for rel in tracked:
        errors.append(f"{rel}: tracked by git inside a local-output folder (build/ or __pycache__/ must not be committed)")
    for e in entries:
        texts = [json.dumps(e.get("licence_evidence", {}), ensure_ascii=False), e.get("notes", "")]
        if any(CLAIM_RE.search(t or "") for t in texts) and e.get("licence_evidence", {}).get("legal_review") != "done":
            errors.append(f"{e.get('id')}: register text claims clearance/verification not recorded in legal_review")
        if e.get("publication") != "published" or not e.get("sha256"):
            continue
        for rel in e["sha256"]:
            p = ROOT / rel
            if not (p.name.startswith("vol-") and p.suffix == ".md" and p.is_file()):
                continue
            head = p.read_text(encoding="utf-8").split("\n---\n", 1)[0]
            for key, dim in FM_FIELDS.items():
                m = re.search(rf"^{key}: (.+)$", head, re.M)
                if m and m.group(1).strip() != e["dimensions"][dim]:
                    errors.append(f"{rel}: front matter {key}={m.group(1).strip()} but register {dim}={e['dimensions'][dim]}")
    for f in sorted(ROOT.rglob("*.md")):
        if ".git" in f.parts or f.relative_to(ROOT).parts[0] == "audits":
            continue
        for m in CLAIM_RE.finditer(f.read_text(encoding="utf-8", errors="replace")):
            errors.append(f"{f.relative_to(ROOT)}: wording claims clearance/verification: {m.group(0)!r}")
    check_leaks(entries, errors)
    for e in errors:
        print("ERROR:", e)
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    print(f"check_sources: {len(entries)} register entries ({summary}), "
          f"{len(covered)} files covered, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
