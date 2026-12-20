# Local CI run for PR #2 at commit e2a41a3 (2026-12-20)

**Commit checked:** `e2a41a3c83b60d4cd11963f69c0812584fcfdc4f`, the head of `v1-trust-audit` and of PR #2. The SHA was
the same before and after each run (local checkout, GitHub branch and the fresh clone), and the clone's tree had no
changes after each run.

**This is not GitHub CI.** GitHub Actions does not start for this account (billing lock). The checks ran on the
owner's Local CI host (Haddad) with MLCI Direct's isolation:
- the shared heavy-job lock, `/var/tmp/lci/heavy.lock`;
- an I/O-pressure and memory gate before the checks;
- the rootless podman CI image `mlci-py314-candidate:1222` (Python 3.14.11), started with
  `--cap-drop=ALL --security-opt=no-new-privileges --userns=keep-id`;
- no credentials mounted, and `--network=none` for every check except `verify_upstream` (network via pasta).

`othoth77/islam` is **not** in the MLCI Direct registry. Adding it would change Local CI's settings, which the owner
ruled out, so the harness in [harness/](harness/) runs the checks directly; `mlci-direct status` was only read. The
release gate runs on the host, because its G8 needs a read-only GitHub API call and no token is allowed into a
container.

## Final run: [run3.log](run3.log)

| Check | Result |
|---|---|
| validate_quran | PASS: 114 surahs, 6,236 ayat, 118 generated files byte-for-byte |
| validate_markdown | PASS: 161 files, 0 errors |
| build_quran rebuild, then `git diff` and `git status` | PASS: no change |
| build_register rebuild, then `git diff` and `git status` | PASS: no change |
| check_sources | PASS: 35 entries (editorial 1, not-imported 6, published 1, quarantined 27), 0 errors |
| check_duplicates | PASS: 128 content files, 0 duplicates |
| verify_upstream (online) | PASS: 27/27 quarantined works' pinned evidence resolves, Tanzil matches, 0 errors |
| unittest | PASS: 53 tests OK |
| C1: section indexes | PASS: 11 generated indexes equal the register; none lists a published work. A committed hand edit (Bukhari marked published) is caught by the unit test (exit 1) and by the rebuild diff (exit 1) |
| C2: last_published fingerprints | PASS: 27 quarantined works, 166 hashes (113 at 23535ce, 53 at f09c6d4), and all 166 equal the git objects at those commits |
| release_gate v1.0.0 | **FAIL (BLOCKED)**: G1–G5 and G7 pass. G6 fails: no `[1.0.0]` changelog entry. G8 fails: the GitHub check `validate` concluded `failure` because the job never started |

## Earlier runs (kept, not hidden)

- [run1.log](run1.log): two failures were in the harness, not the repository.
  - `verify_upstream`: exit 127, because `slirp4netns` is not installed on the host.
  - C1 tamper check: the unit test did catch the edit, but the harness compared the rebuild against HEAD without
    first committing the edit.
- [run2.log](run2.log): `verify_upstream` passed using pasta. The C1 harness lost the unit test's exit code to
  shell quoting, so it reported a failure; the test itself printed `FAILED`, as it should.

All three are complete runs from start to finish on the same commit; no result was set by hand. Local paths in the
logs are replaced with `<repo>`, `<lci>`, `<scratch>`, `<harness>` and `~`. sha256 of the unredacted logs:
run1 `925f6b8d…`, run2 `8985fc93…`, run3 `9061edfc…`.
