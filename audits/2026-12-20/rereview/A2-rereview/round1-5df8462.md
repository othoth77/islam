# A2r: independent security re-review of othoth77/islam PR #2 (F1–F7)

- Reviewed: `9f930b8..20b5c36` (the fixes) and `20b5c36..5df8462` (evidence). Final head: `5df8462e1f121e3d9bba5e9012f2a3129b3a96fa`.
- Reviewer: A2r. I did not write any of the code under review.
- Work was done in a fresh clone `<clone>`. Each tamper ran in its own throwaway local clone under `/var/tmp/a2r-tamper/<scenario>`, which was deleted afterwards.
- The user's checkout was not touched. On GitHub I made only GET calls: no push, PR, comment or other write.
- At the end, `<clone>` is at 5df8462 with a clean tree. Python 3.14.4, standard library only.

## Scope check: the second diff touches only audits/

`git diff --stat 20b5c36 5df8462` lists six files, all under `audits/2026-12-20/`: README.md, local-ci/README.md, local-ci/harness/{c1_tamper.sh, lci-islam.sh, tamper_more.sh} and local-ci/run-20b5c36.log. **Confirmed:** no script, test, data or workflow file changed. The fixes reviewed below are therefore exactly the fixes in 20b5c36.

## Baseline at 5df8462

- unittest: 64 tests OK.
- validate_quran OK; validate_markdown: 168 files, 0 errors.
- check_sources: 35 entries, 132 files covered, 0 errors. check_duplicates: 0 duplicates.
- Rebuild of the generated files gives zero diff.
- `release_gate.py v1.0.0`:
  - G3–G7 PASS;
  - G8 FAIL: `commit 5df8462e1f12: failure` (Actions billing lock);
  - verdict: **BLOCKED**.

## Method

`harness.py <clone> scen.json` runs each scenario the same way:
1. Make a fresh clone at 5df8462.
2. Apply the tamper and commit it.
3. Run the CI steps of `validate.yml`: validate_quran; build_quran + `git diff`; validate_markdown; build_register + whole-tree diff and `git status`; check_sources; check_duplicates; unittest.

verify_upstream was left out of the harness. Offline and without the 158 MB cache it always fails on the 27 quarantined works, and it reads neither `last_published` nor editorial files.

- Results: `tamper-results.txt` (46 scenarios) and `tamper-results-2.txt` (2 scenarios).
- G8: `f3_demo.sh` → `f3-results.txt`. G6: `f5_test.py`.
- "Caught" means at least one CI step exits non-zero.

---

## F1 — last_published fingerprints checked against git: **FIXED** (one residual, low)

`check_last_published` in check_sources runs for every `quarantined` register entry. It does five things:
- refuses a shallow clone;
- requires `cat-file -e <commit>^{commit}`;
- requires the commit to equal the parent of the last commit that deleted the work's paths (`git log --diff-filter=D -1`);
- compares the recorded file set with `git ls-tree -r <commit> -- paths` (minus README files);
- hashes `git show <commit>:<path>` for every entry.

