# Search quality (P2)

How well the lexical search finds what a reader means, measured, with its limits written down.
Everything here is reproduced by `python3 -m unittest tests.test_engine_quality -v`.

## Golden query set

[`golden/search-golden.json`](golden/search-golden.json): 57 queries, each with the expected number of
ayat, the expected `surah:ayah` list (omitted only for the 5 queries above 300 ayat, whose counts are
still checked), the matching level of each query word, a category and a note.

**Provenance: an independent cross-check, not the engine's own output.** The expected values were
computed by `independent_refs()` in [`tests/test_engine_quality.py`](../tests/test_engine_quality.py):

- the canonical XML is parsed with a regular expression (no ElementTree) and `html.unescape`;
- each ayah is split on spaces (the engine uses its own regex tokenizer);
- each entry records the level of every query word, and the test derives it again from the query
  text. Word and prefix mode decide per whitespace-separated word: a word with a hamza (ء أ إ ؤ ئ or a
  hamza sign U+0654/U+0655) is **strict** (hamza-preserving), any other word **loose**
  (hamza-insensitive). آ is a madd, not a hamza. Phrase mode uses one level, strict if any word has a
  hamza. The engine's `word_levels` and `match_level` (`mixed` when levels differ) must agree;
- each query word is an explicit pattern stored in the golden file. Letters are literal; shorthands:
  loose `A` = ا ٱ أ إ آ, `Y` = ي ى ئ, `W` = و ؤ, `H` = an optional standalone ء;
  strict `A` = ا ٱ, `Y` = ي ى, `Z` = one hamza: ء أ إ ؤ ئ, or a hamza sign U+0654/U+0655, optionally on
  a seat ا و ي ى with only vowel signs between seat and sign;
- only the code points listed in the test (`IGNORABLE`: U+0610–U+061A, U+064B–U+065F, U+0670,
  U+0640, U+06D6–U+06ED) may occur between letters; at the strict level U+0654/U+0655 are hamzas, not ignorable;
- exact-mode queries: ayah and query are decomposed (NFD), each run of non-spacing marks is sorted by
  code point (the engine orders by combining class), and a match must cover whole letters with all
  their marks.

`engine.normalize`, the token table and FTS5 are not used (the test only uses `query_words` to check
how many words a pattern must have). The test recomputes every entry and checks
that both the independent computation and the engine give the stored values, so a change to the
source, the rules or the engine shows up as a failure.

| Category | What is tested | Examples (ayat) |
|---|---|---|
| reference | Owner's reference counts | يعقلون 22, تعقلون 24, الله 1,567 |
| diacritics | Vocalised query = plain query; exact mode keeps vocalisation | يَعْقِلُونَ 22 (word and exact) |
| alef-hamza | Strict: أ إ ؤ ئ → ء; loose: bare alef; آ is a madd (loose) | الأرض = ٱلْأَرْضِ (strict) = الارض (loose) 275; آمنوا (loose) = ءامنوا (strict) = امنوا (loose) 254; إن 1,351 (strict) vs ان 1,352 (loose) |
| alef-maksura | ى = ي | موسى = موسي 101; على 607 |
| hamza | Hamza kept at the strict level, ignored at the loose level | مؤمنين = مومنين 34; شيء = شي 180 |
| hamza-level | Hamza separates words only when the query word has one; level per word | ماء 34 (strict) vs ما 918 (loose, includes ماء); الآخرة = الاخرة 69 (loose, meets Uthmani ٱلْـَٔاخِرَةِ); شيئا 76 (strict, meets Uthmani شَيْـًٔا whatever the seat); ماء السموت 4 (mixed) |
| tatweel-dagger-alef | tatweel and superscript alef removed | الرحمن = ٱلرَّحْمَـٰنِ 45 |
| shadda | Word mode ignores shadda; exact mode keeps it, in either mark order | عَلَّمَ = عَلِمَ 74 (word); exact عَلَّمَ 14 (Tanzil or canonical order), عَلِمَ 15 |
| phrase | Consecutive words, marks skipped | لقوم يعقلون 8; بسم الله الرحمن الرحيم 2 (1:1, 27:30); يايها الذين امنوا 89 |
| uthmani-spelling-limit | Modern spelling vs. Uthmani rasm | see expected misses |
| teh-marbuta | ة and ت are different | رحمة 34; رحمت 6 |
| prefix | Word beginnings | يعقل 23 |

