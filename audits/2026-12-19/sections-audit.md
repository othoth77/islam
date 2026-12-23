# Audit of the non-hadith sections of othoth77/islam

Date: 2026-12-19. Scope: `fiqh/`, `tafsir/`, `aqeedah/texts/`, `seerah/`, `islamic-history/`, `scholars/`, plus metadata in `sources/openiti-works.json` and `sources/source-register.json`. The repo was not edited.

Method:
- Read `openiti-works.json`, every work README, and the frontmatter and opening (about 60 lines) of each `vol-01.md`.
- Grep-counted leftover markup across all volumes of each work. The script is `agentE/defects.sh`.
- Checked titles and editions against the OpenITI metadata (`kitab-metadata-automation/output/OpenITI_Github_clone_metadata_light.csv`, downloaded 2026-12-19) and against one upstream file header (Maqalat).
- Wrote death dates from standard references. **The EI2 article titles are given from memory. Volume and page numbers are NOT verified, and each one is marked so.** A citation marked "UNVERIFIED" must be checked before it goes into the repo.

Legend: OK = correct; FIX = metadata error that should be corrected; NOTE = something that must be documented in the work README.

---

## 1. Summary of severe problems (fix first)

| # | Work | Problem |
|---|---|---|
| S1 | mudawwana | **Wrong author.** `author_ar: مالك` is paired with `author_death_ah: 240`. Malik died in 179 AH; 240 is Sahnun's death year. The text itself is Sahnun's record of his questions to Ibn al-Qasim (opening: «قلت لعبد الرحمن بن القاسم…», «قال سحنون…»). This error is repeated in `openiti-works.json`, `source-register.json`, `fiqh/README.md`, `fiqh/maliki/README.md`, the work README and the frontmatter of all 16 volumes. |
| S2 | tafsir-jalalayn | **Incomplete attribution.** The work is credited only to al-Suyuti (d. 911). al-Jalal al-Mahalli (d. 864) wrote the commentary on al-Kahf to al-Nas and on al-Fatiha. al-Suyuti completed al-Baqara to al-Isra'. The file proves this: vol-01.md line 12959 has al-Suyuti's colophon «قال مؤلفه هذا آخر ما كملت به تفسير القرآن الكريم الذي ألفه الشيخ الإمام … جلال الدين المحلي … وفرغ من تأليفه يوم الأحد عاشر شوال سنة سبعين وثمانمائة». |
| S3 | matn-abi-shuja | **Death date 593 AH is very likely spurious.** His student al-Silafi met him in Basra in 500 AH and said «وعاش بعد ذلك مدة لا أتحققها». He gave his birth year as 434. According to 'Abd al-Hakim al-Anis (Alukah, 2015), "593" comes from an editor of al-Bujayrimi's Hashiya who computed it from the "lived 160 years" story. Sarkis then copied it, and al-Zirikli's al-A'lam (1/116-117) took it from Sarkis. The OpenITI URI prefix `0593` repeats the error. The repo should say "d. after 500 AH" and note the 593 variant as disputed. Arabic Wikipedia and islamhouse also give "after 500". The page numbers for al-Silafi's statement are UNVERIFIED (Alukah's footnotes were not read). |
| S4 | ibana-ashari | **Recension problem not documented.** The edition used is Fawqiyya Husayn Mahmud's (Cairo, 1397). Its paragraph 27 (line 143) has the passage «استواء منزها عن الممارسة[=المماسة] والاستقرار والتمكن والحلول والانتقال … فوقية لا تزيده قربا إلى العرش». A published critique (Multaqa Ahl al-Hadith archive, al-maktaba.org/book/31617/44489) says this passage appears only in her MS "س" (and partly "د"). The critique also says the passage is copied word for word from al-Ghazali's al-Arba'in fi Usul al-Din (pp. 7-8, Dar al-Afaq ed.). The same critique says the phrase «نزولا يليق بذاته من غير حركة وانتقال» (line 925 here) and «استواء منزها عن الحلول والاتحاد» (line 939 here) are missing from MSS ك/ز and from the Hyderabad and Cairo (Salafiyya) printings. It also says «وجب أن ينفى ذلك عن الله» (line 1317 here) should read «أن لا ينفى». These are partisan claims from a forum source. Even so, **the repo is publishing one contested recension without saying so.** |
| S5 | maqalat-islamiyyin | **Edition metadata conflicts and is incomplete.** The repo gives only "دار فرانز شتايز، بمدينة فيسبادن". That is a typo for شتاينر (Franz Steiner), and it omits the editor (Hellmut Ritter) and the edition (3rd, 1400/1980). The OpenITI yml for the same version `Shamela0037614` says «نعيم زرزور :: المكتبة العصرية», while the upstream file header says Franz Steiner 1980. The single-volume `[ج 1 ص …]` pagination (611 tags) fits Ritter's one-volume edition, but this needs checking against a print copy. |
| S6 | Several | **Editorial matter and modern apparatus mixed into the "text".** The examples: Qurtubi vol-01 contains the 1964 Dar al-Kutub "مقدمة الطبعة الثانية", with no PARATEXT marker. Siyar vol-01 opens with "[السيرة النبوية]" and "[سير الخلفاء الراشدين]", which have their own pagination and collide with vol 1's `[ج 1 ص 5…]`. Ibn Kathir, Siyar, Qurtubi, Lum'a, Sira and Tabari's tafsir keep about 52,000 orphaned footnote markers whose footnote text is gone. See section 3. |

