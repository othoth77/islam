#!/usr/bin/env python3
"""Build sources/source-register.json (schema 2), sources/bibliography.md and CONTENT_STATUS.md.

Inputs
  sources/openiti-works.json        what was imported from OpenITI (identity, edition, upstream hash)
  sources/rights-assessments.json   per-work assessment (AI-agent audit, human review pending): pinned commit, editorial
                                    material found, licence basis, publication decision
  the Tanzil Quran files (pinned by quran/metadata/source-lock.json)

Every status is recorded in five separate dimensions (provenance, licence,
integrity, human comparison, scholarly review) plus a publication state.  There
is deliberately no single "verified" label.  The output is deterministic so CI
can rebuild it and require a zero diff.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
OPENITI_LICENSE = "CC BY-NC-SA 4.0"
OPENITI_LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
OPENITI_CITATION = ("Nigst, Lorenz; Romanov, Maxim; Savant, Sarah Bowen; Seydi, Masoumeh; "
                    "Verkinderen, Peter; et al. OpenITI: a Machine-Readable Corpus of Islamicate "
                    "Texts, release 2025.1.9. Zenodo. https://doi.org/10.5281/zenodo.3082463")
OPENITI_EVIDENCE = ["https://openiti.org/docs/Terms%20of%20Use.html",
                    "https://openiti.org/documentation/",
                    "https://doi.org/10.5281/zenodo.3082463"]


def hashes(paths: list[str]) -> dict[str, str]:
    out = {}
    for rel in paths:
        p = ROOT / rel
        if not p.exists():
            continue
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in files:
            if f.name == "README.md" and f.parent != ROOT:
                continue
            out[str(f.relative_to(ROOT))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def quran_entry() -> dict:
    paths = ["quran/surahs", "quran/quran-full.md", "quran/metadata"]
    lock = load("quran/metadata/source-lock.json")
    return {
        "id": "quran-hafs-uthmani", "title_ar": "القرآن الكريم — رواية حفص عن عاصم",
        "title_en": "The Holy Quran, Hafs 'an 'Asim, Uthmani script", "author": "—",
        "category": "quran", "work_type": "edition",
        "source_name": "Tanzil Quran Text (Uthmani, Version 1.1) + Tanzil Quran Metadata v1.0",
        "source_url": "https://tanzil.net/download/",
        "edition": "Tanzil Uthmani v1.1 (verified by the Tanzil Project; Madina Mushaf text)",
        "license": "CC BY 3.0 — verbatim copies only, changing the text is not allowed",
        "license_url": "https://tanzil.net/docs/text_license",
        "redistribution": "allowed-verbatim", "publication": "published",
        "dimensions": {"provenance": "pinned", "licence": "explicit-licence",
                       "integrity": "byte-identical-to-pinned-source",
                       "human_comparison": "not-applicable", "scholarly_review": "upstream-only"},
        "licence_evidence": {
            "basis": "Explicit licence from the publisher of the digital text (Tanzil Project): "
                     "CC BY 3.0, verbatim copying permitted with the copyright block and a link to tanzil.net.",
            "evidence_urls": ["https://tanzil.net/docs/text_license", "https://tanzil.net/download/"],
            "legal_review": "not-done",
            "concerns": [],
        },
        "provenance_detail": {"upstream_id": "tanzil-uthmani-1.1", "pinned_sha256": lock},
        "verification": "scripts/validate_quran.py: every ayah byte-identical to the pinned Tanzil XML; "
                        "114 surahs / 6236 ayat; complete copyright block in every derived file",
        "paths": paths, "sha256": hashes(paths),
    }


def openiti_entries(assess: dict) -> list[dict]:
    out = []
    for w in load("sources/openiti-works.json"):
        if w["id"] not in assess:
            raise SystemExit(f"REFUSED: {w['id']} has no entry in sources/rights-assessments.json")
        a = assess[w["id"]]
        pub = a["publication"]
        if pub == "published" and (a.get("quarantine_reason") or a.get("last_published")):
            raise SystemExit(f"REFUSED: {w['id']} is marked published but still has quarantine_reason / "
                             "last_published; lifting a quarantine needs a recorded legal review and removal "
                             "of those fields in a reviewed change")
        pinned_url = a["pinned_url"]
        e = {
            "id": w["id"], "title_ar": w["title_ar"], "title_en": w["title_en"],
            "author": f"{w['author_ar']} (d. {w['author_death_ah']} AH)",
            "author_death_ah": w["author_death_ah"], "category": w["category"],
            "work_type": "original",
            "source_name": f"OpenITI corpus, version {w['openiti_version']} ({w['openiti_status']})",
            "source_url": w["source_url"],
            "edition": w["edition"] or "not stated in OpenITI metadata",
            "license": OPENITI_LICENSE + " (OpenITI corpus licence; see licence_evidence.concerns)",
            "license_url": OPENITI_LICENSE_URL,
            "redistribution": "allowed-noncommercial" if pub == "published" else "uncertain",
            "publication": pub,
            "dimensions": {
                "provenance": "pinned",
                "licence": "assessed-pending-legal-review" if pub == "published" else "uncertain",
                "integrity": "upstream-hash-verified",
                "human_comparison": "not-done",
                "scholarly_review": "not-done",
            },
            "licence_evidence": {
                "basis": a["basis"],
                "evidence_urls": OPENITI_EVIDENCE + a.get("evidence_urls", []),
                "legal_review": "not-done",
                "concerns": a.get("concerns", []),
                "assessed_by": a.get("assessed_by", "unknown"),
                **({"prior_assessment": a["prior_assessment"]} if a.get("prior_assessment") else {}),
            },
            "provenance_detail": {
                "upstream_id": w["openiti_version"],
                "upstream_collection": a.get("upstream_collection", "unknown"),
                "editor": a.get("editor", "unknown"),
                "editor_death": a.get("editor_death", "unknown"),
                "modern_editorial_material": a.get("modern_editorial_material", "not assessed"),
                "pinned_commit": a["pinned_commit"], "pinned_url": pinned_url,
                "upstream_sha256": w["upstream_sha256"], "corpus_release": a.get("corpus_release", "not determined"),
                "citation": OPENITI_CITATION,
            },
            **({"attribution_note": w["attribution_note"]} if w.get("attribution_note") else {}),
            "verification": "Upstream file sha256 checked before conversion (scripts/import_openiti.py); "
                            "machine conversion of OpenITI mARkdown; not collated against the printed edition",
            "paths": [w["dest"]],
        }
        if pub == "published":
            e["sha256"] = hashes([w["dest"]])
        else:
            if a.get("last_published"):
                e["last_published"] = a["last_published"]
            e["quarantine"] = {
                "reason": a["quarantine_reason"],
                "required_action": a["required_action"],
                "reproduce": f"python3 scripts/import_openiti.py <dir with {w['openiti_file']}> "
                             f"--only {w['id']} --include-quarantined  (sha256-checked)",
            }
        out.append(e)
    return out


def editorial_entry() -> dict:
    paths = ["aqeedah/introduction.md", "aqeedah/sunni-aqeedah.md", "aqeedah/ashari.md",
             "aqeedah/maturidi.md", "aqeedah/athari.md",
             *[f"quran/riwayat/{r}/{n}" for r in ("hafs", "qalun", "warsh")
               for n in ("README.md", "manifest.json")]]
    return {
        "id": "project-editorial", "title_ar": "صفحات تعريفية من تحرير المشروع",
        "title_en": "Project-written overview pages and manifests", "author": "islam repository contributors",
        "category": "editorial", "work_type": "editorial", "source_name": "this repository",
        "source_url": "https://github.com/othoth77/islam", "license": "CC BY-SA 4.0",
        "redistribution": "allowed", "publication": "editorial",
        "dimensions": {"provenance": "not-applicable", "licence": "project-own",
                       "integrity": "not-applicable", "human_comparison": "not-applicable",
                       "scholarly_review": "not-done"},
        "licence_evidence": {"basis": "Written by repository contributors and licensed CC BY-SA 4.0.",
                             "evidence_urls": ["https://creativecommons.org/licenses/by-sa/4.0/"],
                             "legal_review": "not-done", "concerns": []},
        "notes": "Orientation only; attributes nothing to any scholar beyond well-established facts. "
                 "Pending scholarly review.",
        "paths": paths,
    }


NOT_IMPORTED = [
    ("quran-qalun", "القرآن الكريم — رواية قالون عن نافع", "Quran, Qalun 'an Nafi'", "—", "quran",
     "KFGQPC Qalun text (King Fahd Glorious Quran Printing Complex)", "https://qurancomplex.gov.sa/",
     "all rights reserved; no redistribution licence found", "not-allowed", "restricted",
     "Written permission from KFGQPC required (draft request: quran/riwayat/qalun/README.md)."),
    ("quran-warsh", "القرآن الكريم — رواية ورش عن نافع", "Quran, Warsh 'an Nafi'", "—", "quran",
     "KFGQPC Warsh text (King Fahd Glorious Quran Printing Complex)", "https://qurancomplex.gov.sa/",
     "all rights reserved; no redistribution licence found", "not-allowed", "restricted",
     "Written permission from KFGQPC required (draft request: quran/riwayat/warsh/README.md)."),
    ("tafsir-saadi", "تيسير الكريم الرحمن", "Taysir al-Karim al-Rahman (al-Sa'di)",
     "عبد الرحمن السعدي (d. 1376 AH / 1956 CE)", "tafsir",
     "OpenITI (scraped from altafsir.com)", "https://github.com/OpenITI/1400AH",
     "author d. 1956: possibly in copyright in the US (URAA restoration); altafsir.com terms",
     "uncertain", "uncertain", "Legal review required before any import."),
    ("hadith-gradings", "أحكام المحدثين على الأحاديث", "Hadith authenticity gradings (modern scholars)",
     "various modern scholars", "hadith", "no legally reusable dataset identified",
     "https://github.com/othoth77/islam/blob/main/RESEARCH_BACKLOG.md",
     "gradings come from copyrighted modern works; common datasets copy sunnah.com, whose terms forbid this",
     "not-allowed", "restricted", "Permission from a grading publisher or an openly licensed dataset required."),
    ("aqaid-nasafi", "العقائد النسفية", "al-'Aqa'id al-Nasafiyya", "نجم الدين عمر النسفي (d. 537 AH)", "aqeedah",
     "no redistributable machine-readable source found", "https://github.com/OpenITI", "n/a", "unknown", "unknown",
     "Find a source with a licence and pinned provenance."),
    ("matn-ibn-ashir", "متن ابن عاشر (المرشد المعين)", "Matn Ibn 'Ashir (al-Murshid al-Mu'in)",
     "عبد الواحد بن عاشر (d. 1040 AH)", "fiqh-maliki",
     "only embedded in Mayyara's commentary", "https://github.com/OpenITI/1075AH", "n/a", "unknown", "unknown",
     "Standalone matn not found; extraction would need human review."),
]


def not_imported_entries() -> list[dict]:
    out = []
    for (i, ta, te, au, cat, sn, su, lic, red, licdim, note) in NOT_IMPORTED:
        out.append({
            "id": i, "title_ar": ta, "title_en": te, "author": au, "category": cat,
            "work_type": "original", "source_name": sn, "source_url": su, "license": lic,
            "redistribution": red, "publication": "not-imported",
            "dimensions": {"provenance": "unknown" if licdim == "unknown" else "documented",
                           "licence": licdim, "integrity": "not-applicable",
                           "human_comparison": "not-applicable", "scholarly_review": "not-done"},
            "licence_evidence": {"basis": lic, "evidence_urls": [su], "legal_review": "not-done",
                                 "concerns": [note]},
            "notes": note, "paths": [],
        })
    return out


PUB_AR = {"published": "منشور", "quarantined": "محجوز (غير منشور)", "not-imported": "غير مستورد",
          "editorial": "تحريري"}


def content_status(works: list[dict]) -> str:
    counts: dict[str, int] = {}
    for w in works:
        counts[w["publication"]] = counts.get(w["publication"], 0) + 1
    L = [
        "# حالة المحتوى — Content status", "",
        "> Generated by `scripts/build_register.py` from `sources/source-register.json` — do not edit by hand.", "",
        "كل عمل يُقيَّم على خمسة أبعاد مستقلة، ولا توجد علامة واحدة اسمها «موثَّق». "
        "Each work is assessed on five independent dimensions; there is deliberately no single “verified” label.", "",
        "| Dimension | Meaning |", "|---|---|",
        "| Provenance | `pinned`: exact upstream file identified by commit and sha256 |",
        "| Licence | `explicit-licence`: the publisher of the digital text grants it in writing; "
        "`assessed-pending-legal-review`: project assessment under QUALITY_POLICY.md, **not legal clearance**; "
        "`uncertain` / `restricted`: not publishable |",
        "| Integrity | `byte-identical-to-pinned-source`: every unit compared with the source; "
        "`upstream-hash-verified`: the source file's sha256 was checked before machine conversion (the conversion itself is not collated) |",
        "| Human comparison | comparison of our text against the stated printed edition by a person |",
        "| Scholarly review | review of attribution and content by a qualified scholar |", "",
        "Publication: " + ", ".join(f"`{k}` = {v}" for k, v in sorted(counts.items())) + ".", "",
        "| Work | Category | Publication | Provenance | Licence | Integrity | Human comparison | Scholarly review | Legal review |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for w in works:
        d = w["dimensions"]
        name = f"`{w['id']}` {w['title_ar']}"
        L.append(f"| {name} | {w['category']} | {w['publication']} | {d['provenance']} | {d['licence']} | "
                 f"{d['integrity']} | {d['human_comparison']} | {d['scholarly_review']} | "
                 f"{w['licence_evidence']['legal_review']} |")
    L += ["", "## Quarantined works — الأعمال المحجوزة", "",
          "Their text is not in the tree. The evidence is kept in the register (pinned upstream URL and sha256), "
          "and the import is reproducible with the command listed there.", "",
          "| Work | Reason | Required action |", "|---|---|---|"]
    for w in works:
        if w["publication"] == "quarantined":
            q = w["quarantine"]
            L.append(f"| `{w['id']}` | {q['reason']} | {q['required_action']} |")
    L += ["", "## Not imported — غير مستورد", "", "| Work | Reason |", "|---|---|"]
    for w in works:
        if w["publication"] == "not-imported":
            L.append(f"| `{w['id']}` {w['title_ar']} | {w['license']}. {w['notes']} |")
    L.append("")
    return "\n".join(L)


STATUS_AR = {
    "published": "منشور",
    "quarantined": "محجوز — النص غير منشور",
}
SECTIONS = {
    "aqeedah/texts": ("المتون العقدية", "../../", "الصفحات التعريفية في [المجلد الأعلى](../introduction.md)."),
    "fiqh": ("الفقه على المذاهب الأربعة", "../",
             "كل مذهب في مجلد مستقل. **عناية خاصة بالمذهب المالكي** لمكانته التاريخية في تونس. "
             "متن ابن عاشر (المرشد المعين) غير متوفر مستقلًا؛ هو مضمَّن في شرح ميارة «الدر الثمين»."),
    "fiqh/maliki": ("المذهب المالكي", "../../", ""),
    "fiqh/hanafi": ("المذهب الحنفي", "../../", ""),
    "fiqh/shafii": ("المذهب الشافعي", "../../", ""),
    "fiqh/hanbali": ("المذهب الحنبلي", "../../", ""),
    "hadith": ("الحديث النبوي", "../",
               "متون الكتب الستة وموطأ مالك من مدونة OpenITI. لا توجد أحكام على الأحاديث: بيانات أحكام المحققين "
               "المعاصرين غير قابلة لإعادة النشر قانونيًا، وأحكام المؤلفين أنفسهم (كقول الترمذي «حسن صحيح») جزء من المتن. "
               "نتائج فحص الترقيم والبيانات في [hadith-audit.md](../audits/2026-12-19/hadith-audit.md)."),
    "tafsir": ("التفسير", "../", "**تفسير السعدي غير مستورد** — انظر [saadi/README.md](saadi/README.md)."),
    "seerah": ("السيرة النبوية", "../", ""),
    "islamic-history": ("التاريخ الإسلامي", "../", ""),
    "scholars": ("تراجم العلماء", "../", ""),
}


def section_indexes(works: list[dict]) -> dict[str, str]:
    """Section README files, generated so they always agree with the register."""
    out = {}
    for sec, (title, up, intro) in SECTIONS.items():
        rows = [w for w in works if w["publication"] in {"published", "quarantined"} and w["paths"]
                and w["paths"][0].startswith(sec + "/") and w["category"] != "quran"]
        L = [f"# {title}", "", "> مولّد آليًا من سجل المصادر — لا يُحرَّر يدويًا.", ""]
        if intro:
            L += [intro, ""]
        if rows and all(w["publication"] == "quarantined" for w in rows):
            L += ["**كل الأعمال في هذا القسم محجوزة** ونصوصها غير منشورة هنا: بعضها بقرار مؤقت من مالك المستودع "
                  "(2026-12-19) إلى حين مراجعة قانونية لسلسلة الحقوق، وبعضها لأسباب وجدها التدقيق. السبب والإجراء "
                  f"المطلوب لكل عمل في [CONTENT_STATUS.md]({up}CONTENT_STATUS.md)؛ ومصدره المثبّت وبصمة ملف المصدر "
                  f"وبصمات ملفاته عند آخر نشر محفوظة في [سجل المصادر]({up}sources/source-register.json).", ""]
        elif any(w["publication"] == "quarantined" for w in rows):
            L += [f"بعض الأعمال محجوزة؛ انظر [CONTENT_STATUS.md]({up}CONTENT_STATUS.md).", ""]
        L += ["| العمل | المؤلف | الطبعة في المصدر | النشر |", "|---|---|---|---|"]
        for w in rows:
            rel = w["paths"][0][len(sec) + 1:]
            name = (f"[{w['title_ar']}]({rel}/README.md)" if w["publication"] == "published" else w["title_ar"])
            ed = (w.get("edition") or "").replace("|", "/")
            L.append(f"| {name} — {w['title_en']} (`{w['id']}`) | {w['author']} | {ed} | {STATUS_AR[w['publication']]} |")
        L.append("")
        out[f"{sec}/README.md"] = "\n".join(L)
    return out


def build_works() -> list[dict]:
    assess = load("sources/rights-assessments.json")["works"]
    return [quran_entry(), *openiti_entries(assess), editorial_entry(), *not_imported_entries()]


def main() -> None:
    works = build_works()
    reg = {"schema_version": 2, "generated_by": "scripts/build_register.py",
           "note": "Licence fields are assessments (OpenITI works: AI-agent audit of 2026-12-19, not yet "
                   "reviewed by a person); legal_review records whether a qualified person reviewed them. "
                   "No script can establish legal ownership.",
           "works": works}
    (ROOT / "sources/source-register.json").write_text(
        json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "CONTENT_STATUS.md").write_text(content_status(works), encoding="utf-8")
    for rel, text in section_indexes(works).items():
        (ROOT / rel).write_text(text, encoding="utf-8")

    lines = ["# المراجع — Bibliography", "",
             "مولّد آليًا من [source-register.json](source-register.json). "
             "انظر [CONTENT_STATUS.md](../CONTENT_STATUS.md) لأبعاد الحالة الخمسة.", ""]
    for cat in dict.fromkeys(w["category"] for w in works):
        lines += [f"## {cat}", "", "| العمل | المؤلف | الطبعة / المصدر | الترخيص | النشر |", "|---|---|---|---|---|"]
        for w in works:
            if w["category"] == cat:
                link = (f"[{w['title_ar']}](../{w['paths'][0]})"
                        if w["paths"] and w["publication"] in {"published", "editorial"} else w["title_ar"])
                ed = (w.get("edition") or w["source_name"]).replace("|", "/")
                lines.append(f"| {link} | {w['author']} | {ed} | {w['license']} | {PUB_AR[w['publication']]} |")
        lines.append("")
    (ROOT / "sources/bibliography.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"register: {len(works)} entries")


if __name__ == "__main__":
    main()
