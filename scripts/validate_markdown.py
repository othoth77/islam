#!/usr/bin/env python3
"""Repository-wide Markdown checks (no third-party dependencies).

  * every .md file is valid UTF-8 and has no NUL / replacement characters
  * YAML front matter, when present, is closed
  * code fences are balanced
  * internal links ([text](path) and [text](path#anchor)) resolve to files;
    #ayah-S-A anchors resolve to an existing ayah id in the target file
Exit code 1 on any failure.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
ID_RE = re.compile(r'id="([^"]+)"')
SKIP_DIRS = {".git", "node_modules", ".venv"}


def md_files():
    for p in ROOT.rglob("*.md"):
        if not SKIP_DIRS.intersection(p.relative_to(ROOT).parts):
            yield p


def main() -> int:
    errors: list[str] = []
    ids_cache: dict[Path, set[str]] = {}
    count = 0
    for f in sorted(md_files()):
        count += 1
        rel = f.relative_to(ROOT)
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: not valid UTF-8")
            continue
        if "\x00" in text or "�" in text:
            errors.append(f"{rel}: contains NUL or U+FFFD")
        lines = text.splitlines()
        if lines and lines[0] == "---" and "---" not in lines[1:]:
            errors.append(f"{rel}: unclosed front matter")
        if sum(1 for ln in lines if ln.lstrip().startswith("```")) % 2:
            errors.append(f"{rel}: unbalanced code fence")
        body = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in LINK_RE.findall(body):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("//"):
                continue  # external link
            path_part, _, anchor = target.partition("#")
            dest = f.resolve() if not path_part else (f.parent / unquote(path_part)).resolve()
            if not dest.is_relative_to(ROOT.resolve()):
                errors.append(f"{rel}: link leaves the repository -> {target}")
                continue
            if not dest.exists():
                errors.append(f"{rel}: broken link -> {target}")
                continue
            if anchor.startswith("ayah-") or anchor.startswith("surah-"):
                if dest not in ids_cache:
                    ids_cache[dest] = set(ID_RE.findall(dest.read_text(encoding="utf-8")))
                if anchor not in ids_cache[dest]:
                    errors.append(f"{rel}: missing anchor -> {target}")
    for e in errors:
        print("ERROR:", e)
    print(f"validate_markdown: {count} files, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
