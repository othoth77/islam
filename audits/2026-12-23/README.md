# Completion review, 2026-12-23

Branch `integration/v1-completion`, on top of #7 (`29f2227`). The review did not change the heads of #2 to #7. #2 then got one
commit of its own, `22f2a37`, which is merged here.
**Nothing here was merged, tagged, released or deployed, and GitHub Actions has not run successfully** (the account is
locked for billing). The reviews below were done by AI agents. They are not a human, scholarly or legal review.

## Who checked what

| Part | Result |
|---|---|
| A. Security | No critical, high or medium finding. I1, I2 and the low findings A1 to A10 are fixed |
| B. Search | A letter unknown to FTS5 widened a query to unrelated ayat: fixed. 1,394 queries against an independent oracle, 0 mismatches after the fix |
| C. Sources and licences | 6,236 of 6,236 ayat byte-identical to the pinned source; 166 of 166 `last_published` fingerprints match; documentation corrected |
| D. API | D1 to D12 fixed, all low or informational. No response with a text that differed from the source |
| E. Independent review of the result | Approved with nits on `af9a9ec` (two low, three informational). The re-review of the fixes on `043b570` found that one of them let a constructed leak through (N1, low); it is fixed, with that construction as a test. `7780da4`: approved, no new finding. Later commits change documents, logs and harness files, and bring in the workflow fix of #2; two more agents checked the corrected documents before they were pushed, and their findings are applied |
| Local CI | [Results and harness](local-ci/README.md) |
| F. Release and recovery | [Merge, release and rollback plan](release-plan.md), [operations guide](../../engine/OPERATIONS.md), backup with a tested restore |

`quran/` and `sources/` have no difference from `29f2227`.

## Open, for the owner

1. **`main` still serves the 166 files of the 27 quarantined works** until #2 is merged. They stay in the git history after that.
2. GitHub Actions: the billing lock. Release gate G8 stays BLOCKED until `validate` has succeeded on GitHub.
3. `sources/` has no row in [LICENSES.md](../../LICENSES.md). CC BY-SA 4.0, like the other project pages, is a proposal, not a decision.
4. There is no deployment target. Public exposure of the API needs the steps in the operations guide.
5. A place for a backup copy off the machine. It must be private, because the history holds the quarantined texts.

## Known limits

- The leak check misses a visible change every 47 letters or fewer, and text hidden by CSS ([QUALITY_POLICY.md](../../QUALITY_POLICY.md) §4).
- The default index check covers the Quran text, not the derived data or index b-trees; the API uses the full check.
- Modern spellings such as «الصلاة» find nothing, because the Uthmani text spells them differently ([engine/QUALITY.md](../../engine/QUALITY.md)).
- Not run: a long load test, an unloaded benchmark, other browsers, and the example systemd unit.
