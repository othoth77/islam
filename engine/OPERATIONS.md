# Operations

How to run, upgrade, back up and recover the engine. **Nothing is deployed.** The project has no server, domain or
hosting target, and only the owner can name one. Everything here runs on one machine, on loopback.

Figures marked "measured" are single runs on the development machine (Python 3.14.4, git 2.53, shared hard disk,
2026-12-23), taken while other jobs were running. Treat them as an order of magnitude.

## Run locally

Requirements: Python 3.10+ with FTS5 in `sqlite3`, and git for the checks and backups. No packages to install.

```bash
python3 -m engine.build_index            # writes build/quran-index.sqlite (git-ignored)
python3 -m engine.build_index --check    # rebuilds in a temp dir, compares with engine/index-lock.json
python3 -m engine.api --quiet            # http://127.0.0.1:8723/
```

| Command | Exit code | Meaning |
|---|---|---|
| `build_index` | 0 / 1 | built / refused (source sha256, counts or output path wrong) |
| `build_index --check` | 0 / 1 | equal to the lock / different, or refused |
| `api` | 0 / 2 / 130 | stopped by a signal / did not start: index missing or refused, address refused, or port in use / Ctrl-C while starting |
| `provenance` | 0 / 1 / 2 | verified / a check failed / no evidence could be produced |
| `scripts/backup.py` | 0 / 1 / 2 | done / the backup is damaged, incomplete or does not restore / wrong usage or cannot run |

The build took 3 s on a quiet machine ([BUILD.md](BUILD.md)) and 7 to 12 s on a busy one. The API starts in about 5 s,
because it checks the whole index and builds the word tables of the modes `modern`, `ranked` and `family` first, and peaks at about
122 MiB of memory during start-up (three starts on a busy machine, 2026-12-30).

[`deploy/quran-engine.service.example`](deploy/quran-engine.service.example) is an example systemd unit for a later,
approved installation. It is not installed anywhere and has never been started. `systemd-analyze verify` accepts it, and
`systemd-analyze security --offline=true` rates it 0.9 (lower is better). Its filter allows every system call seen in a
traced build and server run.

## Health check

```bash
curl -fsS http://127.0.0.1:8723/health
```

Healthy means HTTP 200, `"status":"ok"`, 114 surahs, 6,236 ayat, and `source_sha256` equal to
`8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417`. The text itself is checked in full at start-up;
`/health` then only checks that the index file has not changed since.

The first `/stats` request after a start takes about a second and uses one of the two search slots; later ones reuse the result.
Do not use `/stats` as a health check.

To compare every ayah in the source, the index and the Markdown files, without the server (about five seconds):

```bash
python3 -m engine.provenance --all       # first line: VERIFIED: 6236 of 6236 ayat ...; exit code 0
```

What it does and does not show: [`PROVENANCE.md`](PROVENANCE.md). Answers of the server:

| Answer | Meaning | Action |
|---|---|---|
| 503 `index_changed` | the index file was replaced or modified while the server ran | restart; the new file is checked in full |
| 503 `busy` | connection or search limit reached | retry; if it lasts, look for a runaway client |
| 500 `citation_validation_failed` | an answer did not match the checked text and was withheld | follow "If the text fails verification" |
| no answer | process stopped | start it again and read its message on stderr |

## Signals

| Signal | Effect (measured) |
|---|---|
| SIGTERM, SIGINT (Ctrl-C) | stops accepting within 0.5 s, finishes accepted requests (at most 10 s), exit code 0. A second signal stops at once |
| SIGHUP | stops at once through the default action (Python reports -1) |
| during start-up | SIGTERM: -15, SIGINT: 130 |

The server writes no files, so stopping it at any moment loses nothing. There is no reload signal: restart instead. A
shell without job control starts `&` jobs with SIGINT ignored; stop those with SIGTERM.

## Logs and data protection

- By default each request writes one line to stderr with the client address, method, path and status. **The search text
  is never logged**, not even from a malformed request, and control characters are escaped. `--quiet` turns these lines off; use it for anything other than
  debugging, because `/ayah/...` and `/surah/...` paths still show what was read.
- Questions about religion can reveal a person's beliefs, which many privacy laws treat as sensitive. Do not collect them.
- The API stores no queries, sets no cookies and makes no outgoing connections. Answers carry `Cache-Control: no-store`.
  The page keeps nothing in browser storage.
- Search text is part of the URL (`?q=`). Any proxy in front of the API logs it unless its access log is off or drops
  the query string.
