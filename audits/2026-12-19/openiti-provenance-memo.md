# OpenITI provenance and editorial-material audit: 27 works in othoth77/islam

Date: 2026-12-19. Scope: `sources/openiti-works.json` (27 entries). Nothing in the repo was changed.
Machine-readable results are in `works.json` in this folder.

**This is not legal advice.** The classification applies the project's own mechanical rule. It is not a legal conclusion about copyright status in any jurisdiction.

## 1. What OpenITI itself says (verbatim, short quotes)

Terms of Use, https://openiti.org/docs/Terms%20of%20Use.html (fetched 2026-12-19):
- §5.1: "OpenITI makes its Platform and most Material available for free via open source (GNU AGPL 3.0) and open access (Creative Commons Attribution-Non-Commercial (CC BY-SA) 4.0 International License) licenses." (The label is inconsistent as written: "Non-Commercial" next to "CC BY-SA". §5.2 adds "You also may not use the Creative Material for commercial purposes.")
- §5.3: "Third-Party Material, as defined in the Contributor Agreement, is subject to and protected by applicable law, including, without limitation, domestic and foreign intellectual property laws."
- §8.4.3 (on user contributions): "You will excise all material that is covered by copyright from User Contributions (for example, the editor's introduction and footnotes)."
- §21.2: "OpenITI hereby disclaims all warranties of any kind ... including but not limited to any warranties of merchantability, non-infringement ..."

Documentation, https://openiti.org/documentation/ (fetched 2026-12-19):
- "OpenITI is published under the CC BY-NC-SA 4.0 license. You can use the corpus and publish or share your works based on it according to the license." (section "How can I use OpenITI? What license is used?")
- "OpenITI releases are published under the CC BY-NC-SA 4.0 license. Our files are based firstly on existing open digital libraries, which we acknowledge in our URIs." (section "How do I cite OpenITI texts?")
- "OpenITI has a duty to ensure all content of uploaded texts is not subject to copyright. In order to comply with this, all editions which are still in copyright must have their copyrighted content removed (that is all editorial input, such as footnotes and introductory matter). OpenITI removes this type of content in the course of its text annotation process." (section "what about copyright issues?")
- YML issue tag `EDITORIAL_SECTIONS`: "Anything added by modern editor(s) (the introduction of the editor(s), explanations about the manuscript or the author, indexes at the end of the book, …). These parts will be removed."
- Source table: "JK | al-Jāmiʿ al-kabīr | Books digitized by Jordanian publisher Markaz al-Turāth"; "Shamela | al-Maktaba al-Shāmila | ... Large digital open-access library, scraped ca. 2014 (official version)"; "Sham19Y | ... Additional scrape of new texts in October 2019".
- On Shamela/JK rights: **neither page says anything about rights or licences held by Shamela or by Markaz al-Turath (JK).** They are described only as sources ("existing open digital libraries"). The documentation also says Shamela texts "were typed up by a single typist and proofread by another". So OpenITI's CC BY-NC-SA covers OpenITI's own contribution and makes no claim about upstream digitizers' rights.

Per-file statements: the version YML of 25 of the 27 files carries the comment "All paratextual elements (introductions, footnotes, indices, ...) removed by HRH and MGR (OpenITI Clean operation, 2023)", the issue tag `CLEANED_VERSION`, and a link to the pre-clean text. That covers all files except `muwatta-malik`, `tafsir-qurtubi` and `tafsir-tabari`. (One of the 25, `umdat-fiqh`, still contains modern takhrij even though it is flagged.)

## 2. Method

