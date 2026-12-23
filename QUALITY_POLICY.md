# سياسة الجودة والنشر — Quality and publication policy

هذه السياسة تحدد متى يُنشر نص في هذا المستودع، وكيف تُسجَّل حالته، ومتى يُسمح بإصدار نسخة.
This policy defines when a text may be published in this repository, how its status is recorded,
and when a release may be tagged. It is a project policy, **not legal advice**.

## 1. Five separate status dimensions — خمسة أبعاد مستقلة

Every entry in `sources/source-register.json` carries five dimensions and a publication state.
They are never merged into a single "verified" label.

| Dimension | Values | Who may set it |
|---|---|---|
| **Provenance** — المصدر | `pinned` (upstream file identified by commit + sha256), `documented`, `unpinned`, `unknown`, `not-applicable` | maintainer, with evidence in the register |
| **Licence** — الترخيص | `explicit-licence`, `assessed-pending-legal-review`, `uncertain`, `restricted`, `unknown`, `project-own` | maintainer; `legal_review: done` only after a qualified person reviewed it |
| **Integrity** — سلامة النص | `byte-identical-to-pinned-source`, `upstream-hash-verified`, `not-checked`, `not-applicable` | scripts only |
| **Human comparison** — المقابلة بالطبعة | `not-done`, `partial`, `done`, `not-applicable` | a person, with a review record file |
| **Scholarly review** — المراجعة العلمية | `not-done`, `partial`, `done`, `upstream-only` | a qualified scholar, with a review record file |

`check_sources.py` rejects `partial`/`done` for human comparison or scholarly review unless
`review_records.<dimension>` points to an existing file describing who reviewed what, when,
against which edition.

## 2. Publication rule — قاعدة النشر

A work is **published** (its text is in the tree) only if **all** of these hold:

1. Provenance is `pinned`: exact upstream file, commit and sha256 recorded.
2. Integrity is machine-checked (`byte-identical-to-pinned-source` or `upstream-hash-verified`).
3. Licence is either
   * `explicit-licence`: the publisher of the digital text grants redistribution in writing
     (e.g. Tanzil for the Hafs Quran), or
   * `assessed-pending-legal-review`: the project assessment below finds a basis, and the work is
     clearly labelled as not legally reviewed.
4. Licence evidence URLs are recorded.

### Project assessment for OpenITI texts

OpenITI releases its corpus under CC BY-NC-SA 4.0. That licence covers OpenITI's own work;
it does not by itself settle rights in modern material that may sit inside a digitised edition.
A work from OpenITI passes the project assessment only if:

* the author died before 1900 CE (the original text is old enough to be out of copyright
  everywhere), **and**
* the pinned upstream file contains **no substantive modern editorial text**: no editor's
  introduction, no footnote bodies, no modern grading or *takhrij*. Bare text, section headings,
  page markers and number references are not treated as substantive editorial text.

Anything else, and anything the assessment leaves uncertain, is **quarantined**: its text is removed from the tree, and its evidence stays in the
register (pinned URL, sha256, reason, required action, reproduce command). Quarantine is lifted
only by a recorded legal review (a record under `sources/reviews/`, which may rest on written permission
from the rights holder), never by a script.

The non-commercial (NC) condition of OpenITI's licence applies to everything taken from it.

**Current state (owner decision 2026-12-19):** no classical work is published, whatever its assessment, until
its legal review is recorded. Only the Hafs Quran (explicit licence) is published.

## 3. Hard rules — قواعد لا استثناء فيها

* Never change Quran text. Derived Quran files must be byte-identical to the pinned source and
  carry the complete Tanzil copyright block.
* Never invent a missing passage, a hadith grade, an attribution or a completion figure.
* Keep an author's own judgements (e.g. al-Tirmidhi's *hasan sahih*) as part of the text. Modern
  gradings are editorial material: import them only with their own licence and attribution.
* OCR output is never labelled as verified. Any OCR import needs a quality report (engine, sample
  error rate, reviewer).
* Do not disable or weaken a failing check to get a green build.
* No secrets, tokens or personal data in the repository.

## 4. Automated checks — الفحوص الآلية

