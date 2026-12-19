# Review of the editorial aqeedah pages

Files: `aqeedah/introduction.md`, `aqeedah/sunni-aqeedah.md`, `aqeedah/ashari.md`, `aqeedah/maturidi.md`, `aqeedah/athari.md` (state on 2026-12-19). Not edited.

Citation policy: EI2 = *Encyclopaedia of Islam, New Edition*. Article titles are given from memory. **Volume and page numbers are not verified; every EI2 reference below is marked (vol/page UNVERIFIED).** Primary-text evidence from files in this repo is cited by path and line and has been verified.

Verdicts: **S** = supported; **S-q** = supported but needs a qualifier; **U** = unsupported or inaccurate as written; **STALE** = was true of a plan but is now out of date.

---

## 1. introduction.md

| # | Claim | Verdict | Evidence or citation |
|---|---|---|---|
| I-1 | The section collects the aqeedah texts of أهل السنة والجماعة. | S-q | True of the imported texts. Note that `maqalat-islamiyyin` is a heresiography of *all* Islamic sects, not a Sunni creed. |
| I-2 | The original texts are copied «حرفيًا» from documented sources. | **U (overclaim)** | Every text is `imported-pending-review` and "not collated against the printed edition" (`source-register.json`). The files contain conversion residue (see sections-audit.md §3). The Ibana file reproduces one contested recension (sections-audit S4). Suggested wording: «منقولة آليًا من مدونة OpenITI، بانتظار المقابلة بالمطبوع». |
| I-3 | The texts are registered in the source register. | S | All 4 aqeedah texts appear in `sources/source-register.json`. |
| I-4 | The introductory pages are written by the project, clearly labelled, and not attributed to any scholar. | S | Each page carries «نوع النص: تحرير المشروع». |

## 2. sunni-aqeedah.md

