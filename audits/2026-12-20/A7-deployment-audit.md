# A7 — Production / deployment audit, othoth77/islam @ 9f930b8

Date: 2026-12-20. Mode: READ-ONLY (git show/ls-tree, gh GET calls, local greps, two anonymous HTTP GETs). Nothing written, no settings changed.

## 1. Repository at 9f930b8 (PR #2 head, branch v1-trust-audit)

`git ls-tree -r --name-only 9f930b8` -> 193 files. Filter for hosting/build artifacts:

```
git ls-tree -r --name-only 9f930b8 | grep -iE 'cname|docker|mkdocs|hugo|_config|netlify|vercel|makefile|package.json|deploy|pages'
-> audits/2026-12-19/aqeedah-pages-review.md   (content review, not hosting)
```

No CNAME, Dockerfile, mkdocs.yml, hugo config, _config.yml (Jekyll), netlify.toml, vercel.json, Makefile, package.json, gh-pages branch or deploy script.

`.github/` contains only:
- `workflows/validate.yml` — triggers push main / tags v* / pull_request / workflow_dispatch; `permissions: contents: read`; runs validate_quran, build_quran + diff, validate_markdown, build_register + diff, check_sources, check_duplicates, verify_upstream, unittest, and `release_gate.py` (enforced on v* tags, informational on branches). No deploy, no Pages, no artifact upload, no secrets used.
- `CODEOWNERS` — @othoth77 on sources/, quran/metadata/, scripts/, tests/, .github/, QUALITY_POLICY.md (comment: enforced only if Code Owner review enabled — it is not, see §2).

Docs grep (`git grep -i -E 'deploy|production|github pages|gh-pages|netlify|vercel|...'` over README, ROADMAP, CONTRIBUTING, QUALITY_POLICY, CHANGELOG, .github, scripts): no deploy/production/hosting reference. Only URL to the project itself: `https://github.com/othoth77/islam` (scripts/build_register.py:155,185).

Release is defined only as a git tag gated by a script:
- CONTRIBUTING.md:32 "Changes go through pull requests to `main`; the `validate` workflow is a required check. ... Tags are created only when `scripts/release_gate.py` prints `ALLOWED`."
- QUALITY_POLICY.md §5 "Release gates": `python3 scripts/release_gate.py vX.Y.Z` must print ALLOWED before a tag is created (G1–G8; G4 limited-release naming rule at line 106).
- ROADMAP.md:18 "[ ] `v1.0.0` tag: only when `scripts/release_gate.py v1.0.0` prints `ALLOWED`".
- CHANGELOG.md:3-5 "[Unreleased] — V1 trust audit ... Not tagged: release_gate.py v1.0.0 reports BLOCKED".
- scripts/release_gate.py docstring: gates G1 validators+tests, G2 docs, G3 reproducibility, G4 redistribution basis, G5 no quarantined files, G6 CHANGELOG entry, G7 limitations recorded, G8 GitHub `validate` check succeeded on the commit; "It never creates a tag itself."

Published content layout at 9f930b8: `quran/` 128 files (quran/surahs 115 = 114 surahs + index; quran/metadata incl. source-lock.json and pinned Tanzil XML; riwayat/{hafs,qalun,warsh} manifests).

## 2. GitHub state (gh api, GET only)

```
repos/othoth77/islam -> {"archived":false,"default_branch":"main","has_pages":false,"homepage":null,"private":false,"visibility":"public"}
repos/othoth77/islam/pages -> 404 Not Found            (no GitHub Pages site)
repos/othoth77/islam/environments -> {"total_count":0,"environments":[]}
repos/othoth77/islam/deployments -> []
releases -> 0 ; tags -> []
branches -> ["main","v1-trust-audit"]
PR #2 OPEN, head v1-trust-audit 9f930b88e9740e4e6a40b7a1da97dc2f555283fa
actions/secrets total_count 0 ; actions/variables total_count 0
actions/permissions -> {"enabled":true,"allowed_actions":"all"}
branches/main/protection -> required_status_checks contexts ["validate"] (strict false); enforce_admins false;
  allow_force_pushes false; allow_deletions false; required_signatures false
  required_pull_request_reviews -> required_approving_review_count 1, require_code_owner_reviews false
main = origin/main = f09c6d4eef2fd0f61d2e46c54ee9a221fbe89dba
```

Anonymous HTTP:
```
https://raw.githubusercontent.com/othoth77/islam/main/README.md -> 200
https://othoth77.github.io/islam/                              -> 404
```

Known from memory file (not re-verified here): GitHub Actions jobs never start on this account (billing lock), so G8 cannot pass and the required `validate` check never reports; with enforce_admins=false a merge now would be an admin bypass.

## 3. Owner infrastructure

