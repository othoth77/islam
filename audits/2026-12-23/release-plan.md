# Merge, release and rollback plan (2026-12-23)

**State: a plan. Nothing in it has been merged, tagged, released or deployed.** There is no production target: no Pages
site, environment, deployment, tag or release exists (`gh api`, 2026-12-23), and the owner has named no host. A release
here means a tag and a GitHub Release, nothing more.

## What blocks everything today

GitHub Actions does not start: every `validate` run ends in `failure` because the account is locked for billing.
Until the owner resolves that, no pull request to `main` meets the required check and release gate G8 cannot pass.
**Local CI does not replace it.**

**Until #2 is merged, `main` still serves the quarantined works.** All 166 files listed under `last_published` are
present at `f09c6d4` (45 of them with exactly the recorded bytes, the others in an earlier version). Merging #2 removes
them from the tree; they stay in the git history, by the owner's decision not to rewrite it.

## Facts read from GitHub (read-only, 2026-12-23)

- `main` is `f09c6d4`. Protection: required check `validate` from GitHub Actions (app 15368); branches need not be up to
  date (`strict: false`); force-push and deletion are off; linear history and signatures are not required.
- **No approving review is required.** `A7-deployment-audit.md` (2026-12-20) recorded one required approval; the
  API no longer returns that setting.
- `enforce_admins` is off, so an administrator can bypass the check. **Do not:** no `--admin`, no "merge without waiting".
- **Only `main` is protected.** GitHub would let #3 to #8 merge into the branches below them today, with a failed check.
  **Do not do that:** it would change the head of an earlier, already reviewed PR without any check. Merge a PR only
  after its base is `main`.
- No rulesets. Merge, squash and rebase are all enabled. Auto-merge and automatic branch deletion are off.

| Step | PR | Head | Base today |
|---|---|---|---|
| 1 | #2 | `22f2a3727fedbae9341862fc6cef79363fa85a6c` | `main` |
| 2 | #3 | `d59dfb4f6e71883bae1e635ab76e6c63bd334e12` | `v1-trust-audit` |
| 3 | #5 | `663028a6d75675449b8d1b2c27fa877560ad8eb1` | `engine/p1-core` |
| 4 | #4 | `5f02368c6c3b396c8ce47c3e10c4595a03cb1669` | `engine/p2-p3-quality-stats` |
| 5 | #6 | `91e73c9ce2211ae8fb5028f3062704799307538a` | `engine/p5-api` |
| 6 | #7 | `29f2227f1f72f69143381af93d629ff196747794` | `engine/p4-semantic-eval` |
| 7 | #8 (`integration/v1-completion`) | its final head | `engine/implementation-report` |

**#2 has one commit more than when #3 to #7 were branched.** At `45d8a02` its `validate.yml` would have failed even with
GitHub Actions running ([why](local-ci/README.md)). `22f2a37` fixes that with two lines that set
`PYTHONDONTWRITEBYTECODE: "1"` for the job. #3 to #7 do not contain these lines; #8 does, because #2 was merged into it. So
after steps 2 to 6 `main` differs from the PR head by exactly these two lines, and after steps 1 and 7 by nothing.

