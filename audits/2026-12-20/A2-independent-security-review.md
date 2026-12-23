# A2 independent review: othoth77/islam @ 9f930b88e9740e4e6a40b7a1da97dc2f555283fa (PR #2, v1-trust-audit)

Reviewer: A2. Work was done in fresh clones `<agent-clone>` (tamper harness) and `<agent-clone>` (gate runs). The upstream cache is in `<agent-clone>`; all 27 files match `upstream_sha256`. The user's checkout and GitHub were only read; no `gh` write calls were made. Both clones were reset to 9f930b8 with a clean tree at the end.

Observation: the user's checkout `<repo>` shows ` M CHANGELOG.md`. A2 never wrote to that checkout, so this edit is someone else's.

## Verdict: APPROVE WITH CONDITIONS

No critical or high findings, so nothing blocks the release on its own. The release stays BLOCKED by G6 (no changelog entry) and G8 (GitHub Actions does not run), as expected.

- **C1: FIXED and verified.** Every committed hand edit to a generated file is caught by CI (rebuild, then whole-tree diff) and by release gate G3. That includes every section README, CONTENT_STATUS.md and bibliography.md. The unit test also catches the section READMEs.
- **C2: data correct, but not enforced.**
  - All 166 `last_published` hashes equal `git show <commit>:<path>`. The file sets are complete.
  - A *deleted* entry is caught. An *altered* hash, commit or path passes every check (F1).
  - One work (`tafsir-ibn-kathir`) names an earlier commit than its true last published state (F6).

Conditions before merge: F1 (enforce C2), and F2 or a documented acceptance of it. F3–F5 can be follow-ups, but must be done before any tag.

## Findings

### F1 — MEDIUM — Altered `last_published` fingerprints are not detected (C2 is unenforced)
`test_last_published_fingerprints_kept` checks only three things: the entry is present, `commit` is 40-hex, and the total count is 166. No check compares a hash with git.

Results:
- LP1 (delete the entry, then rebuild): caught by the unit test.
- LP6 (register-only edit): caught by the rebuild diff.
- LP2 (one hash set to zeros), LP3 (commit changed to another sha), LP4 (path renamed, count kept) and LP5 (one entry moved to a fake path, count kept), each followed by a rebuild: **NOT CAUGHT** by any of validate_quran, validate_markdown, check_sources, check_duplicates, verify_upstream, unittest, or the CI rebuild steps.

Reproduce in a clone at 9f930b8:
```
python3 - <<'E'
import json;p='sources/rights-assessments.json';d=json.load(open(p))
x=d['works']['lumat-itiqad']['last_published']['sha256'];x[next(iter(x))]='0'*64
open(p,'w').write(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
E
python3 scripts/build_register.py && git commit -qam t
python3 -m unittest discover -s tests -q; python3 scripts/check_sources.py; python3 scripts/build_register.py; git status --porcelain   # all pass / empty
```
Fix:
- Add a test, or a step in check_sources that runs when `.git` exists, that does three things for every quarantined work: run `git cat-file -e <commit>`; check that `git show <commit>:<path>` hashes to the recorded value; check that the recorded path set equals `git ls-tree -r <commit> -- <paths>` minus READMEs.
- In validate.yml, set `actions/checkout` to `fetch-depth: 0`, so the history is there.

### F2 — MEDIUM — Classical text can sit undetected in editorial pages, hand-written READMEs and new README-only folders
The quarantine controls do not cover these places:
- The `project-editorial` pages (`aqeedah/*.md`, `quran/riwayat/*/README.md`) have no sha256 and no size cap, because they are inside the content directories.
- `tafsir/saadi/README.md` has an 8 KB cap but no other check.
- A new depth-1 folder that holds only a `README.md` (e.g. `hadith/extra/README.md`) is not flagged. check_sources flags unregistered folders only at depth 2 or more, and `README.md` is exempt from the "unregistered content file" rule. Any number of such folders can be added.

All of these committed scenarios were NOT CAUGHT by every check:
- Q6c: a full quarantined volume (lumat-itiqad vol-01, about 30 KB) appended to `aqeedah/athari.md`.
- Q6d: 6 KB of it in `tafsir/saadi/README.md`.
- Q6e': 2,500 characters of it in `quran/riwayat/qalun/README.md`.
- Q5b: 7.5 KB of it in `hadith/extra/README.md`.
- Q5c': 5 folders `fiqh/p1..p5/README.md` with 4,000 characters each.

QUALITY_POLICY §4 documents only the residual gap "outside the content directories (e.g. audits/)" (that is N7, confirmed by Q6 and Q6f). The cases above are not documented.