## Expected misses (recorded, not hidden)

Each has `"expected_miss": true` and `found_instead_by`, naming the query that finds the intended ayat.

| Query | Mode | Ayat | Why | Found instead by |
|---|---|---|---|---|
| السموات, السماوات | word | 0 | Tanzil ٱلسَّمَـٰوَٰتِ normalises to السموت | السموت 180 |
| الصلاة | word | 0 | Tanzil ٱلصَّلَوٰةَ → الصلوة | الصلوة 55 |
| إبراهيم | word | 0 | Tanzil إِبْرَٰهِيمَ → ابرهيم | ابرهيم 40 |
| العالمين | word | 0 | Tanzil ٱلْعَـٰلَمِينَ → العلمين | العلمين 61 |
| الرحمان | word | 0 | dagger alef is removed, not turned into ا | الرحمن 45 |
| يا أيها الذين آمنوا | phrase | 0 | Tanzil writes يَـٰٓأَيُّهَا as one word | يايها الذين امنوا 89 |
| إنا لله وإنا إليه راجعون | phrase | 0 | Tanzil رَٰجِعُونَ → رجعون | …رجعون 1 (2:156) |
| آمنوا | exact | 0 | after NFD the query is ا + maddah U+0653; Tanzil writes ءَامَنُوا۟ (hamza + alef, no maddah) | word mode 254 |

## Conflations found (precision limits of the rules, normalisation v4)

- إنّ، إنْ، أنْ، أنّ are one form at both levels (ءن strict, 1,351 ayat; ان loose). Typed without hamza
  (ان, loose) the query also counts ءَانٍ (55:44, "boiling"): 1,352. Typed with hamza it does not.
- Loose الله (1,567) includes the interrogative ءَآللَّهُ (27:59); at the strict level that word is
  ءالله and the form الله has 1,566 ayat (see STATISTICS.md). These two were first found by the
  independent check under rules v1 and are now separated whenever the query word contains a hamza.
- At the loose level the seat letter of a hamza stays (ئ → ي), so modern شيئا typed loose would be
  شييا and miss Uthmani شَيْـًٔا (شيا); the query has a hamza, so it is matched strict and finds 76.
- Loose ما also finds ماء: 918 ayat. (A query ما is never matched strict; the strict-level form ما
  occurs in 890 ayat, a statistics figure from STATISTICS.md.) The strict query ماء finds 34.
- Engine bug found by the independent normaliser in the statistics test and fixed in engine/p1-core
  (a177eed): in ٱمْرِئٍۭ (52:21) NFD orders U+06ED before the hamza sign and the strict seat rule kept
  the yeh; a strict query امرئ now finds 6 ayat including 52:21.
- على (preposition) and عَلِىٌّ (once, bare) → علي.
- عَلَّمَ (taught), عَلِمَ (knew), عِلْم (knowledge), عَـٰلِم → علم.
- كتب (64 ayat) mixes كِتَـٰب (book), كُتُب (books), كَتَبَ (wrote) and كُتِبَ (was written). With the article,
  الكتب (151 ayat) is always ٱلْكِتَـٰب in this text.

These follow from the rules, which favour recall; they are not bugs. Exact mode separates them.

## Exact mode and mark order

Tanzil orders shadda before the short vowel (U+0651 U+064E), while NFC and many keyboards produce
U+064E U+0651. Exact mode decomposes both sides (NFD) and ignores the order of marks on one
letter, so both orders find the same ayat (`test_exact_mode_ignores_mark_order`, golden G25 = G27), and
a match must cover whole letters. Otherwise it is exact: آمنوا becomes ا + U+0653 + منوا, which Tanzil
does not contain (it writes ءَامَنُوا۟), so exact آمنوا still finds nothing (G11). Whole letters: exact
عَلِم (meem without its vowel) finds 0 ayat, because every such meem in the text carries a vowel and a
match may not end between a letter and its marks; a plain substring search would find 33 (G54).
One exception: a query that itself starts with a mark may begin inside a letter's marks, so its
spans can start with part of a letter; start a query with a letter to get whole letters only.

