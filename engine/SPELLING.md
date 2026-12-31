# Modern-spelling mode (derived, optional)

The Uthmani rasm writes many words without letters that modern Arabic spelling has. Word mode does not
rewrite spellings, so a reader who types الصلاة, السماوات or إبراهيم finds 0 ayat (see "Expected misses" in
[QUALITY.md](QUALITY.md)). [`spelling.py`](spelling.py) adds a separate mode for such queries.

```bash
python3 -m engine.spelling الصلاة                          # 55 ayat; word mode finds 0
python3 -m engine.spelling "يا أيها الذين آمنوا" --phrase   # 89 ayat; phrase mode finds 0
python3 -m engine.spelling السماوات --json --limit 5
```

**What it is not.** It is not a transliteration of the Quran into modern spelling: no rewritten text is stored or
shown. It is not morphology and it does not remove attached particles. The rules, the exception list and the
judgements on this page were made by an AI agent reading the forms in the Tanzil text; **no linguist or
scholar of the orthography has reviewed them**.

## Contract

`spelling_search(con, query, limit=None, offset=0, phrase=False)` returns the shape of `search.search` plus its own
fields. The key sets are closed (`spelling.RESPONSE_KEYS`, `spelling.RESULT_KEYS`). Response, 15 keys:

| Key | Type | Meaning |
|---|---|---|
| `query`, `query_norm` | string | the query without surrounding spaces; its normalised words |
| `mode` | string | always `"modern"` |
| `phrase` | boolean | whether the words had to be consecutive |
| `derived` | boolean | always `true` |
| `spelling_version` | integer | version of the rules, now 2 |
| `match_level` | string | `hamza-preserving`, `hamza-insensitive` or `mixed` |
| `word_levels` | array of `{word, level}` | level of each query word |
| `total_ayat` | integer | ayat found in this mode |
| `exact_word_total_ayat` | integer | ayat word (or phrase) mode finds; `total_ayat` is not that count |
| `matched_forms` | object: query word → array of `{form_original, rules}` | every verbatim form the word matched and the rules used; not limited by `limit` |
| `offset` | integer | as requested (`limit` is not repeated) |
| `results` | array | the page, in mushaf order |
| `spelling_notice` | string | what is derived and what can go wrong; show it with the results |
| `notice` | string | source and licence, as in every mode |

Each result, 8 keys: `ref`, `surah`, `ayah`, `text_original`, `text_sha256` and `matches` as in `search.search`, `rules` (array
of strings, every rule used in this ayah) and `derived` (`true`). Each match, 4 keys: `start`, `end`, `form_original` and
`rules`. The rule `as_written` means word mode finds it too. `final_letter_differs` is a label, not a rule (below).

`validate_spelling(src, payload, query, phrase, limit, offset)` returns the problems of such a response, an empty list
when there are none. `src` is an `assistant.VerifiedText`. The query is run again on that verified text, without the
index, and every value must be equal, in JSON type too. The first call builds a word table (about a second); call it once
at start-up. It uses the same rules, so it finds altered data, not a wrong rule.

- `text_original`, `text_sha256` and the spans are verbatim, as in every other mode. A span covers a whole token.
- `search.MODES`, the index schema, the normalisation version and `index-lock.json` are unchanged.
- **Superset:** every ayah and every span of word mode (or phrase mode) is also returned here. There is no
  exception: the form word mode uses is always looked up first. Tested on every word and phrase query of the golden set, and on every
  distinct normalised word of the text.
- Bad input raises `SearchError` as in `search.search`, and so do more than 200 words. FTS5 is not used for the
  matching, so characters its tokenizer drops cannot widen a query.
- The hamza level is chosen per query word as in word mode, also inside a phrase.

## How it works

For each of the 18,993 distinct word forms, the rules give the modern spellings the form may have. Each rule may be
applied or not at every place it fits, so ٱلسَّمَـٰوَٰتِ is reachable as السموت, السموات, السماوت and السماوات. The
spellings are normalised like the index (strict and loose) and kept in memory as a table from key to form.
A query word is looked up in the index as word mode does, then in this table.