---

## 2. Per-work table

Columns: **Author verified?** compares repo `author_ar` with the text and standard references. **Death AH** gives the repo value, then the verified value with its source. **Edition** compares the repo value with what the file shows. **School** checks the school assignment.

### 2.1 Fiqh

| id | Author verified? | Death AH (repo → verified, source) | Edition (repo vs file) | School | Attribution notes | Defects (counts across all vols) |
|---|---|---|---|---|---|---|
| risala-ibn-abi-zayd | Partly. "القيرواني" is too short and ambiguous. The full name is أبو محمد عبد الله بن أبي زيد عبد الرحمن النفزي القيرواني; the opening line confirms «قال أبو محمد عبد الله بن أبي زيد القيرواني». | 386 → 386 OK. EI2 "Ibn Abī Zayd al-Ḳayrawānī"; Qadi 'Iyad, Tartib al-Madarik (UNVERIFIED vol/page). | "بيروت :: دار الفكر", no editor or year. The file has `[ج 1 ص n]` tags; the editor is unidentifiable. | Maliki OK | The opening creed chapter (باب ما تنطق به الألسنة…) is the "Muqaddimat al-Risala". `aqeedah/sunni-aqeedah.md` points to it as a future `texts/` item, but it is already here. Cross-link it. | 43 lone `#` lines; 42 inline ` \| ` hemistich/line separators in 3 lines (e.g. «بسم الله الرحمن الرحيم \| وصلى الله»); 166 page tags. |
| mukhtasar-khalil | Yes. The text has «خليل بن إسحاق المالكي». Write إسحاق with hamza, not "اسحاق". Full name: ضياء الدين أبو المودة خليل بن إسحاق الجندي. | 767 → **DISPUTED**: 767 (EI2 "Khalīl b. Isḥāḳ", UNVERIFIED; Arabic Wikipedia), 776 (preferred by many Maliki biographers, citing Ibn Marzuq al-Hafid; discussed in Ahmad Baba, Nayl al-Ibtihaj, UNVERIFIED page). Other dates are also reported. NOTE needed. | "أحمد علي حركات :: بيروت :: 1415 :: دار الفكر". The file starts «### مختصر خليل [ج 1 ص 1]». Consistent. | Maliki OK (text: «مختصرا على مذهب الإمام مالك بن أنس») | — | 100 lone `#`; 1 stray `$` («مقدمة المؤلف $ بسم الله»); 278 page tags. |
| mudawwana | **NO (S1).** It should read: سحنون بن سعيد التنوخي (d. 240), رواية عبد الرحمن بن القاسم (d. 191) عن مالك (d. 179). | 240 is Sahnun's date (EI2 "Saḥnūn", UNVERIFIED page), shown with the wrong name. | "بيروت :: دار صادر". 16 vols, with a running header «المدونة الكبرى \| 1 \|» left at vol-01 line 17. | Maliki OK | Must document: (a) it is Sahnun's compilation of Ibn al-Qasim's answers about Malik's doctrine, revising Asad b. al-Furat's Asadiyya; (b) Norman Calder, *Studies in Early Muslim Jurisprudence* (Oxford, 1993), argued for gradual redaction into a later 3rd-century form, and Miklos Muranyi's work on Kairouan manuscripts is usually cited against a late dating (publication details UNVERIFIED). The repo should describe the dating as contested and not settle it. | **2,617 lone `#` lines** (worst in corpus); 2 pipe lines; 2,404 page tags. |
| durr-thamin-mayyara | Yes. محمد بن أحمد ميارة الفاسي. | 1072 → 1072 OK. EI2 "Mayyāra" (UNVERIFIED page). | "عبد الله المنشاوي :: 1429/2008 :: دار الحديث القاهرة". Matches the OpenITI yml. | Maliki OK. It comments on Ibn 'Ashir's (d. 1040) al-Murshid al-Mu'in; the text quotes «يقول عبد الواحد بن عاشر…». | Mayyara wrote a long commentary (this title) and an abridgement (Mukhtasar al-Durr al-Thamin, "Mayyara al-Saghir"). The size (2 MB, 218k tokens) fits the long one, but confirm. The Ibn 'Ashir matn is only inside the commentary (register entry `matn-ibn-ashir` says the same). | Clean on markup; 458 page tags. |
| mukhtasar-quduri | Partly. "أبو الحسين القدوري" is fine but short. Full: أبو الحسين أحمد بن محمد بن أحمد القدوري البغدادي. | 428 → 428 OK. EI2 "al-Ḳudūrī"; al-Qurashi, al-Jawahir al-Mudiyya (UNVERIFIED page). | "كامل محمد محمد عويضة :: 1418/1997 :: دار الكتب العلمية". Consistent. | Hanafi OK | The text opens at «## 1 - كتاب الطهارة» with no author preface (normal for this work). Bracketed hadith «[أن النبي…]» may be editorial; check against print. | Clean; 238 page tags. |
| matn-abi-shuja | Yes for the name: القاضي أبو شجاع أحمد بن الحسين بن أحمد الأصفهاني (confirmed in text). | **593 → disputed/likely wrong (S3).** Use "d. after 500" (al-Silafi). | "عالم الكتب", no editor or year. | Shafi'i OK (text: «على مذهب الإمام الشافعي») | Do not confuse him with the vizier Abu Shuja' al-Rudhrawari (437-488), a confusion al-Anis documents in some printed editions. Title variants: الغاية والتقريب / غاية الاختصار. | `## مقدمة` followed by a literal `...` line; 57 page tags. Otherwise clean. |
| umdat-fiqh | Yes. Muwaffaq al-Din Ibn Qudama. The header line reads «كتاب عمدة الفقه لابن قدامه». | 620 → 620 OK. EI2 "Ibn Ḳudāma al-Maḳdisī"; Ibn Rajab, Dhayl Tabaqat al-Hanabila (UNVERIFIED page). | "العبدلي والعتيبي :: الطائف :: مكتبة الطرفين", no year. | Hanbali OK | **Text starts at «### 2 باب أحكام المياه».** The author's preface and the «كتاب الطهارة» heading are missing; other books (`### 1 كتاب الصلاة` …) are present. It may be truncated upstream; check. Hadith quotations are split by `+` and contain merged fragments, e.g. «ويجوز ذلك في البنيا انقطع البول» (text lost between two passages). | **160 `#2` lines + 25 `### 1` / many `### 2` level-number headings** (unconverted OpenITI heading levels); 35 lone `#`; 148 page tags. |
| zad-mustaqni | Partly. "أبو النجا الحنبلي" is a kunya only. Full: شرف الدين أبو النجا موسى بن أحمد بن موسى الحجاوي المقدسي ثم الصالحي. The OpenITI URI has "Hajjawi", but the name is missing from the repo metadata. | 968 → 968 OK. Ibn al-'Imad, Shadharat al-Dhahab, year 968; al-Zirikli, al-A'lam (UNVERIFIED page). | "علي محمد عبد العزيز الهندي :: مكة :: مكتبة النهضة الحديثة". Consistent. | Hanbali OK (text: «مختصر في الفقه من مقنع الإمام الموفق … الراجح في مذهب أحمد») | Abridges Ibn Qudama's al-Muqni'. Cross-link to umdat-fiqh and the backlog item al-Muqni'. | **Structural loss: only 2 headings in 595 lines.** All كتاب/باب headings are gone, so paragraphs run on («وهي ارتفاع الحدث…» with no «كتاب الطهارة»). Typos visible in the source («اتحاذه», «شحاجة ونكرة», «فروضن»). 202 page tags. |

