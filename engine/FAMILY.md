# Family search (`mode=family`)

Ranked search that finds a word and its related forms: a query with «صبر» also finds «الصابرين». Code: [family.py](family.py). It is a
separate, optional mode. `word`, `phrase`, `prefix`, `exact`, `modern` and `ranked` are unchanged, and so are the index and its lock.

```bash
python3 -m engine.family "ما جزاء الصابرين؟" --limit 5
curl 'http://127.0.0.1:8723/search?mode=family&q=...'
```

**Derived, not scholarship.** An AI agent wrote the rules. No linguist has reviewed them. The mode has no dictionary, no roots and
no idea of meaning. The ayah itself is always verbatim.

## How it works

1. Each word of the text is rewritten in modern spelling, for comparison only.
2. Words are compared at three levels. Each match says which one found it (`how`).

| `how` | What is compared | Example for «صبر» |
|---|---|---|
| `word` | the word without vowels and hamza | صبر |
| `stem` | after attached particles and one common ending are taken off | بالصبر, صبروا, واصبر |
| `skeleton` | the consonants of the stem, without the long vowels inside it | الصابرين, صبّار |

3. The score is BM25 (k1 1.2, b 0.2) added over the three levels. A closer form matches at more levels and so counts more.
4. Question and framing words (ما, هل, قصة, حكم, ...) are left out and listed in `ignored_words`, unless the query has nothing else.

The verbatim text is vowelled, and that decides what is a particle: كِتَاب keeps its first letter because the particle is كَ; أَلْوَاح keeps
its first two because the article starts with alef wasla; لِبَاسٌ keeps its lam because a preposition would not leave that ending. A particle is
taken off only if the rest is a stem that the text also has without doubt. A query has no vowels, so its word gets the stem that
it has in the text. A word typed as the mushaf writes it («الصلوة») is first read as its modern form. Most other
spellings of a single word that `modern` mode accepts («يدعو», «الرحمان») are accepted at the `word` level. Not accepted: the letters of the
mushaf where they spell another word of the text (القيمة for ٱلْقِيَـٰمَة, unless pasted with its small alef),
and an omitted ending if the same form also stands without one («دعائي» misses دُعَآءِ in 14:40).

`validate_family` recomputes the whole answer from the verified text, without the index, and compares every value. It shares the rules with
the search, so it shows that an answer follows the rules, not that the rules are good.

## Measured (2026-12-31)

Share of queries with a relevant ayah among the first ten (Hit@10):

| Query set | n | `ranked` | `family` |
|---|---:|---:|---:|
| Qur'an QA 2023, train + dev (used for choices) | 169 | 0.34 | 0.63 |
| Qur'an QA 2023, test | 44 | 0.27 | 0.57 |
| `public` questions | 36 | 0.56 | 0.78 |
| Paragraphs in everyday language | 32 | 0.00 | 0.16 |
| `golden` word lookups | 44 | 0.84 | 1.00 |
| `modern` spelling lookups | 90 | 0.43 | 0.99 |

- The numbers k1, b, the levels and the word list were chosen on the Qur'an QA 2023 train and dev questions. The test questions never
  decided a choice, but they were measured several times during the work, so they are not a fully unseen test.
- The rules about vowels were changed after looking at word families (كتاب, فتح, لباس), not at questions.
- The public and paragraph questions were written by AI and await human review. Their gold lists are incomplete.
- `modern` and `golden` are word lookups, not questions.
- Paragraphs in everyday language share few words with the text. This mode helps little there; that needs meaning search.
- The Qur'an QA data (CC BY-NC-ND 4.0) stays local; only these totals are published. The first two rows can therefore not be repeated from
  this repository alone, and neither can the paragraphs, which are not in it. The other three can: `python3 -m engine.eval.compare --a ranked --b family`.

Cost: the API needs about 2 s more to start and 35 MiB more memory, for the two word tables (the index's and the verified text's). A
query takes about 7 ms with ten results, and 25-30 ms through the API with a hundred (48 ms for «الله»).

## Known limits

- It joins unrelated words that share letters: «ولد» also finds «والدين», «بنين» also finds «بنان».
- It misses forms whose consonants change: قال and يقولون, اتّقى and وقى, and many broken plurals.
- `total_ayat` counts ayat with any related form of any query word. Never quote it as a word count; use `word` mode or `/stats` for that.
- A noun in ة does not find its forms with a pronoun: «رحمة» misses «رحمته», «صلاة» misses «صلاتهم». Endings for them were tried and
  lowered the result on the public questions.
- Three letters must stay, so short words are nearly untouched: «رب» misses «ربك» and «ربهم», «جنة» misses «جنات», «أب» finds nothing.
- A vocative يا joined to its word is not understood: «ياقوم», «يابني» find other words. Write «يا قوم», «يا بني».
- A hamza before a pronoun changes its letter with the case, and the forms are not joined: «نساءكم» misses «نساؤكم».
- Without its sign a hamza can make two words equal: «أينا» also finds «أئنا».
- At the `word` level a few words still match another word that the mushaf writes with the same letters, if the typed one stands in the
  text only with an article or not at all: «قرون» finds قَـٰرُون, «عقبة» finds عَـٰقِبَة, «جملة» finds جِمَـٰلَتٌ. «امرؤ» also finds أُمِرُوٓا۟.
- Of the 18,993 word forms of the text, 16 (in 18 ayat) do not find themselves when pasted, such as يَبْنَؤُمَّ and ٱلْمَوْءُۥدَةُ.
- Some stems are plainly wrong: «كلمة» also finds «كلما», «فرعون» finds «فرعها», «مالك» finds «مال», «والديه» finds «لديه».

## Other tools looked at

| Tool | Licence | Decision |
|---|---|---|
| Snowball Arabic stemmer 3.2.1 | BSD-3-Clause | measured in place of our stem in the first prototype, on the tuning questions: nDCG@10 0.168 against 0.194. Not used |
| Pseudo relevance feedback, scores from neighbouring ayat | our own trial code | no clear gain. Not used |
| Quranic Arabic Corpus, dictionaries of roots | GPL or unclear | not used, as the owner decided earlier |