The table is built on first use (0.4 s on the development machine) and shared by all connections to the same text in the
process, for at most two different texts. Hits are read from the caller's own index, so a table
can never invent a match.

## Rules

| Rule | What it does | Example (typed ← text) |
|---|---|---|
| `as_written` | no rule: word mode's own form | الصلوة ← ٱلصَّلَوٰةَ |
| `dagger_alef` | dagger alef written as alef | العالمين ← ٱلْعَـٰلَمِينَ |
| `alef_seat` | unvowelled waw, or yeh inside the word, that only carries a dagger alef → alef | الصلاة ← ٱلصَّلَوٰةَ |
| `silent_letter` | a letter marked silent (U+06DF) left out, except the waw of أولئك and أولي, which modern spelling keeps | العلماء ← ٱلْعُلَمَـٰٓؤُا۟ |
| `silent_final_alef` | silent alef after a final waw left out, only after a u-sound or in ٱلرِّبَوٰا۟ | الربا ← ٱلرِّبَوٰا۟ |
| `small_letter` | small waw, yeh or noon standing for a letter written in full; not the long vowel of the pronoun ـه | النبيين ← ٱلنَّبِيِّـۧنَ |
| `small_seen` | sad with a small seen above (2:245, 7:69) or below (52:37) → seen | بسطة ← بَصْۜطَةً |
| `double_lam` | alef wasla + one doubled lam written with two; not in ٱلَّذِى, ٱلَّذِينَ, ٱلَّتِى | الليل ← ٱلَّيْلِ |
| `plural_alef` | final waw after hamza gets the alef of the plural | جاءوا ← جَآءُو |
| `open_teh` | open teh → teh marbuta, for 17 listed nouns | رحمة ← رَحْمَتَ |
| `pausal_alef` | final alef read only in pause (U+06E0) left out, 4 forms; not in أنا and لكنا | الرسول ← ٱلرَّسُولَا۠ |
| `omitted_yeh` | final yeh the text leaves out, at 133 listed places (88 forms); also "my" after a joined vocative | المنادي ← ٱلْمُنَادِ |
| `omitted_waw` | final waw the text leaves out, at 5 listed places | سندعو ← سَنَدْعُ |
| `hamza_seat` | hamza without a seat letter, typed without its sign: the seat its vowels give it in modern spelling | يسالونك ← يَسْـَٔلُونَكَ |
| `wasl_alef` | alef of the imperative "ask" after و or ف | فاسألوا ← فَسْـَٔلُوٓا۟ |
| `vocative_split` | joined vocative read as two words (64 forms) | يا قوم ← يَـٰقَوْمِ |
| `exception` | a single listed form | الأقصى ← ٱلْأَقْصَا |
| `query_madda` | query side: آ read as hamza + alef in a word with another hamza | آباؤنا ← ءَابَآؤُنَا |
| `query_hamza_omitted` | query side, only when the word as typed matches nothing: one bare alef read as a hamza | اسرائيل ← إِسْرَٰٓءِيلَ |
| `final_letter_differs` | label: the typed final ى or ي is the other letter by the vowels of this form | علي ← عَلَىٰ |

**Why open teh is a closed list.** Feminine verbs end in the same letters (قَالَتِ), so no sign in the text separates
noun from verb. The 17 nouns are those the text writes with an open teh where modern spelling has ة. Plurals
in ـٰت are excluded, so جنة does not find جَنَّـٰتٍ.

**Why omitted endings are bound to places.** ٱلْمُنَادِ ends in the same kasra as thousands of complete words, so no sign
separates them. `OMITTED_YEH` and `OMITTED_WAW` list each form **with its ayat**. The AI agent named them from what it knows of
the orthography; a test checks that each form stands there, not that the reading is right. A listed form
matches only there: دِينِ is "my religion" in 109:6 but not in 3:83, and only 11:105 has يَأْتِ for يأتي. Seven of the 93 forms
have such other places. After a joined vocative the kasra itself is the evidence: يَـٰقَوْمِ, يَـٰعِبَادِ, يَـٰٓأَبَتِ
and يَـٰرَبِّ (5 forms with وَيَـٰقَوْمِ, 60 words) are found by يا قوم and by يا قومي.

