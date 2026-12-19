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

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
        if v == 0 and p == 0:
            return ""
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
        if not line.strip():
            continue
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
        f"source_url: {w['source_url']}",
        f"license: {LICENSE_LINE}",
        "status: imported-pending-review",
        "---",
        "",
        "> نص منقول آليًا من مدونة OpenITI دون تصحيح بشري في هذا المستودع. "
        "قد يختلف عن الطبعة المطبوعة؛ يُرجع إلى الطبعة عند الاستشهاد. "
        "أرقام [ج ص] تشير إلى صفحات الطبعة المذكورة.",
        "",
    ])


def main() -> int:
    src_dir = Path(sys.argv[1])
    works = json.loads(WORKS.read_text(encoding="utf-8"))
    for w in works:
        src = src_dir / w["openiti_file"]
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest() != w["upstream_sha256"]:
            print(f"REFUSED {w['id']}: upstream sha256 mismatch")
            return 1
        blocks = convert(data.decode("utf-8"))
        vols = sorted({v for v, _ in blocks})
        dest = ROOT / w["dest"]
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
            f"- **رابط المصدر:** {w['source_url']}",
            f"- **بصمة ملف المصدر (sha256):** `{w['upstream_sha256']}`",
            f"- **الترخيص:** {LICENSE_LINE}",
            "- **الحالة:** مستورد — بانتظار المراجعة البشرية (لم يُقابل بالطبعة المطبوعة)", "",
            "| المجلد | الملف | الحجم |", "|---|---|---|",
            *[f"| {v} | [{n}]({n}) | {s // 1024} KB |" for n, v, s in files], "",
        ]
        (dest / "README.md").write_text("\n".join(readme), encoding="utf-8")
        print(f"{w['id']}: {len(files)} volume file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