Reproduce:
```
git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md >> aqeedah/athari.md; git commit -qam t
python3 scripts/check_sources.py; python3 scripts/validate_markdown.py; python3 -m unittest discover -s tests -q
python3 scripts/build_register.py; git status --porcelain   # all pass / empty
```
Fix:
- Record sha256 for the editorial files in a hand-kept, CODEOWNERS-protected manifest, or cap their size and Arabic-character count.
- In check_sources, flag every depth-1 folder that is neither a `SECTIONS` key of build_register nor a registered work path (with an allow-list for `tafsir/saadi`).
- Apply a per-file budget of Arabic characters to every `README.md` and editorial page.
- Document whatever remains in QUALITY_POLICY §4.

### F3 — MEDIUM — Release gate G8 passes on two environment variables
`release_gate.py` marks G8 PASS whenever `GITHUB_ACTIONS=true` and `GITHUB_WORKFLOW=validate`, without asking GitHub. A local run of the workflow sets both of these variables. Running it with `act` does, for example, and that is realistic while Actions are billing-locked and Local CI is being used.

Together with F5, this produced a false **ALLOWED** for v1.0.0, while the real GitHub `validate` check on 9f930b8 is `failure`. In that run, G1 used verify_upstream offline with the verified cache.

Reproduce:
```
GITHUB_ACTIONS=true GITHUB_WORKFLOW=validate python3 scripts/release_gate.py v1.0.0   # G8 PASS
gh api repos/othoth77/islam/commits/9f930b8.../check-runs --jq '[.check_runs[]|.conclusion]'   # ["failure"]
```
Fix:
- Never trust the environment alone. When running inside Actions, also require `GITHUB_REPOSITORY == othoth77/islam`, `GITHUB_SHA == HEAD`, `GITHUB_SERVER_URL == https://github.com`, and `GITHUB_RUN_ID` to be set.
- Better still, always query the check-runs API, and drop the in-CI branch for the tag job. Alternatively, keep the in-CI branch but treat it only as informational.
- Filter the check-runs query by `app.slug == "github-actions"`.

### F4 — MEDIUM — G4 and publication accept `legal_review: "done"` with no record; the CODEOWNERS review that QUALITY_POLICY relies on is not enforced
- check_sources requires a `review_records` file for `human_comparison` and `scholarly_review` set to `done`. It requires nothing for `licence_evidence.legal_review: done`.
- G4 accepts `legal_review == "done"` as a defended basis.
- Publication is also not refused while the assessment still carries `quarantine_reason`. The round-1 C1 suggestion was not implemented.

Scenario G4x was one commit. It made `build_register.py` pass through a `legal_review` value from rights-assessments, set lumat-itiqad to `published` with `legal_review: done`, restored its files from 23535ce, rebuilt, and updated the three scope constants in the tests.
- Result: every CI check passes (the 8 checks of the harness).
- Release gate: G1–G5 and G7 PASS; "works that individually meet G4: quran-hafs-uthmani, lumat-itiqad".
- Without touching build_register (scenario Q2c), every CI check also passes. Only G4 blocks it.
- CI runs the gate with `|| true` on branches, so CI on a PR does not enforce G4.

QUALITY_POLICY §4 says such changes are "routed to the owner by CODEOWNERS and must be reviewed". GitHub reports otherwise:
- branch protection on `main`: `required_pull_request_reviews: null`, `enforce_admins: false`, `strict: false`;
- no rulesets, and no tag protection.

So that review is not enforced (round-2 R1 is still open).

Reproduce: see `scen.json` entries "Q2c" and "G4x", then `python3 scripts/release_gate.py v1.0.0 --skip-github`.

Fix:
- Require `review_records.legal_review` (an existing file naming reviewer, date and scope) whenever `legal_review` is `done`, and have G4 check that file.
- Refuse `published` while `quarantine_reason` is present.
- Owner action: enable "Require review from Code Owners" and an approving review on `main`, and add a tag ruleset for `v*`.

### F5 — LOW — G6 is a substring match
G6 passes if the text `[1.0.0]` or `## 1.0.0` appears anywhere in CHANGELOG.md. Two examples:
- The line "- Planned for a later [1.0.0]: nothing released yet." made G6 PASS.
- `## 1.0` would also match `## 1.0.0`.

Fix: match a heading with the regex `^## \[?{re.escape(v)}\]?(\s|$)` (multiline).

### F6 — LOW — `tafsir-ibn-kathir.last_published.commit` is not its last published commit
The register records `f09c6d4` for the 8 ibn-kathir volumes. The work was still published at `02dad7f`, where its volume files differ: the front matter changed to `publication: published` and the pinned `source_url`. It was deleted only in `af6a9d3`. The recorded hashes are correct for `f09c6d4`, but the note says "last commit whose tree contained this work's files", and that is not what `f09c6d4` is. The other 26 works are correct: the recorded commit is the parent of the deletion commit.

