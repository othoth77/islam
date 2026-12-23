# Qalun and Warsh: digital sources and licences (research, 2026-12-19)

Method: every claim below comes from a file or page fetched on 2026-12-19 (raw copies in `dl/`), or from the GitHub API. Where something could not be found or fetched, this document says so. Verse counts were computed from the downloaded data, not taken from descriptions.

Expected count: Qalun and Warsh both follow **al-Madani al-Akhir** (المدني الأخير), **6214** ayat. Both KFGQPC v3.0 files below confirm 6214 by counting the ۝ markers (Fatiha 7, Baqara 285, Al Imran 200, …). The Warsh markers run sequentially within every surah.

## Source-by-source

### 1. King Fahd Glorious Quran Printing Complex (KFGQPC), the primary authority

- Files: https://qurancomplex.gov.sa/files/fonts/qalun-3.0.zip (sha256 `db8b4aa65797431af98fed3cfb5ed9b402c2f6adef3dbf631dc277f9e7884bae`) and https://qurancomplex.gov.sa/files/fonts/warsh-3.0.zip (sha256 `e5d46d18336b16eb8d8e3a2585ed5cb7fe9c91b9149a43d7b319069c43fb0777`). Each zip holds `KFGQPC <Riwaya> V30.docx` (the full text) and `KFGQPC <Riwaya> V30.ttf`. The zip entries are dated 2026-11-24.
- Verse count, computed from the DOCX: **Qalun 6214, Warsh 6214**; 114 surahs; no Private Use Area code points. The text uses Arabic Extended-A (U+0870–U+089F, Unicode 14+).
  - Qalun DOCX: the "سورة البقرة" heading sits inline inside the Fatiha/Baqara paragraph instead of on its own line. It is a formatting quirk; the count is unaffected.