| # | Claim | Verdict | Evidence or citation |
|---|---|---|---|
| A-1 | «أهل السنة والجماعة» historically names the majority of Muslims who hold to the Qur'an, Sunna and the way of the Companions. | S-q | This is the standard self-definition. The exact boundaries of the term are contested between the schools below, and the page should say so (see A-2). |
| A-2 | Three schools became well known for setting out creed, and each counts itself within Ahl al-Sunna. | S (as worded) | The careful "يُدرج كلٌّ منها نفسه" (self-identification) is good. A classical source states the tripartite division: al-Saffarini (Hanbali, d. 1188), *Lawami' al-Anwar al-Bahiyya*, «أهل السنة والجماعة ثلاث فرق: الأثرية … والأشعرية … والماتريدية» (vol/page UNVERIFIED; quotation from memory, check wording). **Missing qualifier:** others contest whether the other schools belong in the category. Some Athari authors exclude Ash'aris and Maturidis on the divine attributes. Some Ash'ari and Maturidi authors define Ahl al-Sunna mainly as themselves (often cited: al-Murtada al-Zabidi, *Ithaf al-Sada al-Muttaqin*, UNVERIFIED). Add one neutral sentence recording that the scope of the term is debated, without endorsing a side. |
| A-3 | Ash'ari school: imam Abu al-Hasan 'Ali b. Isma'il al-Ash'ari, d. 324. | S-q | 324 is the most common date. Ibn 'Asakir, *Tabyin Kadhib al-Muftari*, also reports others (330 is the best known) (page UNVERIFIED). EI2 "al-Ashʿarī, Abu 'l-Ḥasan" (vol/page UNVERIFIED). Write «٣٢٤ هـ على الأشهر». |
| A-4 | Maturidi school: Abu Mansur Muhammad b. Muhammad al-Maturidi, d. 333. | S | EI2 "al-Māturīdī" (vol/page UNVERIFIED); al-Qurashi, *al-Jawahir al-Mudiyya* (UNVERIFIED). His name is usually given as محمد بن محمد بن محمود. |
| A-5 | Athari school: attributed to the method of the ahl al-hadith, with Imam Ahmad b. Hanbal (d. 241) put forward. | S-q | Ahmad d. 241: EI2 "Aḥmad b. Ḥanbal" (vol/page UNVERIFIED). Two qualifiers. (a) The table column is headed «الإمام المنسوبة إليه», but no school is named after Ahmad the way the other two are named after their imams, which the cell itself half-admits. (b) **Ahmad is also claimed by the Ash'ari tradition.** The repo's own Ibana text has al-Ash'ari declaring that he follows Ahmad (`aqeedah/texts/ibana/vol-01.md`, para 24: «وبما كان يقول به أبو عبدالله أحمد بن محمد بن حنبل … قائلون»). Presenting Ahmad as belonging to one school only could read as taking sides. Suggest: «يُقدِّمه الأثريون إمامًا، ويحتجّ به غيرهم أيضًا». |
| A-6 | Original texts (e.g. al-Tahawiyya and Ibn Abi Zayd's Muqaddima) are added to `texts/` only after their source and licence are verified. | **STALE** | al-Tahawiyya **is already imported** (`aqeedah/texts/tahawiyya`), status pending review. Ibn Abi Zayd's creed is already in the repo, but under `fiqh/maliki/risala/vol-01.md` (chapter «باب ما تنطق به الألسنة…»), not in `texts/`. Update the sentence and cross-link. |

## 3. ashari.md

| # | Claim | Verdict | Evidence or citation |
|---|---|---|---|
| H-1 | Founder: Abu al-Hasan al-Ash'ari, d. 324. | S-q | See A-3 on the date. "المؤسس" (founder) is common usage. "الإمام الذي تُنسب إليه" is more neutral: the school was systematized by his successors (al-Baqillani and others), and Ash'aris present him as defending an existing Sunni creed rather than founding a new one. |
| H-2 | Historically the predominant creed among Malikis and Shafi'is, including the people of the Maghrib and Tunisia. | S-q | Broadly supported: EI2 "Ashʿariyya" (vol/page UNVERIFIED). For the Maghrib, the Maliki teaching matn used in this repo opens with Ibn 'Ashir's programme «في عقد الأشعري وفقه مالك»; this verse is well known, but its exact line was not found in the repo text by grep, so it is UNVERIFIED here. **Qualifier needed:** "الغالب" is a generalization. Many Shafi'i hadith scholars and some Maliki scholars were not Ash'ari. Suggest «الغالب تاريخيًا» plus «مع وجود استثناءات». |
| H-3 | Notables: al-Baqillani al-Maliki (d. 403), Imam al-Haramayn al-Juwayni (d. 478), Abu Hamid al-Ghazali (d. 505). | S | Baqillani 403: EI2 "al-Bāḳillānī" (UNVERIFIED). Juwayni 478: EI2 "al-Djuwaynī" (UNVERIFIED). Ghazali 505: EI2 "al-Ghazālī" (UNVERIFIED). Al-Baqillani's Maliki affiliation is correct. |
| H-4 | No texts attributed to these imams are added except from a documented, registered source. | S (policy) | — |

## 4. maturidi.md

| # | Claim | Verdict | Evidence or citation |
|---|---|---|---|
| M-1 | Founder: Abu Mansur Muhammad b. Muhammad al-Maturidi al-Samarqandi, d. 333. | S-q | Date S (see A-4). "Founder" has the same caveat as H-1. The school's systematization is usually credited to later Hanafis such as Abu al-Mu'in al-Nasafi (d. 508), *Tabsirat al-Adilla*. That is standard in the literature (e.g. EI2 "Māturīdiyya", vol/page UNVERIFIED). |
| M-2 | Historically the predominant creed among the Hanafis. | S-q | Broadly supported, especially for Transoxania, the Ottomans and South Asia. Not all Hanafis were Maturidi (some early Hanafis were Mu'tazili, and there were Hanafi traditionalists). Add a qualifier. The Tahawiyya, also a Hanafi creed, is claimed by both Maturidi and Athari commentators. |
| M-3 | One of its matns: «العقائد» by Najm al-Din 'Umar al-Nasafi (d. 537). | S | Najm al-Din Abu Hafs 'Umar al-Nasafi, d. 537: EI2 "al-Nasafī" (vol/page UNVERIFIED). The register entry `aqaid-nasafi` says not imported: no source in OpenITI, and my metadata search found none either. |

## 5. athari.md

| # | Claim | Verdict | Evidence or citation |
|---|---|---|---|
| T-1 | Method: setting out creed through the Qur'an, Sunna and the athar of the Salaf, «مع ترك الخوض الكلامي». | S-q, **wording slightly partisan** | This is the Athari self-description. Stated flatly in the project's voice, it implies that the other two schools "plunge into" kalam, which is the Athari polemical framing. Ash'aris and Maturidis would say their kalam defends the same scriptural creed. Also, some Athari authors (e.g. Ibn Taymiyya) argued at length in rational and theological terms. Suggested: «ويُعرف بالتحفظ من علم الكلام والاقتصار على النصوص والآثار، بحسب وصف أصحابه». |
| T-2 | Among those put forward: Imam Ahmad (d. 241). | S-q | See A-5(b): Ahmad is also claimed by the Ash'ari tradition. |
| T-3 | Muwaffaq al-Din Ibn Qudama al-Maqdisi (d. 620), author of «لمعة الاعتقاد». | S | Date: EI2 "Ibn Ḳudāma al-Maḳdisī" (UNVERIFIED); Ibn Rajab, *Dhayl Tabaqat al-Hanabila* (UNVERIFIED). Attribution of the Lum'a to him: no dispute found. Interpretive note: the Lum'a's «وترك التعرض لمعناه» (`aqeedah/texts/lumat-itiqad/vol-01.md`, para 2) is read as *tafwid* by some and contested by some Athari commentators, so the page should not suggest that one reading is the Lum'a's. |

---

## 6. Side-taking and misrepresentation check

1. **No outright misattribution found.** All names and death dates on these pages are correct, with the 324 qualifier for al-Ash'ari.
2. **Mild asymmetries that could read as partisan:**
   - athari.md T-1: «ترك الخوض الكلامي» is stated as fact in the project's voice. Either attribute it to the school's self-description or apply parallel self-descriptions to all three schools.
   - Ahmad b. Hanbal is placed in the Athari row only. Note that the Ash'ari tradition also claims him; the repo's own Ibana text says so (para 24).
   - The fields differ: Ash'ari gets a "الانتشار" line and three notables; Maturidi gets a "الانتشار" line and one matn; Athari gets no "الانتشار" line (e.g. historically the Hanbalis and many hadith scholars). Use the same fields on all three pages: eponym, systematizers, historical spread, key matns, with dates.
3. **Missing context that a neutral page should give:** the scope of «أهل السنة والجماعة» is itself debated (A-2). One sentence recording that, without adjudicating, is enough.
4. **Texts directory neutrality:** `aqeedah/texts/README.md` correctly gives no school labels. Keep it that way. The Ibana README in particular should record both the chronology debate and the recension debate (sections-audit S4), not present the Fawqiyya text as *the* Ibana.
5. **Stale statement:** sunni-aqeedah.md line 13 (A-6).
6. **Overclaim:** introduction.md «حرفيًا» (I-2).

## 7. Suggested minimal edits (for the maintainer; not applied)

- introduction.md: replace «المنقولة حرفيًا من مصادر موثقة» with «المنقولة آليًا من مدونة OpenITI، بانتظار المقابلة بالطبعات المطبوعة».
- sunni-aqeedah.md:
  - Add «٣٢٤ هـ على الأشهر».
  - Add one sentence on the contested scope of the term.
  - Fix line 13: Tahawiyya is imported, and Ibn Abi Zayd's creed is in `fiqh/maliki/risala`.
- ashari.md and maturidi.md: use «الإمام المنسوبة إليه المدرسة» and add «مع استثناءات» to the "الانتشار" line.
- athari.md: attribute the method description to the school, and add a "الانتشار" line (Hanbalis and ahl al-hadith).