**An eighth pull request.** This plan covers the seven above. The build round that started later on 2026-12-23 will be one
pull request on top of #8. It is merged last, after #8, by the same steps. When its head exists: add it to the table, add its
branch at the end of the rehearsal list, and change `7` to `8` in the last check and its message. The new branch must print
`same`, so expect eight lines. Then repeat the rehearsal. It was rehearsed
with eight on 2026-12-30 (#9 at `9f70f86`): eight lines, as expected ([log](../2026-12-30/local-ci/pr9-9f70f86-post.log)).

## Two rules that are easy to break

**1. Merge commits only, never squash or rebase.** `check_sources.py` requires each quarantined work's recorded
`last_published` commit to be the parent of the commit that removed the work. Squash and rebase replace those commits.
24 works cite commits that exist only in #2's own history (`23535ce`, 23 works; `02dad7f`, 1 work) and reach `main` only
through a merge commit. Use **"Create a merge commit"** for every PR, not "Squash and merge" or "Rebase and merge".
Rehearsed for #2 on `f09c6d4`:

| Method | Tree | `check_sources.py` |
|---|---|---|
| merge commit | equals the head's | 0 errors |
| squash | equals the head's | **24 errors** (`last_published.commit ... is not the last commit containing ...`) |
| rebase | equals the head's | **24 errors** |

These counts come from a clone that still held #2's commits. The coordinator's separate simulation, in a clone of `main`
only, where they are missing, gave 145 errors after a squash or rebase and 0 after a merge commit.

**2. Never revert the merge of #2.** `main` today still contains the classical works. A revert brings them back: 209
files changed and 1,436,556 lines added in the content folders in the rehearsal, against the owner's quarantine decision
of 2026-12-19, and it removes the checks that would report it: the older checks on `main` pass after such a revert. After step 1, correct mistakes with a new pull request.
This replaces the rollback line in `A7-deployment-audit.md` for #2.

## Rehearsal

With #2 still at `45d8a02`, in a throwaway clone starting at `f09c6d4`, each head was merged in order with `git merge --no-ff`:

| Merge | Conflicts | Tree after the merge | Tree of the PR head |
|---|---|---|---|
| #2 | 0 | `fe4e301` | `fe4e301` |
| #3 | 0 | `e0331bc` | `e0331bc` |
| #5 | 0 | `98941ff` | `98941ff` |
| #4 | 0 | `022232a` | `022232a` |
| #6 | 0 | `4ecb6c5` | `4ecb6c5` |
| #7 | 0 | `28f5b20` | `28f5b20` |

The final tree equals the tree of `29f2227`. On that final merge commit `check_sources.py` and `validate_quran.py` pass.
Reverting the merges of #7, #6, #4, #5 and #3 in that order (`git revert -m 1`) gives back each earlier tree exactly.

Repeated with #2 at `22f2a37` and #8 with #2 merged in: no conflicts; #2 and #8 give the tree of the PR head,
#3 to #7 differ from it by the two workflow lines only. `check_sources.py` and `validate_quran.py` pass after each of the
seven merges, and the 256 tests pass on the last one. This ran before this text was added to #8.
Reverting the merges of #8, #7, #6, #4, #5 and #3 in that order again gives back each earlier tree exactly.
Repeat it before step 1 if any head has changed. Expect seven lines: `same` for #2 and #8, `workflow lines only` for #3 to
#7. Anything else, or fewer lines, is a stop:

```bash
( set -e                                                        # a failed clone or cd stops here, not in your own clone
git clone https://github.com/othoth77/islam rehearsal
cd rehearsal
git config user.name rehearsal                                  # this clone only
git config user.email rehearsal@example.invalid
git checkout --detach origin/main
changes() { git diff --no-ext-diff --no-color --no-renames --binary "$1" "$2" | grep -v '^index '; }
fix=$(changes 22f2a37^ 22f2a37)                                 # the two added lines and their place in the file
ok=0
for b in v1-trust-audit engine/p1-core engine/p2-p3-quality-stats engine/p5-api engine/p4-semantic-eval \
         engine/implementation-report integration/v1-completion; do
  git merge --no-ff -m "rehearsal: $b" "origin/$b" || break
  case "$(changes "origin/$b" HEAD)" in
    "") echo "$b same"; ok=$((ok+1)) ;;
    "$fix") echo "$b workflow lines only"; ok=$((ok+1)) ;;
    *) echo "$b TREE DIFFERS"; break ;;
  esac
done
[ "$ok" = 7 ] || { echo "STOP: only $ok of 7 merges are as expected"; exit 1; }
python3 scripts/check_sources.py )
```

## Before step 1

- [ ] The owner has resolved the billing lock and approved the merges.
- [ ] The integration PR is open on top of #7, reviewed, and its head has passed Local CI.
- [ ] A backup taken in the maintainer's clone has passed `scripts/backup.py restore-test` (see `engine/OPERATIONS.md`).
- [ ] The seven heads are unchanged: `gh pr list -R othoth77/islam --json number,headRefOid`.
- [ ] One fresh `validate` run on #2 has succeeded, which shows that Actions works again. The other PRs get
      theirs in their own step, after the base change.

**Getting a fresh check.** Changing a PR's base does not start `validate`: the workflow uses the default `pull_request`
types (opened, synchronize, reopened). Re-running an old run is not enough either: GitHub's documentation says a re-run
uses the same `GITHUB_SHA` as the original event, so it tests the old merge with the old base. Close and reopen the PR
instead; the head commit stays the same. This was not tried here, because it changes GitHub.

## Each step

The commands are the same for all seven. Set `PR` and `HEAD` from the table. Do not start a step before the previous one
is complete.

```bash
R=othoth77/islam; PR=2; HEAD=22f2a3727fedbae9341862fc6cef79363fa85a6c
gh pr edit  $PR -R $R --base main                                  # not needed for #2
gh pr close $PR -R $R && gh pr reopen $PR -R $R                    # starts a fresh validate run on the new base
gh pr checks $PR -R $R --watch                                     # wait for the NEW run (it may first show the old one)
gh pr view  $PR -R $R --json baseRefName,headRefOid,mergeable,mergeStateStatus,statusCheckRollup
```

Stop here and check, before the merge:
- [ ] base is `main`, head is `$HEAD`, `mergeable` is `MERGEABLE`, and the `validate` run that
      succeeded started after the base change;
- [ ] the diff shows only this PR's own changes (after the base change, the earlier PRs' commits must be gone from it).

