# Research backlog: foundational works missing per school and section

Date: 2026-12-19. **Nothing was imported.**

OpenITI availability was checked against the OpenITI corpus metadata file `kitab-metadata-automation/output/OpenITI_Github_clone_metadata_light.csv` (downloaded 2026-12-19). The search scripts are `agentE/search.py` and `agentE/q*.txt`. Each URI listed below was found in that file. "pri" means the version OpenITI marks as primary. Token counts are OpenITI's.

## Rights notes (applies to every row)

- **R0 (baseline):** OpenITI texts are distributed CC BY-NC-SA 4.0, the same terms as the rest of the repo. The pre-modern text itself is public domain.
- **R1:** the base edition has a **modern editor whose apparatus** (introduction, footnotes, takhrij) may be copyrighted. Strip footnotes and edition prefaces, or mark them PARATEXT, as already done for Tabari's Tarikh and Siyar.
- **R2:** the author died in the 20th century, so the work may be in copyright in some jurisdictions. The US is the main risk, because of URAA restoration and because GitHub hosts in the US. Needs legal review.
- **R3:** the OpenITI version is scraped from a site with its own terms (e.g. altafsir.com, Shia libraries).
- **R4:** OCR or uncorrected text (e.g. Kraken versions); quality risk.
- **A:** attribution or authenticity issue that must be documented on import.

Priority: P1 = core gap for the Tunisian/Maliki focus or a canonical primer; P2 = important; P3 = nice to have.

---

## 1. Maliki fiqh (first)

