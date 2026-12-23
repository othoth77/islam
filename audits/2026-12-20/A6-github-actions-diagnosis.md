# A6 — GitHub Actions failure on othoth77/islam PR #2 (head 9f930b8)

Date: 2026-12-20. Method: read-only `gh` / `gh api` GET calls only. Nothing was re-run, dispatched, posted or changed.

## 1. Runs in othoth77/islam (all 6 runs ever; total_count = 6, all `failure`)

| run id | created (UTC) | event | head sha | conclusion |
|---|---|---|---|---|
| 50559690854 | 2026-12-20T00:30:53Z | pull_request | 9f930b88e974 | failure |
| 50551172262 | 2026-12-19T23:01:30Z | pull_request | e2a41a3c83b6 | failure |
| 50550462511 | 2026-12-19T22:54:14Z | pull_request | 0ed692b4f395 | failure |
| 50548131215 | 2026-12-19T22:30:25Z | pull_request | f48870ca37d3 | failure |
| 50547439943 | 2026-12-19T22:23:20Z | pull_request | 23535ce9b24c | failure |
| 50523505305 | 2026-12-19T18:26:39Z | push (main) | f09c6d4eef2f | failure |

The workflow has never run successfully in this repository.

## 2. The run on 9f930b8

- Run 50559690854, workflow `.github/workflows/validate.yml`, attempt 1, started 00:30:53Z, ended 00:31:01Z (8 s).
- One job, `validate` (id 156007167593), labels `["ubuntu-latest"]`, `runner_name: ""`, **0 steps**, conclusion failure.
- Annotation (`GET check-runs/156007167593/annotations`):
  > level: failure, path: `.github`, message: **"The job was not started because your account is locked due to a billing issue."**
- The same annotation is on the jobs of all 6 islam runs (jobs 155893861668, 155968702002, 155970906959, 155978209290, 155980394076, 156007167593).
- `gh run view 50559690854 --log` → `log not found: 156007167593` (no logs exist; the job never got a runner).
- PR #2: OPEN, not draft, `mergeStateStatus: BLOCKED`. Check runs on the head: one `validate` from app `github-actions` (id 15368), conclusion failure. Commit statuses: none (`state: pending`, `statuses: []`).

The workflow file itself is not the cause: no step ever started.

## 3. Account-wide check (other othoth77 repos, read-only)

| repo | visibility | latest runs | last success | first failure after it |
|---|---|---|---|---|
| HYBRID | private | 4/4 `startup_failure` (latest 2026-12-20T00:32Z) | 2026-12-14T19:57:51Z | 2026-12-14T21:49:48Z startup_failure |
| MA005 | private | 4/4 `startup_failure` (latest 2026-12-20T00:14Z) | none in last 100 runs | 2026-12-18T19:32Z (in last-100 window) |
| ssangyong | private | 4/4 `startup_failure` (latest 2026-12-20T00:11Z) | 2026-12-14T15:15:36Z | 2026-12-14T22:48:51Z startup_failure |
| hub | private | 4/4 `startup_failure` | 2026-12-14T19:55:20Z | 2026-12-17T07:34:36Z startup_failure |
| MA014 | **public** | 2026-12-19 runs `failure` | 2026-12-14T15:10:32Z | 2026-12-19T11:06:44Z failure |

- MA014 (public) latest job annotation: **"The job was not started because your account is locked due to a billing issue."** — identical to islam.
- Private repos show `startup_failure` (job count 0, e.g. HYBRID run 50559806879), public repos show `failure` with the billing annotation. Same cause, different surface.
- Onset: between 2026-12-14T19:57Z (last success seen) and 2026-12-14T21:49Z (first startup_failure seen). It has persisted for about 5 days across every repo checked. (Consistent with earlier local notes that Actions was "dead" from 2026-12-17.)

## 4. Account / repo facts

- `repos/othoth77/islam`: `{"visibility":"public","private":false}`, owner type User.
- `actions/permissions`: `{"enabled":true,"allowed_actions":"all","sha_pinning_required":false}` (readable, no 403). Actions is enabled; the repo settings are not the problem.
- Rulesets: `[]`; branch rules for main: `[]`.
- `branches/main/protection` (exact relevant JSON):
```json
"required_status_checks": {
  "strict": false,
  "contexts": ["validate"],
  "checks": [ { "context": "validate", "app_id": 15368 } ]
},
"enforce_admins": { "enabled": false }
```
  No `required_pull_request_reviews` block (no required reviews). No signatures, linear history, conversation resolution or lock.
- `GET apps/github-actions` → `{"id":15368,"slug":"github-actions","name":"GitHub Actions"}`.

**Public repos and free minutes:** public repos normally use GitHub-hosted runners for free, but the annotation on islam and MA014 (both public) shows the account billing lock blocks hosted jobs on public repos too. Free public-repo minutes do not get around an account lock.

## 5. Is there a policy-compliant way to satisfy the required check without billing or settings changes?

- The required check is pinned to `app_id: 15368` (GitHub Actions). A commit status or check run named `validate` posted by anyone else (a user token, another app or a local script) **would not satisfy** this requirement. GitHub only accepts a `validate` result from the GitHub Actions app. So a self-made status is technically ineffective, as well as a policy problem: it would pose as CI evidence that did not come from CI. Do not do it. (Nothing was posted.)
- Only GitHub Actions can produce a check from app 15368, and it cannot run jobs while the account is locked. That covers GitHub-hosted runners, and probably self-hosted ones too.
- Self-hosted runners: `actions/runners` → `{"total_count":0,"runners":[]}`. None is registered, and the workflow uses `runs-on: ubuntu-latest` anyway. A self-hosted runner would need a registration (a settings change) and a workflow change. GitHub's lock message says "the job was not started", and I have not verified whether a billing lock also blocks self-hosted jobs. Treat that as unproven.
- `enforce_admins: false`: the repo owner (admin) can technically merge past the failing required check. That is an owner decision. It also conflicts with Issue #1 in this repo, which forbids auto-merge, and with the trust-audit intent. Flag it only; do not do it.

**Conclusion: it cannot be resolved without a billing change or a protection/settings change.** Local validation results can be attached to the PR as evidence for a human reviewer (e.g. in the PR description, clearly marked as local), but they cannot turn the required check green.

## 6. Options for the owner

1. **Fix the billing issue** (Settings → Billing and plans: failed payment, expired card, spending limit or overdue invoice). Then re-run run 50559690854 or push a new commit. This restores CI for all othoth77 repos (HYBRID, MA005, ssangyong, hub, MA014 …), which have been blocked since about 2026-12-14 21:00Z. Recommended.
2. **Admin merge past the required check** (possible because `enforce_admins` is false). Only after reviewing locally reproduced validator results, and only if the owner accepts it under Issue #1 rules. Release must stay blocked until real CI passes.
3. **Change branch protection**: temporarily drop or replace the `validate`/app 15368 requirement. This is a settings change, owner only, and it weakens the gate.
4. **Self-hosted runner** (e.g. the existing Haddad local-CI fleet): needs runner registration plus `runs-on` change. It is unverified whether jobs start while the account is billing-locked. Settings change, owner only.
5. **Move the repo to an organisation or another account with good billing standing**: a large change, listed only for completeness.