1. **Pinning.** For each `source_url`, `gh api repos/OpenITI/<NNNNAH>/commits?path=<path>` (up to 30 commits). The raw file was downloaded at each commit, newest first, until its sha256 equalled `upstream_sha256`. The first match is recorded as `pinned_commit` / `pinned_raw_url`. The script is `scripts/pin.py` and the raw results are in `work/pin.json`.
2. **Release check.** I ran `git hash-object` on each pinned file and compared it with the blob SHA of the same version in `github.com/OpenITI/RELEASE` at tag `v2025.1.9` (contents API). I did **not** download the Zenodo archive (10.5281/zenodo.3082463). The OpenITI documentation names the RELEASE GitHub repo and that Zenodo record as the two places releases are published, and I compared against the GitHub tag.
3. **Metadata.** The version `.yml` was fetched at the pinned commit. Edition, editor, publisher and year come from the `#META#` header inside the pinned text file, which is where OpenITI keeps the source-library card.
4. **Editorial material.** Regex scans of each pinned upstream file looked for: footnote separators; lines that start with a footnote marker followed by typical footnote wording (راجع, في الأصل, في نسخة, انظر, أخرجه, ...); counts of «N» (N) [N] \ N \ markers; keywords (الألباني, صححه, ضعفه, تحقيق:, مصححه, الناشر:, مقدمة الطبعة, هامش, (ش)); `+ رواه` insertions; bracketed word insertions. I also read the opening section of every file and every hit for the risky keywords by hand. Line numbers (L…) are 1-based lines of the pinned upstream file.
5. **Death years.** Taken only from Wikipedia snippets (URLs below). Anything else is marked "not verified".

## 3. Summary

- **publishable-candidate: 24.** **quarantine: 3** (`umdat-fiqh`, `tafsir-qurtubi`, `tafsir-tabari`). **needs-evidence: 0.**
- **sha256:** 26/27 match at a pinned commit. For `tafsir-tabari`, the manifest's `source_url` points to `...Shamela0007798-ara1.inProgress`, whose master sha256 is `0b717bcc…`. None of the 10 commits in that file's history matches the recorded hash. The recorded hash `08cdc59a…` belongs to `openiti_file` (`...mARkdownSimple`), which is unchanged since commit `b775434` (2023-08-30, the commit the `pre-clean` tag points to). So the manifest contradicts itself, and the file actually hashed never went through the 2023 Clean and is not part of RELEASE v2025.1.9.
- **Release 2025.1.9:** all 26 files other than `tafsir-tabari` are byte-identical to the RELEASE v2025.1.9 blobs. The RELEASE file names sometimes carry `.completed` or `.mARkdown` suffixes. Most pins are commit "ns update" of 2025-11-27; `zad-mustaqni` is 2023-09-01.

