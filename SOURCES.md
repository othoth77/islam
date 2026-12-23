# المصادر — Sources

Full machine-readable register: [sources/source-register.json](sources/source-register.json). Human-readable list: [sources/bibliography.md](sources/bibliography.md). OpenITI file list with upstream URLs and sha256: [sources/openiti-works.json](sources/openiti-works.json). Per-work assessment (pinned commit, editorial material, publication decision): [sources/rights-assessments.json](sources/rights-assessments.json). Status matrix: [CONTENT_STATUS.md](CONTENT_STATUS.md).

## Sources used

| Source | Used for | Why chosen |
|---|---|---|
| [Tanzil Project](https://tanzil.net/) — Uthmani text v1.1, metadata v1.0 | Quran (Hafs) | Specialist-verified, continuously monitored, explicit redistribution licence (CC BY 3.0, verbatim). Byte-identical to what tanzil.net serves with the download form's default options (marks, sajdah, alef, tatweel = true), recorded in `quran/metadata/source-lock.json` (2026-12-19; both files downloaded again on 2026-12-23 with the same sha256). |
| [OpenITI](https://openiti.org/) corpus | The 27 classical works, all quarantined: no work is published from it at present | The only source found that covers these 27 works with an explicit licence from the publisher of the digital corpus (CC BY-NC-SA 4.0); that licence does not settle rights in the underlying digital libraries or editions (see LICENSES.md). Each file is pinned to an upstream commit; the 23 files that were published until the owner's quarantine decision are byte-identical (same git blob) to the files in OpenITI release v2025.1.9 (GitHub `OpenITI/RELEASE` tag v2025.1.9; the Zenodo archive itself was not downloaded) — see the provenance audit. Primary (`pri`) versions preferred; secondary (`sec`) used for two works: the Muwatta (Yahya riwaya, ed. Fu'ad 'Abd al-Baqi) and Tafsir al-Qurtubi. |

The search engine adds no source of its own. Its inputs, and the models and question set used only for a local
evaluation and never committed, are listed in [engine/DATA_SOURCES.md](engine/DATA_SOURCES.md).

## Researched and rejected

| Candidate | Reason |
|---|---|
| KFGQPC Qalun / Warsh 3.0 (qurancomplex.gov.sa) and the GitHub mirror thetruetruth/quran-data-kfgqpc | No licence for the text; site says all rights reserved; font licence forbids modification. **Owner action:** request written permission (info@qurancomplex.gov.sa). |
| fawazahmed0/hadith-api (Unlicense) | Text measured 99.6–99.9% identical to sunnah.com, whose terms forbid scraping and mass reproduction; the Unlicense cannot grant rights the publisher does not hold. |
| AhmedBaset/hadith-json | No licence; README says scraped from sunnah.com. |
| mhashim6/Open-Hadith-Data (ODbL) | Upstream claims "Copyright Islam Ware" with no grant found. |
| spa5k/tafsir_api | Code MIT, but tafsir texts come from quran.com/QUL with no data licence. |
| Tanzil `ar.jalalayn` | Tanzil translation terms: non-commercial; duplicate of the OpenITI Jalalayn. |
| OpenITI Tafsir al-Sa'di (Tafsir10098) | Author d. 1956; copyright status in the US uncertain; scraped from altafsir.com. |

## Quarantined

**All 27 OpenITI works are quarantined** (texts not in the tree, evidence kept). 23 by the owner's temporary decision of 2026-12-19 pending a legal review; the following 4 because of the audit's findings:

'Umdat al-Fiqh (modern takhrij inline), Tafsir al-Qurtubi (modern editorial introduction), Tafsir al-Tabari (pre-clean file, provenance inconsistent), Tafsir Ibn Kathir (unresolved editorial restorations). Reasons and required actions: [CONTENT_STATUS.md](CONTENT_STATUS.md).

## OCR

No OCR was performed: every imported text already existed as digital text (Tanzil, OpenITI). No PDF was converted, so there is no OCR quality report. OpenITI texts are typed transcriptions, not OCR (`uncorrected_OCR = False` in OpenITI metadata).

## Missing works

al-'Aqa'id al-Nasafiyya (no source found), standalone Matn Ibn 'Ashir (only inside Mayyara's commentary), Qalun and Warsh Quran (permission needed), Tafsir al-Sa'di (legal review needed), hadith gradings (no licensed dataset), plus the 27 quarantined works, whose texts are not in the tree. Candidates for later releases: [RESEARCH_BACKLOG.md](RESEARCH_BACKLOG.md).