- Server failures always write one `ERROR:` line, also with `--quiet`: the kind of failure only, never the query. To
  investigate, reproduce the request locally with `App.handle`.

## Upgrade and rollback

Keep each version in its own checkout and point a `current` link at the one in use.

1. Take a backup (below).
2. Check out the new commit in a new folder. Clone the full history: `check_sources.py` needs it.
3. In that folder run `python3 scripts/validate_quran.py`, `python3 scripts/check_sources.py`,
   `python3 -m engine.build_index --check` and `python3 -m unittest discover -s tests`. Stop if any fails.
4. Build that version's index, start it on a spare port (`--port 0`) and run the health check.
5. Switch `current` and restart. Run the health check again.

**Rollback:** point `current` at the previous folder and restart. No data needs migrating. Do not carry an index from one
version to another: an index that does not match the version's lock is refused with exit code 2, and rebuilding takes
seconds. Do not run `ANALYZE` or `PRAGMA optimize` on an index either: they add tables, and it is then refused.

## Backup

```bash
mkdir -p /path/outside/the/repository               # the folder must exist and lie outside the repository
python3 scripts/backup.py create /path/outside/the/repository
python3 scripts/backup.py verify       /path/.../islam-<time>/islam.bundle
python3 scripts/backup.py restore-test /path/.../islam-<time>/islam.bundle
```

- **Written:** a new folder `islam-<UTC time>` with two files, `islam.bundle` and `islam.manifest.json`. Always copy or move
  **both, under these names**: `verify` and `restore-test` refuse a bundle without its manifest. Nothing is overwritten.
- **Saved:** `HEAD` and every branch, tag, `refs/backup/*` and remote-tracking ref of that clone, with full history. The
  Quran source is part of that history. `refs/backup/*` exists only in the maintainer's clone, not on GitHub, so run the
  backup there, after `git fetch --all`.
- **Not saved:** the index (rebuild it), uncommitted files (`create` prints a warning), stashes, other ref spaces such as
  notes, git settings, and GitHub's own data: pull request text, reviews,
  issues, branch protection. The maintainer can export those separately with `gh pr list --state all --json ...` and
  `gh api`.
- **Keep it private.** The history still holds the texts of the quarantined works. Do not attach a bundle to a
  release or share it.
- **Refused:** a shallow clone, a clone with `info/grafts`, a missing target folder or one inside the repository, and a `HEAD`
  whose Quran source does not match its own `source-lock.json`. If a ref changes during `create`, run it again.
- `restore-test` runs the validators stored in the bundle, so use it only on your own backups. It needs room for a full
  copy in the temporary folder (`TMPDIR`) and removes that copy afterwards.
- Note the printed bundle sha256 somewhere else. The manifest detects damage, not someone who rewrites both files.
- Keep two copies, one of them off this machine. Where is the owner's decision; none is configured today.

**When:** after every merge to `main`, before any risky git operation, and weekly while work is going on. No schedule is
installed. Delete old backups only after a newer one has passed `restore-test`.

| Step | Measured |
|---|---|
| `create` | 15 s, 42 MB, 305 MB of memory |
| `verify` | 0.1 s |
| `restore-test` (restore, compare all refs and the source sha256, run `validate_quran.py` and `check_sources.py`) | 20 s |
| `git clone --mirror` from the bundle | 3 s |
| clone from GitHub | 33 s |
| rebuild the index | 3 to 12 s |

- **RPO (work that can be lost):** nothing for commits pushed to GitHub, as long as GitHub or one other clone survives.
  For unpushed commits and `refs/backup/*`: everything since the last backup, so at most one week on the schedule above.
- **RTO (time to be back):** under 2 minutes of machine time by the figures above. Finding the copy and
  deciding to use it take longer; 1 hour is a target for a person who has read this page, not a measurement.

## Recovery

**The working copy is lost or damaged, GitHub is fine:** clone again, run the validators, rebuild the index.

**GitHub is lost too** (the push was rehearsed with a local empty repository, 2026-12-23):

```bash
sha256sum islam.bundle                             # must equal the value you noted when the backup was made
git clone --mirror islam.bundle islam.git
git -C islam.git for-each-ref                      # choose what to publish
git -C islam.git push <new-empty-repository> 'refs/remotes/origin/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
```

Never use `git push --mirror`: it would publish `refs/backup/*`. Then clone the new repository, run every validator,
and set branch protection up again (`audits/2026-12-23/release-plan.md` lists its values). The push above sends only what
GitHub had at the last `git fetch`. Branches that were never pushed are under `refs/heads/` in the mirror; push the ones you
need by name. `release_gate.py`
accepts only `othoth77/islam` on github.com, so a new address needs a reviewed change there.