Only when both hold, in the same shell:

```bash
gh pr merge $PR -R $R --merge --match-head-commit $HEAD            # never --admin, --squash, --rebase, --delete-branch
git fetch origin && git rev-parse origin/main
```

After the merge:
- [ ] `git diff $HEAD origin/main` prints nothing for #2 and #8. For #3 to #7 it prints only the two added lines
      (`env:` and `PYTHONDONTWRITEBYTECODE`) in `.github/workflows/validate.yml`;
- [ ] `git rev-list --parents -n 1 origin/main` shows two parents, the previous `main` and `$HEAD`;
- [ ] the `push` run of `validate` on the new `main` commit succeeded. Wait for it;
- [ ] in a fresh full clone, `validate_quran.py` and `check_sources.py` pass.

| Step | Also check | If it goes wrong after the merge |
|---|---|---|
| 1, #2 | no quarantined text: `check_sources.py` reports `quarantined=27`, 0 errors | **Do not revert.** Fix forward with a new PR |
| 2, #3 | `python3 -m engine.build_index --check`: 0 differences | revert PR |
| 3, #5 | tests pass (golden queries, statistics) | revert PR |
| 4, #4 | tests pass; the API starts on `--port 0` and `/health` is healthy | revert PR |
| 5, #6 | no model file in the tree; no new runtime dependency (`engine/eval/requirements.lock` is for the evaluation only) | revert PR |
| 6, #7 | documents and logs only: `git diff --stat` touches only `audits/` | revert PR |
| 7, integration | everything in "Verify after the last merge" | revert PR |

**Revert PR:** `git switch -c revert-prN origin/main && git revert -m 1 <merge commit>`, then a normal PR with a passing
`validate`. Later merges build on earlier ones, so revert from the newest down. To bring the work back later, revert
the revert; merging the same branch again would add nothing.

**If a step fails before the merge,** nothing has changed on `main`. Stop there and leave the later PRs open.
A new commit on a lower PR changes the stack: rehearse again and get new checks for every head above it.

## Verify after the last merge