**Final ى and ي.** على and علي are one word to this engine, and word mode finds 607 ayat for both. The superset rule forbids
leaving any out, so the mode does not narrow the answer. It names the matches that are not the letter typed: of the 607 ayat
for علي, 16 have a match without `final_letter_differs`, and these are exactly the ayat the reference set expects. The label
is only information. Many people type one letter for the other; then the labelled matches are the ones they want.

**Exceptions.** 42 forms in `EXCEPTIONS`, each with its reason: final alef for alef maksura (رَءَا → رأى), the second
yeh of "gives life" (يُحْىِ → يحيي), ابن → بن (needed between two names, but applied everywhere: names are not recognised), and single words such as لَتَّخَذْتَ → لاتخذت, يَبْنَؤُمَّ → يا ابن أم, بِسْمِ → باسم, كُفُوًا → كفؤا, رِئَآءَ → رياء and
لَنَسْفَعًۢا → لنسفعن.

## What a modern typist types and the mode missed

Census of 2026-12-30, by an AI agent. First, every one of the 18,993 forms was turned into one modern spelling letter by letter by a
script that does not use the rules (not kept in the repository), and searched: version 1 already found all of them. The gaps are therefore not in how the
written signs are read but in letters the text does not hint at, and in typing habits:

| Class | Size in the text | Now |
|---|---|---|
| final yeh not written (المنادي, أكرمني) | 88 forms, 133 places | covered, `omitted_yeh` |
| "my" after a joined vocative (يا قومي) | 5 forms, 60 words | covered, `omitted_yeh` |
| final waw not written (سندعو) | 5 forms, 5 places | covered, `omitted_waw` |
| alef of pause (الظنون) | 4 forms, 4 words | covered, `pausal_alef` |
| hamza without a seat, typed without its sign (يسالونك) | 214 forms, 597 words | covered, `hamza_seat`; a hamza that modern spelling also leaves without a seat (سوءة) keeps its place |
| single words (باسم, هزؤا, رياء, يا ويلتا, فإن لم) | 14 forms, 29 words | covered, `exception` |
| two words of the text that modern spelling joins (فيما, ألا, أينما, وحيثما) | about 50 places | not covered: a match would need several tokens |
| ما ل… written مَالِ (ما لهذا) | 4 places | not covered, same reason |
| إذن for إِذًا | 3 forms, 31 words | not covered: it would add all of them to أذن, "permitted" and "ear" |
| بمسيطر for بِمُصَيْطِرٍ | 1 word | not covered: no sign in the text |
| ه typed for ة | 995 forms, 2,344 words | habit, not a spelling (QUALITY.md) |
| أ typed for آ (الأخرة) | 363 forms, 1,644 words | habit; often another word (أمن) |
| hamza typed on alef wasla (إستغفر) | not counted reliably | habit |

## Over-matching, measured

`spelling.collisions(con)` recomputes these figures; a test pins them.

| Figure | Value | Meaning |
|---|---|---|
| `forms_with_added_key` | 3,766 | word forms a rule applies to (11,735 of 77,433 words) |
| `keys_added` | 3,582 | loose keys reached by rules |
| `merged` | 107 | keys that join forms word mode keeps apart |
| `different_sound` | 45 | of these, keys where an added form is vocalised differently from every written one |
| `split_forms` | 69 | forms also read as several words |
| `omitted_endings` | 93 | forms completed at listed ayat; not counted in `merged` and `different_sound` |

Joining is mostly the purpose: 62 of the 107 keys join two writings that sound the same (سُبْحَانَ and سُبْحَـٰنَ),
or two forms that word mode finds with neither spelling (فاووا: فَأْوُۥٓا۟ and فَآءُو, which are different words).

