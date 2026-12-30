# Local CI for #9, 2026-12-30

The owner asked for the tests postponed on 2026-12-23. Local CI is not GitHub CI: GitHub's `validate` has not run because of
the account's billing lock, so release gate G8 is BLOCKED. The state of each postponed test is in
[deferred-tests.md](../../2026-12-23/build-round/deferred-tests.md).

| Tested commit | Result | Log |
|---|---|---|
| #8 `851d9b6` | the 10 steps of `validate.yml` PASS, 256 tests, 27 of 27 downloads | [pr9-d534d31.log](pr9-d534d31.log) (same run) |
| #9 `d534d31` | **FAIL**: 8 of 10 steps; 2 errors in 405 tests, so the gate preview after them did not run. The simulated merge of all eight failed in the same way | [pr9-d534d31.log](pr9-d534d31.log) |
| #9 `9f70f86` | the 10 steps PASS, 406 tests; 27 of 27 tamper cases caught; 166 of 166 fingerprints match; G1 to G7 PASS, G8 BLOCKED. The simulated merge of all eight has the same files as `9f70f86` and passes too | [pr9-9f70f86.log](pr9-9f70f86.log) |
| #9 `9f70f86` | merge rehearsal 8 of 8 as expected; backup, `verify`, `restore-test` and the machine part of the restore checklist PASS; a damaged bundle is refused; benchmark | [post](pr9-9f70f86-post.log), [backup](pr9-9f70f86-backup.log) |
| `864ae28` | two-hour soak test. `engine/` differs from `9f70f86` in the changelog only | [soak-864ae28.log](soak-864ae28.log) |

A log cannot be part of the commit it tests. The result for the commit that adds this folder is in the description of #9.
Local CI uses Python 3.14, `validate.yml` uses 3.12.

## What the tests found

1. **The test files filled the disk of the job.** `tests/test_engine_provenance.py` kept every copy of `quran/` until its last
   test: 525 MB, and `/tmp` has 512 MB there. Two tests failed with "No space left on device". Each copy is now removed after its
   test (peak 83 MB). No limit was raised and no test was removed. `1cc15a6`
2. **The API server kept memory after each request**, 6 to 20 KB depending on the Python version, until Python's garbage
   collector ran. A handler and its deadline timer referred to each other. The first soak run showed it (96 to 121 MiB in 30 s). The defect
   is older than #9. Fixed with a test that fails without the fix. `864ae28`
3. **The retry code worked on a real failure.** In the run on `9f70f86` one download (sahih-bukhari) timed out and succeeded on the next attempt. Run
   `20261223T185914Z-pr8docs3` on #8 had failed for this reason.

An agent that did not write the fixes reviewed them, and also `7d7e101`, which had not been rechecked before. It approved all three. No person has.

## Benchmark

One client, 100 requests per route after the first, on the CI machine while the soak test was running. The table is in the
[log](pr9-9f70f86-post.log). Start-up took 2.55 s. Median times were 0.6 to 21.4 ms; the first `/stats` request took 1.08 s and later ones 4.3 ms. Memory was 84
MiB after start-up and 94 MiB after about 1,900 requests. Memory was not measured per route.

## Soak test

Two hours, four clients, a random mix of 19 requests including wrong ones, half a CPU, 256 MB memory limit. 270,190 answers, each equal
to its reference; no error, no refused request. Memory: 104.7 MiB after one minute, 110.1 MiB at the end. The limit for a failure, set before
the run, was 20 MiB of growth. Two hours cannot exclude slower growth over days.

## Not run

- D-07, the hardened model scripts: they refuse `/var/tmp/islam-p4` because its group can write to it, as designed. The owner decides.
- D-13, the page with a screen reader: needs a person.
- D-18, the example unit loaded by systemd: needs root. `systemd-analyze verify` accepts it.
- D-03, the restore checklist done by a person, and a restore on another machine.

Scripts: [harness](harness/). `final9.sh` also uses the parts described in
[2026-12-23](../../2026-12-23/local-ci/README.md).