### 2.2 Tafsir

| id | Author verified? | Death AH | Edition | Attribution notes | Defects |
|---|---|---|---|---|---|
| tafsir-tabari | Yes. The opening reads «قرئ على أبي جعفر محمد بن جرير الطبري في سنة ست وثلاثمائة». | 310 OK. EI2 "al-Ṭabarī" (UNVERIFIED page). | al-Turki, Dar Hajar. 24 vols here; the print has 24 text vols plus index vols (UNVERIFIED). OK. | — | 114 orphan footnote markers; 32,061 page tags; otherwise clean. |
| tafsir-ibn-kathir | Yes. The opening gives «عماد الدين أبو الفداء إسماعيل بن … عمر بن كثير البصروي الشافعي». | 774 OK. EI2 "Ibn Kathīr" (UNVERIFIED page). | Sami Salama, Dar Tayba, 8 vols. Matches. | Editor is modern. His apparatus is stripped, which is good for rights, but the markers remain. | **About 19,274 lines with orphan footnote markers `(n)`; no footnote text anywhere** (0 footnote bodies found). Headings such as «## مقدمة ابن كثير (1)». 4,516 page tags. |
| tafsir-qurtubi | Yes. The Shamela card in the file names «أبو عبد الله محمد بن أحمد بن أبي بكر بن فرح الأنصاري الخزرجي شمس الدين القرطبي». | 671 OK. EI2 "al-Ḳurṭubī"; Ibn Farhun, al-Dibaj (UNVERIFIED page). | al-Barduni & Atfayyish, Dar al-Kutub al-Misriyya, 2nd ed. 1384/1964, 20 parts. Matches. OpenITI status is `sec` (secondary version). | Vol-01 includes the **1964 publisher's "مقدمة الطبعة الثانية"** and the Shamela card, not marked as PARATEXT (unlike Tabari's Tarikh and Siyar). | **13 `## ....` empty headings**; about 6,791 lines with «n» footnote markers, with only about 30 footnote bodies; 7,447 page tags. |
| tafsir-jalalayn | **NO (S2).** It should read: جلال الدين محمد بن أحمد المحلي (d. 864) and جلال الدين عبد الرحمن بن أبي بكر السيوطي (d. 911). | 911 is only half the story. Add 864. EI2 "al-Maḥallī", "al-Suyūṭī" (UNVERIFIED page). The colophon inside the file is the primary evidence. | "القاهرة :: دار الحديث", no editor or year. The file is in altafsir.com-style layout, with `### الفاتحة : ( 2 ) الحمد لله رب . . . . .` verse stubs. | Note also that `SOURCES.md` lists Tanzil ar.jalalayn as a duplicate (fine). | **Heavy layout junk: 6,423 lines with `< <` / `= n سورة … <`, 6,231 lines starting `> >`, 6,231 verse-stub headings with `( n )`**; 825 page tags. Needs a dedicated cleaner. |
| tafsir-saadi (not imported) | n/a | 1376 AH / 1956 CE OK | — | README note is reasonable. The OpenITI version is `1376CabdRahmanSacdi.TaysirKarimRahman.Tafsir10098-ara1` (verified in metadata). | — |

