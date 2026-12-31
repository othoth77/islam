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
| Second modern-spelling set recomputed from the XML, and the 17 of its 84 entries whose answer differs, pinned | `tests/test_engine_quality.py` `ModernSpellingSet2Tests` and `tests/test_engine_spelling.py` |
| Golden patterns correspond to their queries (second, category-based normaliser) | `test_patterns_correspond_to_their_queries` |
| Documents name the current normalisation version | `test_documents_name_the_current_normalisation_version` |
| Heuristic affix mode labelled (envelope and rows), separate, superset of word mode, measured against hand labels | `AffixHeuristicTests` |
| Statistics equal independent counts (6,236 ayat, 77,433 words, 4,379 marks, 325,386 letters, metadata, word frequency at both levels, every figure in STATISTICS.md) | `tests/test_engine_stats.py` |

`ModernSpellingSetTests` (5 tests, same file as the golden set) recomputes the modern-spelling reference set from the verbatim
words. The set is a target written by an AI agent and awaits human review. Word mode does not reach it.
`test_modern_reference_set` in `tests/test_engine_spelling.py` compares `engine.spelling` with all 99 entries: 83 are
exact, 16 have extra ayat (pinned, with the reason), none misses an ayah.

## Tests of the separate modes and of source evidence

| File | What is tested |
|---|---|
| [`tests/test_engine_spelling.py`](../tests/test_engine_spelling.py) (34 tests) | Modern spelling: expected ayat computed from the XML, superset of word and phrase mode, words that must stay apart, pinned over-matching figures, its validator |
| [`tests/test_engine_search_modes.py`](../tests/test_engine_search_modes.py) (5 tests) | A mode without an implementation is refused; the hamza level is set per word, also across separators; one limit and offset check for all modes |
| [`tests/test_engine_rank.py`](../tests/test_engine_rank.py) (18 tests) | Order, scores and labels of ranked search, and its validator |
| [`tests/test_engine_family.py`](../tests/test_engine_family.py) (22 tests) | Family search: related forms, particles told from root letters, scores recomputed, and its validator against every changed value |
| [`tests/test_engine_eval_metrics.py`](../tests/test_engine_eval_metrics.py) (10 tests) | The evaluation metrics against hand-computed cases, the comparison tool, a quality floor for family search on the public questions, and the folder guard of the evaluation scripts. The only test file that loads evaluation scripts, by path |
| [`tests/test_engine_provenance.py`](../tests/test_engine_provenance.py) (35 tests) | Every copy of an ayah compared with the pinned XML; a changed copy gives `FAILED` |

## API and assistant tests (P5)

[`tests/test_engine_api.py`](../tests/test_engine_api.py) starts the server in the test process on a free loopback port.

| Acceptance criterion | Tests (class `ApiServerTests` unless named) |
|---|---|
| Each route returns verbatim ayat with reference and sha256 | `test_search_word_counts_and_verbatim`, `test_ayah_route`, `test_surah_route`, `test_health` |
| The assistant only cites: no free text, also for hostile questions | `test_assistant_never_adds_free_text`, `test_answer_strings_are_verbatim_or_derived_tokens`, `test_adversarial_questions_stay_cite_only` |
| Altered text, spans or index: the answer is withheld | `test_api_withholds_a_tampered_response`, `test_tampered_index_after_startup_is_withheld`, `test_replaced_index_file_is_refused` |
| New routes: surah list without Quran text, ranges, counts | `test_surahs_route_has_metadata_and_no_quran_text`, `test_surah_range`, `test_surah_range_refusals`, `test_stats_route`, `test_stats_are_computed_once_and_withheld_when_wrong`, `test_new_routes_share_the_request_checks` |
| `/openapi.json` describes real answers and the enforced limits | `test_openapi_describes_real_responses`, `test_openapi_parameters_are_the_enforced_ones`, `test_openapi_has_no_quran_text` |
| One error table, the same in code and API.md | `test_error_table`, `test_api_md_lists_the_routes_parameters_and_errors` (`DocumentationTests`) |
| Counts fit the results; unknown modes are rejected | `test_counts_must_fit_the_results`, `test_assistant_must_not_drop_ayat_silently`, `test_unknown_search_mode_is_never_word_search`, `test_optional_search_mode_uses_its_own_validator` |
| Bad input is a client error, never a crash or a leak | `test_bad_inputs`, `test_malformed_request_line_gets_json`, `test_internal_errors_do_not_leak` |
| Cost, connection and time limits | `test_exact_mode_cost_bounds`, `test_expensive_requests_are_bounded`, `test_connection_limit`, `test_connection_deadline_is_total` |
| The log never holds the search text | `test_log_has_no_query_and_names_internal_errors_by_type_only` |
| Loopback only; Host and cross-site checks; headers | `BindTests`, `test_host_header_allowlist`, `test_cross_site_browser_requests_refused`, `test_security_headers` |
| A signal finishes accepted requests | `ShutdownTests` |
| The example in API.md equals the source | `DocumentationTests` |

## Where the reference counts come from

«يعقلون» 22 and «تعقلون» 24 are numbers of ayat containing the word as a whole word, after
normalisation. They were first measured in the 2026-12-20 Quran study (counting word tokens in the same
canonical file) and are given in the owner's mission brief. They are recomputed here, not copied: if the
source or the rules change, the test fails.

## Known limits (reported, not hidden)

- In word, phrase, prefix and exact mode the Uthmani rasm is not converted to modern spelling, so «السموات» (modern) does not match «ٱلسَّمَـٰوَٰتِ»
  (normalised «السموت»). Use `engine.spelling` (derived, limits in [`SPELLING.md`](SPELLING.md)) or type the Uthmani rasm; [QUALITY.md](QUALITY.md#expected-misses-recorded-not-hidden) lists examples.
- A query word without hamza is hamza-insensitive by design: «ما» also finds «ماء» (918 ayat), «الله» also
  finds the interrogative «ءَآللَّهُ» (27:59). Type the hamza to match it exactly.
- The hamza-preserving level ignores the seat of the hamza, so «إن» and «أن» are the same query
  (1,351 ayat), as are «سئل» and «سأل». Use exact mode to distinguish seats.
- Exact mode with a one-letter query scans most of the text (2–3 s). The API refuses it (at least 2 letters, at most 1,000
  candidate ayat); the command line does not.
- `prefix` matches word beginnings only; it does not strip attached particles (و، ف، ب، ل، ال).
  Results are lexical, not root-based.

## Security tests of the scripts

[`tests/test_security_hardening.py`](../tests/test_security_hardening.py) (23 tests, no network: every download is a fake) covers bounded retries, https only and the
size limit in `verify_upstream.py`, the importer's refusal to delete folders it did not write, relative backup folders, and
the limits of the example systemd unit.

## Backup tests

[`tests/test_backup.py`](../tests/test_backup.py) covers `scripts/backup.py`: create, verify, restore, and refusal of
damaged, incomplete or misplaced backups, on synthetic repositories.

## Tests that have not run

Postponed tests are listed in [deferred-tests.md](../audits/2026-12-23/build-round/deferred-tests.md). They count as not run.