## Heuristic affix mode (optional, separate)

[`affix.py`](affix.py): `engine.affix.affix_search(con, query)` or `python3 -m engine.affix QUERY`.
It is **not** one of the search modes (`search.MODES` is unchanged) and every response carries
`"heuristic": true`, a `heuristic_notice`, and the exact word count under its own key
`exact_word_total_ayat` (each result row also carries `"heuristic": true`). Like word mode it chooses the level per query word (strict forms for a word
with a hamza, loose forms otherwise) and reports `match_level` and `word_levels`. Rules: a proclitic chain (و/ف)(ب/ك/ل)(ال), the ل + ال contraction لل,
pronoun suffixes ه ها هما هم هن ك كما كم كن ي ني نا, ت → ة and ا → ي after a suffix, stem ≥ 2 letters.
Own implementation; no stemmer or morphological data is used.

**False-positive risk.** Letters that look like clitics are often root letters. Measured on hand labels
in [`golden/affix-labels.json`](golden/affix-labels.json) (labelled by an AI agent reading each form in
its ayah; not a linguistic review): 99 true forms, 5 false forms, and at least 16 missed forms over 8
cores. Every matched form is classified (the test requires matched = labelled), so the false-form
figures are complete; missed forms are examples found by inspection, so the missed figures are
**lower bounds**.

| Core | Exact ayat | Affix ayat | Ayat only via false forms | Ayat only via missed forms (at least) | Examples |
|---|---|---|---|---|---|
| رحمة | 34 | 107 | 0 | 6 | missed: رَحْمَتَ (open teh, no suffix) |
| الله | 1,567 | 1,812 | 0 | 13 | missed: تَٱللَّهِ, ٱللَّهُمَّ, أَبِٱللَّهِ |
| اله | 72 | 223 | **144** | 13 | false: لله, ولله, فلله (لل contraction read as ل + اله) |
| ارض | 4 | 439 | 1 | 2 | false: فَارِضٌ (2:68); missed: أَرْضًا, يَـٰٓأَرْضُ |
| قوم | 73 | 274 | 0 | 38 | missed: قَوْمًا (tanwin alef), يَـٰقَوْمَنَآ (46:30–31, vocative) |
| رب | 124 | 858 | 1 | 3 | false: كَرْبٍ (6:64); missed: فَوَرَبِّ |
| نار | 20 | 122 | 0 | 16 | missed: نَارًا, يَـٰنَارُ (21:69, vocative) |
| الناس | 172 | 225 | 0 | 0 | — |

Over the 34 distinct single-word queries of the golden set (form and level), affix mode always returns
a superset of word mode (tested); the widening ranges from none (يعقلون 22 → 22, شيئا 76 → 76) to large
(ان 1,352 → 2,347 and ءن 1,351 → 2,209, each through 43 forms; ما 918 → 1,742; علي 607 → 1,193). Short cores are the riskiest.
A form can also be right for the wrong reason: الربك (37:149 أَلِرَبِّكَ) is counted as a true form of رب,
but the reading the heuristic reports (article ال + ربك) is wrong; the text is interrogative أ + ل + ربك. Not handled: verb affixes, future سـ, oath تـ,
vocative يا, interrogative أ, tanwin alef, dual and plural endings, open teh without a suffix.

## Ranked any-word search (optional, separate)

[`rank.py`](rank.py): `engine.rank.rank_search(con, query, limit=20, offset=0)` or `python3 -m engine.rank QUERY`.
Word mode needs every word of the query in one ayah, so a question typed as a sentence usually finds nothing.
Ranked search takes the same words at the same levels, needs only one of them, leaves out the assistant's
fixed list of question words (reported in `ignored_words`), and orders by BM25. It is not one of `search.MODES`.
Order: score rounded to 4 decimals, highest first; equal scores in mushaf order. Every response says
(`rank_notice`) that a score is lexical closeness, not relevance, authority or meaning. `validate_rank`
recomputes the whole response from the verified text, without FTS5: `total_ayat`, which ayat, their scores and
their order must all be equal, so a wrong total, a repeated ayah or a left-out closer ayah is refused. It shares
the normalisation, the stop words and the level rule with the search, so it cannot find an error in those.