### 2.3 Aqeedah texts

| id | Author verified? | Death AH | Edition | Attribution notes | Defects |
|---|---|---|---|---|---|
| aqida-tahawiyya | Yes. The text reads «قال العلامة حجة الإسلام أبو جعفر الوراق الطحاوي … على مذهب فقهاء الملة أبي حنيفة … وأبي يوسف … ومحمد». | 321 OK. EI2 "al-Ṭaḥāwī" (UNVERIFIED page). | Albani ed., al-Maktab al-Islami 1398/1978. The file (22 KB) holds only the numbered matn (1-105). Albani's notes are **not** included, which is good for rights. | Authenticity is not seriously disputed. The text presents itself as the creed of the Hanafi imams. Ibn Abi al-'Izz (Athari-leaning) and Maturidi/Hanafi commentators claim it differently, so describe it neutrally. | 1 stray `$` («$ بسم الله»); 42 page tags. |
| ibana-ashari | Yes for the name in text: «أبو الحسن علي بن اسماعيل ابن علي بن أبي بشر الأشعري البصري». | 324 → 324 is the most common date. Ibn 'Asakir, Tabyin Kadhib al-Muftari, also reports later dates (330 and others) (UNVERIFIED page). EI2 "al-Ashʿarī, Abu 'l-Ḥasan" (UNVERIFIED). | Fawqiyya Husayn Mahmud, Dar al-Ansar, Cairo 1397. Matches the OpenITI yml. | **MUST document (S4):** (1) chronology and status debate: is it a late work, or an early post-Mu'tazili/transitional statement? See G. Makdisi, "Ash'ari and the Ash'arites in Islamic Religious History", *Studia Islamica* 17-18 (1962-63), and M. Allard, *Le problème des attributs divins* (1965) (both UNVERIFIED page). (2) Recension debate: the Hyderabad, Cairo (Salafiyya), Fawqiyya and later Medina printings differ; see S4. (3) Ibn 'Asakir quotes the Ibana at length in the Tabyin, which is an early witness that the work is authentic. | 14 lone `#`; `### بسم الله` split into heading fragments; **paragraph-number errors** («23» and «24» repeated where 32 and 34 are expected); Qur'an refs «من الآية 7 59» are not normalized; 247 page tags. |
| maqalat-islamiyyin | Yes: al-Ash'ari. The opening matches the known preface («لا بد لمن أراد معرفة الديانات … من معرفة المذاهب والمقالات»). | 324 (same note as Ibana). | **S5:** this is the Ritter edition (Franz Steiner, Wiesbaden, 3rd ed. 1980). The editor is missing and the publisher misspelled ("شتايز"). | Heresiography, not a creed. Classing it with "المتون العقدية" is fine, but the README should say it is a doxography. | Clean on markup; 611 page tags. |
| lumat-itiqad | Yes: Ibn Qudama. Attribution is generally accepted (no serious dispute found). | 620 OK. | Badr b. 'Abd Allah al-Badr, al-Dar al-Salafiyya, Kuwait 1406. The editor is modern and living (rights: his notes are stripped, but **45 lines keep `( n )` markers**). | NOTE, about interpretation not attribution: the phrase «وما أشكل من ذلك وجب إثباته لفظا وترك التعرض لمعناه» (para 2) is read as *tafwid* by some and criticized by some Athari commentators (e.g. Ibn 'Uthaymin's commentary, UNVERIFIED page). The README should not label it with one reading. | 45 orphan footnote lines; 30 page tags. |

