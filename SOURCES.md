# المصادر — Sources

Full machine-readable register: [sources/source-register.json](sources/source-register.json). Human-readable list: [sources/bibliography.md](sources/bibliography.md). OpenITI file list with upstream URLs and sha256: [sources/openiti-works.json](sources/openiti-works.json).

## Sources used

| Source | Used for | Why chosen |
|---|---|---|
| [Tanzil Project](https://tanzil.net/) — Uthmani text v1.1, metadata v1.0 | Quran (Hafs) | Specialist-verified, continuously monitored, explicit redistribution licence (CC BY 3.0, verbatim). |
| [OpenITI](https://openiti.org/) corpus, GitHub master as of 2026-12-19 (release 2025.1.9 licence) | All classical texts | The only source found that covers every requested work with an explicit licence from its publisher (CC BY-NC-SA 4.0). Primary (`pri`) versions preferred; secondary used for Muwatta (Yahya riwaya, ed. Fu'ad 'Abd al-Baqi) and al-Qurtubi (ed. al-Barduni/Atfayyish, complete, instead of the incomplete altafsir.com scrape). |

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

## OCR

No OCR was performed: every imported text already existed as digital text (Tanzil, OpenITI). No PDF was converted, so there is no OCR quality report. OpenITI texts are typed transcriptions, not OCR (`uncorrected_OCR = False` in OpenITI metadata).

## Missing works

al-'Aqa'id al-Nasafiyya (no source found), standalone Matn Ibn 'Ashir (only inside Mayyara's commentary), Qalun and Warsh Quran, Tafsir al-Sa'di, hadith gradings.