Measured on 2026-12-23 with `python3 -m engine.eval.compare` (nothing was tuned on these sets; the metric
functions are those of [`eval/evaluate.py`](eval/evaluate.py), checked by hand-computed cases in
[`tests/test_engine_eval_metrics.py`](../tests/test_engine_eval_metrics.py), where the baselines also reproduce the public numbers recorded on 2026-12-20).
Intervals: 95 % paired bootstrap, 2,000 resamples, seed 20261223, difference ranked - other.

| Set | n | System | Hit@1 | Hit@5 | Hit@10 | MRR@10 | nDCG@10 |
|---|---:|---|---:|---:|---:|---:|---:|
| public questions | 36 | word mode | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| | | `lex_or_sw` (evaluation baseline) | 0.333 | 0.528 | 0.556 | 0.408 | 0.370 |
| | | **ranked** | 0.333 | 0.500 | 0.556 | 0.406 | 0.367 |
| | | ranked - word | +0.333 [+0.194, +0.500] | +0.500 [+0.333, +0.667] | +0.556 [+0.389, +0.722] | +0.406 [+0.268, +0.554] | +0.367 [+0.250, +0.495] |
| | | ranked - `lex_or_sw` | 0.000 [0.000, 0.000] | -0.028 [-0.083, 0.000] | 0.000 [0.000, 0.000] | -0.003 [-0.010, +0.005] | -0.003 [-0.011, +0.003] |
| golden queries | 44 | word mode | 0.818 | 0.818 | 0.818 | 0.818 | 0.818 |
| | | ranked | 0.818 | 0.818 | 0.841 | 0.821 | 0.825 |
| modern spelling | 90 | word mode | 0.322 | 0.389 | 0.389 | 0.350 | 0.311 |
| | | ranked | 0.389 | 0.422 | 0.433 | 0.403 | 0.351 |

How to read this:

- **The public questions were written by an AI agent and await human review**, their gold lists are
  incomplete, and there are 36 of them. The numbers show that ranked search returns something useful where word
  mode returns nothing. They do not show how good it is for real readers.
- Of the 36 questions, 12 share no content word with their gold ayat. Ranked search finds none of them, like
  any lexical search. On the other 24 its Hit@10 is 0.833.
- Ranked search and the evaluation baseline are not shown to differ.
- The golden and modern sets are built from words, so they are regression checks, not measures of quality. An
  expected miss counts against the ayat its author wanted. Word mode's results are in mushaf order, so its
  rank-based values only say that the first results are right. The golden and modern differences are small and
  most of their intervals touch or contain 0: ranking does **not** solve modern spelling.
- Several metrics and sets are compared without correction for multiple comparisons.

## Modern-spelling reference set