- Memory (the assistant's project notes): describes repo, PR #2, quarantine, release gate BLOCKED, CI billing lock, Issue #1 "no automatic merge or release". No hosting/deploy target mentioned.
- Project notes: `find ~/projects -maxdepth 4 -name '*.md' (excl. islam/, islam-research/, node_modules) | xargs grep -il 'othoth77/islam|islam library|islam repo'` -> no matches (an unbounded recursive grep also returned nothing).
- Reverse proxies on Haddad: /etc/caddy absent; `grep -ril islam /etc/nginx /etc/apache2` -> nothing (nginx conf.d empty, sites-enabled only `default`).
- systemd: no islam config in ~/.config/systemd/user. The only "islam" transient units are failed one-shot `systemd-run podman` jobs from the 2026-12-20 Local CI harness (`/var/tmp/lci-islam/...`, image localhost/mlci-py314-candidate) — CI evidence runs, not a service.
- `<repo>-research/2026-12-20-quran-ai/`: a research write-up (REPORT.md, APPENDIX-ayat.md, analysis scripts) — "Did the Quran talk about AI? digital research on the Hafs text"; states it modified no repo files. Not deployment.

## 4. Conclusion

| Item | Exists? |
|---|---|
| Documented production deployment procedure | No (only "tag when release_gate prints ALLOWED") |
| Production environment / hosting (Pages, site, server, proxy, container) | No |
| Secrets requirement | No (0 secrets, 0 variables, workflow is contents:read) |
| Rollback procedure | No |
| Health checks / monitoring | No (validators + release gate are content checks, not runtime health) |

The "production release" of this repository is the GitHub repository itself: the public `main` branch plus a `vX.Y.Z` tag and GitHub Release, unless the owner defines another target. Consumers read it via github.com, clone, or raw.githubusercontent.com.

### Release plan (PLAN ONLY — owner actions, not to be executed by agents; Issue #1 forbids automatic merge/release)
**Corrected on 2026-12-23:** GitHub no longer requires an approving review, and only **Create a merge commit** is safe. The
merge steps for #2 to #8 are in [the release plan](../2026-12-23/release-plan.md).

Preconditions: owner approval; release_gate.py v1.0.0 ALLOWED, which today requires G6 CHANGELOG `v1.0.0` entry, G8 GitHub `validate` green (blocked by Actions billing), and G4 satisfied (holds only because classical works are quarantined; Hafs = explicit licence).
1. Merge PR #2 into main (normal merge, required check `validate` green, 1 approval — no admin bypass).
2. On merged main: add CHANGELOG v1.0.0 entry via PR; run `python3 scripts/release_gate.py v1.0.0` -> ALLOWED.
3. Create annotated tag `v1.0.0` on that commit and push; tag-triggered `validate` runs the enforced gate.
4. Create GitHub Release from the tag (notes from CHANGELOG; state limited scope: Hafs only, Qalun/Warsh missing, classical works quarantined).

### Rollback (owner only)
**Corrected on 2026-12-23: do not revert the merge of #2**, before or after the tag. `main` still holds the classical works
at `f09c6d4`, so the revert below would publish them again. **Do not delete or reuse a published tag** either: mark the
release as withdrawn and publish v1.0.1. The two lines below are the original audit text and no longer apply. See
[the release plan](../2026-12-23/release-plan.md).

- Before tag: `git revert -m 1 <merge-commit>` via a PR (no force-push; force-push/deletion disabled on main).
- After tag: delete the GitHub Release and tag `v1.0.0` (owner decision; consumers may already have cloned), then revert as above; publish a corrective vX.Y.Z+1 rather than re-pointing a tag.

### Post-release verification (read-only)
**Corrected on 2026-12-23:** clone without `--depth 1`. `check_sources.py` needs the full history and fails on a shallow clone.

1. `git clone --branch v1.0.0 --depth 1 https://github.com/othoth77/islam /var/tmp/verify && cd /var/tmp/verify` ; `git rev-parse HEAD` equals the merged/tagged commit.
2. Run: `validate_quran.py`, `build_quran.py && git diff --exit-code`, `validate_markdown.py`, `build_register.py && git status --porcelain` (empty), `check_sources.py`, `check_duplicates.py`, `verify_upstream.py`, `python3 -m unittest discover -s tests`, `release_gate.py v1.0.0` -> ALLOWED.
3. `gh api repos/othoth77/islam/commits/v1.0.0/check-runs` -> `validate` conclusion success; `gh release view v1.0.0`.
4. HTTP: `curl -sI https://raw.githubusercontent.com/othoth77/islam/v1.0.0/<path>` -> 200 for README.md, quran/metadata/source-lock.json, a sample of quran/surahs/*; sha256 of downloaded quran files equals the clone and the hashes recorded in quran metadata/manifests.
5. Quarantine check: no files under the quarantined work paths at the tag (G5), and `raw.githubusercontent.com/othoth77/islam/v1.0.0/<previously-published classical path>` -> 404. Note: history still contains previously published texts (no rewrite, owner decision) — reachable via older commits.
6. Confirm `has_pages` still false / no unintended Pages or environment was created.