| id | author d. AH | collection | pinned commit | sha256 | yml CLEANED | in release 2025.1.9 | intro | fn bodies | takhrij | class |
|---|---|---|---|---|---|---|---|---|---|---|
| ibana-ashari | 324 | JK | 04a2bfdd5f | match | yes | yes | False | 0 | False | publishable-candidate |
| lumat-itiqad | 620 | JK | d586b7ccb5 | match | yes | yes | False | 0 | False | publishable-candidate |
| maqalat-islamiyyin | 324 | Shamela | 04a2bfdd5f | match | yes | yes | False | 0 | False | publishable-candidate |
| aqida-tahawiyya | 321 | JK | 04a2bfdd5f | match | yes | yes | False | 0 | False | publishable-candidate |
| mukhtasar-quduri | 428 | Sham19Y | 81d1d9e0f0 | match | yes | yes | False | 0 | False | publishable-candidate |
| umdat-fiqh | 620 | JK | d586b7ccb5 | match | yes | yes | False | 0 | True | quarantine |
| zad-mustaqni | 968 | JK | 1611f33ac8 | match | yes | yes | False | 0 | False | publishable-candidate |
| durr-thamin-mayyara | 1072 | Sham19Y | 1eec876787 | match | yes | yes | False | 0 | False | publishable-candidate |
| mudawwana | 240 | JK | 0d7362515c | match | yes | yes | False | 0 | False | publishable-candidate |
| mukhtasar-khalil | 767 | JK | e0eca0c7d1 | match | yes | yes | False | 0 | False | publishable-candidate |
| risala-ibn-abi-zayd | 386 | JK | 0260063155 | match | yes | yes | False | 0 | False | publishable-candidate |
| matn-abi-shuja | 593 | Shamela | 4b35be9a08 | match | yes | yes | False | 0 | False | publishable-candidate |
| sunan-abi-dawud | 275 | JK | 47dfd28db9 | match | yes | yes | False | 0 | False | publishable-candidate |
| sahih-bukhari | 256 | JK | 47dfd28db9 | match | yes | yes | False | 0 | False | publishable-candidate |
| sunan-ibn-majah | 273 | JK | 47dfd28db9 | match | yes | yes | False | 0 | False | publishable-candidate |
| sahih-muslim | 261 | Shamela | 47dfd28db9 | match | yes | yes | False | 0 | False | publishable-candidate |
| muwatta-malik | 179 | Shamela | 62b3ebfde6 | match | no | yes | False | 0 | False | publishable-candidate |
| sunan-nasai | 303 | JK | 04a2bfdd5f | match | yes | yes | False | 0 | False | publishable-candidate |
| jami-tirmidhi | 279 | JK | 2559a70673 | match | yes | yes | False | 0 | False | publishable-candidate |
| bidaya-nihaya | 774 | Shamela | e0eca0c7d1 | match | yes | yes | False | 0 | False | publishable-candidate |
| tarikh-tabari | 310 | Shamela | 04a2bfdd5f | match | yes | yes | False | 0 | False | publishable-candidate |
| siyar-alam-nubala | 748 | Shamela | 9168f4a124 | match | yes | yes | False | 0 | False | publishable-candidate |
| sirat-ibn-hisham | 213 | Shamela | 5556c9e17f | match | yes | yes | False | 0 | False | publishable-candidate |
| tafsir-ibn-kathir | 774 | Shamela | e0eca0c7d1 | match | yes | yes | False | 0 | False | publishable-candidate |
| tafsir-jalalayn | 911 | JK | 1af1961d06 | match | yes | yes | False | 0 | False | publishable-candidate |
| tafsir-qurtubi | 671 | Shamela | d98a982f2b | match | no | yes | True | 0 | False | quarantine |
| tafsir-tabari | 310 | Shamela | b775434ba8 | MISMATCH vs source_url | no | no | False | 0 | False | quarantine |

Collections: JK = 14, Shamela = 11, Sham19Y = 2.