### Restore checklist

- [ ] Both files, `islam.bundle` and `islam.manifest.json`, are in one folder.
- [ ] The bundle's sha256 equals the value noted when the backup was made.
- [ ] If any checkout with `scripts/backup.py` is left: `verify` passes, then `restore-test` passes.
- [ ] The mirror is cloned and its refs are looked through **before** anything is pushed. `refs/backup/*` stays private.
- [ ] A fresh full clone passes `validate_quran.py`, `check_sources.py`, `check_duplicates.py` and `build_index --check`, then the tests.
- [ ] `sha256sum` of the Quran source equals the value under "Health check".
- [ ] The index is rebuilt, not copied; `engine.provenance --all` says `VERIFIED`; `/health` is healthy.
- [ ] `git log -1` is the expected last commit; work done after the backup is listed as lost or found elsewhere.
- [ ] Branch protection is set again, and a new backup has been taken.

### What is still untested

- A restore with this checklist from start to end, by a person ([D-03](../audits/2026-12-23/build-round/deferred-tests.md)). A script
  ran the backup, the restore and the validators on `9f70f86` ([2026-12-30](../audits/2026-12-30/local-ci/README.md)); the figures above are older.
- Restoring on another machine, or from an off-machine copy: no such copy exists.
- Pushing to a new repository on GitHub. Only a local empty repository was used.
- Any schedule or alert for backups: none is installed.
- The upgrade, rollback and example systemd unit on a real installation: there is none.

`restore-test` does not run the test suite, rebuild the index or compare with tanzil.net.

## If the text fails verification

Signs: `validate_quran.py`, `build_index`, or the API at start-up reports a hash or text difference, or an answer gives
`citation_validation_failed`.

1. **Stop serving.** Showing no text is better than showing a wrong one.
2. **Do not repair by hand.** Do not edit `quran/`, and do not change `source-lock.json`, `index-lock.json` or a
   validator to make the error go away.
3. Keep the evidence: copy the folder and the index elsewhere; note the time, the commit and the exact message.
4. Find where the difference is:
   - `python3 -m engine.provenance --all` (or a reference such as `2:255`): names each copy that differs from the pinned source;
   - `sha256sum quran/metadata/source/tanzil-quran-uthmani-v1.1.xml` (expected value under "Health check");
   - `git status` and `git diff --stat -- quran sources`: a change on disk only;
   - `git log --oneline -- quran sources`: a committed change.
5. Fix by cause:
   - **Index only:** delete it, rebuild, run `--check`.
   - **Files on disk:** take a fresh clone, and find out what changed them (a person, a program or a failing disk).
   - **Commit on `main`:** undo that commit through a pull request. Do not force-push, and never revert the merge of
     PR #2 (`audits/2026-12-23/release-plan.md` says why).
   - **Every copy differs:** restore the last backup whose `quran_source.sha256` has the expected value.
6. Before serving again, run `validate_quran.py`, `check_sources.py`, `verify_upstream.py` (compares with tanzil.net,
   needs the network), `build_index --check` and the tests. All must pass. `verify_upstream.py` tries a transient network
   error again (3 attempts per file, 10 retries per run) and prints `RETRY`; a wrong sha256 is never retried. If it ends with
   `download failed`, nothing was compared for that file: run it again later. That is not a text error, and not a pass.
7. Record what happened under `audits/`. If wrong text was ever visible to others, say so publicly and name the ayat.

## Before any public exposure

Not allowed today. All of these are needed first:

1. **The owner's written decision**, naming the host, the domain and who operates it.
2. **An independent security review for public exposure.** The earlier reviews do not cover it ([SECURITY.md](SECURITY.md)).
3. **A reverse proxy with TLS** on the same host. The API stays on `127.0.0.1` and has no TLS of its own. Do not use
   `--allow-remote`. The API accepts only known `Host` names, so either the proxy sends `Host: localhost` or the API
   gets `--allowed-host <domain>`.
4. **Rate and connection limits per client in the proxy.** The API has only global limits (32 connections, 2 searches at
   once), so one client can block all others.
5. **Logs without search text** in the proxy as well as the API, and a short privacy notice.
6. **The licence notice.** Keep the Tanzil attribution and link that every answer carries.
7. **Operations:** the health check watched by someone, a backup off the machine that has passed `restore-test`, a
   rehearsed rollback, and a named person for incidents.
8. **A release** made from `main` with `release_gate.py` printing `ALLOWED`. Serve that tag, not a branch.