Reproduce:
```
git log --format=%h --diff-filter=D -1 HEAD -- tafsir/ibn-kathir    # af6a9d3
git show 02dad7f:tafsir/ibn-kathir/vol-01.md | sha256sum            # differs from the recorded value
```
Fix: record `02dad7f9…` and its 8 hashes for ibn-kathir, or reword the note. The same applies to the addendum's "f09c6d4 for the 4 audit-quarantined works".

### F7 — LOW — N2 only partly fixed; the addendum overstates it
Only `tafsir-tabari`'s `required_action` adds "a recorded legal review is required". `umdat-fiqh`, `tafsir-qurtubi` and `tafsir-ibn-kathir` still allow a re-import after "a documented transformation ... **or** a legal review". This contradicts the owner decision and the addendum ("N2 audit-quarantined works also require a legal review").

Reproduce:
```
python3 -c "import json;d=json.load(open('sources/rights-assessments.json'))['works'];[print(k,d[k]['required_action']) for k in ('umdat-fiqh','tafsir-qurtubi','tafsir-ibn-kathir')]"
```
Fix: append the owner-decision sentence to those three entries.

### F8 — LOW — Infrastructure details published in the Local CI evidence (new in this commit)
`audits/2026-12-19/local-ci-2026-12-20/` (README, harness script, run1–3 logs) publishes:
- the host name (`haddad`) and kernel version;
- the uid (`--user 1000:1000`);
- internal tool names and state (`mlci-direct status`, `/var/tmp/lci/heavy.lock`, `localhost/mlci-py314-candidate:1222` with its image id);
- an I/O and memory gate profile.

There are no secrets, tokens, personal e-mail addresses or home paths; paths are redacted as `<repo>`, `<lci>` and so on.

Fix (optional): replace the host name and internal tool or state lines with placeholders, as was done for the paths.

### Informational (no severity)
- **N6** still applies: G3 rebuilds in place and leaves the regenerated files in the tree.
- `validate.yml` pins actions by tag (`@v4`, `@v5`) rather than by commit SHA.
- The `validate` check on 9f930b8 is `failure`, because Actions never start (billing lock). Every control above is therefore manual until Actions run.
- The tag-triggered gate runs only after the tag exists. It reports, but cannot prevent, a tag.

## Results by scope item

1. **C1:** 8 committed hand edits, all caught. CI rebuild with whole-tree diff = FAIL in all 8; unittest `test_section_indexes_match_register` = FAIL for the 6 section READMEs. Release gate G3 = FAIL with `M <file>` for hadith, fiqh/hanbali and aqeedah/texts (G1 also fails).
   - C1a: status flip in hadith.
   - C1b: link to removed `tabari/` in tafsir; validate_markdown also fails.
   - C1b2: external link in seerah.
   - C1c: added text line in fiqh/maliki.
   - C1d: quarantine paragraph removed in aqeedah/texts.
   - C1e: trailing edits in scholars and islamic-history.
   - C1f: CONTENT_STATUS.md.
   - C1g: bibliography.md.
2. **C2:** 166/166 hashes match git (113 at 23535ce, 53 at f09c6d4); file sets are complete; register equals rights-assessments. Deletion caught; alteration not caught (F1). Commit imprecision for ibn-kathir (F6).
3. **Quarantine controls:**

   | Scenario | Caught? | Caught by |
   |---|---|---|
   | Q1 restore a folder | yes | check_sources, unittest; G5 |
   | Q2 flip to published, then rebuild | yes | validate_markdown, check_sources, verify_upstream, unittest |
   | Q2b flip, restore files, rebuild | yes | unittest only (owner-scope test); G4 at gate |
   | Q2c same, with the test edited | no | nothing in CI; G4 at gate only (F4) |
   | Q3 delete `pinned_url` in the register | yes | check_sources, unittest, rebuild diff |
   | Q3b delete `pinned_url` in rights-assessments, then rebuild | yes | build_register crashes (KeyError); unittest, rebuild diff |
   | Q4 change `upstream_sha256` in openiti-works, then rebuild | yes | verify_upstream (also offline: N5 fix works) |
   | Q4b change it in the register only | yes | rebuild diff |
   | Q5 new `vol-01.md` folder | yes | check_sources |
   | Q5b / Q5c' README-only depth-1 folders | no | F2 |
   | Q6 audits/, under 128 KB | no | N7 |
   | Q6f ROADMAP.md, under 128 KB | no | N7 |
   | Q6b text in a generated README | yes | validate_markdown, unittest, rebuild diff |
   | Q6c / Q6d / Q6e' editorial page and hand-written READMEs | no | F2 |

