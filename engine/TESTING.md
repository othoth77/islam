# Testing

```bash
python3 -m unittest tests.test_engine -v      # engine tests only
python3 -m unittest discover -s tests -v      # all repository tests (validators + engine)
python3 -m engine.build_index --check         # reproducibility against the lock
```

## Engine tests ([`tests/test_engine.py`](../tests/test_engine.py))

| Acceptance criterion | Test |
|---|---|
| Source integrity and pinned sha256 | `test_source_sha256_is_the_pinned_value`, `test_refuses_modified_source` |
| 114 surahs, 6,236 ayat | `test_counts_114_and_6236` |
| No missing, duplicated or reordered ayah | `test_no_duplicate_or_missing_ayah` |
| Index text equals the source, ayah by ayah, with sha256 | `test_every_ayah_verbatim_and_hashed` (cross-checked with an independent regex parser, not ElementTree) |
| Round trip: tokens rebuild every ayah; spans point into the verbatim text | `test_token_round_trip_rebuilds_every_ayah`, `test_normalised_index_matches_tokens` |
| Search hit -> original ayah | `test_search_hit_maps_back_to_original` |
| Reference counts «يعقلون» 22, «تعقلون» 24 | `test_reference_counts` |
| Reproducible build, equal to the lock | `test_rebuild_is_identical_and_matches_lock` |
| Build never modifies sources, never writes into the repository outside `build/` | `test_build_does_not_modify_sources`, `test_refuses_to_write_into_repository_outside_build` |
| Index from another source or rule version refused | `test_index_from_other_source_is_refused` |
| FTS syntax in a query is not interpreted | `test_fts_syntax_is_not_interpreted` |
| Diacritised query == plain query | `test_diacritised_query_equals_plain_query` |
| Why the derived index exists (raw Uthmani FTS5 finds nothing) | `test_raw_uthmani_is_not_searchable_without_normalisation` |
| MIT, no GPL/QAC material, standard library only, build output never committed | `LicenceTests` |

## Where the reference counts come from

«يعقلون» 22 and «تعقلون» 24 are numbers of ayat containing the word as a whole word, after
normalisation. They were first measured in the 2026-12-20 Quran study (counting word tokens in the same
canonical file) and are given in the owner's mission brief. They are recomputed here, not copied: if the
source or the rules change, the test fails.

## Known limits (reported, not hidden)

- Uthmani rasm is not converted to modern spelling, so «السموات» (modern) does not match «ٱلسَّمَـٰوَٰتِ»
  (normalised «السموت»). Query in Uthmani rasm or use `prefix`/`exact`.
- `prefix` matches word beginnings only; it does not strip attached particles (و، ف، ب، ل، ال).
  Results are lexical, not root-based.