A hamza on the line after أ gets no letter in this mode, because أَءِنَّا would then join أَيُّنَا. «أئذا» and «أئنا» are found by their
hamza; typed without it («ايذا») they are not.
Reading the other 45, the AI agent found **8 that join different words**; the rest are the same word or another
inflection of it (نِعْمَةَ and نِعْمَتَ).

<!-- different words -->
| Key | Written so | Added by a rule |
|---|---|---|
| الولدان | ٱلْوَٰلِدَانِ (the two parents) | ٱلْوِلْدَٰنِ (children, youths) |
| اولو | أَوَلَوْ (even if) | أُو۟لُوا۟ (possessors of) |
| وراي | وَرَآءِى (behind me) | وَرَءَا (and saw) |
| جملة | جُمْلَةً (all at once) | جِمَـٰلَتٌ (camels) |
| فاوا | فَأْوُۥٓا۟ (so take refuge) | فَآءُو (they returned) |
| يحيي | يَحْيَىٰ (the name, or "lives") | يُحْىِۦ (gives life) |
| ويحيي | وَيَحْيَىٰ (the name, or "lives") | وَيُحْىِ (gives life) |
| تسالون | تَسَآءَلُونَ (you ask one another) | تُسْـَٔلُونَ (you are asked), only without the hamza |
<!-- end -->

Of the 93 forms with an omitted ending, 22 meet a form that is written in full elsewhere: the same word (ٱلْمُهْتَدِ and
ٱلْمُهْتَدِى) or, once, another inflection of it (يُؤْتِ and يُؤْتَىٰ).

These add to the conflations word mode already has (QUALITY.md): سنة finds both "year" and "sunna" there too.
Splitting the vocative also widens a query, as intended: قوم 73 → 118 ayat, موسى 101 → 124.
The figures count forms of the index. They do not bound what an arbitrary typed word can match.

## Against the modern reference set

[`golden/modern-spelling.json`](golden/modern-spelling.json) has 99 queries whose expected ayat were computed from the XML
by an agent that had not read this module (see QUALITY.md). `test_modern_reference_set` compares all of them:

| Result | Entries |
|---|---:|
| Exactly the expected ayat | 83 |
| All expected ayat, and more | 16 |
| An expected ayah missing | 0 |

The extra ayat, by entry:

- **Word mode returns them too**, so the superset rule keeps them: M30 رأى 1, M61 ملك 2, M63 علم 16, M65 كتب 43, M67 سحر 6,
  M69 قتل 1, M71 عمل 2, M73 مسجد 3, M75 الهدى 2, M76 الهدي 21, M77 علي 591.
- **The word stands after a joined vocative**, which the set counts as another word: M04 هارون 1, M33 إبراهيم 4,
  M35 داود 1, M61 ملك 1, M62 مالك 1.
- **The interrogative form** in 10:51 and 10:91: M39 الآن 2.

Version 2 of the rules changes none of these figures. Every one of the 16 was looked at again: 11 are only word mode's own
ayat, which the superset rule keeps, or partly so (M61); the vocative ones hold the word asked for; and الآن is how many readers
would quote 10:91. No rule could drop them without losing something a reader wants, so none was added.

### Second set

[`golden/modern-spelling-2.json`](golden/modern-spelling-2.json) has 84 more queries, committed before the rules of version 2
were written. Its author, an AI agent, **had read this module** and chose many queries because they failed, so the figures show
that the gaps were closed, not how often a reader meets one. Places where the text leaves letters out are hand-listed in the
file (`also`). `test_second_modern_reference_set` pins every difference:

| Result | Version 1 | Version 2 |
|---|---:|---:|
| Exactly the expected ayat | 18 | 67 |
| All expected ayat, and more | 5 | 11 |
| An expected ayah missing | 61 | 6 |
| Expected ayat missing, all entries | 204 | 47 |

Missing in version 2:

- **Real gaps**, kept on purpose (table above): N52 بمسيطر 1, N53 إذن 26, N56 وحيثما 2, N57 ما لهذا الكتاب 1.
- **Doubtful expectations**, left as they were written: N32 يا قومي 9, all وَيَـٰقَوْمِ, although an attached و is another word in both
  sets; N62 إلي 8, where the reader accepts أُو۟لِى without the waw that modern spelling writes.

