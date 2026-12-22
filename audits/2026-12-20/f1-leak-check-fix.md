# F1 fix: the leak check reads what git stores or would add (2026-12-20)

The owner approved fixing finding F1 in PR #2. F1: `check_leaks` in `scripts/check_sources.py` walked the whole
working tree, gitignored files included. A local `python3 -m engine.build_index` writes the gitignored
`build/quran-index.sqlite`, which holds the Quran in the engine's normalised spelling. Tafsir works quote that text,
so check_sources reported 1,119 false "letter passages from quarantined works". Clean clones (CI) were never
affected.

The owner's requirements:
1. Scan tracked files and skip local build outputs that git ignores.
2. Exclude no tracked folder or file that could hold forbidden content.
3. Add a test proving a derived local database raises no false alarm.
4. Add a negative test: text from the 27 quarantined works in a tracked file must fail.
5. Run full Local CI.
6. Get an independent review.
7. Recheck #2–#7 after the base moves.
8. Update the evidence.

Nothing under `quran/`, `sources/` or the licence files changed. Nothing was merged, tagged or released.

**Correction (2026-12-21).** A later review of the whole stack showed that reading blobs closes the hidden-copy cases
only for UTF-8 text. A quarantined text committed as UTF-16 and hidden with skip-worktree behind a harmless working
copy still passes check_sources in that checkout; a fresh clone, as in CI, catches it. File names are not scanned
either. Both were fixed later on #2 (`df7fee8`, `45d8a02`), with a related
gap for UTF-16 without a byte-order mark: see [merge-readiness.md](merge-readiness.md). The review rounds and tests below
are for the commits they name, before those fixes.

## Commits on PR #2 (`v1-trust-audit`)

| Commit | Content |
|---|---|
| `a5846f6` | `check_leaks` reads `git ls-files --cached` only. Tests: an ignored sqlite database holding quarantined text raises no leak alarm and fails once force-added; an excerpt of each of the 27 quarantined works in its own tracked file, across seven folders including `build/`, is reported for every work. |
| `0e40d73` | Review fixes (below). New `leak_check_files()`. |
| `bfb2fc0` | Review nits: stronger assertions, a HEAD-gitlink test, attribute tokens only, a CHANGELOG sentence. |

What the leak check reads at `bfb2fc0`:
- every blob in `HEAD` and in the index, read from the object store with `git cat-file --batch`;
- the working copy of every indexed file;
- every untracked file that git does not ignore (`git ls-files --others --exclude-standard`).

That last item was asked for by the #2 session. Its tamper harness writes untracked files, and an un-added file is
one `git add` away from a commit. The owner's requirement 2 also points this way. So "tracked" was widened to
"tracked or addable". Files git ignores are still not read, which is the F1 fix itself.

These are errors (fail closed):
- any git failure, or an object that cannot be read;
- an empty index;
- a submodule (gitlink) in the index or in `HEAD`;
- a `.gitattributes` or `info/attributes` line that sets `working-tree-encoding`, `filter` or `ident`.

## Tests

`tests/test_validators.py` on `bfb2fc0` holds 91 tests, all OK. The F1 tests are:

| Test | Proves |
|---|---|
| `test_leak_check_ignores_local_build_outputs` | An ignored sqlite database and manifest holding quarantined text raise no leak alarm. The same text in an untracked, non-ignored file is reported by the leak check itself. The database is reported once force-added. |
| `test_quarantined_text_in_a_tracked_file_fails` | On the real repository, an excerpt of each of the 27 quarantined works (as last published) in its own tracked file is reported, per file, in `audits/`, `docs/`, `engine/`, `quran/`, `sources/`, `build/` and the top level. |
| `test_leak_hidden_by_working_tree_encoding_fails` | Covers `working-tree-encoding=UTF-16LE`: git stores UTF-8 Arabic, and the working copy is bytes below 0x80. The blob is read, and the attribute is refused. |
| `test_leak_staged_but_gone_from_working_copy_fails` | A staged leak whose working copy is deleted, cleaned, or marked skip-worktree. |
| `test_leak_committed_then_unstaged_fails` | A leak in `HEAD` after `git rm --cached` and an ignore rule. |
| `test_leak_check_refuses_submodules` | A gitlink in the index, and in `HEAD` only. |
| `test_leak_check_with_empty_index_fails` | Nothing tracked is an error. |
| `test_attribute_check_reads_attributes_not_path_patterns` | `filter.md -text` and similar lines are not errors; `-filter`, `!ident` and `[attr]` macros are. |

The earlier leak tests (entities, invisible characters, markup, letter variants, split files, and so on) were left
as they were. They write untracked files.

PR #3 adds `test_built_index_raises_no_leak_alarm` to `tests/test_engine.py`. It builds the real index with
`python3 -m engine.build_index` into the gitignored `build/` of a clone of `HEAD`. check_sources passes. Once the
index is force-added, check_sources fails with the leak check's own message.

