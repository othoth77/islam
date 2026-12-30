# خارطة الطريق — Roadmap

The path from today to a stable version, and what comes after it. No dates are promised: each stage has an entry
condition, an exit condition and a named decider. Status of every work: [CONTENT_STATUS.md](CONTENT_STATUS.md).
Rules: [QUALITY_POLICY.md](QUALITY_POLICY.md).

**Deciders.** *Owner*: the repository owner. *Developer*: whoever maintains the code, AI agents included. *External person*:
a human outside the project with the needed qualification. An AI review never replaces an owner or external decision.

## Where things stand (2026-12-23)

- `main` holds the first import only. The trust baseline and the search engine are in seven open pull requests
  (#2, #3, #5, #4, #6, #7, #8, in that order). None is merged, tagged, released or deployed.
- Until #2 is merged, `main` still shows the texts of the 27 quarantined works.
- GitHub Actions does not start: the owner's account is locked for billing. Local CI does not replace it.
- Heavy tests of the current build round are postponed by the owner and count as **not run**
  ([list](audits/2026-12-23/build-round/deferred-tests.md)).

Done on those branches: the Hafs text pinned to Tanzil and checked byte for byte; the register with five status
dimensions; the quarantine with preserved evidence; validators with tamper tests; the release gate; the
[search engine](engine/README.md) with statistics, a local API and a cite-only assistant; backup and
[operations guide](engine/OPERATIONS.md).

## Path to a stable version

| Stage | Entry condition | Exit condition | Who decides |
|---|---|---|---|
| **1. Finish the build round** | #2 to #8 are frozen | The new branches are joined on one integration branch with one pull request above #8; an independent review has no open serious finding; the documents describe what is in the tree | Developer |
| **2. Run the postponed tests** | Stage 1 done; the owner lifts the postponement | Every row of the list has a result on the final head, and every `FAIL` is fixed and run again | Owner (when), developer (result) |
| **3. Restore GitHub Actions** | None; can start today | A fresh `validate` run on #2 succeeds | Owner: only they can resolve the billing lock |
| **4. Merge the stack** | Stages 2 and 3 done; a backup has passed `restore-test`; the merge rehearsal is repeated with all heads | All pull requests are on `main` in order, each with its own successful `validate` run, by **merge commits only** ([plan](audits/2026-12-23/release-plan.md)) | Owner approves; developer carries out |
| **5. Settle what a version fixes** | Stage 4 done | The items below are closed, each in its own pull request | Developer; the owner for the first item |
| **6. Release `v1.0.0`** | Stage 5 done; the release date is in `CHANGELOG.md` | `scripts/release_gate.py v1.0.0` prints `ALLOWED` (all gates, G8 included), then the tag and its own `validate` run succeed | Owner |

Stage 5, from the architecture review of 2026-12-23:

- [ ] **Decide whether the version number stays part of `content_sha256`** (A3). Today `__version__` is hashed into the index, so
      a new number changes the pinned hash although no text changed. Do not change `__version__` before this is decided.
- [ ] Move the validators of all routes from `assistant.py` to a module of their own, `contract.py`, unchanged, and give
      the response format a version (A5).
- [ ] Shorten the test run without removing a check: the release gate and the tamper script repeat work, and several test
      classes build the same index (A9).

Known limit of this design: the leak check compares with the quarantined texts in the git history, so that history must
stay complete for good (A8). If it ever has to be cleaned, the check must first be rebuilt on stored fingerprints. The owner decides.

## Open decisions for the owner

Facts from the data and sources review of 2026-12-23. Several concern rights or licence wording; this list draws no conclusion.

| # | Question | Fact |
|---|---|---|
| D1 | When is #2 merged, and should `LICENSES.md` say meanwhile that the tip of `main` holds the quarantined texts? | `LICENSES.md` names older commits only |
| D3 | How should the licence of the Quran **metadata** be worded? | It is stated in three ways: `LICENSES.md`, `quran/metadata/surahs.json` and the register. A fix touches `quran/`, a protected path |
| D4 | Which licence covers `sources/`? | `LICENSES.md` has no row for it |
| D5 | Which licence covers the code inside `audits/`? | One row puts all of `audits/` under CC BY-SA 4.0; scripts elsewhere are MIT |
| D6 | Should `LICENSES.md` name `.gitignore`, and should the root have a `LICENSE` file? | Neither exists today |
| D9 | How should the pages speak about hadith gradings? | `hadith/README.md`, `SOURCES.md` and `RESEARCH_BACKLOG.md` word it differently |

## Engine features

These do not block `v1.0.0`. A feature enters when it has its own module, a closed response format, tests with
independently computed values, and measured errors. The developer proposes; the owner decides on new data or models.

- [x] Ranked any-word search (`engine/rank.py`) and source evidence per ayah (`engine/provenance.py`): in the build round, heavy
      tests not run
- [x] API routes for the surah list, ranges, counts and an OpenAPI description: in the build round, heavy tests not run
- [x] Family search (`engine/family.py`): ranked search that also finds related forms of a word. Its rules await the same linguistic review
- [x] Search by modern spelling (`engine/spelling.py`): in the build round, heavy tests not run. Its rules await the linguistic review below
- [x] Modern-spelling and ranked modes in the API and the page (`mode=modern`, `mode=ranked`): in the build round, heavy tests not run
- [x] Compare the modern-spelling mode with its reference set and record the differences: `test_modern_reference_set`, heavy tests not run
- [ ] Roots and lemmas: only after a data source with a clear licence is found ([engine/MORPHOLOGY.md](engine/MORPHOLOGY.md)). Owner
- [ ] Semantic search: only after the human review of the question set below ([engine/SEMANTIC.md](engine/SEMANTIC.md)). Owner

## Reviews by people

They can run beside the stages above. None has started, and no result may be claimed before its record exists.

| Review | Entry condition | Exit condition | Who decides |
|---|---|---|---|
| **Linguistic review of the search**: hand labels of the affix mode, rules, exceptions and lists of omitted endings of the modern-spelling mode, stems and word families of the family mode, evaluation questions, both modern-spelling reference sets (all written by AI agents) | The rules and lists are stable (after stage 1) | A named reviewer's record; corrections merged | External person who knows Arabic and the Uthmani rasm |
| **Scholarly review of the aqeedah overview pages** | None | A review record as `QUALITY_POLICY.md` requires | External scholar |
| **Legal review of the quarantined works** | The owner commissions it; the register can record a finished review (D2: today the builder always writes `not-done`) | A recorded conclusion per work. A work returns only with `legal_review: done` **and** the owner's decision | External lawyer, then the owner |
| **Comparison with the printed editions** | A work is about to be republished | A review file per work | External person |
| **Permission for Qalun and Warsh** | The owner sends the [request](audits/2026-12-19/kfgqpc-permission-request.md) | Written permission or an explicit licence | Rights holder, then the owner |

## Public exposure of the engine

Not part of `v1.0.0`; the engine stays a local tool. **Entry:** a release exists and the owner has named a host, a domain and an
operator in writing. **Exit:** every point of "Before any public exposure" in [engine/OPERATIONS.md](engine/OPERATIONS.md#before-any-public-exposure)
is met, including a security review by an independent external person. **Decides:** the owner.

## Later content

Only after the release and the reviews each item needs:

- [ ] Qalun 'an Nafi' (priority for Tunisia) and Warsh 'an Nafi', each as `quran/riwayat/<name>/` with its own source lock and
      validator (Madani count; 6,214 ayat, computed from the King Fahd Complex files on 2026-12-19, to be checked again at import)
- [ ] Missing foundational works listed in [RESEARCH_BACKLOG.md](RESEARCH_BACKLOG.md), Maliki first
- [ ] Hadith gradings, only from a dataset with an explicit licence, stored separately from the text
- [ ] Glossary
- [ ] Optional: per-hadith anchors and cross-references, when numbering is verified per edition
