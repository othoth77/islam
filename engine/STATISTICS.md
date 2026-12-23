# Statistics (P3)

[`stats.py`](stats.py) computes counts from the derived index. Nothing is estimated or copied from
elsewhere. Every figure on this page is recomputed by
[`tests/test_engine_stats.py`](../tests/test_engine_stats.py) from the XML files by an independent route
(regex parsing, space tokens, letters by Unicode properties, a category-based normaliser) and pinned
there, so a change to any of them fails the tests.

```bash
python3 -m engine.build_index                     # once
python3 -m engine.stats                           # JSON on stdout (top 100 word forms)
python3 -m engine.stats --top 20 --out build/quran-stats.json
```

## Definitions

| Term | Definition |
|---|---|
| ayah | An `<aya>` of the canonical XML. The basmala before surahs (an XML attribute) is not an ayah and is not counted; 1:1 and 27:30 are ayat. |
| token | A run of non-space characters of the verbatim ayah. |
| word | A token with letters left after normalisation (`token.kind = 'word'`). |
| mark | A token made only of annotation signs: a standalone pause or sajdah mark (`kind = 'mark'`). |
| letter | A code point of the **verbatim** ayah in U+0621–U+063A, U+0641–U+064A or U+0671 (alef wasla); over the code points that occur in the text this equals Unicode category Lo named "ARABIC LETTER …". Letters with hamza (ء أ إ ؤ ئ) count once each. **Not counted:** hamza written as a combining sign U+0654/U+0655 (773 in the text, 772 of them on tatweel, e.g. شَيْـًٔا, ٱلْـَٔاخِرَةِ), vowel and annotation signs, the superscript (dagger) alef U+0670, small waw/yeh U+06E5/U+06E6, tatweel U+0640, spaces. This is a code-point rule chosen for reproducibility, not a count of pronounced hamzas: counting the 773 signs would give 326,159. |
| frequency | Occurrences of each normalised word form over all words, and the number of ayat containing it, at both levels of normalisation v4: `loose` (hamza-insensitive) and `strict` (hamza-preserving). Forms are search keys, not lemmas or roots: different words can share one form (see [QUALITY.md](QUALITY.md)). |
| revelation | Meccan/Medinan per surah as given by Tanzil `quran-data.xml` v1.0, copied unchanged into the index. It is Tanzil's classification, not a finding of this project. |

Other letter counts in circulation differ because they count the dagger alef, the small waw/yeh or
the hamza differently, or use another script edition. Compare only counts that use the same definition.

## Output

Deterministic JSON (`sort_keys`, fixed tie-break), with:

- `index`: `content_sha256` of the index it was computed from (recomputed from the tables; equal to
  [`index-lock.json`](index-lock.json)), source and metadata sha256, schema and normalisation versions;
- `definitions`, `totals`, `revelation`, `surahs` (114 rows), `word_frequency.loose` and `word_frequency.strict`;
- `notice`: what is Quran text and what is derived.

## Measured values (index content_sha256 `be4a1176…1934`, normalisation 4)

| Total | Value | Independent check in the test |
|---|---|---|
| Surahs | 114 | regex over the XML |
| Ayat | 6,236 | regex over the XML; per surah equal to the metadata `ayas` |
| Words | 77,433 | space tokens not made only of listed annotation code points |
| Standalone marks | 4,379 | same |
| Tokens | 81,812 | words + marks |
| Letters | 325,386 | Unicode category and name, not the module's character class |
| Distinct normalised word forms | 14,584 loose; 14,694 strict | category-based normaliser in the test; every form's occurrences and ayat equal |
| Forms occurring once | 8,516 loose; 8,613 strict | same |

| Revelation (Tanzil) | Surahs | Ayat | Words | Letters | Marks |
|---|---|---|---|---|---|
| Meccan | 86 | 4,613 | 47,440 | 196,964 | 2,356 |
| Medinan | 28 | 1,623 | 29,993 | 128,422 | 2,023 |

Examples: al-Fatiha 7 ayat, 29 words, 139 letters; al-Baqara 286 ayat, 6,117 words, 25,841 letters.
Most frequent loose forms: من 2,763 occurrences (2,023 ayat), الله 2,155 (1,567 ayat), ان 1,605
(1,352), في 1,185, ما 1,048. At the strict level: الله 2,153 (1,566 ayat; the interrogative ءَآللَّهُ
is a separate form), ءن 1,604 (1,351), ما 1,013 (890). Forms with attached particles (والله, بالله, لله)
are separate forms in these counts.

The independent normaliser in the statistics test found one engine bug, since fixed in engine/p1-core
(a177eed): in ٱمْرِئٍۭ (52:21) Unicode NFD places the small low meem U+06ED before the hamza sign, and the
strict seat rule kept the yeh (امريء instead of امرء). The engine and the independent normaliser now
agree on every token; a strict query امرئ finds 6 ayat including 52:21.

Quran words on this page are from Tanzil Quran Text (Uthmani, version 1.1), Tanzil Project, CC BY 3.0, https://tanzil.net,
and are not covered by the engine's MIT licence.