4. **Source locks:**

   | Scenario | Caught by |
   |---|---|
   | S1 one letter in 002.md | validate_quran, check_sources, unittest, both CI rebuild steps |
   | S2 one fatha removed in quran-full.md | the same |
   | S3 one fatha removed in the source XML | the same |
   | S4 one hex character of the lock | the same |
   | S5 XML changed, lock recomputed, Quran rebuilt | unittest (independent pin) and online verify_upstream (tanzil.net serves 8c5aeae2…) |
   | S6 = S5 plus the test pin changed | online verify_upstream only, which runs in CI (the offline mode skips Tanzil) |

5. **Determinism:** `build_quran.py` and `build_register.py` were run twice, and once more with PYTHONHASHSEED=123 and LC_ALL=C. The tree hash was identical every time (`604245…`) and the tree was clean.
6. **release_gate:** G1, G2, G3, G5 and G7 behave correctly. False passes:
   - G8 through environment variables (F3);
   - G6 through substring match (F5);
   - G4 through an unrecorded `legal_review: done` (F4).

   G4 cannot be passed for an OpenITI work through the register alone, because build_register hardcodes `not-done` and the rebuild diff catches a hand edit. The Quran entry rightly passes G4 with `explicit-licence`.
7. **N1–N7:**

   | Note | Status | Detail |
   |---|---|---|
   | N1 | fixed (acceptable) | The text is now generic ("بعضها … وبعضها …"), including in sections that have no audit quarantine. |
   | N2 | partly open | F7. |
   | N3 | fixed | The ibana concern points to the register's attribution_note. |
   | N4 | fixed | LICENSES lines 43–47. |
   | N5 | fixed | Offline verify_upstream now reports errors; Q4 was caught offline. |
   | N6 | open | Documented; acceptable. |
   | N7 | open | Documented; confirmed by Q6 and Q6f. F2 extends it into the content directories (undocumented). |

8. **Secrets and personal data:** `git grep` over the whole tree at 9f930b8, audits and logs included, found:
   - no tokens (`ghp_`, `github_pat_`, `sk-`, AKIA, private keys, `password=`, and so on);
   - no home paths;
   - e-mail addresses: only the public `info@qurancomplex.gov.sa`;
   - commit identities: only the GitHub noreply address.

   The host name and infrastructure details are in the Local CI evidence (F8).

## Commands run (key ones, with results)
- `git clone https://github.com/othoth77/islam <agent-clone> && git checkout 9f930b8`: HEAD 9f930b88e974…
- validate_quran: OK (114 surahs, 6236 ayat, 118 files). validate_markdown: 162 files, 0 errors. check_sources: 35 entries, 132 files, 0 errors. check_duplicates: 128 files, 0 duplicates.
- `build_quran.py` and `build_register.py`, then `git status --porcelain`: empty.
- `python3 -m unittest discover -s tests`: 53 tests OK (Python 3.14.4).
- `verify_upstream.py` online: 27/27 quarantined evidence resolves; Tanzil matches; 0 errors (2m46s).
- `fetch_cache.py`: 27/27 pinned upstream files match `upstream_sha256` (158 MB, in <agent-clone>).
- `check_lp.py`: 166 ok, 0 bad; file sets complete; register equals rights-assessments.
- `check_lp2.py`: 26 works have their recorded commit as the parent of the deletion commit; ibn-kathir does not (F6).
- `harness.py scen.json` (38 committed tamper scenarios × 8 checks), `scen2.json` (2), and `scen3.json` (online verify_upstream, 2): results in tamper-results*.txt.
- `release_gate.py v1.0.0` runs:
  - baseline: G6 FAIL, G8 FAIL/skip, BLOCKED;
  - G8 spoof: G8 PASS;
  - G8 spoof plus the G6 probe: **ALLOWED** (rc 0);
  - G4x: G4 PASS with two works;
  - C1 edits in hadith, fiqh/hanbali and aqeedah/texts: G3 FAIL each time.
- `gh api` (GET only):
  - branch protection on main: checks [validate], reviews null, admins false, strict false;
  - check-run `validate` on 9f930b8: failure;
  - PR #2: OPEN, head 9f930b8;
  - tags: 0; rulesets: 0.
- `git grep` for secrets, paths, e-mail addresses and host names at 9f930b8: see item 8.

Files in the scratchpad directory A2/: harness.py, mkscen.py, scen*.json, tamper-results*.txt, check_lp*.py, fetch_cache.py, baseline.txt, unittest-baseline.txt, verify-upstream-online.txt, g4x.sh.
