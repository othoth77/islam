#!/usr/bin/env python3
"""Convert OpenITI mARkdown files into the library's Markdown, one file per volume.

Usage: python3 scripts/import_openiti.py <dir-with-downloaded-openiti-files>

The works, their upstream URL and the sha256 of each upstream file are listed in
sources/openiti-works.json; a file whose sha256 differs is refused.

Only OpenITI *markup* is changed; the Arabic text is copied as-is:
  * the OpenITI header (#META# lines) is dropped (its data goes in front matter)
  * "### |", "### ||" ... headings  -> "##", "###" ... ; "### $" (biography) -> "####"
  * "# |" (older JK chapter marker)   -> "###"; the word "AUTO" (machine-made header) removed
  * "# " paragraph marker removed; "~~" line continuations joined into one paragraph
  * PageVxxPyyy / PageEndVxxPyyy      -> page reference [ج xx ص yyy]; V00P000 dropped
  * msNNN milestones removed; @QB@ / @QE@ (Quran quotation) -> ﴿ / ﴾
  * %~% (hemistich separator)         -> " ... "; "\\ N \\" (hadith number) -> [N]
  * "### |PARATEXT|"                  -> an HTML comment marking edition paratext
Each volume (from the page markers) becomes vol-NN.md.
"""
from __future__ import annotations

import os
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sources import SECTION_DIRS  # noqa: E402

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
WORKS = ROOT / "sources" / "openiti-works.json"
LICENSE_LINE = "CC BY-NC-SA 4.0 (OpenITI corpus) — see LICENSES.md"

PAGE_RE = re.compile(r"Page(?:End)?V(\d+)P(\d+)")
MS_RE = re.compile(r"\s*\bms[0-9A-Z]+\b")
HADITH_NO_RE = re.compile(r"\\ (\d+) \\")
HEAD_RE = re.compile(r"^### (\|+|\$+)\s*(.*)$")
JK_HEAD_RE = re.compile(r"^# (\|+)\s*(.*)$")