### Quarantine details
- **umdat-fiqh** (JK000287, ed. al-Abdali and al-Utaybi): modern takhrij is printed in the text. There are about 93 `+ رواه/أخرجه …` insertions, for example L53 "+ رواه البخاري", L1077 "+ رواه أحمد وأبو داود و ضعفه الالباني في ضعيف", L2520 "وصححه الألباني".
- **tafsir-qurtubi** (Shamela0020855): the YML is not flagged as cleaned (it is an unfilled template). The text opens with the edition card (L43 "تحقيق: أحمد البردوني وإبراهيم أطفيش") and the 2nd-edition preface (L52 "مقدمة الطبعة الثانية", which refers to the edition's "الهامش" and is signed at L112 "مصححه أحمد عبد العليم البردوني", 1372 AH / 1952). An editorial biography of al-Qurtubi follows. About 17k «N» markers remain, but no footnote bodies were detected.
- **tafsir-tabari**: quarantined because of the manifest/provenance mismatch above. The content of the hashed file showed no intro or footnote bodies, but it has about 1,760 `[+البحر …]` metre labels (editorial).

### Residual flags on publishable-candidates (rule satisfied, but worth a human look)
- `tafsir-ibn-kathir`: about 3,488 bracketed word insertions (for example L324 "[عن الأعرج] (3)"). These look like textual restorations by the editor (Salama). They are emendations, not intro, footnotes or takhrij.
- `siyar-alam-nubala`: 22 bracketed insertions (L34502 "[عمرو بن عوف] (1)"). `bidaya-nihaya`: the YML still lists `EDITORIAL_SECTIONS`, but its 3,259 brackets are mostly headings.
- `lumat-itiqad`: "حديث صحيح" appears at L193 and L209 in the body text. I read these as Ibn Qudama's own words, not modern grading, but did not check that against a print.
- `muwatta-malik`: not flagged `CLEANED_VERSION`, but no editorial bodies were found.
- `jami-tirmidhi`: the pre-clean link points to `1420MuhammadNasirDinAlbani.SahihWaDacifSunanTirmidhi.JK000140`, meaning the source carried al-Albani's gradings. The cleaned, pinned file contains no "الألباني".
- `aqida-tahawiyya` (ed. al-Albani): only his paragraph numbers remain.
- The `\ N \`, (N), «N» and [N] markers left in many files are either footnote references without bodies or hadith/page cross-reference numbers. The project's converter turns `\ N \` into `[N]`, so those reference numbers now show in the published text.

## 4. Editor death years (verified only where a source is cited)
- al-Albani: d. 1999 (https://en.wikipedia.org/wiki/Al-Albani)
- M. Fu'ad Abd al-Baqi: 1882–1968 (https://en.wikipedia.org/wiki/Muhammad_Fuad_Abdul_Baqi; some Arabic sources say 1967)
- Ahmad M. Shakir: 1892–1958 (https://en.wikipedia.org/wiki/List_of_contemporary_Islamic_scholars)
- Abu Ghudda: d. 16 Feb 1997 (https://en.wikipedia.org/wiki/Abd_al-Fattah_Abu_Ghudda)
- Shu'ayb al-Arna'ut: d. 27 Oct 2016 (https://en.wikipedia.org/wiki/Shu%27ayb_al-Arna%27ut)
- Muhyi al-Din Abd al-Hamid: d. 1392 AH / 1972 (https://ar.wikipedia.org/wiki/محمد_محيي_الدين_عبد_الحميد)
- Ibrahim Atfayyish: 1888–1965 (https://ar.wikipedia.org/wiki/أبو_إسحاق_إبراهيم_اطفيش)
- Hellmut Ritter: d. 1971 (https://en.wikipedia.org/wiki/Hellmut_Ritter). The upstream metadata for Maqalat does not name an editor, so attributing that edition to Ritter is not verified.
- **Not verified:** al-Bugha, al-Turki, Sami Salama, al-Barduni, al-Saqqa, al-Abyari, Shalabi, Fawqiyya Husayn, Badr al-Badr, Uwayda, al-Abdali, al-Utaybi, al-Hindi, al-Minshawi, Harakat. Editors of Muwatta, Muslim (except the PDF name in the YML) and Tarikh al-Tabari are not named in the metadata.

## 5. Uncertainties and limits
- Detection uses regex plus reading of the opening sections and keyword hits. I did not read the 27 files in full, so a missed footnote body or editorial passage in an unusual format is possible, especially in the very large files (Siyar, Bidaya, Qurtubi, the two Tabaris, Ibn Kathir).
- "Footnote bodies = 0" means none were detected. It is not a proof of absence.
- Some `#META#` author death years in JK headers are wrong (`umdat-fiqh` says 541, `zad-mustaqni` 690, `mudawwana` 179). The manifest's `author_death_ah` was used, and it is correct for all 27 (all before 1900).
- I did not check the Zenodo copy of release 2025.1.9 itself, only the GitHub RELEASE tag `v2025.1.9` (tag commit dated 2026-02-09).
- OpenITI makes no statement about Shamela/JK digitization rights, and the 2023 Clean operation is OpenITI's own claim. Both are evidence to weigh, not guarantees (see Terms §21.2).