Extra in version 2:

- **Word mode returns them too:** N09, N10 2 each, N61 على 15, N62 إلي 377, N63 إلى 21, N64 لدى 4, N67 يحيي 4.
- **The vocative counts as another word:** N25 عبادي 5, N66 يحيى 1, N67 يحيي 1, N78 ربي 2.
- **The set overlooked them:** N17 يهديني 18:24, N60 مسوولا 25:16, N64 لدى 12:25. They are right.
- **One letter to the engine:** N09 and N10 (يأتي, يؤتي) 1 each, N66 يحيى 18 (gives life).

## Limits

- Attached particles are not removed: والصلاة and الصلاة are different words here, as in word mode.
- Two words of the text that modern spelling joins are not joined: فيما does not find فِى followed by مَا.
- المسيطرون finds 52:37, but بمسيطر does not find بِمُصَيْطِرٍ (88:22): the text has no small seen there, and no
  rule replaces an unmarked sad.
- The hamza-free spelling keeps the letter the text has under the hamza, or gets the seat of `hamza_seat`: العلماء is
  found, العلما is not.
- A hamza typed where the text has alef wasla (إبن), and ه for ة (الصلاه), are not repaired.
- Endings the text leaves out are completed at the listed places only. A place missing from the list is not found. A form the text
  writes with tanwin (هَادٍ) is not completed: modern spelling has no yeh there either.
- "My" is completed after a joined vocative only: رَبِّ alone is not found by ربي, because in many places it is "the Lord of".
- يحيى finds 23 ayat; in 18 of them the word is "gives life", modern يحيي. The typed ى is not used to drop them: ى and ي
  are one letter in this engine, many people type one for the other, and a general rule would lose the words they
  mean. `final_letter_differs` tells them apart.
- One spelling can hide a rare second one: read `rules` and `matched_forms`, and use exact mode to separate words.

## For a human linguist

Open questions, listed by the independent reviewer. Until someone qualified answers them, the choices are an AI agent's.

1. The 17 nouns of `open_teh`, above all بينت (35:40) and جملت (77:33): is a singular with ة the
   right modern spelling, or a plural in ات?
2. يحيى and يحيي: may one query find both, as now?
3. ابن and بن: is it right that بن finds every ٱبْن, not only between two names?
4. تترى for تَتْرَا (23:44).
5. أأعجمي for ءَا۬عْجَمِىٌّ (41:44).
6. The small low seen U+06E3 in ٱلْمُصَۣيْطِرُونَ (52:37): is المسيطرون a spelling a reader should find it by?
7. Omitted final yeh and waw (المنادي, أكرمني, سندعو): are the lists `OMITTED_YEH` and `OMITTED_WAW` complete and right, above all
   وَنُذُرِ (six times in surah 54), عِقَابِ, عَذَابِ (38:8), دُعَآءِ (14:40), نَذِيرِ (67:17) and وَصَـٰلِحُ (66:4, plural or singular)?
8. يا قومي, يا أبتي and يا ربي beside يا قوم, يا أبت and يا رب: are both usual?
9. Should ربي also find رَبِّ where it means "my Lord" and no vocative is written?
10. Are كفؤا, هزؤا, رياء, وميكائيل, وليكونن, لنسفعن, يا ويلتا, يا حسرتا and يا أسفا spellings a reader should find these words by?
    For some of them the text follows a different reading, not only a different spelling.
11. إذن for إِذًا: is it wanted although it cannot be told apart from أذن here?

Tests: `python3 -m unittest tests.test_engine_spelling`. Expected ayat there are computed from the XML, not by this module.

Quran words on this page are from Tanzil Quran Text (Uthmani, version 1.1), Tanzil Project, CC BY 3.0,
https://tanzil.net, and are not covered by the engine's MIT licence. The meanings in brackets only tell
words apart; they are not a translation.