**Mutation evidence.** Each mutation is a temporary edit of `check_sources.py`, restored afterwards. These were run
by the author and by the reviewer.

| Mutation | Result |
|---|---|
| old `check_leaks` (100549a) | the ignored-database test fails (`build/quran-index.sqlite: 361 letter passages`) |
| `--cached` only (a5846f6 logic) | 13 failures, counting subtests: 9 earlier leak tests (12 failures) and the ignored-database test |
| scan nothing / skip `audits/` / skip `build/` / skip `quran/` / skip top-level files | the 27-works test fails |
| do not read index blobs | the staged test fails (3 cases) |
| do not read `HEAD` blobs | the committed-then-unstaged test fails |
| attribute check off | the UTF-16LE test fails |
| empty-index check off | its test fails |
| gitlink check off (index / `HEAD`) | the submodule test fails |
| skip `.sqlite` files | the ignored-database test fails |

The reviewer's bypass script, adapted to `0e40d73`:
- E0, a plain committed leak in a fresh clone: exit 1, `audits/leak.md: 278 letter passages`.
- E1, UTF-16LE working-tree-encoding in a fresh clone: exit 1. At `a5846f6` it exited 0 with 0 errors.
- E2, staged then deleted: exit 1.
- E3, staged then cleaned: exit 1.
- E4, not a git repository: exit 1.

On the real repository, check_sources takes 15.1 s at `a5846f6` and 15.6 s at `0e40d73`, with 0 errors. In the
engine worktree that still holds a real built index under `build/`, it passes too; before the fix, that same tree
reported 1,119 passages.

## Independent review

All rounds were done by one agent that did not write the change. It used scratch clones under the shared heavy lock.

1. **`a5846f6`: CHANGES REQUESTED.**
   - (1, medium-high, older than F1) The check read the working-tree file, not the blob git publishes. With
     `working-tree-encoding=UTF-16LE`, quarantined text was committed and served as UTF-8 Arabic while check_sources
     exited 0 on a fresh, CI-like clone. Locally, a staged leak whose working copy was deleted or cleaned also
     passed, as did skip-worktree and filters.
   - (2) The force-added-database assertion was satisfied by another rule.
   - (3) Tracked paths missing on disk were skipped silently.
   - (4) An empty index passed.
   - Confirmed sound: fail-closed on git failure, odd path bytes, symlinks, `ISLAM_ROOT` in a parent repository, and
     the CI checkout with `fetch-depth: 0`.
2. **`0e40d73`: APPROVE WITH NITS.** All earlier findings fixed, and no new bypass. Checked: `cat-file` parsing,
   `ISLAM_ROOT` as a subdirectory, unborn `HEAD` failing closed, cost. Nits:
   - the untracked assertion was satisfied by the letter-budget rule;
   - the HEAD-gitlink branch was untested;
   - the attribute regex matched path patterns (an error, not a miss);
   - an untracked nested repository is not read (INFO: once added it is a gitlink and refused);
   - a CHANGELOG sentence was broken.
3. **`bfb2fc0`: APPROVE.** All addressed nits confirmed by mutation. Two open items, not fixed so as not to move #2
   again:
   - Optional: the attribute test does not pin the skipping of the first token. Lines such as `filter -text` would.
   - INFO: a quoted pattern containing spaces can cause a false positive, which fails closed.

## Local CI on PR #2

The harness is unchanged (`lci-islam.sh`, sha256 `abf74cd1…`). Each run used a fresh clone from GitHub and recorded
the SHA before and after. It waited for the shared heavy lock and the gate (I/O pressure and free memory).

| Head | Tests | Result | Log |
|---|---|---|---|
| `a5846f6` | 85 | all 12 checks PASS; release gate G1–G7 PASS, G8 BLOCKED | [pr2-a5846f6.log](local-ci/merge-readiness/pr2-a5846f6.log) |
| `0e40d73` | 90 | all 12 checks PASS (its container `verify_upstream_online` resolved 27/27); **release gate G1 FAIL** | [pr2-0e40d73.log](local-ci/merge-readiness/pr2-0e40d73.log) |
| `bfb2fc0` (final) | 91 | all 12 checks PASS, `origin_sha_match` PASS; release gate G1–G7 PASS, **G8 BLOCKED** | [pr2-bfb2fc0.log](local-ci/merge-readiness/pr2-bfb2fc0.log) |

On `0e40d73`, the release gate's own run of `verify_upstream.py` on the host resolved 26 of 27 quarantined works'
pinned evidence: a network fetch failed. The gate failed closed and the harness recorded FAIL. The run is kept as it
is and is not counted as a pass. That head was superseded by `bfb2fc0`, whose run passes.

G8 stays BLOCKED: GitHub Actions has not run a job (billing lock). Local CI is not GitHub CI.
