# سجل البحث — Research backlog

Open research questions and candidate works. Nothing here is imported or approved. Full tables with
OpenITI identifiers and rights notes: [audits/2026-12-19/research-backlog-agent.md](audits/2026-12-19/research-backlog-agent.md)
(identifiers checked against OpenITI; scholarly citations there are unverified). Every candidate must pass
[QUALITY_POLICY.md](QUALITY_POLICY.md) §2 before import.

## A. Blocked on permission or legal review

| Item | Blocker | Next step |
|---|---|---|
| Quran, Qalun 'an Nafi' (priority) | KFGQPC text: «جميع الحقوق محفوظة», no licence on the text files | Owner sends the draft request: [kfgqpc-permission-request.md](audits/2026-12-19/kfgqpc-permission-request.md) |
| Quran, Warsh 'an Nafi' | Same | Same request |
| Lift audit quarantine: 'Umdat al-Fiqh, Tafsir al-Qurtubi, Tafsir al-Tabari, Tafsir Ibn Kathir | Modern editorial material / pre-clean provenance | See CONTENT_STATUS.md, required action per work |
| Tafsir al-Sa'di (d. 1956) | Possibly in US copyright (URAA); altafsir.com terms | Legal review |
| al-Tahrir wa-l-Tanwir, Ibn 'Ashur (d. 1973; Tunisian) | In copyright | Permission from the rights holders |
| Hadith gradings | No dataset with a usable licence (see [grading-datasets.md](audits/2026-12-19/grading-datasets.md)); HadeethEnc permits use with credit under custom terms, covering about 3,500 selected hadith | Ask HadeethEnc for written confirmation before bundling; keep grades separate from text |
| Legal review of the 23 works quarantined by owner decision (2026-12-19) | `legal_review: not-done` | Owner commissions the review; republish per work |

## B. Riwayat — sources checked (2026-12-19)

KFGQPC v3.0 (6,214 ayat each, Madani count; all rights reserved) · Tanzil (Hafs only) · QuranEnc (no Qalun/Warsh) ·
QUL (Warsh from the KFGQPC script, licence "not yet confirmed") · fawazahmed0/quran-api (modified, renumbered to 6,236) ·
Quranpedia (KFGQPC-derived, plus a Libyan Awqaf Qalun) · risan/quran-json (copies Quranpedia). Not yet researched:
Moroccan al-Mushaf al-Muhammadi. Details: [riwayat-research.md](audits/2026-12-19/riwayat-research.md).

## C. Candidate works for V2 (priority 1 per section)

| Section | Work | OpenITI identifier |
|---|---|---|
| Maliki | al-Murshid al-Mu'in (Matn Ibn 'Ashir) | not standalone in OpenITI; extract from Mayyara with review |
| Maliki | al-Kafi, Ibn 'Abd al-Barr | `0463IbnCabdBarr.KafiFiFiqh.JK000881-ara1` |
| Maliki | al-Sharh al-Kabir, al-Dardir / Hashiyat al-Dasuqi | `1201AhmadDardirAbuBarakat.SharhKabir.JK000193-ara1` / `1230IbnAhmadDasuqi.HashiyatCalaSharhKabir.JK000241-ara1` |
| Maliki | al-Fawakih al-Dawani (on the Risala) | `1125IbnGhanimAzhariNafrawi.FawakihDawani.JK000238-ara1` |
| Hanafi | al-Hidaya | `0593BurhanDinFarghaniMarghinani.HidayaFiSharhBidaya.JK000242-ara1` |
| Shafi'i | Minhaj al-Talibin | `0676Nawawi.MinhajTalibin.JK001168-ara1` |
| Hanbali | al-Muqni'; al-Rawd al-Murbi' | `0620IbnQudamaMaqdisi.MuqnicFiFiqh.JK000787BK1-ara1`; `1051IbnYunusBuhutiHanbali.RawdMurbic.JK000190-ara1` |
| Aqeedah | Umm al-Barahin (al-Sanusi); al-Wasitiyya | `0895AbuCabdAllahSanusi.MatnSanusiyya.JK001240` (content to confirm); `0728IbnTaymiyya.CaqidaWasitiyya.JK000359` |
| Seerah | al-Shifa; Zad al-Ma'ad | `0544QadiCiyad.Shifa.Shamela0023645`; `0751…ZadMacad.JK000105` |

Not found in OpenITI: al-'Aqa'id al-Nasafiyya (and al-Taftazani's commentary), Jawharat al-Tawhid,
al-Juwayni's al-Irshad, Multaqa al-Abhur. al-Fiqh al-Akbar: attribution to Abu Hanifa is disputed and must be
documented on import.

## D. Quality work to do before any classical text is republished

- Footnote-number markers remain where OpenITI removed the footnote text (largest: Siyar).
  Decide whether to keep them (faithful to source) or strip them as a documented transformation.
- Tafsir al-Jalalayn: about 6,400 lines of web-layout residue (`> >`, verse stubs) from the source.
- Zad al-Mustaqni': most chapter headings missing upstream. Tarikh al-Tabari: three markup leftovers.
- Hadith: Muslim's Kitab al-Iman untagged (1–99), Tirmidhi and Nasa'i numbering gaps/duplicates,
  meaningless `[1]` tokens in Bukhari, malformed upstream headings. See [hadith-audit.md](audits/2026-12-19/hadith-audit.md).
- Siyar vol-01: origin of the opening sira/caliphate sections unconfirmed.

## E. Attribution questions to document or resolve

Abu Shuja' death date (593 vs. after 500) · Khalil (767/776) · Ibn Hisham (213/218) · Ibn Majah (273/275 in the source header) ·
al-Ibana recensions and dating · Maqalat edition (Ritter vs. OpenITI's metadata) · Mudawwana redaction debate.