| Pri | Work | Author (d. AH) | OpenITI URI (pri unless noted) | Tokens | Rights / notes |
|---|---|---|---|---|---|
| P1 | al-Murshid al-Mu'in (Matn Ibn 'Ashir) | 'Abd al-Wahid b. 'Ashir (1040) | **Not found as a standalone text** (searched `Cashir`, `Murshid`, `^104x`). Only embedded in Mayyara's commentary, which is already imported. | — | Extract the verse matn from `durr-thamin`. That needs human review against a printed matn (register `matn-ibn-ashir` says the same). |
| P1 | al-Kafi fi Fiqh Ahl al-Madina | Ibn 'Abd al-Barr (463) | `0463IbnCabdBarr.KafiFiFiqh.JK000881-ara1` (also Shamela0007367, ed. Wuld Madik, sec) | 197k | R0. JK base is DKI Beirut 1407 (no named editor in metadata). |
| P1 | al-Sharh al-Kabir 'ala Mukhtasar Khalil | al-Dardir (1201) | `1201AhmadDardirAbuBarakat.SharhKabir.JK000193-ara1` | 475k | R0. Printed with 'Illaysh's notes (Dar al-Fikr). Probably the same base as the Dasuqi Hashiya; check for overlap. |
| P1 | Hashiyat al-Dasuqi 'ala al-Sharh al-Kabir | al-Dasuqi (1230) | `1230IbnAhmadDasuqi.HashiyatCalaSharhKabir.JK000241-ara1` | 1.17M | R0. Contains al-Dardir's commentary and Khalil's matn interleaved, so it may make the separate al-Dardir import redundant. |
| P1 | al-Sharh al-Saghir / Bulghat al-Salik (Aqrab al-Masalik) | al-Dardir (1201), Hashiya by al-Sawi (1241) | `1241IbnMuhammadKhalwatiSawi.BulghatSalik.JK007085-ara1` | 499k | R1 (DKI 1995, "ضبطه وصححه محمد عبد السلام شاهين"). A standalone al-Sharh al-Saghir was not found. |
| P1 | al-Fawakih al-Dawani (commentary on the Risala) | al-Nafrawi (1125/1126) | `1125IbnGhanimAzhariNafrawi.FawakihDawani.JK000238-ara1` | 511k | R0. Natural companion to the already imported Risala. |
| P2 | al-Muqaddimat al-Mumahhidat | Ibn Rushd al-Jadd (520) | `0520IbnRushdJadd.Muqaddimat.Shamela0021735-ara1` | 413k | R1 (Dar al-Gharb, Hajji ed.). Companion to the Mudawwana. |
| P2 | al-Bayan wa-l-Tahsil | Ibn Rushd al-Jadd (520) | `0520IbnRushdJadd.BayanWaTahsil.Shamela0021751-ara1` | 2.27M | R1 (Hajji et al.). Very large. |
| P2 | Tahdhib al-Mudawwana | al-Baradhi'i (d. 438 per OpenITI URI; date to verify) | `0438AbuSacidBaradhici.TahdhibMudawwana.Shamela0008487-ara1` | 295k | R1 (Muhammad al-Amin Wuld Muhammad Salim, Dubai). The standard Maliki abridgement of the Mudawwana. |
| P2 | al-Nawadir wa-l-Ziyadat | Ibn Abi Zayd (386) | `0386IbnAbiZaydQayrawani.NawadirWaZiyadat.Shamela0096257-ara1` | 1.68M | R1 (Dar al-Gharb). Kairouan author, so strong local relevance. |
| P2 | al-Talqin | al-Qadi 'Abd al-Wahhab (422) | `0422QadiCabdWahhabThaclabi.TalqinFiFiqh.JK000120-ara1` | 45k | R1 (al-Ghani, Mecca 1415). Also available: al-Ma'una `…Macuna.ShamAY0031806-ara1`, al-Ishraf `…Ishraf.Sham19Y0014245-ara1` (ed. al-Habib b. Tahir). |
| P2 | Mukhtasar al-Akhdari (al-'Ibadat) | al-Akhdari (983) | `0983IbnMuhammadSahgirAkhdari.MukhtasarFiCibadat.JK009285-ara1` | 3k | R0. Classic beginner primer in the Maghrib; small. |
| P2 | al-Qawanin al-Fiqhiyya | Ibn Juzayy al-Kalbi (741) | `0741IbnAhmadGharnatiKalbi.QawaninFiqhiyya.JK000253-ara1` | 112k | R0 (no edition info in metadata, so identify the base). |
| P2 | Mawahib al-Jalil (commentary on Khalil) | al-Hattab (954) | `0954HattabRucayniMaghribi.MawahibJalil.JK000281-ara1` | 1.46M | R0 (Dar al-Fikr 1398). |
| P2 | Sharh al-Kharashi 'ala Khalil | al-Kharashi (1101) | `1101IbnCabdAllahKharshi.SharhMukhtasarSayyidiKhalil.JK005201-ara1` | 908k | R0. |
| P2 | al-Dhakhira | al-Qarafi (684) | `0684ShihabDinQarafi.Dhakhira.Shamela0001717-ara1` | 1.22M | R1 (Dar al-Gharb, Hajji et al.). |
| P2 | Tuhfat al-Hukkam | Ibn 'Asim (829) | `0829IbnCasimGharnati.TuhfatHukkam.Shamela0006532-ara1` | 18k | R1 (Dar al-Afaq). Judicial manual widely taught in the Maghrib. |
| P3 | Bidayat al-Mujtahid (comparative) | Ibn Rushd al-Hafid (595) | `0595IbnRushdHafid.BidayatMujtahid.JK000222-ara1` | 305k | R0. Comparative across schools, Maliki author. |
| P3 | Kifayat al-Talib al-Rabbani (Abu al-Hasan al-Manufi, 939) | — | **Not found** (`Manufi`, `KifayatTalib` match only an unrelated Zaydi work). | — | — |
| P3 | al-Tafri' | Ibn al-Jallab (378) | **Not found.** | — | — |
| — | al-Muwatta' | Malik (179) | Already in `hadith/muwatta-malik` (sec version `Shamela0001699`). | — | Cross-link it from `fiqh/maliki/README.md`. |

Maliki biography and history (Tunisian focus; see also §8):
- Tartib al-Madarik, Qadi 'Iyad (544): `0544QadiCiyad.TartibMadarik.Shamela0031215-ara1` (Moroccan Fadala edition). R1.
- al-Dibaj al-Mudhahhab, Ibn Farhun (799): `0799IbnFarhun.DibajMudhahhab.JK000174-ara2` (sec; check status). R0.
- Riyad al-Nufus, Abu Bakr al-Maliki (d. 464 per URI; date to verify): `0464AbuBakrMaliki.RiyadNufus.Sham19Y0148883-ara1`. R1 (Bashir al-Bakkush, Dar al-Gharb 1994). Kairouan scholars.
- Ma'alim al-Iman, al-Dabbagh, with additions by Ibn Naji (d. 837 per URI): `0837IbnNaji.MacalimIman.Noorlib0007682-ara1`. R1 and R3 (Noorlib). Kairouan.
- Shajarat al-Nur al-Zakiyya, Muhammad Makhluf (1360/1941): `1360IbnQasimMakhluf.ShajaratNur.Shamela0007669-ara1`. **R2** (20th-century author) + R1 (notes by 'Abd al-Majid Khayali).

## 2. Hanafi fiqh

| Pri | Work | Author (d.) | OpenITI URI | Tokens | Rights / notes |
|---|---|---|---|---|---|
| P1 | al-Hidaya | al-Marghinani (593) | `0593BurhanDinFarghaniMarghinani.HidayaFiSharhBidaya.JK000242-ara1` | 346k | R0. The matn Bidayat al-Mubtadi' is also available: `…Bidaya.JK000278-ara1`. |
| P1 | Kanz al-Daqa'iq | Hafiz al-Din al-Nasafi (710) | `0710IbnAhmadHafizDinNasafi.KanzDaqaiq.Sham19Y0014262-ara1` | 37k | R1 (Sa'id Bakdash, Dar al-Basha'ir 2011, a recent critical edition; strip the apparatus). |
| P2 | al-Ikhtiyar li-Ta'lil al-Mukhtar | al-Mawsili (683) | `0683IbnMahmudMajdDinMawsili.IkhtiyarLiTaclil.JK009404-ara1`; better base: `…Shamela0001066-ara1` (Halabi 1937, sec) | 277k | Prefer the 1937 base for rights (fewer modern notes). |
| P2 | Radd al-Muhtar (Hashiyat Ibn 'Abidin) | Ibn 'Abidin (1252) | `1252IbnCabidinDimashqi.RaddMukhtar.JK000170-ara1` | 2.53M | R0. Very large. |
| P2 | Bada'i' al-Sana'i' | al-Kasani (587) | `0587IbnMascudCalaDinKasani.BadaicSanaic.JK000150-ara1` | 1.45M | R0. |
| P3 | al-Mabsut | al-Sarakhsi (483) | `0483IbnAhmadSarakhsi.Mabsut.JK000266-ara1` | 2.47M | R0. |
| P3 | al-Asl | al-Shaybani (189) | `0189MuhammadShaybani.Asl.Sham19Y0014285-ara1` | 1.42M | R1 (recent multi-volume critical edition). |
| P3 | Multaqa al-Abhur | Ibrahim al-Halabi (956) | **Not found.** | — | — |

## 3. Shafi'i fiqh

| Pri | Work | Author (d.) | OpenITI URI | Tokens | Rights / notes |
|---|---|---|---|---|---|
| P1 | Minhaj al-Talibin | al-Nawawi (676) | `0676Nawawi.MinhajTalibin.JK001168-ara1` | 77k | R0. Do not confuse with `0676Nawawi.MinhajFiSharhMuslim` (commentary on Sahih Muslim). |
| P1 | Fath al-Qarib (commentary on Abu Shuja') | Ibn Qasim al-Ghazzi (918) | `0918IbnQasimShamsDinGhazzi.FathQarib.Shamela0035120-ara1` | 41k | R1 (al-Jaffan wa-l-Jabi / Dar Ibn Hazm). Companion to the imported Abu Shuja'. |
| P2 | Kifayat al-Akhyar | al-Hisni (829) | `0829TaqiDinDimashqiHisni.KifayatAkhyar.JK000119-ara1` | 194k | R1 (Baltaji & Wahbi Sulayman). |
| P2 | 'Umdat al-Salik | Ibn al-Naqib (769) | `0769IbnLuluShihabDinIbnNaqibShafici.CumdatSalik.Shamela0037344-ara1` | 41k | R1 (Qatar, al-Shu'un al-Diniyya). |
| P2 | al-Umm | al-Shafi'i (204) | `0204Shafici.Umm.JK000147-ara1` | 1.19M | R0. |
| P2 | al-Muhadhdhab | Abu Ishaq al-Shirazi (476) | `0476AbuIshaqShirazi.MuhadhdhabFiFiqh.JK000272-ara1` | 496k | R0. |
| P3 | Mughni al-Muhtaj | al-Khatib al-Shirbini (977) | `0977KhatibShirbini.MughniMuhtaj.JK000888-ara1` | 1.18M | R0. |
| P3 | Tuhfat al-Muhtaj | Ibn Hajar al-Haytami (974) | `0974IbnHajarHaytami.TuhfatMuhtaj.Shamela0009059BK1-ara1` | 1.03M | R0. Do not confuse with Ibn al-Mulaqqin's hadith work of the same title. |
| P3 | Nihayat al-Muhtaj | al-Ramli (1004) | `1004ShamsDinRamli.NihayatMuhtaj.JK007135-ara1` | 1.01M | R0. |
| P3 | Rawdat al-Talibin; al-Majmu' | al-Nawawi (676) | `0676Nawawi.RawdatTalibin.JK000192-ara1`; `0676Nawawi.Majmuc.JK000913-ara1` | 1.08M; 1.34M | R1 (Rawda: Shawish, al-Maktab al-Islami). |

## 4. Hanbali fiqh

| Pri | Work | Author (d.) | OpenITI URI | Tokens | Rights / notes |
|---|---|---|---|---|---|
| P1 | al-Muqni' | Ibn Qudama (620) | `0620IbnQudamaMaqdisi.MuqnicFiFiqh.JK000787BK1-ara1` | 322k (BK1; the token count suggests it may include a commentary, so check) | R0 for JK; the Sham19Y0019233 version is 108k (Jeddah 2000), which suits a matn better. |
| P1 | al-Rawd al-Murbi' (commentary on Zad al-Mustaqni') | al-Buhuti (1051) | `1051IbnYunusBuhutiHanbali.RawdMurbic.JK000190-ara1` | 150k | R0. Companion to the imported Zad. |
| P2 | Mukhtasar al-Khiraqi | al-Khiraqi (334) | `0334IbnHusaynKhiraqi.MukhtasarMinMasailIbnHanbal.JK000428-ara1` | 32k | R1 (Shawish). Earliest Hanbali mukhtasar. |
| P2 | Dalil al-Talib | Mar'i al-Karmi (1033) | `1033MarciKarmi.DalilTalibCalaMadhhabIbnHanbal.JK000115-ara1` | 37k | R0. |
| P2 | Akhsar al-Mukhtasarat | Ibn Balban (1083) | `1083IbnBalbanDimashqi.AkhsarMukhtasarat.JK000202-ara1` | 17k | R1 (al-'Ajami). |
| P2 | al-Kafi | Ibn Qudama (620) | `0620IbnQudamaMaqdisi.KafiFiFiqh.JK000254-ara1` | 419k | R0. |
| P3 | al-Mughni | Ibn Qudama (620) | `0620IbnQudamaMaqdisi.Mughni.JK000154-ara1` | 1.75M | R0. |
| P3 | Muntaha al-Iradat | Ibn al-Najjar (972) | `0972IbnAhmadIbnNajjarHanbali.MuntahaIradat.Sham19Y0013664-ara1` | 138k | R1 (al-Turki). |
| P3 | Kashshaf al-Qina'; al-Insaf | al-Buhuti (1051); al-Mardawi (885) | `1051IbnYunusBuhutiHanbali.KashshafQinac.JK000148-ara1`; `0885CalaDinMardawi.Insaf.JK000788-ara1` | 1.10M; 1.10M | R0 / R1 (al-Fiqi). |

## 5. Aqeedah

Present all of these neutrally, with no school-labelled "correct" creed.

| Pri | Work | Author (d.) | School tradition | OpenITI URI | Rights / notes |
|---|---|---|---|---|---|
| P1 | al-'Aqa'id al-Nasafiyya | Najm al-Din 'Umar al-Nasafi (537) | Maturidi | **Not found** (searched `Caqaid`, `Nasafi`, `^0537`: only al-Qand, Talibat al-Talaba, al-Taysir). Agrees with register `aqaid-nasafi`. | Needs another PD source. Arabic Wikisource and archive.org scans are possible candidates (not checked). |
| P1 | Sharh al-'Aqa'id al-Nasafiyya | al-Taftazani (792/793) | Maturidi/Ash'ari | **Not found.** Only Sharh al-Maqasid: `0792IbnCumarTaftazani.SharhMaqasid.JK001157-ara1`. | — |
| P1 | Umm al-Barahin (al-'Aqida al-Sughra / al-Sanusiyya) | al-Sanusi (895) | Ash'ari (Maghrib) | Probably `0895AbuCabdAllahSanusi.MatnSanusiyya.JK001240-ara1` (1.5k tokens, which fits the length of Umm al-Barahin). Also `0895AbuCabdAllahSanusi.ThalathCaqaidAshcariyya.Kraken22021606122500-ara1` (24k; "three Ash'ari creeds"). | Confirm the content is Umm al-Barahin. The Kraken version is **R4** (OCR). Core text for the Maghrib/Tunisia. |
| P1 | al-'Aqida al-Wasitiyya | Ibn Taymiyya (728) | Athari | `0728IbnTaymiyya.CaqidaWasitiyya.JK000359-ara1` | 4.9k tokens. R1 (Ibn Mani' ed., Riyadh, a government body). |
| P1 | Kitab al-Tawhid | al-Maturidi (333) | Maturidi (primary) | `0333AbuMansurMaturidi.Tawhid.JK000339-ara1` | R1 (Fathalla Kholeif, Alexandria; editor's introduction). |
| P2 | Jawharat al-Tawhid | Ibrahim al-Laqani (1041) | Ash'ari | **Not found** (`Jawhara`, `^1041`). | — |
| P2 | al-Fiqh al-Akbar | attributed to Abu Hanifa (150) | Hanafi/Maturidi | `0150AbuHanifa.FiqhAkbar.JK001085-ara1` | **A: attribution disputed.** The text is transmitted via Hammad b. Abi Hanifa / Abu Muti' al-Balkhi, and scholarship (e.g. A.J. Wensinck, *The Muslim Creed*, 1932, UNVERIFIED pages) dates the versions later. R1 (Maktabat al-Furqan 1999). |
| P2 | al-Luma' fi al-Radd 'ala Ahl al-Zaygh | al-Ash'ari (324) | Ash'ari (primary) | `0324Ashcari.LamcFiRadd.Rafed0003452-ara1` | R1 (Hammuda Ghuraba) + R3 (Rafed). |
| P2 | Tabyin Kadhib al-Muftari | Ibn 'Asakir (571) | Ash'ari (biography/apologetic) | `0571IbnCasakir.TabyinKadhib.Shamela0006549-ara1` | R0. Also an early witness for the Ibana (sections-audit S4). |
| P2 | Sharh al-'Aqida al-Tahawiyya | Ibn Abi al-'Izz (792) | Athari-leaning Hanafi | `0792SadrDinIbnAbiCizzAdhraci.SharhCaqidaTahawiyya.JK000146-ara1` | R1. Alternative: `0733ShujacDinTurkistani.SharhCaqidaTahawiyya.Kraken…` (a Maturidi commentary, R4), which allows a balanced pairing. |
| P2 | Usul al-Sunna | Ahmad b. Hanbal (241) | Athari | `0241IbnHanbal.UsulSunna.JK000354-ara1` | 1.6k tokens. R0/R1. **A:** this is the 'Abdus b. Malik transmission; note the riwaya. |
| P2 | Sharh al-Sunna | al-Barbahari (329) | Athari | `0329Barbahari.SharhSunna.JK000752-ara1` | R1 (al-Qahtani). **A:** some modern researchers have questioned the attribution to al-Barbahari (UNVERIFIED; check before import). |
| P2 | al-Iqtisad fi al-I'tiqad; Qawa'id al-'Aqa'id | al-Ghazali (505) | Ash'ari | `0505Ghazali.Iqtisad.JK009219-ara1`; `0505Ghazali.QawacidCaqaid.JK000954-ara1` | R0. |
| P3 | Kitab al-Tawhid | Ibn Khuzayma (311) | Athari | `0311IbnKhuzaymaNaysaburi.Tawhid.JK009159-ara1` | R1 (al-Shahwan). |
| P3 | al-Insaf | al-Baqillani (403) | Ash'ari | `0403AbuBakrBaqillani.Insaf.JK009220-ara1` | R1. (al-Tamhid was not found.) |
| P3 | al-Durra al-Mudiyya; Lawa'ih al-Anwar | al-Saffarini (1188) | Athari | `1188ShamsDinSaffarini.DurraMudiyya.JK001229-ara1`; `…LawaihAnwar.Sham19Y0016618-ara1` | R1. *Lawami' al-Anwar* itself was not found, but it is useful as the classical source for the "three schools" framing (aqeedah review A-2). |
| P3 | al-Irshad | Imam al-Haramayn al-Juwayni (478) | Ash'ari | **Not found** (only al-Burhan, Ghiyath al-Umam, etc.). | — |
| P3 | Bad' al-Amali | al-Ushi (575) | Maturidi | **Not found.** | — |

## 6. Tafsir

| Pri | Work | Author (d.) | OpenITI URI | Rights / notes |
|---|---|---|---|---|
| P1 | Taysir al-Karim al-Rahman | al-Sa'di (1376 AH / 1956 CE) | `1376CabdRahmanSacdi.TaysirKarimRahman.Tafsir10098-ara1` (517k) | **R2** (author d. 1956; possible US URAA restoration) + **R3** (altafsir.com scrape, introductions missing). Keep excluded pending legal review, as the repo already does. |
| P1 | al-Tahrir wa-l-Tanwir | Muhammad al-Tahir Ibn 'Ashur (1393 AH / 1973 CE), **Tunisian** | `1393MuhammadTahirIbnCashurTunisi.TahrirWaTanwir.JK009362-ara1` (2.88M; Dar Sahnun, Tunis 1997) | **R2, high risk.** Author d. 1973. Publisher editions run 1984-1997. US protection is likely. Do not import without explicit permission. Highly relevant to the Tunisian focus. |
| P1 | al-Muharrar al-Wajiz | Ibn 'Atiyya (541 per URI; often 542) | `0541IbnCatiyyaAndalusi.MuharrarWajiz.Shamela0023632-ara1` (1.14M) | R1 (DKI, 'Abd al-Shafi Muhammad). Andalusian Maliki. |
| P1 | Ahkam al-Qur'an | Ibn al-'Arabi al-Ishbili (543) | `0543IbnCarabiIshbili.AhkamQuran.JK000917-ara1` (488k) | R1 ('Ata). Maliki legal tafsir. |
| P2 | Ma'alim al-Tanzil (Tafsir al-Baghawi) | al-Baghawi (510/516) | `0510IbnMascudBaghawi.Tafsir.Shamela0000041-ara1` (852k) | R1 (al-Nimr et al., Dar Tayba). |
| P2 | al-Tashil li-'Ulum al-Tanzil | Ibn Juzayy (741) | `0741IbnAhmadGharnatiKalbi.TashilLiCulumTanzil.JK001480-ara1` (341k) | R0. Andalusian Maliki, concise. |
| P2 | al-Jawahir al-Hisan | al-Tha'alibi (873 per URI; often 875) | `0873AbuZaydThacalibi.JawahirHisan.Sham19Y0023618-ara1` (571k) | R1 (Mu'awwad & 'Abd al-Mawjud). Algerian Maliki. |
| P2 | Madarik al-Tanzil | Hafiz al-Din al-Nasafi (710) | `0710IbnAhmadHafizDinNasafi.Tafsir.JK000876-ara1` (513k) | R0. Hanafi/Maturidi. |
| P2 | Anwar al-Tanzil | al-Baydawi (685) | `0685NasirDinBaydawi.AnwarTanzil.Tafsir01006-ara1` (pri; 477k) | **R3** (altafsir source). The JK and Shamela versions are sec. |
| P3 | al-Kashshaf | al-Zamakhshari (538) | `0538JarAllahZamakhshari.Kashshaf.JK001496-ara1` | R1. **A:** Mu'tazili author; label it so. |
| P3 | Mafatih al-Ghayb | Fakhr al-Din al-Razi (606) | `0606FakhrDinRazi.MafatihGhayb.JK006478-ara1` (2.98M) | R0. **A:** whether al-Razi completed it himself is debated; the continuators named in the literature include al-Khuwayy and al-Qamuli (UNVERIFIED; check before documenting). |
| P3 | Ahkam al-Qur'an | al-Jassas (370) | `0370IbnCaliJassas.AhkamQuran.JK000871-ara1` | R1 (Qamhawi). Hanafi legal tafsir. |
| P3 | Ta'wilat Ahl al-Sunna (Tafsir al-Maturidi) | al-Maturidi (333) | `0333AbuMansurMaturidi.Tafsir.Tafsir02094-ara1` (pri, 1.39M) | R3. |

## 7. Seerah and shama'il

| Pri | Work | Author (d.) | OpenITI URI | Rights / notes |
|---|---|---|---|---|
| P1 | al-Shifa bi-Ta'rif Huquq al-Mustafa | Qadi 'Iyad (544) | `0544QadiCiyad.Shifa.Shamela0023645-ara1` (122k; Dar al-Fayha', Amman) | R1. Maghribi Maliki author, central to the local tradition. |
| P1 | Zad al-Ma'ad | Ibn Qayyim al-Jawziyya (751) | `0751IbnQayyimJawziyya.ZadMacad.JK000105-ara1` (552k) | R1 (Shu'ayb and 'Abd al-Qadir al-Arna'ut, Risala 1986; heavy takhrij apparatus, which must be stripped). |
| P2 | al-Rawd al-Unuf (commentary on Ibn Hisham) | al-Suhayli (581) | `0581AbuQasimSuhayli.RawdUnuf.Masaha002028Vols-ara1` (pri, 533k) | R3 (Masaha library). Companion to the imported Sira. |
| P2 | 'Uyun al-Athar | Ibn Sayyid al-Nas (734) | `0734IbnSayyidNas.CuyunAthar.Shamela0023653-ara1` | R0/R1 (Dar al-Qalam). |
| P2 | al-Shama'il al-Muhammadiyya | al-Tirmidhi (279) | `0279Tirmidhi.ShamailMuhammadiyya.JK000139-ara1` | R1 (al-Julaymi). Avoid `MukhtasarShamail…` (Albani's abridgement: modern authorship, R1/R2). |
| P2 | Dala'il al-Nubuwwa | al-Bayhaqi (458) | `0458Bayhaqi.DalailNubuwwa.JK006838-ara1` | R1 (Qal'aji ed. likely). |
| P2 | al-Maghazi | al-Waqidi (207) | `0207Waqidi.Maghazi.Shamela0023680-ara1` (Marsden Jones ed.) | R1 (Marsden Jones, Oxford 1966, reprinted by Dar al-A'lami): **an editor's copyright issue.** |
| P3 | al-Mawahib al-Laduniyya | al-Qastallani (923) | `0923AhmadQastallani.MawahibLaduniyya.Shamela0023685-ara1` | R0. |
| P3 | Jawami' al-Sira | Ibn Hazm (456) | `0456IbnHazm.JawamicSira.Shamela0009728-ara1` | R1 (Ihsan 'Abbas ed. exists as sec). |
| P3 | al-Durar fi Ikhtisar al-Maghazi wa-l-Siyar | Ibn 'Abd al-Barr (463) | `0463IbnCabdBarr.Durar.Shamela0010695-ara1` | R0/R1. |
| P3 | al-Tabaqat al-Kubra | Ibn Sa'd (230) | `0230IbnSacd.TabaqatKubra.ShamAY0035884-ara1` (pri; 'Ali Muhammad 'Umar, Khanji 2001) | R1. The Ihsan 'Abbas / Dar Sadir version is sec. |

## 8. History and biography (Tunisia and Maghrib first)

| Pri | Work | Author (d.) | OpenITI URI | Rights / notes |
|---|---|---|---|---|
| P1 | Kitab al-'Ibar (with the Muqaddima) | Ibn Khaldun (808), **Tunis-born** | `0808IbnKhaldun.Tarikh.Shamela0012320-ara1` (1.38M; Khalil Shahada, Dar al-Fikr) | R1. Check that the Muqaddima is included (vol 1 of the Shahada edition). |
| P1 | Riyad al-Nufus | Abu Bakr al-Maliki (d. ~460s) | `0464AbuBakrMaliki.RiyadNufus.Sham19Y0148883-ara1` | R1 (al-Bakkush). Kairouan. |
| P1 | Ma'alim al-Iman fi Ma'rifat Ahl al-Qayrawan | al-Dabbagh (696) / Ibn Naji (837) | `0837IbnNaji.MacalimIman.Noorlib0007682-ara1` | R1 + R3. **A:** composite work (al-Dabbagh with Ibn Naji's additions); document both authors. |
| P1 | Tartib al-Madarik | Qadi 'Iyad (544) | `0544QadiCiyad.TartibMadarik.Shamela0031215-ara1` | R1. |
| P2 | al-Bayan al-Mughrib | Ibn 'Idhari (fl. 712; URI uses 0725) | `0725IbnCidhariMarrakushi.BayanMughrib.Shamela0011782-ara1` | **R1, high risk:** Colin & Lévi-Provençal edition, a 20th-century European critical edition with a significant editorial contribution. The editors' death dates are UNVERIFIED here (Lévi-Provençal is usually given as d. 1956). Check its status. |
| P2 | al-Kamil fi al-Tarikh | Ibn al-Athir (630) | `0630IbnAthirCizzDin.Kamil.JK000911-ara1` | R1 (al-Qadi, DKI). |
| P2 | Tarikh al-Islam | al-Dhahabi (748) | Several, all sec (e.g. `0748Dhahabi.TarikhIslam.Sham30K0004263-ara1`, Bashshar 'Awwad, Dar al-Gharb 2003) | R1. Also useful for checking the Siyar Sira/Khulafa question (sections-audit). |
| P2 | al-Dibaj al-Mudhahhab | Ibn Farhun (799) | `0799IbnFarhun.DibajMudhahhab.JK000174-ara2` (sec; check whether a pri version exists) | R0. |
| P2 | Wafayat al-A'yan | Ibn Khallikan (681) | `0681IbnKhallikan.WafayatAcyan.Shamela0001000-ara1` | R1 (Ihsan 'Abbas, d. 2003: an **editor's copyright issue**). |
| P3 | Tabaqat al-Shafi'iyya al-Kubra | al-Subki (771) | `0771TajDinSubki.TabaqatShaficiyyaKubra.Shamela0006739-ara1` | R1 (al-Tanahi & al-Hulw). |
| P3 | al-Jawahir al-Mudiyya | Ibn Abi al-Wafa' al-Qurashi (775) | `0775IbnAbiWafa.JawahirMudiya.JK000806BK1-ara1` (BK1 only) | R0 (Karachi reprint). Possibly incomplete (BK1). |
| P3 | Tabaqat al-Hanabila; al-Dhayl | Ibn Abi Ya'la (526); Ibn Rajab (795) | `0526IbnAbiYacla.TabaqatHanabila.JK000213-ara1`; `0795IbnRajabHanbali.DhaylTabaqatHanabila.Shamela0031366-ara1` | R1 (al-Fiqi; al-'Uthaymin). |
| P3 | Shajarat al-Nur al-Zakiyya | Makhluf (1360/1941) | `1360IbnQasimMakhluf.ShajaratNur.Shamela0007669-ara1` | **R2.** |
| P3 | Sila of al-Tabari's Tarikh | 'Arib b. Sa'd | Not searched. | Needed only if completeness of the Dar al-Turath set matters. |

---

## 9. Not found in OpenITI (needs another source or permission)

Matn Ibn 'Ashir (standalone); al-'Aqa'id al-Nasafiyya; Sharh al-'Aqa'id (al-Taftazani); Jawharat al-Tawhid (al-Laqani); al-Irshad (al-Juwayni); Bad' al-Amali; al-Tamhid (al-Baqillani); Multaqa al-Abhur; Kifayat al-Talib al-Rabbani (al-Manufi); al-Tafri' (Ibn al-Jallab); al-Thamar al-Dani (al-Abi); a standalone al-Sharh al-Saghir (al-Dardir; only inside Bulghat al-Salik).

## 10. Suggested next steps

1. Fix the metadata errors in sections-audit §1 (S1-S5) before adding anything new.
2. Pilot P1 small matns first: al-Akhdari, Minhaj al-Talibin, Kanz al-Daqa'iq, al-Wasitiyya, the Sanusiyya (after confirming its content), and Mukhtasar al-Khiraqi. They are small and easy to review by hand.
3. Pair matns with their companions to give balanced coverage: Zad ↔ al-Rawd al-Murbi'; Abu Shuja' ↔ Fath al-Qarib; Risala ↔ al-Fawakih al-Dawani; Ibn Hisham ↔ al-Rawd al-Unuf.
4. Keep Ibn 'Ashur and al-Sa'di out until a legal review is done (R2).