[`golden/modern-spelling.json`](golden/modern-spelling.json): 99 queries in modern (imla'i) spelling, with the
ayat a reader who types them wants. It is a **target** for a spelling-aware search, not a description of word mode,
which finds 0 ayat for السماوات, a word that stands in 180. The modern-spelling mode is compared with all 99 entries by
`test_modern_reference_set` in [`tests/test_engine_spelling.py`](../tests/test_engine_spelling.py): 83 exact, 16 with
extra ayat, none with an expected ayah missing. The extra ayat are listed with reasons in [SPELLING.md](SPELLING.md). Queries, categories and reasons were written by an AI agent and
await human review; the expected values are computed and recomputed by `ModernSpellingSetTests`.

| Field | Meaning |
|---|---|
| `id`, `query`, `mode` | `word` (one word) or `phrase` (consecutive words) |
| `category`, `reason` | what the entry tests, and why it is there |
| `flags` | spelling facts of this query that the general rules may not assume (below) |
| `pair_with` | for an ambiguous pair: the other query. The two must share no word form |
| `expected_ayat`, `expected_refs` | number of ayat, and all references in mushaf order |
| `forms` | the distinct verbatim words matched, so that a reader can check the entry by eye |

Categories: dagger-alef 23, ambiguous-pair 18, phrase 12, negative 9, alef-omitted-in-modern-spelling 7,
waw-for-alef 5, letter-count 5, ya-for-alef 4, small-letters 4, hamza-madda 4, hamza-seat 4, open-teh 4.

**Matcher rules** (`modern_word_regex`, `modern_hits` in the test file). No engine module is used, and the set was
made without reading [`spelling.py`](spelling.py). The verbatim word is read with its vowels; it must match as a whole, so
an attached particle, article or suffix is another word:

- ا = ا or ٱ, a dagger alef, و directly followed by a dagger alef, or (not at the end) ى directly followed by one;
- a dagger alef must be read as ا. It may be skipped only with the flag `omitted-alef`, for words that modern
  spelling itself writes without the alef (الرحمن, هذا). This is what keeps ملك and مالك apart;
- final ى = ى that is bare after a fatha; ي = any other ى, ي, or a small yeh. With the flag `final-alef-for-ya`,
  final ى may also be a plain ا;
- any hamza letter = any hamza letter or sign, whatever its seat; آ = hamza + long a. A hamza is never skipped;
- ة = ة; with the flag `open-teh` also ت;
- لل = two lams, or one lam with a shadda; و and ن may be the small letters U+06E5 and U+06E8;
- a letter carrying U+06DF is silent and may be read or skipped (مائة and مئة both match);
- the small waw U+06E5 and small yeh U+06E6 may be read or skipped: داود needs the small waw of the text skipped,
  because modern spelling leaves it out. The small high yeh U+06E7 and small noon U+06E8 are never skipped;
- vowels, shadda, madd, pause signs and tatweel are skipped; يا is joined to the next word.

Limits: homographs stay together (سنة is year, practice and slumber); the two places where الأيكة is written
without its first alef (26:176, 38:13) are not covered by any rule, so the word was left out of the set;
typing habits such as ه for ة are negatives by decision.

**Second set.** [`golden/modern-spelling-2.json`](golden/modern-spelling-2.json) has 84 more queries (N01 to N84) with the same fields, matcher
and definition; set 1 is unchanged. One field is new: `also` lists places the matcher cannot see because the text leaves letters
out or joins words (المنادي for ٱلْمُنَادِ in 50:41). Expected = matcher + `also`. These places are **judgements of an AI agent**, not
computed; `ModernSpellingSet2Tests` recomputes the rest and checks that each listed form stands verbatim at each place. The set was
committed before the rules it tests, but its author had read [`spelling.py`](spelling.py), unlike the author of set 1. Results and doubtful
entries: [SPELLING.md](SPELLING.md). The evaluation above uses set 1 only.

**Doubtful entries, for a human linguist** (listed by the independent reviewer; the entries are unchanged):

| Entry | Expected ayat | Question |
|---|---:|---|
| M79 ملاك | 0 | Is a negative right, or does a reader who types it want the word for angel, which the text writes without the long alef? |
| M86 الحياه | 0 | ه for ة is common in typing. Should a spelling-aware search accept it? |
| M77 علي | 16 | Many people type final ي for ى, and then mean على. Is the strict reading the wanted one? |
| M56 الرحمان | 45 | Not the standard modern spelling. Should it count as a spelling variant at all? |
| M60 سنة | 17 | Merged homographs: year, practice, slumber |
| M61 ملك | 31 | Merged homographs: angel, king, dominion |
| M63 علم | 58 | Merged homographs: knew, taught, knowledge |
| M40 آمنوا | 254 | Merged homographs: the perfect (they believed) and the imperative (believe) |

**Found with this set:** the golden entry for إبراهيم (G40) names ابرهيم as the query that finds it instead, and that finds
40 ayat. The text has the word in 52: in the other 12 every occurrence is written with a small high yeh,
which the normalisation removes. The golden value is right for its query, but it is not the whole word.

Quran words on this page are from Tanzil Quran Text (Uthmani, version 1.1), Tanzil Project, CC BY 3.0, https://tanzil.net,
and are not covered by the engine's MIT licence.
