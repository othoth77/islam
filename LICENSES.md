# التراخيص — Licenses

This repository is **multi-licensed**. Each file is governed by the licence of the work it belongs to, as recorded in [sources/source-register.json](sources/source-register.json).

| Content | Paths | Licence | Conditions |
|---|---|---|---|
| Quran text (Hafs, Uthmani) | `quran/surahs/`, `quran/quran-full.md`, `quran/metadata/source/tanzil-quran-uthmani-v1.1.xml` | Tanzil Project, **Creative Commons Attribution 3.0**, with Tanzil terms of use | Verbatim copies only: **changing the text is not allowed**. Name Tanzil Project as the source, link to https://tanzil.net, and keep the Tanzil copyright block (embedded in every file that holds the text and checked byte-for-byte). |
| Quran metadata (surah names, order, divisions; no ayah text) | `quran/metadata/source/tanzil-quran-data-v1.0.xml` and the files generated from it: `quran/metadata/surahs.json`, `quran/metadata/structure.json`, `quran/surahs/README.md` | Tanzil Quran Metadata v1.0, (C) 2008-2009 Tanzil.info. The file states `license="cc-by"` and no version number | Name Tanzil as the source, with a link to https://tanzil.net. The source file is kept unchanged; the generated files hold the same data in another layout. |
| Classical texts from OpenITI (none published at present; see below) | `hadith/`, `tafsir/`, `fiqh/*/<work>/`, `aqeedah/texts/`, `seerah/`, `islamic-history/`, `scholars/` (work folders) | **CC BY-NC-SA 4.0** (OpenITI's licence; see below for its limits) ([legal code](https://creativecommons.org/licenses/by-nc-sa/4.0/)) | Attribution to OpenITI (citation below), **non-commercial use only**, adaptations must be shared under the same licence. |
| Project-written pages (overviews, READMEs, manifests, audits) | `aqeedah/*.md`, `quran/riwayat/`, section `README.md` files, `audits/`, top-level docs | **CC BY-SA 4.0**; **not CC BY-SA:** the quotations these pages contain | Attribution, share-alike. The pages quote words and short phrases of the Quran text (Tanzil terms above), and the reports in `audits/2026-12-19/` quote headings, title and edition lines, colophons and short phrases of the quarantined OpenITI files as evidence (longest continuous match measured on 2026-12-23: 16 words). Quotations are not project-written text. |
| Scripts, tests and workflows | `scripts/`, `tests/`, `.github/` | **MIT**; **not MIT:** Quran text quoted in the tests (Tanzil Project, **CC BY 3.0**, with Tanzil terms of use) | See below. `tests/` holds isolated words and short phrases of the Quran text. |
| Quran Research Engine (code and its documentation) | `engine/` | **MIT** ([engine/LICENSE](engine/LICENSE)), no GPL exceptions; **not MIT:** Quran text quoted in these files (Tanzil Project, **CC BY 3.0**, with Tanzil terms of use) | No third-party code is included. The engine itself uses the standard library only; the optional evaluation container (`engine/eval/container/`) installs third-party packages that are not committed. The third-party data is Quran text from Tanzil Uthmani v1.1 (https://tanzil.net), under the Tanzil terms above: 72 short quotes in `engine/eval/questions_public.json`, copied verbatim (changing them is not allowed), and isolated words and short phrases in the engine's documentation, code comments and golden files, some of them with the vowel marks in another Unicode order. The Quran text the engine copies into its derived index (`build/`, not committed) stays under the Tanzil licence above: verbatim only. Components and inputs are listed in [engine/DATA_SOURCES.md](engine/DATA_SOURCES.md). |

**OpenITI citation:** Nigst, Lorenz; Romanov, Maxim; Savant, Sarah Bowen; Seydi, Masoumeh; Verkinderen, Peter; et al. *OpenITI: a Machine-Readable Corpus of Islamicate Texts*, release 2025.1.9. Zenodo. https://doi.org/10.5281/zenodo.3082463

## What the OpenITI licence covers — and what it does not

**Covered.** OpenITI releases its corpus under CC BY-NC-SA 4.0. Its documentation states: "all editions
which are still in copyright must have their copyrighted content removed (that is all editorial input,
such as footnotes and introductory matter). OpenITI removes this type of content in the course of its text
annotation process." ([openiti.org/documentation](https://openiti.org/documentation/); quoted in
[audits/2026-12-19/openiti-provenance-memo.md](audits/2026-12-19/openiti-provenance-memo.md).)

**Not settled by that licence.**

* OpenITI took its texts from digital libraries (al-Maktaba al-Shamila; JK, the al-Jami' al-Kabir collection
  of Markaz al-Turath; and others) that publish no open licence of their own. OpenITI's terms describe them
  only as existing digital libraries and say nothing about their rights.
* The underlying printed editions are often modern critical editions. Whether residual editorial work
  (e.g. bracketed restorations, numbering, headings) carries rights is not assessed by any licence.
* OpenITI's own Terms of Use mislabel the licence in one place ("Attribution-Non-Commercial (CC BY-SA)",
  §5.1); this repository relies on the CC BY-NC-SA 4.0 statement in the documentation and Zenodo release.

**What this repository does about it** (see [QUALITY_POLICY.md](QUALITY_POLICY.md) §2):

* **No OpenITI work is published in the tree that holds this file**, in whole or in part; only the short evidence
  quotations named in the table above remain. By the owner's decision of 2026-12-19 every classical work is
  temporarily quarantined until a legal review of the rights chain is done. Their entries, pinned upstream URLs,
  sha256 values and the audit evidence are kept in [sources/source-register.json](sources/source-register.json)
  and [audits/2026-12-19/](audits/2026-12-19/README.md).
* Before that decision, 23 works met the project rule of [QUALITY_POLICY.md](QUALITY_POLICY.md) §2 (author died
  before 1900; no substantive modern editorial text in the pinned file). That assessment was made by AI agents and
  is not legal clearance; it is kept in the register as `prior_assessment`. Four works failed it: 'Umdat al-Fiqh,
  Tafsir al-Qurtubi, Tafsir al-Tabari, Tafsir Ibn Kathir ([CONTENT_STATUS.md](CONTENT_STATUS.md)).
* A work returns only after its legal review is recorded (`legal_review: done`) and the owner decides to republish.
* Quarantined text remains in this repository's **git history**: in commit `b76253b` on `main` and in earlier
  commits of the `v1-trust-audit` branch. The owner decided on 2026-12-19 not to rewrite history for now;
  removing it would require rewriting `main`.
* Rights holders with concerns can open an issue. Text in the current tree will be removed promptly; removal
  from git history requires the owner to rewrite history, which has not been done (decision of 2026-12-19).

**Non-commercial.** Everything taken from OpenITI may be used for non-commercial purposes only.

**Quran (Tanzil).** Tanzil's licence is explicit: CC BY 3.0, verbatim copies only, keep the copyright block,
link to tanzil.net. Every generated file that holds the text carries the complete block (checked byte-for-byte) and a visible link.

## MIT License (scripts, workflows and `engine/`)

Copyright (c) 2026 islam repository contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