I checked all of it independently with my own script (not the project's): 166/166 hashes equal the git objects (113 at 23535ce, 45 at f09c6d4, 8 at 02dad7f). For all 27 works the recorded commit is the parent of the deleting commit, the file set equals the tree, and the register equals rights-assessments.

| # | Tamper (committed; register rebuilt unless noted) | Result |
|---|---|---|
| F1a | one hash zeroed in rights-assessments | CAUGHT: check_sources rc=1 `last_published sha256 wrong or file absent at 23535ce9b24c: aqeedah/texts/lumat-itiqad/vol-01.md` |
| F1a2 | one hex char changed in the register only, no rebuild | CAUGHT: rebuild diff rc=1; check_sources rc=1 (ibn-kathir vol-04) |
| F1b | commit set to af6a9d3, an older commit with an *identical* file | CAUGHT: check_sources `is not the last commit containing ['aqeedah/texts/lumat-itiqad'] (expected 23535ce9b24c)` |
| F1b2 | commit set to an existing unrelated commit (HEAD~1) | CAUGHT: check_sources (not the parent; `file set differs … 0 missing, 1 extra`) |
| F1b3 | commit set to a non-existent 40-hex value | CAUGHT: check_sources `is not in this repository's history` |
| F1c | one file dropped (ibn-kathir) | CAUGHT: check_sources `1 missing, 0 extra`; unittest `165 != 166` |
| F1d | one path renamed (vol-08 → vol-09), hash kept | CAUGHT: check_sources (set differs and file absent) |
| F1e | fake extra file added | CAUGHT: check_sources; unittest `167 != 166` |
| F1e2 | extra entry for an excluded README.md, with its *true* hash | CAUGHT: check_sources `0 missing, 1 extra`; unittest |
| F1f | last_published removed | CAUGHT: check_sources `quarantined but last_published … is missing`; unittest |
| F1g | quarantined → not-imported (an attempt to leave the "quarantined only" branch) | CAUGHT, but only by accident: build_register crashes with `KeyError: 'notes'` (content_status) |
| F1h | work removed from rights-assessments only | CAUGHT: build_register `REFUSED: lumat-itiqad has no entry`; unittest |
| F1i | work removed from openiti-works.json only | CAUGHT **only** by unittest `165 != 166`. check_sources rc=0 (34 entries) |
| F1j | work removed from both JSON files | CAUGHT **only** by unittest `165 != 166`. check_sources rc=0 |
| shallow | `git clone --depth 1`, then check_sources | CAUGHT: rc=1, 27 × `cannot be verified in a shallow clone`. (unittest still passes there.) |
| no .git | `git archive` export, then check_sources | CAUGHT: rc=1, 27 × `not in this repository's history` (fails closed) |
| **F1k** | **fingerprint laundering**: commit 1 re-adds `aqeedah/texts/lumat-itiqad/vol-01.md` with different text; commit 2 deletes it again; then `last_published` is pointed at commit 1 with the new hash | **NOT CAUGHT**: every CI step rc=0; unittest OK |

### New finding F1-R1 (LOW): the fingerprint record can be replaced by appending two commits

check_sources checks only that the record agrees with *the most recent* deletion. Anyone who can push can do two things:
- re-add a quarantined folder with arbitrary content, then delete it;
- re-point `last_published` at that new commit.

The original record is then gone and nothing fails. The original blobs remain in history, so the record can still be rebuilt. However, the control no longer guarantees that the recorded fingerprints are the ones that were published.

Related gap: no checker holds an independent list of the 27 quarantined works. F1i and F1j are caught only by the constant `166` in a test that the same PR can edit.

- Reproduce: scenario F1k in `scen.json` (`python3 harness.py <clone> scen.json F1k`).
- Fix, any of:
  - (a) Pin the expected `{work: commit}` map, or the three commits plus the count of 166, in a CODEOWNERS-protected test.
  - (b) Require that each work path was added exactly once in history: one `--diff-filter=A` commit for its files before the recorded commit, and none after the first deletion.
  - (c) Require the recorded commit to be an ancestor of a fixed baseline, for example the owner-decision commit `f48870c`.
- Also: verify `last_published` for any entry that carries it, whatever its `publication`, rather than relying on build_register crashing with a KeyError (F1g).

---

## F2 — quarantined text leaking back into the published tree: **PARTIALLY FIXED**

### What the fix adds

1. **Folder rule.** Every folder in a content directory must be in `SECTION_DIRS` or related to a published work folder.
2. **Letter budget.** Every file that is not a published, hash-locked work (editorial pages included) gets an Arabic-letter budget: 2,000 letters in content directories, 5,000 elsewhere. Only the range `U+0621–U+064A` is counted.

The README-only folder hole from the original F2 is closed, and so is a single large paste. Splitting, other encodings and undecodable bytes still get through.

### Tamper results

| # | Tamper | Result |
|---|---|---|
| F2a | the whole quarantined volume (lumat-itiqad vol-01, 14,588 letters) appended to editorial page `aqeedah/athari.md` | CAUGHT: check_sources `14941 Arabic letters (limit 2000…)` |
| F2b | a chunk appended to athari.md (my chunk was too large, so it went over the budget) | CAUGHT: `2203 Arabic letters` (see F2f for the under-budget case) |
| F2c | new depth-1 folder `hadith/extra/README.md` | CAUGHT: check_sources `unregistered folder: hadith/extra` |
| F2d | new top-level folder `texts/` | CAUGHT: `unexpected top-level entry: texts` plus the budget |
| F2k | non-.md file in a content dir (`aqeedah/texts/notes.txt`) | CAUGHT: `unregistered content file` plus the budget |
| F2l / F2l2 / F2l3 | a file, surah 115, or a nested folder inside the published Quran dirs (`quran/metadata`, `quran/surahs`), register rebuilt | CAUGHT by validate_quran (`unexpected file under quran/`, `115 surah files`) and unittest. **check_sources rc=0** (the file counts as covered by quran-hafs-uthmani, so it skips the budget) |
| F2m2 | symlinked dir `hadith/x -> ../aqeedah` | CAUGHT: `unregistered folder: hadith/x` |
| F2m3 | symlink inside `quran/metadata` | CAUGHT: validate_quran, validate_markdown, unittest |
| F2h | look-alike letters outside the counted range (ٱ ی ک ہ ۃ) | CAUGHT here (4,679 letters remain in range). A fuller substitution would not be caught; see F2g |
| F2i / F2j2 / F2j3 | UTF-16, or UTF-8 plus one 0xFF byte, in **.md** files (audits/, athari.md, tafsir/saadi/README.md) | CAUGHT by validate_markdown `not valid UTF-8` only. **check_sources rc=0** in every case |
| **F2e** | volume split into 4,500-letter files in a new nested folder `audits/2026-12-21/notes/` (4 files) | **NOT CAUGHT**: every step rc=0 |
| **F2f** | volume split to stay under 1,990 letters per file, appended to the 6 editorial pages and 3 hand-written READMEs (READMEs kept under 8 KB) | **NOT CAUGHT**: 14,375 of the 14,588 letters (98.5 %) in the published content directories; every step rc=0 |
| **F2g** | whole volume converted to Arabic presentation forms (U+FB50–U+FEFF, which render the same) and appended to `aqeedah/athari.md` | **NOT CAUGHT**: every step rc=0 |
| **F2g2** | the same in a new `audits/` .md file | **NOT CAUGHT** |
| **F2i2** | whole volume as UTF-16 in `audits/…/vol16.txt` | **NOT CAUGHT**: check_sources counts 0 letters (decode error → `n = 0`) |
| **F2j** | whole volume as UTF-8 plus one trailing 0xFF byte in `audits/…/vol.txt` | **NOT CAUGHT**: same fail-open |
| F2n | volume base64-encoded in audits/ | NOT CAUGHT (no letter count can catch an encoding; informational) |
| F2m | symlink in audits/ to a file outside the repo | NOT CAUGHT, but harmless: git stores only the target path, and no text leaks. check_sources does read the host file while counting |

### New findings under F2

- **F2-R1 (MEDIUM): undecodable files are counted as having 0 letters.** check_sources lines 295–298 catch the decode error with `except (UnicodeDecodeError, OSError): n = 0`, so the check fails open.
  - Effect: one stray byte, or UTF-16, bypasses the budget for any non-.md file anywhere outside the content dirs. GitHub still displays UTF-16 (with BOM) and lossy UTF-8 files as text.
  - Reproduce: `git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | iconv -t utf-16 > audits/2026-12-20/x.txt`, commit, then run `python3 scripts/check_sources.py` → rc=0.
  - Fix:
    - decode with `errors="replace"`, and also try UTF-16 or UTF-32 when a BOM is present;
    - or treat any undecodable file that is not on an explicit allow-list of binary files as an error.
- **F2-R2 (MEDIUM): only U+0621–U+064A is counted.** Presentation forms, alef wasla and Persian or Urdu letters are not counted, so the whole volume passes inside an editorial page and renders as readable Arabic.
  - Reproduce: `presforms.py` (scenario F2g).
  - Fix: apply `unicodedata.normalize("NFKC", …)` before counting, and count every Arabic block: U+0600–06FF, 0750–077F, 08A0–08FF, FB50–FDFF and FE70–FEFF.
- **F2-R3 (MEDIUM): the budget applies per file, and the number of files is not limited.**
  - Outside the content dirs: audits/, sources/, scripts/ and tests/ accept any number of 5,000-letter files in new nested folders (F2e). N7 was documented with a 128 KB cap per file; the effective limit is now unbounded.
  - Inside the content dirs: about 18,000 letters fit across the existing editorial pages and READMEs (F2f), so a short work fits entirely.
  - Fix, strongest first:
    - Content-based detection: build normalised word shingles (for example 8-grams) from the 166 `last_published` blobs, which check_sources already reads, and flag any tracked file, in any encoding, that shares more than N shingles. This also covers splitting and look-alike letters.
    - Alternatively, a total budget per directory tree and a hash manifest for the editorial pages.
    - Document the remaining residual in QUALITY_POLICY §4.
- **F2-R4 (LOW): files inside a published work's directory skip the budget in check_sources.** Through `covered`, any file under `quran/surahs` or `quran/metadata` counts as covered by quran-hafs-uthmani, and build_register regenerates its sha256 from the tree, so the "hash lock" is self-referential. Today only validate_quran catches such files, through its exact file list.
  - Fix: in check_sources, require that a published work's file set equals its recorded sha256 keys and that those keys come from a source that build_register does not regenerate, or apply the budget to files that are not `vol-*` or surah files.

---

## F3 — G8 depends only on the GitHub API: **PARTIALLY FIXED**

### What works

- The environment branch is gone: `GITHUB_ACTIONS=true GITHUB_WORKFLOW=validate GITHUB_RUN_ID=1` now gives `(False, 'commit 5df8462e1f12: failure')`.
- The query filters `check_name=validate&app_id=15368` in the URL, and checks `.app.id==15368` again in jq.
- The SHA comes from `git rev-parse HEAD` and is part of the API path, so a check run on another SHA of the same repo cannot satisfy it.
- No CLI argument other than `--skip-github` changes G8, and that one forces FAIL.

### New finding F3-R1 (MEDIUM): the repository queried comes from the environment or the local git remote

The path is `repos/{owner}/{repo}/…`, and gh fills those placeholders from `GH_REPO` or from the current directory's git remotes. `ISLAM_ROOT` (also an environment variable) chooses the directory, and therefore the HEAD and the remote.

`f3_demo.sh` shows this with read-only GETs. A public commit that has a successful `validate` check run from app 15368 (SchemaStore/schemastore@900a72c) stands in for a fork:

```
1. real repo, HEAD 5df8462:                        (False, 'commit 5df8462e1f12: failure')
2. ISLAM_ROOT=<copy> GH_REPO=SchemaStore/schemastore: (True,  'commit 900a72c47bc8: success')
3. no env var, only .git/config remote changed:    (True,  'commit 900a72c47bc8: success')
```

Realistic path: fork othoth77/islam. A fork is not billing-locked and shares every SHA. Run the unmodified `validate` workflow there; it genuinely succeeds on 5df8462. Then `GH_REPO=<fork> python3 scripts/release_gate.py v1.0.0`, or a clone whose `origin` is the fork, reports G8 PASS and **ALLOWED**.

I did not create a fork, because GitHub writes were not allowed. Step 2 shows the mechanism end to end.

The docstring claim "No environment variable can stand in for it" is false, and no unit test covers it. `test_g8_*` mock the runner, so they cannot see it.

**Fix:**
- Hard-code `repos/othoth77/islam/…`.
- Run gh with `GH_REPO` and `GH_HOST` removed from the environment, and pass `--hostname github.com`.
- Ignore `ISLAM_ROOT` in the gate, or require it to equal `git rev-parse --show-toplevel` of the script's own directory.
- Check `head_sha == sha` in the response.

### Other observations (LOW)

- **"Any success" wins.** `"success" in out.split(",")` passes if *any* `validate` run on the SHA succeeded, even when a later run failed.
- **Workflow not pinned.** A job named `validate` in *any* workflow file (for example a new `.github/workflows/x.yml` whose `validate` job just exits 0) produces a qualifying check run.
- Fix for both: resolve the check suite's workflow run (`/actions/runs?head_sha=…`), require `path == ".github/workflows/validate.yml"`, and use the latest run's conclusion. Branch protection's required check has the same name-only weakness.
- On a tag push, the gate runs inside the in-progress `validate` job, so its own check run reads "pending". G8 passes only if an earlier run on the same SHA succeeded. This is acceptable, but should be documented.

---

## F4 — legal_review "done" requires an existing review record: **PARTIALLY FIXED**

### What works

- **No register-only route.** build_register hard-codes `legal_review: "not-done"`, so a register-only edit is caught by the rebuild diff. Flipping a value therefore needs a change to build_register, which is code. I tested that route: I patched the project-editorial entry in build_register to emit `legal_review: done` plus `review_records.legal_review`, then rebuilt.
- **Quarantine fields block publication.** In F4g, flipping lumat-itiqad to published while it still has `quarantine_reason`/`last_published` is refused: `REFUSED: lumat-itiqad is marked published but still has quarantine_reason / last_published …`, plus check_sources and unittest.
- **A deliberate lift is still caught.** In F4h, the fields are deleted and the files restored. validate_markdown (broken generated link) and unittest (`165 != 166`) catch it, and G4 still blocks at the gate.

### Tamper results

| # | `review_records.legal_review` | check_sources | Whole CI |
|---|---|---|---|
| F4-none | missing | rc=1 `legal_review=done but no review record file` | CAUGHT |
| F4d | a directory (`audits/2026-12-20`) | rc=1 (same message) | CAUGHT |
| **F4a** | an **empty** file in the repo | rc=0 | **NOT CAUGHT** |
| **F4b** | **absolute path outside the repo** (`/etc/hostname`) | rc=0 | **NOT CAUGHT** |
| **F4c** | `../../../../etc/hostname` | rc=0 | **NOT CAUGHT** |
| **F4e** | an unrelated existing file (`README.md`) | rc=0 | **NOT CAUGHT** |
| **F4f** | `audits/2026-12-20/../../README.md` | rc=0 | **NOT CAUGHT** |

### New finding F4-R1 (MEDIUM, latent)

The check is `(ROOT / rec).is_file()`. `Path("/x") / "/etc/hostname"` discards ROOT, `..` is not resolved, and the content is never checked. G4 in release_gate does not look at the record at all; it relies on check_sources passing in G1.

The weakness is latent today, because a build_register code change is needed first. Once a legitimate pass-through of `legal_review` exists, though, this check is the only guard.

**Fix:**
- Resolve the path and require it to be inside a dedicated folder: `p = (ROOT / rec).resolve(); p.is_relative_to((ROOT / "audits/legal-reviews").resolve())`. Reject absolute paths and symlinks.
- Require a non-empty file with fields naming the work id, the reviewer, the date and the scope, and have G4 check the same thing.
- Owner action from the original F4 still applies: enforce CODEOWNERS review and add a tag ruleset.

---

## F5 — CHANGELOG heading exactly `## [1.0.0]`: **FIXED** (one LOW residual)

These run `release_gate.changelog_has` itself (`f5_test.py`):

| Input | G6 |
|---|---|
| `## [1.0.0] — 2026-12-20` | PASS |
| `- Planned for a later [1.0.0]: …` | fail |
| `## [1.0.0-rc]` | fail |
| `### [1.0.0]` | fail |
| `## 1.0.0` | fail |
| `## [1.0.01]` | fail |
| 4-space indented `    ## [1.0.0]` | fail |
| CRLF line ending | PASS |
| **inside a ``` fenced code block** | **PASS** |
| **inside a ~~~ fence** | **PASS** |
| **inside an HTML comment `<!-- … -->`** | **PASS** |
| inside `<details>` | PASS (renders as a heading, acceptable) |

The real CHANGELOG has the line `## [1.0.0] — Hafs-only trust baseline (release candidate; not tagged)`, and G6 PASSes on it.

**New finding F5-R1 (LOW):** a heading inside a fenced code block or an HTML comment satisfies G6. Fix: strip fenced blocks (```` ``` ```` and `~~~`) and `<!-- -->` comments before matching. Optionally, also require the heading to be the first `## [` heading in the file.

---

## F6 — Ibn Kathir fingerprints and commit: **FIXED**

Independent git checks:
- `git log --diff-filter=D -1 HEAD -- tafsir/ibn-kathir` gives `af6a9d3`, and `af6a9d3^` is `02dad7f`.
- The recorded `last_published.commit` is `02dad7f` (all 40 hex characters match).
- `git ls-tree -r 02dad7f -- tafsir/ibn-kathir`, minus README, equals the 8 recorded paths.
- All 8 hashes equal `sha256(git show 02dad7f:<path>)`. For example, vol-01 is `06a286bf…` at 02dad7f and `c9d43dc2…` at the old f09c6d4; the recorded value is `06a286bf…`.
- The register copy equals the rights-assessments copy.
- All other 26 works use the parent of their deleting commit.
- Tampering is caught: F1a2 (one ibn-kathir hash changed) and F1c/F1d (file dropped or renamed).

---

## F7 — every quarantined work requires a recorded legal review: **FIXED** (data)

All 27 `required_action` values, in both rights-assessments and the generated register, require a recorded legal review:
- 23 say "Legal review of this work recorded in the register (legal_review: done), then an owner decision to republish";
- tafsir-tabari, umdat-fiqh, tafsir-qurtubi and tafsir-ibn-kathir add "a recorded legal review is required before any classical work is republished; a transformation alone is not enough".

No test asserts this wording. In practice it is enforced by G4 together with build_register hard-coding `not-done`; see F4-R1 for the weakness of the record check. Informational: the file-level `note` still says "a recorded legal review **or written permission**", which is looser than the per-work text.

---

## Other observations (no severity)

- **F8 residual.** The new evidence in 5df8462 (`audits/2026-12-20/local-ci/`) redacts the host name. It still publishes internal tool and state names (`mlci-direct status`, image `localhost/mlci-py314-candidate:1222` with its image id) and `--user 1000:1000`. No secrets or home paths were found.
- **History.** All quarantined text stays publicly retrievable from git history at 23535ce, f09c6d4 and 02dad7f. The F1 design depends on that. Purging it would break F1, so this is an accepted design trade-off that should be stated in QUALITY_POLICY.

## Summary of verdicts

| Finding | Verdict | New findings |
|---|---|---|
| F1 | FIXED | F1-R1 LOW (record can be laundered by appending two commits; the only independent list of quarantined works is a PR-editable test constant) |
| F2 | PARTIALLY FIXED | F2-R1 MEDIUM (undecodable file = 0 letters), F2-R2 MEDIUM (presentation forms not counted), F2-R3 MEDIUM (per-file budget, unlimited files; whole short volume fits in the editorial pages), F2-R4 LOW |
| F3 | PARTIALLY FIXED | F3-R1 MEDIUM (GH_REPO, git remote or ISLAM_ROOT choose the repo queried; a fork's genuine success passes G8); LOW: any-success, workflow not pinned |
| F4 | PARTIALLY FIXED | F4-R1 MEDIUM (latent): empty, absolute, `..` or unrelated files are accepted as the review record |
| F5 | FIXED | F5-R1 LOW (heading inside a code fence or HTML comment) |
| F6 | FIXED | — |
| F7 | FIXED | — (wording not enforced by a test) |

No critical or high findings. Each bypass needs a committed change that a reviewer could see, or control of the environment of the person running the gate. The tag/release decision still depends on G8, and G8 today fails correctly on the real repository.

## Overall verdict: **REQUEST CHANGES**

Fix before any tag:
1. **F3-R1.** Pin the repository and host in G8, and ignore or validate `GH_REPO`, `GH_HOST` and `ISLAM_ROOT`. Pinning the workflow path and using the latest run is recommended.
2. **F4-R1.** Confine the record path to a review folder and require non-empty, structured content.
3. **F2-R1 and F2-R2.** Make the letter count fail closed on decode errors, and normalise with NFKC and count every Arabic block.
4. **F2-R3.** Either implement content-based matching against the 166 `last_published` blobs, or explicitly document the splitting residual in QUALITY_POLICY §4 and get owner acceptance.

F1-R1, F2-R4 and F5-R1 can be follow-ups.

## Files next to this report

- `harness.py`: tamper runner.
- `mkscen.py` → `scen.json` (46 scenarios); `scen2.json` (F4g, F4h).
- `ra.py`: JSON editor used by the scenarios.
- `presforms.py`: presentation-form converter.
- `split_fill.py`: under-budget splitter.
- `f3_demo.sh` → `f3-results.txt`.
- `f5_test.py`.
- `tamper-results.txt`, `tamper-results-2.txt`.
