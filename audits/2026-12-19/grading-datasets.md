# Hadith grading / text datasets — licence research (no import)

Date: 2026-12-19. Nothing was imported. Rule applied: a dataset without an explicit licence or terms is
**not usable**; a licence placed by a re-packager does not clear rights it never had (provenance must
also be clean). Quotes are verbatim from the cited page/file as fetched on 2026-12-19.

## Summary

| # | Dataset | Licence (as stated) | Provenance | Grades? (by whom) | Verdict |
|---|---|---|---|---|---|
| 1 | sunnah.com (site + API) | No open licence; scraping and mass reproduction forbidden; API by key on request | Arabic from al-eman.com and "now-defunct sources"; English from various translators | Yes: al-Albani and Darussalam (Zubair 'Ali Za'i) | **Needs permission** |
| 2 | fawazahmed0/hadith-api (+ HF `fawazahmed0/hadith-data`) | Unlicense (GitHub); CC0 (HF card) | Compiled from sunnah.com, al-maktaba.org (Shamela) grade books, hadithbd, urdupoint, etc. | Yes: al-Albani, al-Arna'ut, Muhyi al-Din 'Abd al-Hamid, Abu Ghudda, Ahmad Shakir, Bashar 'Awwad, Zubair 'Ali Za'i… | **Not usable** (compiler's waiver does not cover third-party content) |
| 3 | AhmedBaset/hadith-json | **None** | "scraped from Sunnah.com" | Inherits sunnah.com fields | **Not usable** |
| 4 | mhashim6/Open-Hadith-Data (and fork halimbahae/Hadith) | ODbL 1.0 + DbCL 1.0 (claimed) | CSVs from ceefour/hadith-islamware = Islam Ware database, "Copyright (C) 2006-2014 Islam Ware" | No grades (text + "tafseel") | **Needs permission** (from Islam Ware; re-licensing not shown to be authorised) |
| 5 | LK-Hadith-Corpus (ShathaTm; HF `arbml/LK_Hadith`) | **None** in repo | Six books, bilingual; authors' papers (IMAN 2019, LREC 2020) | Yes: `English_Grade` / `Arabic_Grade` columns (sunnah.com-style grades) | **Not usable** |
| 6 | Sanadset 650K (Mendeley Data) | CC BY 4.0 | "collected from Hadith websites … web scraping"; websites anonymised | No (sanad/matn segmentation only) | **Needs permission / provenance review**; no grades anyway |
| 7 | al-Albani gradings (Sahih/Da'if al-Sunan etc.) | Copyrighted print works (al-Albani d. 1420/1999); digital copies on Shamela/al-maktaba carry no licence | — | Yes (al-Albani) | **Not usable** |
| 8 | dorar.net (al-Mawsu'a al-Haditha + API) | Proprietary terms; content "ملك حصري" of Dorar | Dorar's encyclopedia (gradings quoted from muhaddithin) | Yes (each grader named) | **Not usable** (API display only, under terms) |
| 9 | islamweb.net | Personal, non-commercial viewing only; public redistribution prohibited without written consent | Islamweb library | Takhrij/grades in library books | **Not usable** without written permission |
| 10 | HadeethEnc.com (API + downloads) | Custom terms: attribution, keep meaning intact, no inappropriate ads; offline storage and commercial use allowed if translations stay free | IslamHouse / HadeethEnc editorial project | Yes: `grade` + `attribution` per hadith (HadeethEnc editorial verdicts with references) | **Usable with conditions** (custom terms; ~selection only, not whole collections) — confirm repackaging with them |
| 11 | Thaqalayn (thaqalayn.net; ThaqalaynAPI) | API code GPL-3.0; data scraped from thaqalayn.net, no data licence | Shia collections | Some | **Out of scope** (Shia); data not licensed anyway |
| 12 | HuggingFace / Kaggle re-uploads (e.g. `meeAtif/hadith_datasets` MIT, `quranlab/hadith` "mixed", `emadjumaah/hadith-kg` CC BY 4.0) | Licences set by uploaders | sunnah.com links/grades; fawazahmed0 + mhashim6 + HadeethEnc; Sanadset-like scraped corpora | Inherited | **Not usable** (inherit 1/2/4/6); Kaggle not checked one by one — assume the same until shown otherwise |

**Bottom line:** no independent dataset of *modern scholarly gradings* (al-Albani, al-Arna'ut, Shakir, Abu Ghudda, Za'i) is
legally reusable today. The only legally clean grading material is (a) the authors' own judgements already inside the OpenITI
text (Tirmidhi's "حسن صحيح" etc.; Abu Dawud's and al-Nasa'i's remarks — see `hadith-audit.md` §5.2), and (b) HadeethEnc's
editorial grades for its selection, under HadeethEnc's own terms. Everything else needs written permission.

---

## Details and quotes

### 1. sunnah.com
- URLs: https://sunnah.com/about , https://sunnah.com/developers , https://github.com/sunnah-com/api (no LICENSE file; GitHub licence field empty).
- Quote (about, §8 "Reproduction, Copying, Scraping"): "We do not permit the scraping of our data, nor mass reproduction of entire books or collections on other websites. … If you would like a snapshot of hadith data, consider using our API. Reproducing individual hadith or selections of hadith for a teaching/didactic/presentation purpose is permitted."
- Quote (developers): "You will need an API key to access this data; you can create an issue on our GitHub repo to request one."
- Provenance (about §6): "The Arabic text on our website is sourced from al-eman.com and other now-defunct sources."
- Grades (about §6): "At this point we are displaying grade decisions by Shaykh al-Albani and Darussalam (Hafiz Zubair `Ali Za`i)."
- Verdict: needs permission (and the grades themselves belong to al-Albani's / Darussalam's publishers).

### 2. fawazahmed0/hadith-api
- URL: https://github.com/fawazahmed0/hadith-api (licence: The Unlicense; LICENSE begins "This is free and unencumbered software released into the public domain."). HF mirror https://huggingface.co/datasets/fawazahmed0/hadith-data (card: `license: cc0-1.0`, `source: https://github.com/fawazahmed0/hadith-api`).
- Provenance — References.md: "Here is a list of websites that helped me either directly or indirectly in making this possible:" followed by al-maktaba.org, sunnah.com, hadithbd.com, urdupoint.com, hamariweb.com, zubairalizai.com, and grade sources such as "https://al-maktaba.org/book/1755 abu dawed, albani", "…/book/32832 abu dawed, arnaut", "…/book/783 nasai , albani", "…/book/33865 nasai, abu Ghuddah", "…/book/33754 Tirmidhi, Ahmed Muhammad Shakir", "…/book/33861 Tirmidhi, Bashar Awad Maarouf", "…/book/810 Ibn majah ,albani".
- Grades: yes, multiple named graders (above).
- Verdict: not usable — the Unlicense/CC0 can only waive the compiler's own rights; the gradings come from copyrighted books (al-Albani, al-Arna'ut, Bashar 'Awwad, Za'i) and from sites that forbid scraping (sunnah.com).

### 3. AhmedBaset/hadith-json
- URL: https://github.com/AhmedBaset/hadith-json — GitHub licence field empty; no LICENSE file in the repo root (files: README.md, db, src, …).
- Quote (README): "A comprehensive JSON database of 50,884 hadiths … scraped from Sunnah.com and covering 17 canonical books."
- Verdict: not usable (no licence; scraped against sunnah.com's terms).

### 4. Open Hadith Data (mhashim6) and halimbahae/Hadith
- URL: https://github.com/mhashim6/Open-Hadith-Data — LICENSE: "This Open-Hadith-Data project is made available under the Open Database License: http://opendatacommons.org/licenses/odbl/1.0/. Any rights in individual contents of the database are licensed under the Database Contents License: http://opendatacommons.org/licenses/dbcl/1.0/"
- Provenance (README): "The original CSV files can be found in hadith-islamware repository." → https://github.com/ceefour/hadith-islamware README: "Hadith database from Islam Ware. Copyright (C) 2006-2014 Islam Ware. The files are provided here and signed by Hendy Irawan for preservation purposes." (GitHub shows the Unlicense on that repo, contradicting its own copyright line.)
- Grades: none (diacritised text + "تفصيل الحديث").
- halimbahae/Hadith is a repackaging of the same nine CSVs (licence "Other").
- Verdict: needs permission from Islam Ware; the ODbL label is not shown to be authorised by the rights holder.

### 5. LK-Hadith-Corpus
- URL: https://github.com/ShathaTm/LK-Hadith-Corpus — no licence (field empty, no LICENSE file). README: "Bilingual parallel corpus of English-Arabic Islamic Hadith … Extracted from the six canonical Hadith books"; columns include "English_Grade", "Arabic_Grade"; "If you use this Hadith corpus, kindly site the paper: Altammami, S , Atwell, E and Alsalka…".
- Verdict: not usable (no licence; derived content incl. third-party grades).

### 6. Sanadset 650K
- URL: https://data.mendeley.com/datasets/5xth87zwb5 (listing: "Licence CC BY 4.0"); paper PMC9440281 (Data in Brief 44, 2022).
- Provenance (paper): "The dataset was collected from Hadith websites (these hadiths originated from ancient Islamic books). We used web scraping with the help of Python libraries such as Beautiful Soup and Selenium"; "Privacy: While the data is free and public, we anonymize the website and Hadith pages."; "Scrapping policies: The web resource does not have any special scrapping policy."
- Grades: none.
- Verdict: needs permission / provenance review (source site undisclosed; digitisations can carry site terms, e.g. islamweb forbids redistribution). Not a grading source in any case.

### 7. al-Albani gradings
- Published in al-Albani's *Sahih/Da'if Sunan Abi Dawud, al-Tirmidhi, al-Nasa'i, Ibn Majah* (al-Albani d. 1420/1999; publishers e.g. Maktabat al-Ma'arif / Gharras). Digital copies on al-maktaba.org (books 1755, 783, 782, 810 cited by fawazahmed0) have no licence.
- Verdict: not usable (in copyright; no licence).

### 8. dorar.net
- URL: https://dorar.net/api-services/terms
- Quotes: "حقوق الملكية: جميع المحتويات وقواعد البيانات المستخرجة من الـ API هي ملك حصري لمؤسسة \"الدرر السنية\". ولا يمنح استخدام الـ API أي حق ملكية لطالب الخدمة."; "التحديث الدوري: يلتزم المستخدم بتحديث البيانات المخزنة مؤقتاً دورياً…"; "لا يجوز بيع البيانات المباشرة…"; "إتاحة المعاينة: يلتزم المستخدم بتوفير بيئة تجريبية أو صلاحية وصول لمؤسسة \"الدرر السنية\" لمراجعة الالتزام بشروط الخدمة". The search snippet of the same page also reads: "لا يجوز عرض متن الحديث مجرداً من خلاصة حكم المحدث بالموسوعة".
- Grades: yes (each verdict attributed to a named muhaddith).
- Verdict: not usable for a static open repo (exclusive ownership, caching/refresh duties, pre-publication review).

### 9. islamweb.net
- URL: https://www.islamweb.net/ar/article/226933/ (الشروط والأحكام)
- Quotes: "…للمستخدم بالاطلاع على المحتوى وتنزيله وطباعته للاستخدام الشخصي وغير التجاري فقط…"; "الاستخدام الممنوع: يُمنع منعاً باتاً نسخ، تعديل، توزيع، إعادة نشر، عرض، أو نقل أي جزء من محتوى الموقع لأغراض تجارية أو عامة دون الحصول على موافقة كتابية صريحة ومسبقة من إدارة الموقع."; also forbids automated collection ("عدم استخدام أي وسيلة آلية (مثل الروبوتات أو العناكب) لجمع…").
- Verdict: not usable without written permission.

### 10. HadeethEnc.com
- URLs: https://hadeethenc.com/en/home (downloads), API docs https://documenter.getpostman.com/view/5211979/TVev3j7q , API https://hadeethenc.com/api/v1/
- Quotes (API docs, "Contents of the project can be used, with the following terms and conditions"): "Required: Preserve the integrity of the translated text without any modifications that alter its intended meaning, clearly credit HadeethEnc.com as the source, and do not display inappropriate ads alongside the content." "Allowed Usage: You may download and store the content for offline usage within your applications or platforms. Commercial use in paid apps is also permitted, provided the Hadith translations remain free to access and are not placed behind a paywall." "Recommended: Display the translation version number (when applicable), retain version metadata in your files/database (if you republish the downloaded files)…"
- Grades: yes — e.g. `GET /hadeeths/one/?language=ar&id=2962` returns `"grade": "صحيح"`, `"attribution": "متفق عليه"`, plus `reference` (Bukhari 6864, Muslim 1678, …). Grades are HadeethEnc's editorial verdicts (supported by references), not a single named muhaddith. Coverage is a curated selection (one HF re-packager counts 3,574 hadith), not full collections.
- Verdict: usable with conditions (attribution, integrity, version metadata). The terms are custom, not a standard licence; before bundling into a CC BY-NC-SA repo, get a short written confirmation from HadeethEnc.

### 11. Thaqalayn (out of scope)
- https://github.com/MohammedArab1/ThaqalaynAPI — GPL-3.0 for code; README: "I first built a web scraper … to get all the hadiths on thaqalayn.net." No data licence from thaqalayn.net. Shia corpus — out of scope for this repository; noted only.

### 12. HuggingFace / Kaggle re-uploads
- `meeAtif/hadith_datasets` (MIT): "Sunnah Dataset … with English + Arabic + grading + reference links" with `"Reference": "https://sunnah.com/bukhari:1"` → sunnah.com-derived.
- `quranlab/hadith` (`license: other`, "mixed-per-row-pd-arabic-and-reference"): "The text here reaches you through the work of fawazahmed0/hadith-api, mhashim6/Open-Hadith-Data and HadeethEnc.com." → inherits 2/4/10.
- `emadjumaah/hadith-kg` (CC BY 4.0): "715,790 hadith from 425 classical collections" — provenance not stated on the card (scale suggests a Sanadset-type scrape).
- Kaggle: not checked individually (no time-boxed verification); known Kaggle hadith sets are generally re-uploads of sunnah.com scrapes or Open-Hadith-Data — treat as not usable until a licence and clean provenance are shown.
- Verdict: not usable.
