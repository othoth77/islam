#!/usr/bin/env python3
"""Build sources/source-register.json and sources/bibliography.md.

Entries come from: the Tanzil Quran (pinned), sources/openiti-works.json,
project-written (editorial) pages, and works researched but not imported.
Every imported file gets a sha256 so check_sources.py can detect silent edits.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPENITI_LICENSE = "CC BY-NC-SA 4.0"
OPENITI_LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
OPENITI_CITATION = ("Nigst, Lorenz; Romanov, Maxim; Savant, Sarah Bowen; Seydi, Masoumeh; "
                    "Verkinderen, Peter; et al. OpenITI: a Machine-Readable Corpus of Islamicate "
                    "Texts, release 2025.1.9. Zenodo. https://doi.org/10.5281/zenodo.3082463")


def hashes(paths: list[str]) -> dict[str, str]:
    out = {}
    for rel in paths:
        p = ROOT / rel
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in files:
            if f.name == "README.md" and f.parent != ROOT:
                continue
            out[str(f.relative_to(ROOT))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def main() -> None:
    works = []
    hafs_paths = ["quran/surahs", "quran/quran-full.md", "quran/metadata"]
    works.append({
        "id": "quran-hafs-uthmani", "title_ar": "القرآن الكريم — رواية حفص عن عاصم",
        "title_en": "The Holy Quran, Hafs 'an 'Asim, Uthmani script", "author": "—",
        "category": "quran", "work_type": "edition",
        "source_name": "Tanzil Quran Text (Uthmani, Version 1.1) + Tanzil Quran Metadata v1.0",
        "source_url": "https://tanzil.net/download/",
        "edition": "Tanzil Uthmani v1.1 (verified by Tanzil Project; based on the Madina Mushaf text)",
        "license": "CC BY 3.0 — verbatim copies only, changing the text is not allowed",
        "license_url": "https://tanzil.net/docs/text_license",
        "redistribution": "allowed-verbatim", "status": "imported-verified",
        "verification": "scripts/validate_quran.py: every ayah byte-identical to the pinned Tanzil XML; 114 surahs / 6236 ayat",
        "paths": hafs_paths, "sha256": hashes(hafs_paths),
    })
    for w in json.loads((ROOT / "sources/openiti-works.json").read_text(encoding="utf-8")):
        works.append({
            "id": w["id"], "title_ar": w["title_ar"], "title_en": w["title_en"],
            "author": f"{w['author_ar']} (d. {w['author_death_ah']} AH)",
            "author_death_ah": w["author_death_ah"], "category": w["category"],
            "work_type": "original",
            "source_name": f"OpenITI corpus, version {w['openiti_version']} ({w['openiti_status']})",
            "source_url": w["source_url"], "upstream_sha256": w["upstream_sha256"],
            "edition": w["edition"] or "not stated in OpenITI metadata",
            "license": OPENITI_LICENSE, "license_url": OPENITI_LICENSE_URL,
            "redistribution": "allowed-noncommercial", "status": "imported-pending-review",
            "verification": "machine conversion of OpenITI markup (scripts/import_openiti.py); "
                            "text not collated against the printed edition",
            "notes": "OpenITI texts derive from digital libraries (Shamela, JK, altafsir.com); "
                     "OpenITI's 2023 Clean operation removed editors' paratext. " + OPENITI_CITATION,
            "paths": [w["dest"]], "sha256": hashes([w["dest"]]),
        })
    editorial = ["aqeedah/introduction.md", "aqeedah/sunni-aqeedah.md", "aqeedah/ashari.md",
                 "aqeedah/maturidi.md", "aqeedah/athari.md", "quran/riwayat"]
    works.append({
        "id": "project-editorial", "title_ar": "صفحات تعريفية من تحرير المشروع",
        "title_en": "Project-written overview pages and manifests", "author": "islam repository contributors",
        "category": "editorial", "work_type": "editorial", "source_name": "this repository",
        "source_url": "https://github.com/othoth77/islam", "license": "CC BY-SA 4.0",
        "redistribution": "allowed", "status": "editorial",
        "notes": "Orientation only; attributes nothing to any scholar. Pending scholarly review.",
        "paths": editorial,
    })
    not_imported = [
        ("quran-qalun", "القرآن الكريم — رواية قالون عن نافع", "Quran, Qalun 'an Nafi'", "—", "quran",
         "KFGQPC Qalun 3.0", "https://qurancomplex.gov.sa/fonts", "all rights reserved; font licence forbids modification",
         "not-allowed", "Needs written permission from KFGQPC (see quran/riwayat/qalun/README.md)"),
        ("quran-warsh", "القرآن الكريم — رواية ورش عن نافع", "Quran, Warsh 'an Nafi'", "—", "quran",
         "KFGQPC Warsh 3.0", "https://qurancomplex.gov.sa/fonts", "all rights reserved; font licence forbids modification",
         "not-allowed", "Needs written permission from KFGQPC (see quran/riwayat/warsh/README.md)"),
        ("tafsir-saadi", "تيسير الكريم الرحمن", "Taysir al-Karim al-Rahman (al-Sa'di)", "عبد الرحمن السعدي (d. 1376 AH / 1956 CE)",
         "tafsir", "OpenITI Tafsir10098 (scraped from altafsir.com)", "https://github.com/OpenITI/1400AH",
         "uncertain: author d. 1956; possible US copyright restoration (URAA); altafsir.com copyright",
         "unknown", "Excluded pending legal review"),
        ("hadith-gradings", "أحكام المحدثين على الأحاديث", "Hadith authenticity gradings (al-Albani, al-Arna'ut, etc.)",
         "various modern scholars", "hadith", "fawazahmed0/hadith-api (text and grades copied from sunnah.com / al-maktaba.org)",
         "https://github.com/fawazahmed0/hadith-api", "sunnah.com terms forbid mass reproduction; gradings come from copyrighted modern works",
         "not-allowed", "Needs permission from sunnah.com or the grading publishers"),
        ("aqaid-nasafi", "العقائد النسفية", "al-'Aqa'id al-Nasafiyya", "نجم الدين عمر النسفي (d. 537 AH)", "aqeedah",
         "not found in OpenITI or Arabic Wikisource", "https://github.com/OpenITI", "n/a", "unknown",
         "No machine-readable redistributable source found"),
        ("matn-ibn-ashir", "متن ابن عاشر (المرشد المعين)", "Matn Ibn 'Ashir (al-Murshid al-Mu'in)", "عبد الواحد بن عاشر (d. 1040 AH)",
         "fiqh-maliki", "only embedded in Mayyara's commentary (fiqh/maliki/durr-thamin)", "https://github.com/OpenITI/1075AH",
         "n/a", "unknown", "Standalone matn not found; would need extraction + human review"),
    ]
    for (i, ta, te, au, cat, sn, su, lic, red, note) in not_imported:
        works.append({"id": i, "title_ar": ta, "title_en": te, "author": au, "category": cat,
                      "work_type": "original", "source_name": sn, "source_url": su, "license": lic,
                      "redistribution": red, "status": "not-imported", "notes": note, "paths": []})
    reg = {"schema_version": 1, "generated_by": "scripts/build_register.py", "works": works}
    (ROOT / "sources/source-register.json").write_text(
        json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    lines = ["# المراجع — Bibliography", "",
             "مولّد آليًا من [source-register.json](source-register.json). "
             "الحالة: `imported-verified` = مُتحقق آليًا مقابل المصدر؛ `imported-pending-review` = مستورد دون مقابلة بشرية بالطبعة؛ `not-imported` = لم يُستورد.", ""]
    for cat in dict.fromkeys(w["category"] for w in works):
        lines += [f"## {cat}", "", "| العمل | المؤلف | الطبعة / المصدر | الترخيص | الحالة |", "|---|---|---|---|---|"]
        for w in works:
            if w["category"] == cat:
                link = f"[{w['title_ar']}](../{w['paths'][0]})" if w["paths"] else w["title_ar"]
                ed = (w.get("edition") or w["source_name"]).replace("|", "/")
                lines.append(f"| {link} | {w['author']} | {ed} | {w['license']} | `{w['status']}` |")
        lines.append("")
    (ROOT / "sources/bibliography.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"register: {len(works)} entries")


if __name__ == "__main__":
    main()