| Script | Blocks on |
|---|---|
| `scripts/validate_quran.py` | changed source (sha256 lock), wrong counts, missing/duplicate/unexpected ayah IDs, any text difference, altered copyright block |
| `scripts/build_quran.py` + `git diff` | non-reproducible Quran files |
| `scripts/build_register.py` + `git diff` (whole tree) | register, bibliography, CONTENT_STATUS.md or a generated section index edited by hand or out of date |
| `scripts/check_sources.py` | missing fields or evidence, publication rule violations, quarantined text in tree, unrecorded review upgrades, sha256 mismatch, unregistered files, duplicate upstream, unknown top-level entries, oversized READMEs or non-content files, front matter disagreeing with the register, clearance/verification wording not backed by a recorded review, `legal_review: done` (or a done/partial human or scholarly review) without a review record in `sources/reviews/` whose front matter names the work, the review, the reviewer, the date and the conclusion, a published entry still carrying quarantine fields, a folder in the content directories that is neither a section nor a published work, more Arabic letters than the budget in a file that is not a hash-locked published work (2,000 in the content directories, 5,000 elsewhere; counted after Unicode NFKC, so presentation forms count), a file outside published works that is not UTF-8 or holds control characters (UTF-16 without a byte-order mark), a file or folder name outside `A-Z a-z 0-9 . _ / -`, an Arabic letter the leak check cannot read (Supplement, Extended and dotless forms), a bidi override or isolate character or a `<bdo>` tag (up to 20 in a `.py` file), a tracked symbolic link or submodule, a git attribute that changes content in the working tree or in `git archive` (`working-tree-encoding`, `filter`, `ident`, `export-subst`, `export-ignore`) (these rules, the letter budget and the size limits are applied to HEAD and index blobs as well as to working copies), any file (Quran files included) matching the quarantined works as last published at more than 40 probes, or at more than 150 across the whole tree; both sides are compared as runs of Arabic letters, tree files as written, with HTML comments and tags removed, and with link and image targets, titles, reference labels and multi-line tags removed as well, read forwards and backwards (entities decoded, Unicode NFKC, letter variants folded, every other character and every separator removed) in 48-letter passages probed every 16 letters (Quran passages ignored), and `last_published` fingerprints that are incomplete, untrue to the git objects or not at the last commit that contained the work (needs full git history) |
| `scripts/check_duplicates.py` | byte-identical content files, duplicate work definitions |
| `scripts/verify_upstream.py` | a published text that is not byte-identical to a fresh re-import of its pinned upstream file (catches hand edits, invented passages or grades, truncation, text moved between works); Tanzil sources differing from tanzil.net |
| `scripts/validate_markdown.py` | invalid UTF-8, NUL/U+FFFD, unclosed front matter, unbalanced fences, broken internal links and anchors |
| `tests/` | a validator that fails to detect a tampered copy |

These scripts check recorded evidence and text integrity. They cannot establish who owns the
rights in a text, and they cannot stop someone with write access from changing an assessment or the
source lock itself: such changes are routed to the owner by `.github/CODEOWNERS` and must be reviewed.
Known residual gaps: third-party text that is not one of the quarantined works, placed in small amounts under the
Arabic-letter budgets in pages that are not hash-locked, is not detected; quarantined text re-encoded beyond these
normalisations (base64, transliteration, images), paraphrased, or written with other letters of the basic Arabic block
that only resemble the original (such as U+06AB for kaf) is not detected. In figures: a passage shorter than 48 letters (about 9 words) is never matched; one changed,
inserted or dropped letter every 47 letters or fewer (one every 8 to 12 words; the
usual invisible places, such as link targets, titles, comments and tags, are read, but a letter can still be hidden in
others, such as elements that a style or the `hidden` attribute hides, or code-fence info strings) defeats the check; and
about 700 contiguous letters (about 140 words) in one file, or about 2,400 letters across the tree, stay under the
limits; the leak check reads the quarantined
texts from git history, so it needs a full clone, and it reads what git stores or would add (HEAD and index blobs from the
object store, working copies, untracked files git does not ignore; all of them must be plain UTF-8 without control
characters and have plain ASCII paths); text in commit messages, branch or tag names is not read; local outputs that git ignores (a built search
index under `build/`) are not read; `verify_upstream.py` uses the repository's own importer as its reference, so
a change to the importer must be reviewed on its own; the wording lint matches a fixed list of phrases.
`verify_upstream.py` needs network access to raw.githubusercontent.com and tanzil.net.

## 5. Release gates — بوابات الإصدار

`python3 scripts/release_gate.py vX.Y.Z` must print `ALLOWED` before a tag is created:

| Gate | Condition |
|---|---|
| G1 | every validator and the test suite pass |
| G2 | README, SOURCES, LICENSES, CONTENT_STATUS, QUALITY_POLICY, CONTRIBUTING, CHANGELOG, ROADMAP, RESEARCH_BACKLOG exist |
| G3 | rebuilding generated files gives a zero diff |
| G4 | every published work has an explicit licence **or** a completed legal review |
| G5 | no quarantined text in the tree |
| G6 | CHANGELOG has an entry for the version |
| G7 | known scope limitations (Qalun, Warsh) are recorded |
| G8 | the most recent completed GitHub Actions `validate` check run on the commit in othoth77/islam succeeded (local runs, other repositories and forks do not count) |

If only some works meet G4, the release must be named and described as a limited release
covering only those works.