In a fresh full clone of `main`:

```bash
python3 scripts/validate_quran.py && python3 scripts/validate_markdown.py
python3 scripts/build_quran.py && python3 scripts/build_register.py && test -z "$(git status --porcelain)"
python3 scripts/check_sources.py && python3 scripts/check_duplicates.py && python3 scripts/verify_upstream.py
python3 -m engine.build_index --check
python3 -m unittest discover -s tests
sha256sum quran/metadata/source/tanzil-quran-uthmani-v1.1.xml   # 8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417
```

Then take a new backup and run `restore-test` on it.

## Release gate on the merge commit

G8 looks up the exact commit that is checked out. A merge commit is a new commit, so **a green check on a PR head does not
count for `main`**. Only a run on the merge commit does, normally the `push` run. Checked with `release_gate.github_ci`,
the first three rows with simulated GitHub answers:

| Situation | G8 |
|---|---|
| PR head succeeded, merge commit has no completed run | FAIL, `no completed GitHub Actions check run` |
| merge commit succeeded | PASS |
| merge commit succeeded, a later run on it failed | FAIL: the latest completed run decides |
| real, `f09c6d4` (`main` today) and `29f2227` | FAIL: `failure` |

**Not run to the end:** `release_gate.py v1.0.0` on the rehearsed final merge commit was started and then cancelled, because
the shared machine was overloaded. On that commit these passed when run one by one: `validate_quran`,
`validate_markdown`, `check_sources`, `check_duplicates`, `build_quran` and `build_register` with no diff, and
`build_index --check`. `verify_upstream` and the full test suite were not run on it, but both passed later on a simulated
merge of all seven heads ([results](local-ci/README.md)). The gate itself has not been run on a merge commit.

Never use `--skip-github` for a release decision. It always leaves G8 failed.

## Tag and release (only when the gate prints ALLOWED)

1. Set the release date in `CHANGELOG.md` under `## [1.0.0]` with a small PR, merged like the others.
2. Wait for `validate` on the resulting `main` commit.
3. In a fresh full clone of `main`:

```bash
set -e
git switch main
git pull --ff-only
python3 scripts/release_gate.py v1.0.0          # stop unless it prints "release v1.0.0: ALLOWED" and exits 0
git tag -a v1.0.0 -m "v1.0.0: Quran, Hafs (Tanzil Uthmani v1.1)"
git push origin v1.0.0
```

`set -e` stops the script if the gate refuses. The tag starts `validate` again and enforces the gate there. When that
run has succeeded (`gh run list -R othoth77/islam --branch v1.0.0`, then `gh run watch <run id> --exit-status`):

```bash
gh release create v1.0.0 -R othoth77/islam --verify-tag --title "v1.0.0: Quran, Hafs" --notes-file NOTES.md
```

If the tag's run fails on a download, re-run it: until then G8 fails for this commit.

The notes come from `CHANGELOG.md` and must say: Hafs only; no Qalun or Warsh; no classical work, tafsir, hadith or
translation; the engine is a local tool; this project has not done a human comparison or scholarly review of the text;
Tanzil attribution. Do not attach a backup bundle: its history holds the quarantined texts.

**Check the release:** clone the tag in full, run the list above, and compare `git rev-parse v1.0.0^{commit}` with the
commit that passed the gate.

**Undo:** before the tag is pushed, `git tag -d v1.0.0`. Afterwards, mark the release as withdrawn in its notes and
publish v1.0.1. Do not move or reuse a published tag: people may already have it.

## What only the owner can do

1. Resolve the GitHub billing lock.
2. Approve the seven merges, and later the tag and the release.
3. Decide on branch protection. Suggested: turn on `enforce_admins`, disable squash and rebase merging for this repository.
4. Choose where the off-machine backup copy lives.
5. Name a production host and domain, if one is wanted, and commission the security review that must come first
   (`engine/OPERATIONS.md`, "Before any public exposure").
