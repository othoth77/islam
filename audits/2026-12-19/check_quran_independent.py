#!/usr/bin/env python3
"""Independent integrity audit of the Hafs Quran in othoth77/islam.

Written from scratch; shares no code with scripts/build_quran.py or
scripts/validate_quran.py. Read-only: it never writes into the repository.

Approach (deliberately different from the repo's validator):
  * the Tanzil XML is parsed TWICE, with pyexpat (SAX-style) and with a raw
    byte-level regex, and the two parses must agree exactly;
  * every line of every Markdown file is classified; any line that is not a
    known structural line, an ayah line or a basmala line is reported
    (the repo validator only looks at lines starting with '<a id="ayah-');
  * ayah texts are compared as raw UTF-8 bytes, and the full concatenated
    text is hashed on both sides;
  * the copyright block is compared byte-for-byte with the XML comment;
  * the sajdah sign U+06E9 inside the text is cross-checked against the
    <sajdas> metadata; juz/hizb/manzil/ruku/page markers are range-checked.

Usage: python3 -I check_quran_independent.py /path/to/islam [fresh_tanzil.xml]
Exit status 0 if every check passes, 1 otherwise.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
import xml.parsers.expat
from pathlib import Path

RESULTS: list[tuple[str, str, str]] = []  # (check id, PASS/FAIL/WARN, evidence)


def record(cid: str, ok: bool | None, evidence: str) -> None:
    status = "PASS" if ok else ("WARN" if ok is None else "FAIL")
    RESULTS.append((cid, status, evidence))


# --------------------------------------------------------------------------- XML

def parse_text_xml_expat(data: bytes):
    suras: list[dict] = []
    comments: list[str] = []
    p = xml.parsers.expat.ParserCreate("UTF-8")

    def start(name, attrs):
        if name == "sura":
            suras.append({"index": int(attrs["index"]), "name": attrs.get("name"), "ayat": []})
        elif name == "aya":
            suras[-1]["ayat"].append({"index": int(attrs["index"]), "text": attrs["text"],
                                      "bismillah": attrs.get("bismillah"),
                                      "extra": sorted(set(attrs) - {"index", "text", "bismillah"})})

    p.StartElementHandler = start
    p.CommentHandler = comments.append
    p.Parse(data, True)
    return suras, comments


def parse_text_xml_regex(data: bytes):
    """Byte-level parse; no XML library. Valid only because the file has no
    entities ('&' count is checked to be zero)."""
    out = {}
    for sm in re.finditer(rb'<sura index="(\d+)" name="([^"]*)">(.*?)</sura>', data, re.S):
        s = int(sm[1])
        ayat = []
        for am in re.finditer(rb'<aya ([^>]*?)\s*/>', sm[3]):
            attrs = dict(re.findall(rb'(\w+)="([^"]*)"', am[1]))
            ayat.append((int(attrs[b"index"]), attrs[b"text"], attrs.get(b"bismillah")))
        out[s] = ayat
    return out


def parse_attrs_regex(data: bytes, tag: bytes):
    return [dict((k.decode(), v.decode()) for k, v in re.findall(rb'(\w+)="([^"]*)"', m[1]))
            for m in re.finditer(rb"<" + tag + rb" ([^>]*?)\s*/>", data)]


# --------------------------------------------------------------------------- MD

AYAH_RE = re.compile(r'^<a id="ayah-(\d+)-(\d+)"></a>(.*) ﴿([٠-٩]+)﴾$')
BASMALA_RE = re.compile(r'^<p class="basmala">(.*)</p>$')
AR2INT = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
SUSPICIOUS = {"﻿", "​", "‌", "‍", "‎", "‏", "‪", "‫",
              "‬", "‭", "‮", "⁦", "⁧", "⁨", "⁩", "\r", " "}


def extract_comment_blocks(text: str) -> list[str]:
    return re.findall(r"<!--\n(.*?)\n-->", text, re.S)


def parse_md(path: Path, notice_body: str):
    """Return (ayat, basmalas, unknown_lines, front_matter, comment_blocks)."""
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    lines = text.split("\n")
    ayat, basmalas, unknown = [], [], []
    fm: dict[str, str] = {}
    i = 0
    if lines and lines[0] == "---":
        i = 1
        while lines[i] != "---":
            k, _, v = lines[i].partition(": ")
            fm[k] = v
            i += 1
        i += 1
    in_comment = False
    for n in range(i, len(lines)):
        ln = lines[n]
        if in_comment:
            if ln == "-->":
                in_comment = False
            continue
        if ln == "<!--":
            in_comment = True
            continue
        if ln == "":
            continue
        m = AYAH_RE.match(ln)
        if m:
            ayat.append((int(m[1]), int(m[2]), m[3], int(m[4].translate(AR2INT)), n + 1))
            continue
        m = BASMALA_RE.match(ln)
        if m:
            basmalas.append((m[1], n + 1, len(ayat)))  # len(ayat) = position before next ayah
            continue
        if re.match(r"^#{1,2} سورة \S", ln) or re.match(r'^<a id="surah-\d+"></a>$', ln) \
                or re.match(r"^(مكية|مدنية) — عدد آياتها [٠-٩]+$", ln) \
                or ln.startswith("# القرآن الكريم — ") or ln.startswith("النص منقول حرفيًا"):
            continue
        unknown.append((n + 1, ln[:80]))
    return ayat, basmalas, unknown, fm, extract_comment_blocks(text), raw


# --------------------------------------------------------------------------- main

def main(root: Path, fresh: Path | None) -> int:
    src = root / "quran/metadata/source"
    text_xml = src / "tanzil-quran-uthmani-v1.1.xml"
    data_xml = src / "tanzil-quran-data-v1.0.xml"
    tb, db = text_xml.read_bytes(), data_xml.read_bytes()

    # C01 source lock
    lock = json.loads((root / "quran/metadata/source-lock.json").read_text())
    shas = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (text_xml, data_xml)}
    record("C01 source sha256 == source-lock.json", lock == shas, json.dumps(shas))

    # C02 fresh upstream copy (optional)
    if fresh:
        fb = fresh.read_bytes()
        record("C02 repo XML byte-identical to freshly downloaded Tanzil XML", fb == tb,
               f"fresh sha256={hashlib.sha256(fb).hexdigest()} size={len(fb)} repo size={len(tb)}")

    # C03 two independent parses agree; file hygiene
    hyg = {"amp": tb.count(b"&"), "CR": tb.count(b"\r"), "BOM": tb.startswith(b"\xef\xbb\xbf")}
    suras, comments = parse_text_xml_expat(tb)
    rx = parse_text_xml_regex(tb)
    agree = len(suras) == len(rx) and all(
        [(a["index"], a["text"].encode(), a["bismillah"].encode() if a["bismillah"] else None)
         for a in s["ayat"]] == rx[s["index"]] for s in suras)
    extra_attrs = sorted({x for s in suras for a in s["ayat"] for x in a["extra"]})
    record("C03 expat parse == raw-regex parse of XML", agree and hyg["amp"] == 0,
           f"hygiene={hyg}; unexpected aya attributes={extra_attrs}")

    ref = {(s["index"], a["index"]): a["text"] for s in suras for a in s["ayat"]}
    order = [(s["index"], a["index"]) for s in suras for a in s["ayat"]]

    # C04 counts and contiguity in XML
    contiguous = [s["index"] for s in suras] == list(range(1, 115)) and all(
        [a["index"] for a in s["ayat"]] == list(range(1, len(s["ayat"]) + 1)) for s in suras)
    record("C04 XML: 114 surahs, 6236 ayat, indices contiguous", len(suras) == 114 and len(ref) == 6236
           and contiguous, f"surahs={len(suras)} ayat={len(ref)} contiguous={contiguous}")

    # C05 quran-data consistency
    meta = {int(d["index"]): d for d in parse_attrs_regex(db, b"sura")}
    cnt_ok = all(int(meta[s["index"]]["ayas"]) == len(s["ayat"]) for s in suras)
    starts_ok, acc = True, 0
    for s in range(1, 115):
        if int(meta[s]["start"]) != acc:
            starts_ok = False
        acc += int(meta[s]["ayas"])
    names_ok = all(meta[s["index"]]["name"] == s["name"] for s in suras)
    record("C05 quran-data: per-surah ayas, cumulative start offsets, names match text XML",
           cnt_ok and starts_ok and names_ok and len(meta) == 114,
           f"counts={cnt_ok} starts={starts_ok} names={names_ok} total={acc}")

    # C06 bismillah attribute
    bism = {(s["index"], a["index"]): a["bismillah"] for s in suras for a in s["ayat"] if a["bismillah"]}
    expected_b = {(s, 1) for s in range(2, 115) if s != 9}
    by_val: dict[str, list[int]] = {}
    for (s_, _a), v in bism.items():
        by_val.setdefault(v, []).append(s_)
    variants = {("== text of 1:1" if v == ref[(1, 1)] else "differs from 1:1 (" +
                 " ".join(f"U+{ord(c):04X}" for c in v[:3]) + "...)"): sorted(ss) if len(ss) < 5 else len(ss)
                for v, ss in by_val.items()}
    record("C06 XML bismillah attr: present exactly on aya 1 of surahs 2-114 except 9 (1:1 is a counted ayah)",
           set(bism) == expected_b,
           f"count={len(bism)} surah1_attr={(1, 1) in bism} surah9_attr={(9, 1) in bism} variants={variants}")

    # Notice
    xml_comment = comments[0] if comments else ""
    notice_core = xml_comment.strip("\n")  # what a derived file would carry

    # C07..C12 per-surah Markdown
    md_items, basmala_ok, unknown_all, fm_bad, notice_report, misc = [], True, [], [], {}, []
    marker_bad, cross_file = [], []
    files = sorted((root / "quran/surahs").glob("[0-9][0-9][0-9].md"))
    for f in files:
        s_exp = int(f.stem)
        ayat, basm, unknown, fm, blocks, raw = parse_md(f, notice_core)
        for (s, a, t, num, ln) in ayat:
            if s != s_exp:
                cross_file.append(f"{f.name}:{ln}")
            if num != a:
                marker_bad.append(f"{f.name}:{ln}")
        md_items += [(s, a, t) for s, a, t, _, _ in ayat]
        want_b = [bism[(s_exp, 1)]] if (s_exp, 1) in bism else []
        if [b[0] for b in basm] != want_b or any(b[2] != 0 for b in basm):
            basmala_ok = False
        unknown_all += [(f.name, *u) for u in unknown]
        m = meta[s_exp]
        exp_fm = {"surah": str(s_exp), "name_ar": m["name"], "ayah_count": m["ayas"],
                  "revelation": m["type"], "revelation_order": m["order"],
                  "name_translit": m["tname"], "name_en": m["ename"]}
        if any(fm.get(k) != v for k, v in exp_fm.items()):
            fm_bad.append(f.name)
        notice_report[f.name] = blocks
        for ch in SUSPICIOUS:
            if ch.encode() in raw:
                misc.append(f"{f.name}: contains U+{ord(ch):04X}")
        if raw.startswith(b"\xef\xbb\xbf"):
            misc.append(f"{f.name}: BOM")
    record("C07 114 surah files", len(files) == 114, f"files={len(files)}")
    record("C08 surahs/*.md: ayah set & order == XML (no missing/duplicate/extra/cross-file)",
           [(s, a) for s, a, _ in md_items] == order and not cross_file,
           f"md_ayat={len(md_items)} cross_file={cross_file[:5]}")
    diffs = [(s, a) for s, a, t in md_items if t.encode("utf-8") != ref.get((s, a), "").encode("utf-8")]
    record("C09 surahs/*.md: every ayah text byte-identical to XML", not diffs and len(md_items) == 6236,
           f"differing={len(diffs)} first={diffs[:5]}")
    record("C10 surahs/*.md: ayah end-marker number == ayah id", not marker_bad, f"bad={marker_bad[:5]}")
    record("C11 surahs/*.md: basmala line only where XML has bismillah attr, value == that surah's attr byte-for-byte, before ayah 1",
           basmala_ok, "checked 114 files")
    record("C12 surahs/*.md: no unclassified content lines (nothing added outside ayah/basmala/headings)",
           not unknown_all, f"unknown={unknown_all[:5]}")
    record("C13 surahs/*.md: front matter matches quran-data", not fm_bad, f"bad={fm_bad[:5]}")
    record("C14 surahs/*.md: no BOM/CR/zero-width/bidi/NBSP characters", not misc, f"{misc[:5]}")

    # C15 full file
    full = root / "quran/quran-full.md"
    fa, fbm, fun, _, fblocks, fraw = parse_md(full, notice_core)
    f_items = [(s, a, t) for s, a, t, _, _ in fa]
    f_diff = [(s, a) for s, a, t in f_items if t.encode() != ref.get((s, a), "").encode()]
    f_marker = [(s, a) for s, a, _, num, _ in fa if num != a]
    record("C15 quran-full.md: 6236 ayat, canonical order, byte-identical, markers ok",
           [(s, a) for s, a, _ in f_items] == order and not f_diff and not f_marker,
           f"ayat={len(f_items)} differing={len(f_diff)} bad_markers={len(f_marker)}")
    record("C16 quran-full.md: exactly 112 basmala lines, all verbatim; no unclassified lines",
           len(fbm) == 112 and [b[0] for b in fbm] == [bism[k] for k in sorted(bism)] and not fun,
           f"basmalas={len(fbm)} unknown={fun[:5]}")
    notice_report[full.name] = fblocks

    # C17 whole-text hash
    h_xml = hashlib.sha256("\n".join(ref[k] for k in order).encode()).hexdigest()
    h_md = hashlib.sha256("\n".join(t for _, _, t in md_items).encode()).hexdigest()
    h_full = hashlib.sha256("\n".join(t for _, _, t in f_items).encode()).hexdigest()
    record("C17 sha256(concatenated ayat): XML == surahs/*.md == quran-full.md",
           h_xml == h_md == h_full, f"xml={h_xml} md={h_md} full={h_full}")

    # C18 normalisation not applied
    non_nfc = [k for k in order if unicodedata.normalize("NFC", ref[k]) != ref[k]]
    md_map = {(s, a): t for s, a, t in md_items}
    preserved = all(md_map[k] == ref[k] for k in non_nfc)
    record("C18 Unicode normalisation NOT applied (XML ayat that are not NFC are preserved as-is in MD)",
           preserved, f"XML ayat not in NFC form={len(non_nfc)}; all preserved un-normalised={preserved}")

    # C19 notice byte-for-byte
    per_file = {}
    for name, blocks in notice_report.items():
        per_file[name] = ("exact-xml-comment" if xml_comment in blocks else
                          "xml-comment-minus-leading/trailing-newlines" if notice_core in blocks else
                          "MISSING/ALTERED")
    kinds = sorted(set(per_file.values()))
    record("C19 Tanzil notice in all 115 Markdown files byte-identical to XML comment body",
           "MISSING/ALTERED" not in kinds and len(per_file) == 115,
           f"variants={kinds}; xml_comment_sha256={hashlib.sha256(xml_comment.encode()).hexdigest()} "
           f"embedded_sha256={hashlib.sha256(notice_core.encode()).hexdigest()} "
           f"difference=only the XML comment's 2 leading newlines and 1 trailing newline are dropped "
           f"(xml_comment starts {xml_comment[:3]!r}, ends {xml_comment[-3:]!r})")

    # C20 structure.json == quran-data
    st = json.loads((root / "quran/metadata/structure.json").read_text(encoding="utf-8"))
    tag_map = {"juzs": b"juz", "hizbs": b"quarter", "manzils": b"manzil", "rukus": b"ruku",
               "pages": b"page", "sajdas": b"sajda"}
    st_ok, st_counts = True, {}
    for key, tag in tag_map.items():
        xmlv = parse_attrs_regex(db, tag)
        jsv = [{k: str(v) for k, v in d.items()} for d in st.get(key, [])]
        st_counts[key] = (len(xmlv), len(jsv))
        if xmlv != jsv:
            st_ok = False
    record("C20 structure.json identical (values) to quran-data juz/quarter/manzil/ruku/page/sajda",
           st_ok, f"(xml,json) counts={st_counts}")
    exp_counts = {"juzs": 30, "hizbs": 240, "manzils": 7, "rukus": 556, "pages": 604, "sajdas": 15}
    ref_ok = True
    for key, n in exp_counts.items():
        items = st.get(key, [])
        pos = [order.index((d["sura"], d["aya"])) if (d["sura"], d["aya"]) in ref else -1 for d in items]
        if len(items) != n or -1 in pos or (key != "sajdas" and pos != sorted(pos)) or pos[0:1] != ([0] if key != "sajdas" else pos[0:1]):
            ref_ok = False
    record("C21 structure markers: expected counts, every marker points to an existing ayah, monotonic, start at 1:1",
           ref_ok, f"expected={exp_counts}")

    # C22 sajdah sign in text vs sajda metadata
    sign = {k for k in order if "۩" in ref[k]}
    sj = {(int(d["sura"]), int(d["aya"])) for d in parse_attrs_regex(db, b"sajda")}
    types = sorted({d["type"] for d in parse_attrs_regex(db, b"sajda")})
    record("C22 U+06E9 sajdah sign in text appears exactly at the 15 <sajda> ayat of quran-data",
           sign == sj, f"text={sorted(sign)} only_text={sorted(sign - sj)} only_meta={sorted(sj - sign)} types={types}")

    # C23 surahs.json
    sj_meta = json.loads((root / "quran/metadata/surahs.json").read_text(encoding="utf-8"))
    sm_ok = sj_meta["surah_count"] == 114 and sj_meta["ayah_count"] == 6236 and all(
        str(e["ayah_count"]) == meta[e["index"]]["ayas"] and str(e["start_offset"]) == meta[e["index"]]["start"]
        and e["name_ar"] == meta[e["index"]]["name"] and str(e["rukus"]) == meta[e["index"]]["rukus"]
        and str(e["revelation_order"]) == meta[e["index"]]["order"] for e in sj_meta["surahs"])
    record("C23 surahs.json consistent with quran-data", sm_ok and len(sj_meta["surahs"]) == 114,
           f"has_source_attribution_field={'source' in sj_meta}")
    if "source" not in sj_meta:
        record("C24 surahs.json carries Tanzil attribution", None,
               "no source/licence field in surahs.json (structure.json has one)")

    # C25 inventory: no unexpected files anywhere under quran/
    allowed = {"README.md", "quran-full.md", "surahs/README.md", "metadata/source-lock.json",
               "metadata/structure.json", "metadata/surahs.json",
               "metadata/source/tanzil-quran-uthmani-v1.1.xml", "metadata/source/tanzil-quran-data-v1.0.xml"}
    allowed |= {f"surahs/{i:03d}.md" for i in range(1, 115)}
    for r in ("hafs", "qalun", "warsh"):
        allowed |= {f"riwayat/{r}/README.md", f"riwayat/{r}/manifest.json"}
    present = {str(p.relative_to(root / "quran")) for p in (root / "quran").rglob("*") if p.is_file()}
    unexpected = sorted(present - allowed)
    missing = sorted(allowed - present)
    record("C25 quran/ tree contains exactly the expected files (no stray copies, no un-validated riwaya text)",
           not unexpected and not missing, f"unexpected={unexpected[:10]} missing={missing[:10]}")

    # print
    width = max(len(c) for c, _, _ in RESULTS)
    for c, st_, ev in RESULTS:
        print(f"{st_:4}  {c.ljust(width)}  | {ev}")
    fails = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    print(f"\n{len(RESULTS)} checks, {fails} FAIL, {sum(1 for _, s, _ in RESULTS if s == 'WARN')} WARN")
    return 1 if fails else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None))