### 2.4 Seerah, history, scholars

| id | Author verified? | Death AH | Edition | Attribution notes | Defects |
|---|---|---|---|---|---|
| sirat-ibn-hisham | Yes: «قال أبو محمد عبد الملك بن هشام». | 213 → **DISPUTED: 213 or 218.** EI2 "Ibn Hishām" (UNVERIFIED which date it prefers); al-Suhayli, al-Rawd al-Unuf, for 213 (UNVERIFIED page). NOTE needed. | al-Saqqa, al-Abyari, Shalabi, al-Babi al-Halabi (2nd ed. 1955, 2 vols). Matches: ends «انتهى الجزء الرابع … [ج 2 ص 671]». | **Must credit Ibn Ishaq (d. 150 or 151):** the work is Ibn Ishaq's Sira in the recension of Ziyad al-Bakka'i, abridged and annotated by Ibn Hisham. The text says so: «حدثنا زياد بن عبد الله البكائي، عن محمد بن إسحاق المطلبي». | 12 lone `#`; about 204 orphan `[n]` markers; 1,385 page tags. |
| tarikh-tabari | Yes: al-Tabari. The text has «قال أبو جعفر…». | 310 OK. | "دار التراث - بيروت". This is the reprint of Muhammad Abu al-Fadl Ibrahim's edition; the repo does not name the editor. 10 vols here; the text ends with year 302 («تم الكتاب، وهو آخر تاريخ ابن جرير»). The Sila ('Arib b. Sa'd) usually printed as vol 11 is **not** included; say so. | — | **3 broken markup leftovers:** vol-05 line 1469 «ذكر الخبر عن سبب ش### \|\|\| ذكرخوصه» (a heading spliced into a word); vol-06 line 17 «حذيفة بن اليم~~ان»; vol-07 line 8171 «Page~~P007» (a broken PageV milestone). 5,823 page tags. PARATEXT is marked correctly. |
| bidaya-nihaya | Yes: Ibn Kathir. The text has «قال الشيخ الإمام … أبو الفداء عماد الدين إسماعيل بن كثير». | 774 OK. | al-Turki, Dar Hajar 1424/2003. 20 vols here. OK; ends «آخر الكتاب … [ج 20 ص 444]». | — | Clean; 13,100 page tags. |
| siyar-alam-nubala | Yes: al-Dhahabi. | 748 OK. EI2 "al-Dhahabī" (UNVERIFIED page). | Risala edition under Shu'ayb al-Arna'ut. **The edition string is truncated** in all metadata: «مجموعة من المحققين بإشراف الشي». It should end «…الشيخ شعيب الأرناؤوط :: مؤسسة الرسالة» (as in OpenITI metadata). | Vol-01 holds "[السيرة النبوية]" (lines 17-10507) and "[سير الخلفاء الراشدين]" (10509-14083) **before** «الجزء الأول … 1 - أبو عبيدة». These sections carry `[ج 1 ص …]` tags that duplicate the real vol 1 pagination, so citations are ambiguous. In the Risala edition these were issued as separate introductory volumes. Whether the editors supplied them from al-Dhahabi's *Tarikh al-Islam* is a common claim, but **UNVERIFIED here**; check the editors' introduction. | **About 25,926 lines with orphan `(n)` footnote markers**, plus 4 footnote bodies; 12,781 page tags. PARATEXT is marked. |

