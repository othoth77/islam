# Security review, 2026-12-23 (base 851d9b6)

An internal defensive review by a build agent, by reading and with small local probes. It is not an independent review and
not a review for public exposure. Severity assumes today's use: one person's machine, loopback, nothing deployed.

**Result:** no critical, high or medium finding. Eight low or operational defects were fixed here (P2 was first a proposal), three changes were
handed to other agents, and the known limits stay as they are.

## Fixed

| # | Severity | Place | Problem | How it could matter | Fix |
|---|---|---|---|---|---|
| S1 | operational | `scripts/verify_upstream.py`, `fetch` | no retry | one timeout among 29 downloads failed the whole check (seen in Local CI) | at most 3 attempts per file and 10 retries per run, pauses of 2 s and 8 s, each retry printed |
| S2 | low | same, `main` | `openiti_file` was joined to the scratch folder unchecked | a change to JSON files alone could make the script write a file at any path the user can write. Reproduced: a file appeared outside the scratch folder. The importer's own check (audit A9) runs only afterwards. It needs a person to run the script on an unreviewed change | only plain file names; refused before any download |
| S3 | low | same, `fetch` | any URL scheme, redirects to http, no size limit, no total time limit | the sha256 protects the content, so the risk is a local file read as a "download" (reproduced with `file://`), memory use and a hanging run | https on every hop, 64 MB per file (largest pinned work: about 29 MB), 60 s per read, 300 s per attempt |
| S4 | low | same, `main` | unknown options were ignored | a mistyped `--offline` went online without a word | unknown options are refused (exit 2) |
| S5 | low | `scripts/import_openiti.py`, `main` | `dest` could be a section such as `fiqh/hanafi`; the importer deleted it with every work in it | a wrong line in the JSON deletes other works from the working copy; git still has them if they were committed | refuses a folder that holds anything it did not write; nothing is deleted |
| S6 | low | `scripts/backup.py`, `create` | a relative folder failed on Python 3.10 and 3.11 (git runs elsewhere, and `mkdtemp` keeps the path relative there); a ref name that is not UTF-8 stopped it with a traceback | no backup is made; nothing is damaged. The first was reproduced by simulating the old `mkdtemp`, not on those versions | the folder is made absolute; ref names pass through as bytes |
| S7 | low | `engine/deploy/quran-engine.service.example` | core dumps were not switched off | a dump could hold search text, which can reveal beliefs. Example only, never installed | `LimitCORE=0` |
| P2 | low | `engine/stats.py`, `main` | `--out` wrote in place, so a hard link was written through (reproduced) | the path check cannot see that the link's other name is a tracked file | `build_index._atomic_write`: a new file is moved into place |

What counts as transient in S1: timeouts, resets, unreachable network, temporary DNS failure, a TLS connection cut short, a body
shorter than announced, and HTTP 502, 503 or 504. HTTP 4xx (408 and 429 included), HTTP 500, a bad certificate, a file that is
too large and a wrong sha256 fail at once. A wrong hash is compared once, after a complete download, so a retry cannot turn it
into a pass. The final failure still exits with 1. If every server stalls, the run can exceed the 30 minutes of the workflow
job, which then fails.

`engine/SECURITY.md` still said that there is no server. That is corrected.

## Proposed and handed over (not applied on this branch)

P1 went to the API agent, P3 and P4 to the ranking agent. Their branches show whether they were applied.

| # | Severity | Place | Problem | Proposed change |
|---|---|---|---|---|
| P1 | low | `engine/api.py`, `App.handle` | only `Sec-Fetch-Site: cross-site` is refused. A page of another local program (`http://localhost:3000`) is `same-site`, because a site ignores the port. Probe: 200. It cannot read the answer (no CORS headers) but can use the two search slots | refuse when the value is in `("cross-site", "same-site")`; the engine's own page sends `same-origin`. Add `same-site` to `test_cross_site_browser_requests_refused` |
| P3 | low | `engine/eval/fetch_models.sh` | `curl -L` may follow a redirect to http and has no size or stall limit; sha256 and size are checked, but only afterwards | add `--proto '=https' --proto-redir '=https' --max-filesize "$size" --connect-timeout 30 --speed-limit 1024 --speed-time 60` |
| P4 | low | `engine/eval/*.sh` | the fixed folder `/var/tmp/islam-p4` is in a place every local user can write. Another user who creates it first controls the scripts that `run_all.sh` starts. No effect on a machine with one user | after `mkdir -p`, stop unless `[ -O /var/tmp/islam-p4 ] && [ ! -L /var/tmp/islam-p4 ]` |

## Open items of earlier audits

| Item | State now |
|---|---|
| I2, `export-subst` not refused | **closed**: `content_attrs` in `check_sources.py` refuses `export-subst` and `export-ignore`, also with `-`, with a value, in a macro and after a quoted pattern (probed). The repository has no `.gitattributes` |
| Inserted letters defeat the leak check | **still true, accepted limit**: on synthetic text, one extra letter after every 47 letters leaves 0 matches. `QUALITY_POLICY.md` says so. A smaller window would report more false matches; review by a person remains the control |
| Swap of the index and back during a request (ABA) | **still possible in theory, accepted**: it needs write access to the index folder. Answers are checked against the copy in memory, so Quran text cannot be altered; hits could be left out |
| One client can use all connections or both search slots | **accepted for loopback**: the limits are global. A proxy with limits per client is a condition for exposure (`engine/OPERATIONS.md`) |

## Checked, no finding

- **Query cost.** Slowest of 17 probes, handling and validation together: 63 ms (prefix mode, 100 one-letter words, 100
  results). Whole surahs: 5 ms. Earlier audits measured 0.36 s for the worst accepted exact query; not repeated.
- **HTTP.** Total deadline of 10 s, 32 connections, slots released in `finally`, no request bodies, `Host` list always on (this
  stops DNS rebinding), GET only.
- **SQL and FTS.** Bound parameters; column names come from fixed tables; FTS terms are quoted.
- **Page.** All data goes in through `textContent` or text nodes; the CSP allows the inline script and style by hash only.
- **Logs.** No query text, no unknown path, control characters escaped, failures by type only.
- **Index.** Built in a private folder and moved into place; links refused; checked in full at start and pinned by identity,
  ctime included.
- **XML and JSON.** The engine checks the sha256 of the XML before parsing; `validate_quran.py` parses it even after
  reporting a mismatch, which matters only for a hostile local file and still ends in failure.
- **Subprocesses.** Argument lists, no shell. The refs of a backup go through stdin, so a ref name cannot become an option.
- **Backups.** The folder has mode 0700; `restore-test` runs code from the bundle, as documented.
- **Workflow.** `contents: read` and `checks: read`, no `pull_request_target`, no stored credentials, the tag name is quoted. Both
  action commits equal the release tags named beside them (read from GitHub today). `ubuntu-latest` and Python `3.12` move with
  their patch versions: accepted.

## Not covered

The Python files under `engine/eval/` and the harness scripts under `audits/` were not reviewed. No real download, backup of
this repository, load test or start of the systemd unit was made.

## Tests

`tests/test_security_hardening.py` (17 tests, no network, Python 3.14 and 3.12), `tests/test_backup.py` (10) and
`UpstreamRederivationTests` (2) pass on the changed scripts as a developer check, not CI. **Postponed:** the full suite, the real
`verify_upstream.py`, `check_sources.py`, `backup.py create` and `restore-test` on this repository, and the release gate.