def inline(text: str, state: dict) -> str:
    def page(m):
        v, p = int(m[1]), int(m[2])
        if v == 0:
            return ""  # V00 = no volume information in the source
        if v:
            state["vol"] = v
        return f" [ج {v} ص {p}] "
    text = PAGE_RE.sub(page, text)
    text = MS_RE.sub("", text)
    text = text.replace("@QB@", "﴿").replace("@QE@", "﴾").replace("%~%", " ... ")
    text = HADITH_NO_RE.sub(r"[\1]", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def convert(raw: str):
    """Yield (volume, markdown_block) in document order."""
    body = raw.split("#META#Header#End#", 1)[1]
    state = {"vol": None}
    para: list[str] = []
    blocks: list[tuple[int | None, str]] = []

    def flush():
        if para:
            vol_before = state["vol"]
            txt = inline(" ".join(para), state)
            if txt:
                blocks.append((vol_before or state["vol"], txt))
            para.clear()

    for line in body.splitlines():
        line = line.rstrip()
        if line.startswith("~~"):
            para.append(line[2:])
            continue
        flush()
        if not line.strip() or line.strip() == "#":
            continue  # bare '#' lines are empty paragraph markers, not headings
        m = HEAD_RE.match(line)
        if m:
            marks, title = m[1], m[2]
            if title.strip().upper() == "|PARATEXT|" or "PARATEXT" in title:
                blocks.append((state["vol"], "<!-- PARATEXT (مادة من الطبعة، ليست من المتن) -->"))
                continue
            level = min(len(marks) + 1, 6) if marks[0] == "|" else 4
            title = re.sub(r"^AUTO\s*", "", title.strip())
            t = inline(title, state)
            blocks.append((state["vol"], f"{'#' * level} {t}" if t else ""))
            continue
        m = JK_HEAD_RE.match(line)
        if m:
            t = inline(re.sub(r"^AUTO\s*", "", m[2]), state)
            blocks.append((state["vol"], f"### {t}" if t else ""))
            continue
        para.append(line[2:] if line.startswith("# ") else line)
    flush()
    first = next((v for v, _ in blocks if v), 1)
    out, cur = [], first
    for v, b in blocks:
        cur = v or cur
        if b:
            out.append((cur, b))
    return out


def front(w: dict, vol: int, nvols: int) -> str:
    return "\n".join([
        "---",
        f"work_id: {w['id']}",
        f"title_ar: {w['title_ar']}",
        f"title_en: \"{w['title_en']}\"",
        f"author_ar: {w['author_ar']}",
        f"author_death_ah: {w['author_death_ah']}",
        f"volume: {vol}",
        f"volumes_in_source: {nvols}",
        f"edition: \"{w['edition']}\"",
        f"source: OpenITI {w['openiti_version']}",
        f"source_url: {w['pinned_url']}",
        f"license: {LICENSE_LINE}",
        "publication: published",
        "provenance: pinned",
        "licence_status: assessed-pending-legal-review",
        "integrity: upstream-hash-verified",
        "human_comparison: not-done",
        "scholarly_review: not-done",
        "---",
        "",
        "> نص منقول آليًا من مدونة OpenITI دون تصحيح بشري في هذا المستودع. "
        "قد يختلف عن الطبعة المطبوعة؛ يُرجع إلى الطبعة عند الاستشهاد. "
        "أرقام [ج ص] تشير إلى صفحات الطبعة المذكورة.",
        "",
    ])


CONTENT_DIRS = {"hadith", "tafsir", "fiqh", "aqeedah", "seerah", "islamic-history", "scholars"}


def safe_paths(w: dict) -> bool:
    """The importer deletes and refills ``dest``: it must be a work folder below a content directory of this
    repository, not a section (SECTION_DIRS), and the source must be a plain file name in SRC_DIR (audit A9)."""
    dest, src = Path(w["dest"]), w["openiti_file"]
    if dest.is_absolute() or ".." in dest.parts or len(dest.parts) < 2 or dest.parts[0] not in CONTENT_DIRS \
            or dest.as_posix() in SECTION_DIRS:
        return False
    if (ROOT / dest).resolve() != ROOT.resolve() / dest:      # a symbolic link on the way
        return False
    return Path(src).name == src and src not in ("", ".", "..")


SHA_LABEL = "**بصمة ملف المصدر (sha256):**"      # in every README.md the importer writes
VOLUME_NAME = re.compile(r"vol-[0-9]{2,}\.md")


def own_file(p: Path, work_id: str) -> bool:
    """True for a regular file that looks like this work's import: its README.md by SHA_LABEL, a volume by its name
    and the work_id that opens its front matter. Later edits inside such a file are not noticed."""
    if p.is_symlink() or not p.is_file():
        return False
    if p.name == "README.md":
        return SHA_LABEL.encode() in p.read_bytes()
    return bool(VOLUME_NAME.fullmatch(p.name)) and p.read_bytes().startswith(f"---\nwork_id: {work_id}\n".encode())


def foreign_entries(dest: Path, work_id: str) -> list[str]:
    """Entries of an existing ``dest`` that do not look like an earlier import of this work: never deleted."""
    if not dest.exists():
        return []
    if not dest.is_dir():
        return [dest.name]
    return sorted(p.name for p in dest.iterdir() if not own_file(p, work_id))


def main() -> int:
    """Usage: import_openiti.py SRC_DIR [--only ID ...] [--include-quarantined]

    Works whose publication decision in sources/rights-assessments.json is
    'quarantined' are skipped unless --include-quarantined is given (for local
    review only: quarantined text must not be committed).
    """
    argv = sys.argv[1:]
    if not argv:
        print(main.__doc__)
        return 2
    src_dir = Path(argv[0])
    only = set(argv[argv.index("--only") + 1:]) - {"--include-quarantined"} if "--only" in argv else None
    include_q = "--include-quarantined" in argv
    assess_file = ROOT / "sources" / "rights-assessments.json"
    assess = json.loads(assess_file.read_text(encoding="utf-8"))["works"] if assess_file.exists() else {}
    works = json.loads(WORKS.read_text(encoding="utf-8"))
    for w in works:
        w = {**w, "pinned_url": assess.get(w["id"], {}).get("pinned_url", w["source_url"])}
        if only is not None and w["id"] not in only:
            continue
        if assess.get(w["id"], {}).get("publication") == "quarantined" and not include_q:
            print(f"skipped {w['id']}: quarantined (see CONTENT_STATUS.md)")
            continue
        if not safe_paths(w):
            print(f"REFUSED {w['id']}: dest or openiti_file is outside the allowed folders, or dest is a section")
            return 1
        src = src_dir / w["openiti_file"]
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest() != w["upstream_sha256"]:
            print(f"REFUSED {w['id']}: upstream sha256 mismatch")
            return 1
        blocks = convert(data.decode("utf-8"))
        vols = sorted({v for v, _ in blocks})
        dest = ROOT / w["dest"]
        if foreign := foreign_entries(dest, w["id"]):
            print(f"REFUSED {w['id']}: {w['dest']} holds entries the importer did not write "
                  f"({', '.join(map(ascii, foreign[:5]))}); nothing was deleted")
            return 1
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        files = []
        for v in vols:
            name = f"vol-{v:02d}.md"
            text = front(w, v, len(vols)) + "\n\n".join(b for vv, b in blocks if vv == v) + "\n"
            (dest / name).write_text(text, encoding="utf-8")
            files.append((name, v, len(text.encode("utf-8"))))
        readme = [
            f"# {w['title_ar']}", "",
            f"- **العنوان (لاتيني):** {w['title_en']}",
            f"- **المؤلف:** {w['author_ar']} (ت {w['author_death_ah']} هـ)",
            f"- **الطبعة المعتمدة في المصدر:** {w['edition'] or 'غير مذكورة'}",
            f"- **المصدر:** OpenITI `{w['openiti_version']}` ({'نسخة أساسية' if w['openiti_status'] == 'pri' else 'نسخة ثانوية'})",
            f"- **رابط المصدر (مثبّت على إيداع):** {w['pinned_url']}",
            f"- {SHA_LABEL} `{w['upstream_sha256']}`",
            f"- **الترخيص:** {LICENSE_LINE}",
            *([f"- **ملاحظة في النسبة / Attribution note:** {w['attribution_note']}"] if w.get("attribution_note") else []),
            "- **الحالة:** منشور؛ المصدر مثبّت؛ الترخيص مُقيَّم بانتظار مراجعة قانونية؛ "
            "لم يُقابل بالطبعة المطبوعة؛ لم يُراجع علميًا. التفاصيل في [CONTENT_STATUS.md]("
            f"{'../' * len(w['dest'].split('/'))}CONTENT_STATUS.md).", "",
            "| المجلد | الملف | الحجم |", "|---|---|---|",
            *[f"| {v} | [{n}]({n}) | {s // 1024} KB |" for n, v, s in files], "",
        ]
        (dest / "README.md").write_text("\n".join(readme), encoding="utf-8")
        print(f"{w['id']}: {len(files)} volume file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
