# Release audit — 2026-12-20 (PR #2, Hafs-only v1.0.0 candidate)

The mission lead (the integrating session) ran independent agents in parallel against commit `9f930b8`, then
fixed the actionable findings as the only agent allowed to change release files. Every agent was read-only.

| Agent | Task | Result | Report |
|---|---|---|---|
| A1 (lead) | Git and PR audit | `e2a41a3..9f930b8` changes only `audits/` (7 files); tree clean; PR #2 mergeable but blocked by the failed `validate` check | this file |
| A2 | Independent security and integrity review | APPROVE WITH CONDITIONS; no critical or high findings; F1–F4 medium, F5–F8 low | [A2](A2-independent-security-review.md) |
| A3 | Quran and source validation, with its own checker | PASS on all 6 checks: fresh Tanzil download matches the lock; 12,472 ayat (surah files + full file) byte-identical; metadata consistent; 27/27 quarantined pins match; 0/135 quarantined snippets found in the tree (135/135 found at their last commits as a control) | [A3](A3-quran-source-validation.md) |
| A4 (lead) | Local CI on the release commit | [local-ci/](local-ci/README.md): every check passes on `20b5c36`; release gate BLOCKED on G8 only | — |
| A5 (lead) | CHANGELOG `[1.0.0]` and version consistency | entry added; it describes the Hafs-only scope. The repository has no other version field (no manifest version, no package file); the earlier `0.1.0` entry was never tagged | — |
| A6 | GitHub Actions diagnosis | every run since the repository's first push fails before a runner starts: "The job was not started because your account is locked due to a billing issue." The same lock blocks the owner's other repositories since 2026-12-14. The required check accepts only `validate` from GitHub Actions (app 15368). Not resolvable without a billing or settings change | [A6](A6-github-actions-diagnosis.md) |
| A7 | Production and deployment audit | no deployment target exists: no Pages site, environment, deployment, hosting config or secret. The release is the GitHub repository itself (`main`, tag, GitHub Release) | [A7](A7-deployment-audit.md) |

**Correction to A7:** A7 states that `main` requires one approving review. The protection API shows
`required_pull_request_reviews: null` (checked by the lead and by A6); the only requirement is the `validate` check.

## A2 findings and what was done

| Finding | Severity | Action |
|---|---|---|
| F1 `last_published` values could be altered undetected | medium | `check_sources.py` now checks every fingerprint against the git object, the file set against the tree at that commit, and that the commit is the last one that contained the work; CI fetches full history; 5 new tests |
| F2 text could be parked in editorial pages or new first-level folders | medium | allow-list of section folders; Arabic-letter budget (2,000 in content directories, 5,000 elsewhere) for every file that is not a hash-locked published work; 2 new tests. Small injections under the budget remain a documented residual gap |
| F3 G8 passed on two environment variables | medium | G8 now always reads the GitHub Actions check run (app 15368) for the commit; CI passes a read-only token with `checks: read`; tests |
| F4 `legal_review: done` needed no record | medium | a review record file is required; a published entry may not keep quarantine fields; `build_register.py` refuses such a flip; tests. Requiring Code Owner review and protecting `v*` tags are owner settings, not changed |
| F5 G6 matched a substring | low | G6 needs a `## [1.0.0]` heading; test |
| F6 wrong commit for Tafsir Ibn Kathir | low | `last_published` now at `02dad7f`, the parent of the commit that removed it (8 front-matter hashes updated); the new F1 check verifies all 27 |
| F7 N2 only partly applied | low | the three remaining audit-quarantined works now also require a recorded legal review |
| F8 host details in the 2026-12-20 Local CI logs | low | accepted: no secrets, and the logs are historical evidence and stay unchanged; new logs redact the host name and kernel |

These fixes were not re-reviewed by A2.

## Re-review and final Local CI (later on 2026-12-20)

The owner asked for Local CI on `5df8462` itself, an independent re-review of the F1–F7 fixes, and a source
integrity recheck. The re-review found further bypasses. They were fixed and reviewed again over eight rounds, ending
with **APPROVE on the final code head `be6df8e`**. Local CI passes every check on `5df8462` and on `be6df8e`; the
release gate is BLOCKED on G8 only (GitHub Actions billing lock). See [rereview/](rereview/README.md).

## Quran Research Engine (PRs #3–#6)

The engine work stacked on PR #2 is reported in
[engine-implementation-report.md](engine-implementation-report.md). Its independent reviews are stored next to
the code they review: P1 rounds 1–3 in #3 (`engine-p1-review-round*.md`), P5 in #4, P2/P3 in #5 and P4 in #6.
The Local CI logs for the four PR heads are `local-ci/run-engine-*.log` (before the restack). The final runs on the
head of every PR, #2–#6, after the restack into one merge order, are in
[merge-readiness.md](merge-readiness.md) and `local-ci/merge-readiness/`. The owner-approved F1 fix to #2's leak check, with its
tests, reviews and runs, is in [f1-leak-check-fix.md](f1-leak-check-fix.md).