---

## 3. Conversion-defect grep counts (per work, all volumes)

Counts are **matching lines** (`grep -c`), except where "occurrences" is stated. The patterns the task asked about (`### |`, `PageV`, `ms0`, `@QB@`, `~~`, `%~%`, "Milestone") are almost all absent. The remaining defects are other OpenITI or altafsir residues.

| work | `### \|` | PageV | ms0 | @QB@ | `~~` | `%~%` | lone `#` | `#2`-style level | ` \| ` inline | `< <` / `> >` | stray `$` | `## ....` | orphan footnote-marker lines |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| risala | 0 | 0 | 0 | 0 | 0 | 0 | 43 | 0 | 3 lines (42 occurrences) | 0 | 0 | 0 | 0 |
| mukhtasar-khalil | 0 | 0 | 0 | 0 | 0 | 0 | 100 | 0 | 0 | 0 | 1 | 0 | 1 |
| mudawwana | 0 | 0 | 0 | 0 | 0 | 0 | **2,617** | 0 | 2 | 0 | 0 | 0 | 1 |
| durr-thamin | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mukhtasar-quduri | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| matn-abi-shuja | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 (but a literal `...` line) | 0 |
| umdat-fiqh | 0 | 0 | 0 | 0 | 0 | 0 | 35 | **160** (+ `### 1`/`### 2` headings) | 0 | 0 | 0 | 0 | 0 |
| zad-mustaqni | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 (but headings lost) |
| tafsir/tabari | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 114 occurrences |
| tafsir/ibn-kathir | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **19,274** |
| tafsir/qurtubi | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **13** | **6,791** |
| tafsir/jalalayn | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **6,423 / 6,231** | 0 | 0 | (6,231 are verse-number stubs) |
| tahawiyya | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| ibana | 0 | 0 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 1 | 0 | 0 |
| maqalat-islamiyyin | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lumat-itiqad | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 45 |
| sirat-ibn-hisham | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | about 204 occurrences |
| tarikh-tabari | **1** (as `ش### \|\|\|`) | **1** (as `Page~~P007`) | 0 | 0 | **2** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bidaya-nihaya | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 occurrences |
| siyar-alam-nubala | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **25,926** |

Recommended converter fixes (`scripts/import_openiti.py`):
1. Drop lone `#` paragraph markers.
2. Map `### n` / `#n` heading levels.
3. Drop stray `$`.
4. Handle splices like `### |||` and `~~` inside words; `Page~~P` is a PageV milestone broken across lines.
5. Write a Jalalayn-specific cleaner for the altafsir `= n سورة <`, `n < <`, `> >` layout.
6. Strip, or mark, footnote anchors whose footnote text is missing.
7. Wrap edition prefaces in PARATEXT consistently (Qurtubi).

---

## 4. Metadata-template issues (all works)

- `author_ar` often holds only a nisba or kunya (القيرواني, الطبري, الذهبي, أبو النجا الحنبلي). Two entries go the other way and hold an over-long Shamela string that the README then renders twice: «…(المتوفى: 593هـ) (ت 593 هـ)» in `fiqh/README.md` and the Maqalat row of `aqeedah/texts/README.md`. Add `author_full_ar`, `author_lat` and `death_ah_note` (for disputed dates) fields.
- `fiqh/README.md` heading says "الفقه على المذاهب الأربعة". That is fine, but Hanafi, Shafi'i and Hanbali have only one or two short matns each (see backlog).
- Qurtubi is correctly labelled "نسخة ثانوية" (OpenITI `sec`). The README could add a sentence on why a secondary version was chosen.
- `aqeedah/introduction.md` says the texts are copied "حرفيًا" (verbatim) from sources, while every text is "imported-pending-review, not collated". That is an overclaim; see aqeedah-pages-review.md.