- Licence, word for word:
  - Website footer (https://qurancomplex.gov.sa/): «جميع الحقوق محفوظة لمجمع الملك فهد لطباعة المصحف الشريف © 2026».
  - The DOCX files contain **no** licence or permission statement. Their properties name only the author of the file.
  - TTF name-table ID 0 (copyright): "The digitally signed machine readable Typeface(Font) licensed to you is copyrighted, (2010), King Fahd Glorious Quran Printing Complex. … All rights reserved. This Font is the property of King Fahd Glorious Quran Printing Complex, and may not be reproduced, modified without the express written approval of King Fahd Glorious Quran Printing Complex."
  - TTF name-table ID 13 (licence): "Permission is hereby granted, Free of Cost, to any person obtaining a copy of this Font accompanying this license, the rights to Use, Copy, Distribute, subject to the following conditions: 1. The Font Software cannot be Sold, Modified, Altered, Translated, Reverse Engineered, Decompiled, Disassembled, Reproduced or Attempted to discover the Source Code of this Font in no means. …"
- Redistribution or modification of the **text**: no licence is granted. The site says "All rights reserved". The only permission text applies to the **font** ("Use, Copy, Distribute" the font, with no modification). It says nothing about extracting the text from the DOCX and republishing it.
- Derives from KFGQPC: it **is** KFGQPC.
- Contact (on the homepage, 6 occurrences): **info@qurancomplex.gov.sa**.
- The developer page linked by mirrors (`/techquran/dev/`, `/en/techquran/dev/`) now returns **404**. The old `fonts.qurancomplex.gov.sa` redirects to the homepage.

### 2. Tanzil (tanzil.net)

- Has no Warsh or Qalun. The download form (https://tanzil.net/download/) offers only `simple`, `simple-plain`, `simple-min`, `simple-clean`, `uthmani` and `uthmani-min`. The FAQ (https://tanzil.net/docs/faq) says: "Tanzil Quran text is carefully derived from Medina Mushaf … (narration of Hafs)". No page fetched mentions Warsh or Qalun.
- Licence: CC BY 3.0, verbatim only (see `quran-audit.md` §5). Not applicable here.

### 3. Quranic Universal Library, QUL (qul.tarteel.ai)

- Lists "Quran Script(Warsh) - Ayah by Ayah" (https://qul.tarteel.ai/resources/quran-script/qpc-warsh-script-ayah; JSON 372.2 KB, MD5 `279799acbaf05c8ea6d03a1ac1392a02`) and "Quran Script(Warsh) - Word by Word". Tags: `qpc-warsh`, which is the KFGQPC (QPC) script. No Qalun resource was found. Downloads require an account, so the file was **not** downloaded and its verse count is **not verified**.
- Licence field on the resource page, verbatim: **"Licence / Not yet confirmed"** (page updated 28 July 2026).
- QUL FAQ (https://qul.tarteel.ai/faq), verbatim: "The resources available on QUL vary in their copyright status. Some are in the public domain, while others may be subject to specific licenses. We recommend reviewing the licensing information provided by each resource's author before use." Also: "All translations, Quran scripts, and recitations available on QUL are based on the Hafs narration. We plan to expand support to include other Qirats in the future." This contradicts the Warsh listing; the FAQ is probably out of date.
- Credits page: "King Fahd Quran Printing Complex — For publishing many of the original images and fonts available in QUL".
- Redistribution: **not established** (licence "Not yet confirmed"). Derives from KFGQPC: yes (`qpc-warsh`).

### 4. QuranEnc (quranenc.com)

- The API page (https://quranenc.com/en/home/api/, fetched) contains no mention of Warsh/ورش or Qalun/قالون. QuranEnc publishes translations and tafsir. **No Qalun or Warsh Quran text was found.**

### 5. fawazahmed0/quran-api (GitHub; jsDelivr)

- Editions `ara-quranwarsh` and `ara-quranqaloon` exist. Repository licence: **The Unlicense** (GitHub API).
- Edition metadata, verbatim (editions.json): `ara-quranwarsh`: source "https://qurancomplex.gov.sa/", comment "Version 8, **The verse numbering of this quran has been changed to Uthmanic version** … The following characters were replaced (to open fathatan,dammatan and kasratan) to conform to unicode standard,'ٖ'(u+0656)->'ࣲ'(u+08f2),'ٗ'(u+0657)->'ࣰ'(u+08f0),'ٞ'(u+065E)->'ࣱ'(u+08f1)". The Qaloon comment is equivalent.
- Verse count, computed from the downloaded files: **6236 for both**. They were re-segmented to Hafs/Kufi numbering, so they are **not** in the riwaya's own 6214 count.
- Assessment: KFGQPC text, **modified** (re-numbered, with characters substituted). The Unlicense on the repository cannot license a third party's text. **Unsuitable**, both legally and on integrity grounds.

### 6. thetruetruth/quran-data-kfgqpc (GitHub mirror)

- README: "Quran Data from King Fahd Glorious Quran Printing Complex (https://qurancomplex.gov.sa/en/techquran/dev/)". It includes `warsh/` and `qaloon/` folders. GitHub API: **licence none**; last push 2022-02-15.
- Assessment: an unlicensed copy of KFGQPC data. **Unsuitable.**

### 7. Quranpedia (quranpedia.net, operated by OsoulCenter)

- Dumps at https://api.quranpedia.net/dumps/: `mushafs-4` "مصحف ورش", `mushafs-7` "مصحف قالون", and `mushafs-12` "مصحف الأوقاف الليبية (قالون)".
- Index descriptions, verbatim:
  - mushaf 4: «المصحف الكريم برواية ورش عن نافع بالخط العثماني **من إصدار مجمع الملك فهد** لطباعة المصحف الشريف، نسخة موافقة للمطبوع»
  - mushaf 7: the same wording for Qalun.
  - mushaf 12: «مصحف دولة ليبيا للأوقاف برواية قالون عن نافع — نسخة متجهة (SVG) مولّدة من صور المصحف.»
- Verse count, computed: **6214 for each of 4, 7 and 12**.
- Derivation, measured: compared ayah by ayah with KFGQPC v3.0, Warsh has 5761 identical + 432 differing only in whitespace + **21 other differences** (for example 2:14 `يَسْتَهْزِےـُٔ` vs KFGQPC `يَسْتَهْزِۓُ`). Qalun has 5756 + 435 + 23. So it is **KFGQPC text with small edits**.
- Licence (https://api.quranpedia.net/dumps/LICENSE.md, version 2026-12-19), verbatim excerpts:
  - "The classical works contained in this data — the Quran text in its canonical qira'at, and the classical tafsirs — are the shared heritage of the Muslim ummah; no one claims ownership of them. The digitization, structuring, verification, diacritical correction (dabt), linking, and metadata in this dataset are the work of the Quranpedia.net team"
  - "Republishing this data — in full or in part — as a downloadable database or dataset requires: (1) crediting Quranpedia.net as the source with a link, and (2) stating this dump's version."
  - "The content is continuously corrected. … distributing outdated Quranic text is the distributor's responsibility."
- Assessment: Quranpedia permits republication **of its own contribution**, but it states that these mushafs are KFGQPC editions. Its licence does not, and cannot, clear KFGQPC's "all rights reserved". The text also differs from KFGQPC v3.0 in about 21–23 ayat, so it is not a verbatim copy of the authority. Mushaf 12 is generated from images of the **Libyan Awqaf** mushaf, which is a further rights holder, and is rendered with the KFGQPC Qalun font V21. **Do not import** without KFGQPC permission (and Libyan Awqaf permission for mushaf 12).

### 8. risan/quran-json (GitHub, CC BY-SA 4.0)

- README, verbatim: "| [Quranpedia.net](https://api.quranpedia.net/dumps/LICENSE.md) | KFGQPC editions: `qpc-hafs`, `hafs-nastaliq`, `warsh`, `qalun`, `duri`, `shubah`, `susi` | Republish with credit and dump version |".
- Assessment: a second-hand copy of Quranpedia's KFGQPC-derived text. The CC BY-SA licence covers only the dataset compilation, not the KFGQPC text. **Unsuitable** for the same reasons as #7.

### 9. Other GitHub repositories found (not used)

- radouane-saddiki/Quran (MIT): "issu des données du Complexe du Roi Fahd (KFGQPC), police Warsh Uthmanic v2.1". A KFGQPC derivative; the MIT licence cannot cover it.
- Youssef-osama33/Quran: a "Base + Diffs" qira'at dataset built on Hafs, licence NOASSERTION, coverage partial (`001`, `078–114`).
- quran-center/quran-meta (MIT): **metadata only** (juz, hizb, page and similar for eight riwayat; Warsh 6214). It contains no Quran text. Possibly useful later for Madani-count structure metadata, after checking its own sources.

### 10. "aliftaa"

- A search for "aliftaa" combined with Warsh/Qalun returned no relevant result, so **no source by that name could be identified.** Not assessed.

### 11. Mushaf al-Madina Warsh/Qalun (printed) and its apps

- The Complex's homepage advertises the «تطبيق مصحف المدينة النبوية - ورش» apps (App Store / Google Play). They are applications, not redistributable text. Same rights holder as #1.
- The Moroccan Mushaf Muhammadi (Mohammed VI Foundation) is another authority for Warsh. It was **not researched** in this pass; no claim is made about it.

## Comparison

| Source | Riwayat | Count (computed) | From KFGQPC? | Licence (verbatim key phrase) | Redistribute text? |
|---|---|---|---|---|---|
| KFGQPC v3.0 zip | Qalun, Warsh | 6214 / 6214 | is KFGQPC | «جميع الحقوق محفوظة»; font: "may not be reproduced, modified without the express written approval" | **No** (permission needed) |
| Tanzil | none (Hafs only) | n/a | n/a | CC BY 3.0 verbatim | n/a |
| QUL qpc-warsh | Warsh only | not verified (login) | yes | "Licence: Not yet confirmed" | **Not established** |
| QuranEnc | none found | n/a | n/a | n/a | n/a |
| fawazahmed0/quran-api | Warsh, Qaloon | 6236 / 6236 (re-numbered) | yes, modified | Unlicense (repo) | **No** (modified third-party text) |
| thetruetruth/quran-data-kfgqpc | Warsh, Qaloon (+6) | not counted | yes | none | **No** |
| Quranpedia dumps 4/7 | Warsh, Qalun | 6214 / 6214 | yes (stated, ~99.6 % identical) | "Republishing … requires crediting Quranpedia.net … and stating this dump's version" | **No** (cannot clear KFGQPC rights) |
| Quranpedia dump 12 | Qalun (Libyan Awqaf) | 6214 | font from KFGQPC; text from Libyan mushaf images | as above | **No** (Libyan Awqaf + KFGQPC) |
| risan/quran-json | Warsh, Qalun | not counted | yes, via Quranpedia | CC BY-SA 4.0 (dataset) | **No** |

## Conclusions

- **Qalun ʿan Nāfiʿ: needs permission.** No source found today offers the Qalun text under a licence that originates from the rights holder. Every digital Qalun text found traces back to KFGQPC, which reserves all rights, or to the Libyan Awqaf mushaf. **Not importable now.**
- **Warsh ʿan Nāfiʿ: needs permission.** The same applies. QUL's Warsh resource is itself KFGQPC's QPC script, and its licence is "Not yet confirmed". **Not importable now.**
- The repo's current stance (`quran/riwayat/{qalun,warsh}/manifest.json`: `"status": "not-imported"`, `"blocked_by": "no redistribution licence for the text from KFGQPC"`) is **correct** and should stay.
- Recommended path: send the permission request in `kfgqpc-permission-request.md` to info@qurancomplex.gov.sa. If permission is granted:
  - import **verbatim from the KFGQPC v3.0 DOCX**, not from any mirror, recording its zip sha256 (above);
  - keep the Madani al-Akhir 6214 count, with no re-numbering to Hafs;
  - reproduce whatever attribution wording the Complex specifies;
  - do not redistribute the TTF (its licence forbids modification, and a font is not needed in Markdown); point readers to the Complex's download page instead.
- Optional fallback (needs the owner's decision): ask QUL/Tarteel whether they hold a KFGQPC licence for `qpc-warsh` that allows sub-licensing. Even if they do, KFGQPC remains the rights holder, so asking KFGQPC directly is the cleaner route.
