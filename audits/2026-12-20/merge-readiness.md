# Merge readiness of PRs #2–#7 with Local CI (2026-12-20)

The owner asked for Local CI on Haddad to be used for every verification step, instead of waiting for GitHub
Actions, which is blocked by the account billing lock. This file holds the evidence and the final state. **Nothing
was merged, tagged, released or deployed.** Local CI is not GitHub CI, and no GitHub CI result is claimed.

## Final state

| Order | PR | Branch ← base | Head tested | Tests | 12 checks | Release gate | Review |
|---|---|---|---|---|---|---|---|
| 1 | [#2](https://github.com/othoth77/islam/pull/2) | `v1-trust-audit` ← `main` | `5df8462` | 64 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE WITH CONDITIONS (independent review round 3; A2 security review); A3 source validation PASS 6/6 |
| 2 | [#3](https://github.com/othoth77/islam/pull/3) | `engine/p1-core` ← `v1-trust-audit` | `53bb303` | 111 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE WITH NITS |
| 3 | [#5](https://github.com/othoth77/islam/pull/5) | `engine/p2-p3-quality-stats` ← `engine/p1-core` | `0ee9243` | 134 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE |
| 4 | [#4](https://github.com/othoth77/islam/pull/4) | `engine/p5-api` ← `engine/p2-p3-quality-stats` | `5483ea1` | 181 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE WITH NITS; restack APPROVE |
| 5 | [#6](https://github.com/othoth77/islam/pull/6) | `engine/p4-semantic-eval` ← `engine/p5-api` | `560c2d5` | 182 | PASS | G1–G7 PASS, **G8 BLOCKED** | APPROVE; restack APPROVE |
| 6 | [#7](https://github.com/othoth77/islam/pull/7) | `engine/implementation-report` ← `engine/p4-semantic-eval` | see the PR comment | — | see the PR comment | — | changes only `audits/` |

All six PRs show `MERGEABLE` on GitHub. A head that contains its own Local CI log cannot exist, so #7's own run is
recorded in a PR comment rather than in this file.

**G8 is BLOCKED, not passed.** GitHub created a `validate` check run on every tested head (GitHub Actions app,
id 15368). Each run has conclusion `failure` and one annotation: "The job was not started because your account is
locked due to a billing issue." No job ran. The release gate itself still exits 1 and refuses release v1.0.0.

## Restack for the requested merge order

Before, #4, #6 and #7 were each based directly on #3. To merge in the order #2 → #3 → #5 → #4 → #6 → #7 without
conflicts, #4 was rebased onto #5, #6 onto #4 and #7 onto #6. The PR bases were changed to match. Pushes used
`--force-with-lease` against the old heads, which are kept as local backup refs.

| PR | Old head | New head | What changed |
|---|---|---|---|
| #5 | `0ee9243` | `0ee9243` | nothing |
| #4 | `1096da2` | `5483ea1` | 7 of 8 commits have an identical patch; the last one differs only in its context lines in three shared docs |
| #6 | `e3bcea0` | `560c2d5` | same patch, except the context lines of two shared docs |
| #7 | `721258b` | rebased, then evidence added | the old commit is unchanged; this file and the logs were added |

Conflicts arose only in `engine/CHANGELOG.md`, `engine/ARCHITECTURE.md` and `engine/README.md`. They were resolved
by keeping every line each branch added:
- the changelog runs newest first: P4, P5, P2/P3, 0.1.0;
- the status table has one row each: P3 implemented, P4 evaluated (no model added), P5 implemented (loopback only);
- the README lists the docs of both P2/P3 and P5.

**Independent review of the restack: APPROVE.** It was done by an agent that did not perform the rebase.
- `git range-diff` on all three moved branches.
- Every file each old branch touched has that branch's exact blob in the final tree. The only exceptions are the
  three shared docs, and every line added there is still present.
- The final tree removes only 4 lines, and each was removed by its own branch.
- There is no diff under `quran/` or `sources/` between `v1-trust-audit` and the final tree.
- In fresh clones, #4 runs 181 tests and #6 runs 182, all OK with no skips.

The reviewer's one nit predates the restack: the engine README does not mention P4/SEMANTIC.md. It is left
unchanged so that no PR's content changes.

## How each Local CI run worked

The harnesses are in [local-ci/harness/merge-readiness/](local-ci/harness/merge-readiness/), with local paths
replaced by placeholders:
- `lci-islam.sh` for #2: PR #2's own 12 checks, including `tamper_more`;
- `lci-engine.sh` for #3–#7: the same checks, with `engine_checks` in place of `tamper_more`;
- `g8_classify.sh`: the G8 state.

The unedited scripts' sha256 values are in each log's first line:
- `lci-islam.sh`: `abf74cd1…`
- `lci-engine.sh`: `c6cf67c3…`
- `g8_classify.sh`: `8b8ae807…`

`engine_checks.sh`, `c1_tamper.sh` and `tamper_more.sh` are byte-identical to the copies already in
[local-ci/harness/](local-ci/harness/).

For every run:
1. **SHA before.** The harness records the local checkout, the GitHub branch (`git ls-remote`) and the PR head. It
   makes a fresh clone from GitHub and checks out the requested SHA (an exit on mismatch). The tree must be clean.
2. **Resources.** It waits for the shared `/var/tmp/lci/heavy.lock` (flock) and a gate: I/O pressure avg60 ≤ 20
   and at least 4 GiB of free memory. Each check runs in rootless podman with 4 GiB memory, 4 CPUs, 512 pids, no
   capabilities, `no-new-privileges`, no credentials, and `--network=none`. The one exception is
   `verify_upstream`, which needs the network.
3. **The 12 checks.** It runs them, records their exit codes as returned, and releases the lock.
4. **Release gate.** On the host it runs `release_gate.py v1.0.0`, then `g8_classify`.
5. **SHA after.** It records the clone HEAD, the tree status, the local checkout and the GitHub branch again.
   `origin_sha_match` passes only if the GitHub branch equalled the tested SHA both before and after.

`g8_classify` changes no result. It gives **BLOCKED** only if all of the following hold:
- exactly one gate line each for G1–G8;
- G1–G7 all PASS;
- at least one GitHub Actions `validate` run on the commit;
- every such run has conclusion `failure`;
- every annotation on those runs equals the billing-lock message exactly.

Anything else is FAIL, including a commit with no run at all, or any other annotation. PASS needs G1–G8 to pass
with exit 0. The first version gave BLOCKED when no run existed. The independent review requested a change, and it
now gives FAIL. Re-review: APPROVE, after 15 stub cases.

The Local CI project registry, timer and settings were not touched. `mlci-direct status` (read-only, in each log)
shows `enabled: false`. The repository is not registered.

## Results per run

| PR | Commit (full) | Lock wait → acquired | Gate at start | SHA before = after | GitHub branch = SHA before and after | `quran/`+`sources/` digest | Log |
|---|---|---|---|---|---|---|---|
| #2 | `5df8462e1f121e3d9bba5e9012f2a3129b3a96fa` | 10:22:59 | io 0.86, 21,581 MiB free | yes | yes | not part of this harness (C2 hashes 166/166 checked) | [pr2-5df8462.log](local-ci/merge-readiness/pr2-5df8462.log) |
| #3 | `53bb303f0f9fb3c54cc875c71dd7a752af734f6e` | 09:56:31 | io 1.89, 21,488 MiB | yes | yes | `c701d90b…` before = after | [pr3-53bb303.log](local-ci/merge-readiness/pr3-53bb303.log) |
| #5 | `0ee924303c3835dcc859efdbe3616e820166c5cf` | 10:01:56 | io 1.18, 21,620 MiB | yes | yes | `c701d90b…` before = after | [pr5-0ee9243.log](local-ci/merge-readiness/pr5-0ee9243.log) |
| #4 | `5483ea1b0c0846de68e4b97f24158c32a94046e3` | 10:08:33 | io 0.80, 21,601 MiB | yes | yes | `c701d90b…` before = after | [pr4-5483ea1.log](local-ci/merge-readiness/pr4-5483ea1.log) |
| #6 | `560c2d547ff8cec1a5e6059a63945e76124bb53d` | 10:16:00 | io 1.06, 21,606 MiB | yes | yes | `c701d90b…` before = after | [pr6-560c2d5.log](local-ci/merge-readiness/pr6-560c2d5.log) |

Every check in every run returned exit 0:
- validate_quran, validate_markdown;
- the build_quran and build_register rebuilds, with no diff;
- check_sources, check_duplicates, verify_upstream_online, unittest;
- engine_checks on #3–#6, or tamper_more on #2;
- c1_section_indexes, c2_last_published, and c2_hashes_vs_git (166/166);
- origin_sha_match.

The only non-zero exits in the logs are:
- the release gate (G8);
- the intended negative steps inside the tamper checks, whose expected failures are printed next to them.

A first run on #2 (09:15, same SHA, same result) used the harness from before the `origin_sha_match` summary row
was added. It was rerun so that every PR has the same summary, and only the rerun is stored.

## GitHub Actions (separate)

GitHub Actions has not run a job on any of these commits (billing lock). No GitHub result is claimed.

`main` is protected: it requires the status check `validate` from the GitHub Actions app (id 15368). So **#2 cannot
be merged into `main` through the normal path until GitHub Actions runs and passes.** Local CI cannot satisfy that
rule, and this work did not change or bypass it. Admin enforcement is off (`enforce_admins: false`), so an
administrator override is technically possible. Using it would bypass branch protection, which is the owner's
decision alone.

## Merge procedure for the owner (not executed)

1. Restore GitHub Actions (billing), and let `validate` run on #2's head `5df8462`. Then merge #2 into `main`.
2. Use **Create a merge commit**, or Rebase and merge, for each PR, not Squash. A squash would make the next PR's
   diff against `main` show the squashed commits again.
3. After each merge, change the next PR's base to `main`, because automatic branch deletion is off. Then let
   `validate` run and merge, in the order #3 → #5 → #4 → #6 → #7.
4. Tag or release v1.0.0 only when the release gate passes G1–G8 on the commit to be tagged. Today G8 is BLOCKED.
