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
| Index from another source or rule version refused | `test_index_from_other_source_or_version_is_refused` |
| Tampered ayah text refused on open (with or without a matching hash) | `test_tampered_ayah_text_is_refused`, `test_ayah_text_stored_as_blob_is_refused` |
| Tampered derived data refused by full verification | `test_tampered_derived_data_is_refused_by_full_verification` |
| Index opened read-only; paths with `#`/`?` | `test_index_is_opened_read_only`, `test_path_with_uri_characters` |
| No write through symbolic links; failed build keeps the previous index | `test_refuses_to_write_through_symlinks`, `test_failed_build_keeps_previous_index` |
| FTS tokenizer part of `content_sha256` | `test_fts_definition_is_part_of_the_content_digest` |
| Full Tanzil notice in the index | `test_index_carries_full_tanzil_notice` |
| FTS syntax in a query is not interpreted | `test_fts_syntax_is_not_interpreted` |
| Characters the FTS5 tokenizer drops never widen a query; a lone surrogate is a clean error | `test_characters_unknown_to_the_fts_tokenizer_do_not_widen_a_query`, `test_lone_surrogate_in_query_is_a_clean_error` |
| Diacritised query == plain query | `test_diacritised_query_equals_plain_query` |
| Phrase order, prefix spans, offset/limit, separators | `test_phrase_and_prefix`, `test_offset_and_limit`, `test_separators_in_query_split_words_like_the_index` |
| Hamza: «ماء» ≠ «ما» with hamza; «الآخرة» = «الاخرة»; level per word; composed hamza queries strict | `test_hamza_levels`, `test_word_levels_are_chosen_per_word`, `test_composed_hamza_queries_are_hamza_preserving` |
| Every strict form equals an independent derivation (seat + hamza sign → ء) | `test_strict_forms_never_keep_a_seat_before_a_hamza` |
| NFC and NFD queries give the same results (word and exact) | `test_queries_in_nfc_and_nfd_give_the_same_results` |
| Exact mode ignores only mark order/composition, matches whole letters | `test_exact_mode_ignores_only_mark_order`, `test_exact_matches_whole_letters_only` |
| Swapped ayah numbers, damaged FTS index, missing lock | `test_swapped_references_are_refused`, `test_damaged_fts_index_is_refused_by_full_verification`, `test_missing_lock_is_a_clean_error` |
| Hard-linked outputs replaced, not written through; mid-build error reported, no temp dir left | `test_hardlinked_outputs_are_replaced_not_written_through`, `test_mid_build_error_is_not_masked_and_leaves_no_temp_dir` |
| check_sources reports tracked files in `build/`/`__pycache__/`, and a git failure | `test_check_sources_reports_tracked_local_outputs` |
| Why the derived index exists (raw Uthmani FTS5 finds nothing) | `test_raw_uthmani_is_not_searchable_without_normalisation` |
| MIT, no GPL/QAC material, standard library only, build output never committed | `LicenceTests` |

## Quality and statistics tests (P2, P3)

| Acceptance criterion | Test |
|---|---|
| Golden queries: engine == independent regex computation over the XML == stored values; level per query word | `tests/test_engine_quality.py` `GoldenSearchTests` |
| Golden patterns correspond to their queries (second, category-based normaliser) | `test_patterns_correspond_to_their_queries` |
| Documents name the current normalisation version | `test_documents_name_the_current_normalisation_version` |
| Heuristic affix mode labelled (envelope and rows), separate, superset of word mode, measured against hand labels | `AffixHeuristicTests` |
| Statistics equal independent counts (6,236 ayat, 77,433 words, 4,379 marks, 325,386 letters, metadata, word frequency at both levels, every figure in STATISTICS.md) | `tests/test_engine_stats.py` |

## Where the reference counts come from

«يعقلون» 22 and «تعقلون» 24 are numbers of ayat containing the word as a whole word, after
normalisation. They were first measured in the 2026-12-20 Quran study (counting word tokens in the same
canonical file) and are given in the owner's mission brief. They are recomputed here, not copied: if the
source or the rules change, the test fails.

## Known limits (reported, not hidden)

- Uthmani rasm is not converted to modern spelling, so «السموات» (modern) does not match «ٱلسَّمَـٰوَٰتِ»
  (normalised «السموت»). Query in Uthmani rasm or use `prefix`/`exact`.
- A query word without hamza is hamza-insensitive by design: «ما» also finds «ماء» (918 ayat), «الله» also
  finds the interrogative «ءَآللَّهُ» (27:59). Type the hamza to match it exactly.
- The hamza-preserving level ignores the seat of the hamza, so «إن» and «أن» are the same query
  (1,351 ayat), as are «سئل» and «سأل». Use exact mode to distinguish seats.
- Exact mode with a one-letter query scans most of the text (2–3 s); callers exposing it (the API)
  should limit such queries.
- `prefix` matches word beginnings only; it does not strip attached particles (و، ف، ب، ل، ال).
  Results are lexical, not root-based.

## Backup tests

[`tests/test_backup.py`](../tests/test_backup.py) covers `scripts/backup.py`: create, verify, restore, and refusal of
damaged, incomplete or misplaced backups, on synthetic repositories.
