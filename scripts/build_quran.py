#!/usr/bin/env python3
"""Generate the Hafs Quran Markdown files from the verbatim Tanzil source XML.

The Quranic text is copied character-for-character from
quran/metadata/source/tanzil-quran-uthmani-v1.1.xml. Nothing is normalised,
re-ordered or corrected. validate_quran.py re-parses the Markdown and checks it
against the same XML, so any drift fails CI.

Usage: python3 scripts/build_quran.py
"""
from __future__ import annotations

import os
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
SRC = ROOT / "quran" / "metadata" / "source"
TEXT_XML = SRC / "tanzil-quran-uthmani-v1.1.xml"
DATA_XML = SRC / "tanzil-quran-data-v1.0.xml"
SURAH_DIR = ROOT / "quran" / "surahs"
META_DIR = ROOT / "quran" / "metadata"

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

REVELATION_AR = {"Meccan": "مكية", "Medinan": "مدنية"}


def tanzil_notice() -> str:
    """The copyright block exactly as Tanzil ships it (required in derived files)."""
    raw = TEXT_XML.read_text(encoding="utf-8")
    m = re.search(r"<!--(.*?)-->", raw, re.S)
    assert m, "Tanzil copyright block not found"
    return m.group(1).strip("\n")


def ar(n: int) -> str:
    return str(n).translate(AR_DIGITS)


def ayah_line(s: int, a: int, text: str) -> str:
    return f'<a id="ayah-{s}-{a}"></a>{text} ﴿{ar(a)}﴾'


def load():
    text_root = ET.parse(TEXT_XML).getroot()
    data_root = ET.parse(DATA_XML).getroot()
    meta = {int(e.get("index")): e.attrib for e in data_root.find("suras")}
    return text_root, data_root, meta


def front_matter(s: int, m: dict, count: int) -> str:
    return "\n".join([
        "---",
        f"surah: {s}",
        f"name_ar: {m['name']}",
        f"name_translit: {m['tname']}",
        f"name_en: {m['ename']}",
        f"revelation: {m['type']}",
        f"revelation_order: {m['order']}",
        f"ayah_count: {count}",
        "riwaya: hafs-an-asim",
        "verse_count_system: kufi",
        "source: Tanzil Quran Text (Uthmani, Version 1.1)",
        "source_url: https://tanzil.net/",
        "source_file: quran/metadata/source/tanzil-quran-uthmani-v1.1.xml",
        "license: CC BY 3.0, verbatim copies only (see LICENSES.md)",
        "text_integrity: byte-identical-to-pinned-source",
        "scholarly_review: upstream (Tanzil Project); not re-reviewed by this project",
        "---",
    ])


ATTRIBUTION = ("المصدر: [Tanzil Quran Text](https://tanzil.net/) — Tanzil Project, "
               "CC BY 3.0، نسخ حرفي فقط ([الترخيص](https://tanzil.net/docs/text_license)).")


def check_lock() -> dict:
    """The lock is maintained by hand; the build refuses to run on a changed source."""
    lock = json.loads((META_DIR / "source-lock.json").read_text(encoding="utf-8"))
    for name, digest in lock["files"].items():
        actual = hashlib.sha256((SRC / name).read_bytes()).hexdigest()
        if actual != digest:
            raise SystemExit(f"REFUSED: {name} sha256 {actual} != source-lock.json {digest}")
    return lock


def render() -> dict[str, str]:
    """Every generated file under quran/, as {relative path: content}. Writes nothing."""
    out: dict[str, str] = {}
    notice = tanzil_notice()
    text_root, data_root, meta = load()
    full = [
        "# القرآن الكريم — رواية حفص عن عاصم (الرسم العثماني)",
        "",
        "النص منقول حرفيًا من مشروع تنزيل (Tanzil) دون أي تعديل. "
        "عدد السور ١١٤ وعدد الآيات ٦٢٣٦ (العدّ الكوفي).",
        "",
        ATTRIBUTION,
        "",
        "<!--",
        notice,
        "-->",
        "",
    ]
    index_rows = []
    surahs_json = []
    for sura in text_root.findall("sura"):
        s = int(sura.get("index"))
        m = meta[s]
        ayat = sura.findall("aya")
        assert len(ayat) == int(m["ayas"]), f"surah {s}: count mismatch with metadata"
        slug = f"{s:03d}"
        lines = [front_matter(s, m, len(ayat)), "", "<!--", notice, "-->", "",
                 f"# سورة {m['name']}", "",
                 f"{REVELATION_AR[m['type']]} — عدد آياتها {ar(len(ayat))}", "",
                 ATTRIBUTION, ""]
        full += [f"## سورة {m['name']}", "", f'<a id="surah-{s}"></a>', ""]
        for aya in ayat:
            a = int(aya.get("index"))
            if aya.get("bismillah"):
                bl = f'<p class="basmala">{aya.get("bismillah")}</p>'
                lines += [bl, ""]
                full += [bl, ""]
            line = ayah_line(s, a, aya.get("text"))
            lines += [line, ""]
            full += [line, ""]
        out[f"quran/surahs/{slug}.md"] = "\n".join(lines)
        index_rows.append(f"| {ar(s)} | [{m['name']}]({slug}.md) | {m['tname']} | "
                          f"{REVELATION_AR[m['type']]} | {ar(len(ayat))} |")
        surahs_json.append({
            "index": s, "name_ar": m["name"], "name_translit": m["tname"],
            "name_en": m["ename"], "revelation": m["type"],
            "revelation_order": int(m["order"]), "ayah_count": len(ayat),
            "rukus": int(m["rukus"]), "start_offset": int(m["start"]),
            "file": f"quran/surahs/{slug}.md",
        })
    out["quran/quran-full.md"] = "\n".join(full)

    # Structural metadata (juz, hizb, manzil, ruku, page, sajda) from quran-data.xml.
    structure = {"source": "Tanzil Quran Metadata v1.0 (CC BY)",
                 "source_url": "https://tanzil.net/docs/quran_metadata"}
    for tag in ("juzs", "hizbs", "manzils", "rukus", "pages", "sajdas"):
        el = data_root.find(tag)
        structure[tag] = [{k: (int(v) if v.isdigit() else v) for k, v in c.attrib.items()}
                          for c in el]
    out["quran/metadata/surahs.json"] = (
        json.dumps({"riwaya": "hafs-an-asim", "surah_count": 114,
                    "source": "Tanzil Quran Text (Uthmani, Version 1.1) and Tanzil Quran Metadata v1.0",
                    "source_url": "https://tanzil.net/", "license": "CC BY 3.0 (https://tanzil.net/docs/text_license)",
                    "ayah_count": sum(x["ayah_count"] for x in surahs_json),
                    "surahs": surahs_json}, ensure_ascii=False, indent=1) + "\n")
    out["quran/metadata/structure.json"] = json.dumps(structure, ensure_ascii=False, indent=1) + "\n"
    out["quran/surahs/README.md"] = "\n".join([
        "# فهرس السور — رواية حفص عن عاصم", "",
        "| # | السورة | Transliteration | النزول | الآيات |",
        "|---|---|---|---|---|", *index_rows, ""])
    return out


def main() -> None:
    check_lock()
    files = render()
    for rel, content in files.items():
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / rel).write_text(content, encoding="utf-8")
    print(f"built {len(files)} files under quran/")


if __name__ == "__main__":
    main()
