# Hadith collections audit — othoth77/islam (`hadith/`)

Date: 2026-12-19. Read-only audit; the repository was not modified.
Scope: `hadith/{bukhari,muslim,abu-dawud,tirmidhi,nasai,ibn-majah,muwatta-malik}/` against
`sources/openiti-works.json` and the seven upstream OpenITI files (downloaded to
`agentD/upstream/`, all seven sha256 values match `upstream_sha256` in `openiti-works.json`).

Supporting material in this folder:
- `scripts/numbering.py` → `numbering.json` (number extraction, gaps, duplicates, back-steps)
- `scripts/defects.py` → `defects.json` (markup and heading defect scan, with examples)
- `upstream/*.txt` (OpenITI source files) — the `.yml` version files were read online.

Method note: "upstream-origin" means the same defect is present in the pinned OpenITI file and
`scripts/import_openiti.py` copied it faithfully; "converter" means the import script introduced it.

---

## 1. Summary table

| Collection | Author / d. AH (repo vs upstream) | Edition per upstream (verified) | Kitab/bab as headings? | Numbering scheme detected | Numbers found vs known total | Grades in text | Main defects |
|---|---|---|---|---|---|---|---|
| Bukhari | البخاري, 256 = 256 | al-Bugha, Dar Ibn Kathir/al-Yamama, 3rd ed. 1407/1987 (README correct) | Yes: kitab `##` (100), bab `###` (3,596), tafsir sub-bab `####` (363) | al-Bugha, leading `N ` | 1–7124 contiguous, 0 gaps; total **7,124 = al-Bugha total** (verified, see §3) | Only the author's own remarks (e.g. `قال أبو عبد الله … وهم`); no editorial grades | 706 headings split mid-title, 6 bab headings as plain text, 26 headings >300 chars, **4,899 spurious `[1]` tokens** |
| Muslim | مسلم, 261 = 261 | **Fu'ad 'Abd al-Baqi** (Dar Ihya' al-Turath reprint) — README names only an OCLC URL | Yes: kitab `##` (56 incl. muqaddima + 1 unnumbered sub-kitab), bab `###` (1,389) | 'Abd al-Baqi: general `(N)` + per-kitab `#### N -` | `(N)`: 2,922 of 1–3033; **1–99 missing** + 12 gaps; known total 3,033 | None editorial; a few remarks by Muslim himself | Kitab al-Iman: 163 isnad lines rendered as `####` headings; 130 non-monotonic `(N)`; 143 `[ص: N]`; title truncated |
| Abu Dawud | أبو داود السجستاني, 275 = 275 | Muhyi al-Din 'Abd al-Hamid, Dar al-Fikr (correct) | Partly: kitab and bab both `###` with a meaningless `1 ` prefix; kitab 1 is plain text | Muhyi al-Din, leading `N ` (+ trailing `[N]` on 3,894 hadith, all consistent) | 1–5274 contiguous, 0 gaps/dups; **= 5,274** | Abu Dawud's own remarks (1,035 `قال أبو داود`; ≈153 with judgement terms) | Flattened hierarchy; inline `[390]` inside kitab headings; 32 bare `#` lines |
| Tirmidhi | الترمذي, 279 = 279 | Ahmad Shakir et al., Dar Ihya' al-Turath (correct) | Yes: kitab `##` (50), bab `###` (2,220) | Shakir, hadith number as its own `#### N` heading | 3,954 unique of 1–3956; gaps 458, 2498; 20 duplicated values; **max 3956 = Shakir total** | **Tirmidhi's own grades, abundant (original text)**; none editorial | Hadith numbers as headings; 55 split headings; 18 bare `#`; title truncated |
| Nasa'i | النسائي, 303 = 303 | Abu Ghudda, Maktab al-Matbu'at al-Islamiyya, Aleppo 1406/1986 (correct) | Yes: kitab `##` (52), bab `###` (2,511) | Abu Ghudda, leading `N ` | 5,757 unique of 1–5758; gap 318; 11 dup values; known total 5,758 | Nasa'i's own remarks (184 `قال أبو عبد الرحمن`; ≈86 with judgement terms) | Small; title truncated to "سنن" |
| Ibn Majah | القزويني, **273 vs upstream header 275** | Fu'ad 'Abd al-Baqi, Dar al-Fikr (correct) | Partly: kitab and bab both `###` with `1 ` prefix | 'Abd al-Baqi, leading `N ` (+ trailing `[N]` on 2,937) | 1–4341 contiguous, 0 gaps/dups; **= 4,341** | Essentially none (40 `قال أبو الحسن` = al-Qattan's riwaya additions) | **Trailing `[N]` disagrees with the leading number on 1,971 lines** (+1/+2 from #1376); 38 bare `#` |
| Muwatta (Yahya) | مالك بن أنس, 179 = 179 | **Fu'ad 'Abd al-Baqi** (Dar Ihya' al-Turath 1406/1985) — README names publisher only | Yes: kitab `##` (61), bab `###` (702) | 'Abd al-Baqi, per-kitab `N -` on its own line (no global number) | 1,832 numbered units in 61 kitabs; dup numbers in 3 kitabs; total for this numbering **not verified** | None editorial | 466 `[ص: N]`; one `</span>` |

No collection contains leftover `PageV…`, `ms…` milestones, `@QB@/@QE@`, `%~%`, `~~`, `### |`, `#META#` or `AUTO` in the body (scan in `defects.json`).

---

## 2. Metadata check (Part 1a)

Upstream `#META#` header and the OpenITI `.yml` version file were compared with `openiti-works.json`
and the README / front matter.

| Work | Field | Repo | Upstream | Verdict |
|---|---|---|---|---|
| Muslim | edition | `http://www.worldcat.org/oclc/1158880746` only | header: `دار احياء التراث العربي، بيروت n.d.`, 5 vols, Shamela_0001727; yml LINKS: noor-book "صحيح الامام مسلم ت محمد فؤاد عبدالباقي ط1 دار احياء التراث العربي" | **Incomplete**: editor not named. Shamela book card 1727 (fetched 2026-12-19): "المحقق: محمد فؤاد عبد الباقي … مطبعة عيسى البابي الحلبي … ثم صورته دار إحياء التراث العربي … ١٣٧٤ه - ١٩٥٥م، عدد الأجزاء: ٥ (الأخير فهارس)". README should say Fu'ad 'Abd al-Baqi edition. Repo has 4 volume files = 4 text volumes (vol. 5 is indexes) — consistent. |
| Muslim | title_ar | `صحيح` | `صحيح مسلم` | **Truncated** |
| Tirmidhi | title_ar | `سنن` | `الجامع الصحيح سنن الترمذي` (alt `سنن الترمذي`) | **Truncated** |
| Nasa'i | title_ar | `سنن` | `المجتبى من السنن` (alt `سنن النسائي (المجتبى)`) | **Truncated** |
| Tirmidhi | edition | `أحمد محمد شاكر وآخرون … دار إحياء التراث العربي` | same | Correct. ("وآخرون": vols 3–5 were edited by others — commonly given as Fu'ad 'Abd al-Baqi and Ibrahim 'Atwa 'Awad; not verified here.) yml: page numbers of vol. 3 do not follow the 2nd-ed. PDF; vols 4–5 paginated per hadith only. |
| Muwatta | edition | OCLC + `1406 هـ - 1985 م :: دار إحياء التراث العربي` | `EdEDITOR NODATA`; Shamela_0001699 | **Incomplete**: Shamela book card 1699: "صححه ورقمه وخرج أحاديثه وعلق عليه: محمد فؤاد عبد الباقي … دار إحياء التراث العربي … ١٤٠٦ه - ١٩٨٥م [ترقيم الكتاب موافق للمطبوع]". Riwaya of Yahya confirmed (Shamela title "موطأ مالك - رواية يحيى - ت عبد الباقي"). openiti_status is `sec` (secondary version) and the README correctly says "نسخة ثانوية"; it is the only one of the seven not marked PRIMARY_VERSION upstream. |
| Ibn Majah | author_death_ah | 273 | header `AuthorDIED 275`, URI `0273IbnMaja` | Repo follows the URI (273, the commonly given date). Upstream header internally inconsistent — worth a note. |
| Bukhari | edition | al-Bugha, Dar Ibn Kathir/al-Yamama 1407/1987 | same; 3rd ed. (`EdNUMBER الثالثة`) | Correct; edition number could be added. yml: collated with a later reprint, "page numbers and title numbers differ". |
| Abu Dawud | edition | Muhyi al-Din 'Abd al-Hamid, Dar al-Fikr | same | Correct |
| Nasa'i | edition | Abu Ghudda, Aleppo 1406/1986 | same; 2nd ed.; yml: "published with a sharh by al-Suyuti and marginal notes by al-Sindi … not included in the digitized version" | Correct |
| All | author names | short forms (e.g. `البخاري`, `مسلم`) | full names in header | Acceptable; full names could be used. |

All seven upstream yml files state "All paratextual elements (introductions, footnotes, indices, ...) removed by HRH and MGR (OpenITI Clean operation, 2023)" — this is why no editor footnotes/gradings remain (§5).

---

## 3. Numbering (Part 1c)

Detection rules (see `scripts/numbering.py`): leading `^N ` on non-heading lines (Bukhari, Abu Dawud,
Nasa'i, Ibn Majah; lines `N كتاب` excluded), `#### N` (Tirmidhi), `^(N)` and `#### N -` (Muslim),
`^N -$` per kitab (Muwatta).

Known totals used for comparison:
- Bukhari, al-Bugha numbering: **7,124**. Verified: Shamela copy of the al-Bugha edition ends with
  "7124 (6/2749) - [ش ختم البخاري كتابه بحديث الحمد والتسبيح…]" (arabic-books.amuslim.org mirror of
  Shamela, book 1681, page 009.htm) — the repo's last hadith is 7124 at `[ج 6 ص 2749]`
  (`bukhari/vol-06.md`, last line). (Fath al-Bari / 'Abd al-Baqi numbering is 7,563 — different scheme.)
- Abu Dawud (Muhyi al-Din) 5,274; Muslim ('Abd al-Baqi general numbers) 3,033; Ibn Majah ('Abd al-Baqi)
  4,341; Tirmidhi (Shakir) 3,956; Nasa'i (Abu Ghudda) 5,758 — source: list on
  ahl-alquran.com/arabic/printpage.php?doc_type=1&doc_id=2459 (a polemical site; figures match the
  maxima found in the files and common references, but this is a secondary source — treat as
  "commonly cited", not verified against print).
- Muwatta ('Abd al-Baqi per-kitab numbering): total **unknown / not verified**.

| Collection | Occurrences | Unique | Range | Gaps | Duplicated values | Notes |
|---|---|---|---|---|---|---|
| Bukhari | 7,135 | 7,124 | 1–7124 | 0 | 11: 2, 8, 23, 39, 192, 372 (= bab numbers of 6 bab headings that lost their heading marker, e.g. `bukhari/vol-01.md:2751` "39 باب حد إتمام الركوع"; upstream `# 39 باب`), 619, 3905, 4537, 4626, 6705 (al-Bugha's own "N م" repeat convention, e.g. `vol-01.md:2267` "619 م") | Matches al-Bugha total exactly |
| Muslim `(N)` | 6,634 | 2,922 | 100–3033 | 111: 1–99 and 609, 896, 937, 1065, 1173, 1367, 1683, 1697, 1824, 1882, 2291, 2293 | 1,682 values repeat (expected: one `(N)` per riwaya) | 130 back-steps, some look like upstream typos (`muslim/vol-01.md:3067` "(247)" after (274)) |
| Muslim `#### N -` (per kitab) | 6,264 in 55 kitabs | — | — | 47 kitabs have a gap, a duplicate or do not start at 1 (Kitab al-Iman starts at 32 — numbers 1–31 not tagged) | — | details in `numbering.json` |
| Abu Dawud | 5,274 | 5,274 | 1–5274 | 0 | 0 | trailing `[N]` on 3,894 hadith, all equal to the leading number |
| Tirmidhi `#### N` | 3,976 | 3,954 | 1–3956 | 458, 2498 (also absent upstream) | 20 (815, 945, 1114, 1185, 1195, 1322, 1770, 1904, 2261, 2533, 2534, 2543, 2568, 2573, 2824, 2953×3, 2961, 3435, 3615, 3799×3) | |
| Nasa'i | 5,769 | 5,757 | 1–5758 | 318 (absent upstream) | 11 (207, 384, 466, 512, 570, 571×3, 665, 682, 1270, 2821, 5564) | |
| Ibn Majah | 4,341 | 4,341 | 1–4341 | 0 | 0 | trailing `[N]` (2,937 lines) differs from the leading number on **1,971** lines (+1 from 1376, then +2; last `[4342]` on hadith 4340). Upstream has the same `\ N \` markers (e.g. hadith 1375 ends with `\ 1376 \`). The leading number is the one that matches 'Abd al-Baqi's 4,341. |
| Muwatta (per kitab) | 1,832 in 61 kitabs | — | — | — | duplicates in kitab 20 (13×3, 48×2), 21 (49×2), 31 (14×2, 37×2) | no global number in this edition file |

---

## 4. Headings (Part 1b) — 3 samples each

| Collection | Samples (file:line) | Verdict |
|---|---|---|
| Bukhari | `vol-02.md:451` `## ( 32 كتاب الحج )`; `vol-02.md:1145` `### ( 124 باب الذبح قبل الحلق )`; `vol-02.md:95` `### ( 11 باب صدقة العلانية` + continuation paragraph at :97 ending `)` | Kitab/bab preserved. 706 headings have an unclosed `(` because the bab title continues in the next paragraph (upstream; the yml says title extents are inconsistent). 6 bab titles are plain paragraphs (`vol-01.md:2751`, `vol-03.md:1889`, `vol-04.md:2197`, `vol-04.md:3105`, …; upstream `# N باب`). 26 headings > 300 chars (title + Quran/commentary). One `####` that is commentary (`vol-04.md:3485`). |
| Muslim | `vol-02.md:419` `## 8 - كتاب صلاة العيدين`; `vol-02.md:201` `### 10 - باب ذكر الخطبتين…`; `vol-02.md:4861` `### 33 - باب التقصير في العمرة` | Preserved. Per-kitab hadith numbers are `####` headings (`#### 9 -`), and in Kitab al-Iman 163 isnad openings are `####` headings (e.g. `vol-01.md:63`) — upstream tagged them `### $`, the converter maps `### $` → `####`. |
| Abu Dawud | `vol-02.md:705` `### 1 ( 351 باب فاتحة الكتاب )`; `vol-02.md:1833` `### 1 ( 54 باب طواف القارن )`; `vol-01.md:1087` `### 1 ( 2 كتاب الصلاة [390] )` | Bab preserved; **kitab and bab at the same level**, every heading prefixed `1 ` (JK artifact `# | 1 (`), hadith-number markers inside kitab headings, kitab 1 (`vol-01.md:17` "1 كتاب الطهارة") is plain text. |
| Tirmidhi | `vol-02.md:63` `### ( 183 باب ما جاء أنه لا صلاة إلا بفاتحة الكتاب )`; `vol-02.md:1557` `### ( 376 باب … )`; kitab `## ( 49 كتاب الدعوات … )` | Preserved. Hadith numbers are `#### N` headings (upstream `### |||`). 55 split titles. |
| Nasa'i | `vol-02.md:225` `## ( 8 كتاب المساجد )`; `vol-02.md:63` `### ( 11 الأذان في غير وقت الصلاة )`; `vol-02.md:993` `### ( 24 إيجاب قراءة فاتحة الكتاب في الصلاة )` | Preserved; one unnumbered kitab `vol-07.md:287` `## ( كتاب المزارعة )`; 3 split titles. |
| Ibn Majah | `vol-02.md:495` `### 1 ( 13 كتاب الأحكام )`; `vol-02.md:91` `### 1 ( 11 باب ما لا يحل بيعه )`; `vol-02.md:1329` `### 1 ( 21 باب من قتل دون ماله فهو شهيد )` | Same flattening and `1 ` prefix as Abu Dawud; 37 kitab headings all present. |
| Muwatta | `vol-02.md:393` `## 22 - كتاب النذور والأيمان`; `vol-02.md:177` `### باب ما جاء في إعطاء النفل من الخمس`; `vol-02.md:3411` `### باب القضاء في رهن الثمر والحيوان` | Preserved (61 kitabs). Babs unnumbered (as in the edition). |

---

## 5. Authenticity grades (Part 1d)

### 5.1 Editorial (modern) gradings — none found

Searched all 37 volume files: `الألباني` 0, `الأرناؤوط` 0, `تحقيق الألباني` 0, `قال الشيخ` (0 grading uses; the 9 hits are
`قال الشيخ الإمام … البخاري` at `bukhari/vol-01.md:21`, al-Juludi-type riwaya notes such as `muslim/vol-04.md:4545`, and narrator text),
bracketed tags `(صحيح)`/`(ضعيف)` 0, 'Abd al-Baqi / al-Bugha note markers `[ش` 0, al-Busiri `في الزوائد` 0. Every `شاكر` hit is a
narrator name, a Quran word or the front-matter edition line. The Tirmidhi yml shows the pre-clean OpenITI file came from
al-Albani's *Sahih wa Da'if Sunan al-Tirmidhi* (JK000140); the cleaned file used here has **no** al-Albani text (0 hits).
So the README statement "لا توجد أحكام على الأحاديث" holds for editorial grades.

### 5.2 The authors' own judgements — present (original text, 3rd c. AH)

| Collection | Count | Examples |
|---|---|---|
| Tirmidhi | `قال أبو عيسى` 3,458 occurrences on 3,187 lines; 2,732 `هذا حديث <grade>` phrases: حسن صحيح 1,227 · حسن غريب 507 · غريب 355 · حسن 251 · حسن صحيح غريب 203 · صحيح 78 · حسن غريب صحيح 48 · صحيح غريب 18 · مرسل 8 · منكر 6 · others <6 each (regex count; wording variants not all captured) | `tirmidhi/vol-01.md:57` "قال أبو عيسى هذا حديث حسن صحيح"; `vol-01.md:447` "هذا حديث غريب حسن صحيح"; `vol-04.md:4809` (the "holding an ember" hadith, isnad via عمر بن شاكر) "قال أبو عيسى هذا حديث…" |
| Abu Dawud | `قال أبو داود` 1,035; ≈153 followed within 120 chars by a judgement term (ضعيف/منكر/ليس بالقوي/صحيح/وهم/مرسل…) — heuristic | `abu-dawud/vol-01.md:75` "قال أبو داود هذا حديث منكر"; `vol-01.md:2055` "هذا الحديث ليس بصحيح [752]"; `vol-03.md:3101` "وهو عندنا صحيح [3526]" |
| Nasa'i | `قال أبو عبد الرحمن` 184; ≈86 with judgement terms | `nasai/vol-03.md:1813` "هذا حديث منكر"; `vol-04.md:189` "ربيعة ضعيف"; `vol-01.md:355` "هذا خطأ والصواب…" |
| Muslim | `قال مسلم` 35; 4 with judgement terms | `muslim/vol-01.md:4327` "…فقال: هو صحيح" (Muslim on Abu Hurayra's hadith); `vol-02.md:7729` "أخطأ…" |
| Bukhari | `قال أبو عبد الله` 135; 7 with judgement terms | `bukhari/vol-01.md:3477` "…ولكنه وهم" |
| Ibn Majah | none of the author's; `قال أبو الحسن` 40 = al-Qattan's riwaya additions; `vol-01.md:3671` "قال أبو إسحاق هذا حديث صحيح" (transmitter's remark inside the text) | false positive: `vol-01.md:4025` "موضوع" = "placed" (Hamza's body), not a grade |
| Muwatta | none | — |

These belong to the original works (public domain text) and may be kept; if a "grade" field is ever derived,
Tirmidhi's own verdicts are the only systematic, legally clean source inside the repo (label them "حكم الترمذي", not a modern grade).

---

## 6. Conversion defects (Part 1e)

| Defect | Where (count) | Origin |
|---|---|---|
| Bare `#` lines → render as **empty H1 headings** in Markdown | ibn-majah 38, abu-dawud 32, tirmidhi 18, bukhari 2 (e.g. `ibn-majah/vol-01.md:17`, `abu-dawud/vol-01.md:1089`) | **Converter**: upstream empty paragraph marker `#` is not stripped (only `# ` with a space is) |
| `\ 1 \` turned into `[1]` as if it were a hadith number | bukhari 4,899 line-final `[1]` (every value is 1; e.g. `bukhari/vol-01.md:27`) | **Converter assumption** (docstring: `\ N \` = hadith number) wrong for Bukhari; meaning of the upstream marker unknown (likely a removed-footnote/volume marker) |
| Trailing `[N]` ≠ leading hadith number | ibn-majah 1,971 lines | Upstream markers; converter keeps both → contradictory numbers on one line |
| `[ج 0 ص 10]` | `muslim/vol-01.md:67` (1) | Converter drops only V00P000, not V00Pnnn |
| Inline `[ص: N]` page refs (no volume, different format) | muwatta 466, muslim 143 | Upstream (Shamela page numbers in text; Muwatta yml: "page numbers … must be removed") |
| `</span>` in a heading | `muwatta-malik/vol-02.md:857` | Upstream (yml ISSUES: HTML_TAGS) |
| Isnad lines as `####` headings | muslim 163 (Kitab al-Iman), mostly vol-01 | Upstream `### $` mis-tag + converter `### $`→`####` |
| Hadith numbers as headings | tirmidhi 3,976 `#### N`; muslim 6,264 `#### N -` | Upstream structural tags; a rendering choice, but it bloats the TOC |
| Split / over-long headings | bukhari 706 unclosed + 26 >300 chars; tirmidhi 55; abu-dawud 16; ibn-majah 15; nasai 3 | Upstream |
| Bab heading as plain text | bukhari 6 | Upstream (`# N باب`) |
| Flattened kitab/bab level, `1 ` prefix, `[N]` inside kitab heading | abu-dawud, ibn-majah (all headings) | Upstream JK markup (`# | 1 ( … )`), converter maps every `# |` to `###` |
| Truncated `title_ar` | muslim, tirmidhi, nasai | Repo metadata |
| Edition editor missing | muslim, muwatta | Repo metadata |
| PARATEXT comment | `nasai/vol-08.md:2907` (1) | Expected (closing colophon) |

## 7. Recommendations (no action taken)

1. Fix metadata: full `title_ar` for Muslim/Tirmidhi/Nasa'i; name Fu'ad 'Abd al-Baqi for Muslim and Muwatta; note Ibn Majah header date conflict.
2. Converter: strip bare `#`; drop all `V00P…` markers; do not emit `[N]` from `\ N \` for Bukhari (or verify per work); for Ibn Majah drop the trailing markers or flag them as upstream numbers.
3. Consider demoting hadith-number pseudo-headings (Tirmidhi `####`, Muslim `#### N -`) to plain text, and fixing Muslim Kitab al-Iman (numbers 1–99) by collation with the printed 'Abd al-Baqi edition.
4. Keep "no grades" statement but add one line: the authors' own judgements (Tirmidhi, Abu Dawud, Nasa'i) are part of the text.
