# Changelog

## [1.0.0] — Hafs-only trust baseline (release candidate; not tagged)

The date is set when the `v1.0.0` tag is made. The tag is made only when `scripts/release_gate.py v1.0.0` prints
`ALLOWED`, which needs a successful GitHub CI `validate` check (G8). A local CI run does not satisfy G8.

**What this release publishes:** the Quran, Hafs 'an 'Asim, Uthmani script, from Tanzil Uthmani v1.1
(CC BY 3.0, verbatim), byte-identical to the pinned source: 114 surahs and 6,236 ayat in 114 surah files, plus a
full-text file and metadata. It also publishes the project's own pages (overviews, policy, status, audits) and code.

**What it does not publish:** no classical work. All 27 OpenITI works are quarantined: their texts are not in the
tree, and their register entries, pinned upstream URLs, sha256 values and the 166 per-file `last_published`
fingerprints are kept. 23 were quarantined by the owner's decision (2026-12-19) pending a legal review; 4 because of
the audit's findings. Qalun and Warsh, Tafsir al-Sa'di, hadith gradings and translations are not included.

**Owner decision (2026-12-19):** every classical work is temporarily quarantined pending a legal review.
Only the Hafs Quran and the project's own pages are published. Git history is not rewritten for now.

**Status model**
- Register schema 2: five separate dimensions (provenance, licence, integrity, human comparison, scholarly
  review) plus publication state; the single `imported-verified` label is removed.
- New `sources/rights-assessments.json` (per-work assessment) and generated `CONTENT_STATUS.md`.
- New QUALITY_POLICY.md, ROADMAP.md, RESEARCH_BACKLOG.md; LICENSES.md now states what OpenITI's licence
  does and does not cover.

**Content**
- Quarantined (text removed from the tree, evidence kept): 'Umdat al-Fiqh, Tafsir al-Qurtubi, Tafsir al-Tabari,
  Tafsir Ibn Kathir (after independent review).
- All 23 OpenITI works that passed the assessment were pinned to upstream commits (byte-identical to release
  v2025.1.9) and re-derivable byte-for-byte from them (`scripts/verify_upstream.py`), then quarantined by the
  owner's decision: their texts are removed from the tree; register entries, pinned URLs, sha256 values and
  the prior assessment are kept.
- Section indexes (`hadith/README.md` etc.) are now generated from the register.
- Attribution fixes: al-Mudawwana (Sahnun from Ibn al-Qasim, not Malik), Tafsir al-Jalalayn (al-Mahalli and
  al-Suyuti), notes on Abu Shuja', Khalil, Ibn Hisham, al-Ibana; Maqalat and Siyar editions; full titles
  for Muslim, al-Tirmidhi, al-Nasa'i.
- Converter: 2,876 empty `#` lines and one `[ج 0 …]` marker dropped; no text line changed.
- Aqeedah pages: neutral wording, "verbatim" overclaim removed.
- Quran: visible Tanzil attribution in every file; front matter status split into dimensions; ayah text unchanged.

**Checks**
- 2026-12-23: the source check also refuses tracked symbolic links, `export-subst`/`export-ignore`, bidi overrides and
  Arabic letters it cannot read, and reads text hidden in link targets and similar markup; gate G3 fails if a build
  fails; the workflow's actions are pinned to commits; the importer refuses paths outside the work folders.
- 2026-12-23: `scripts/backup.py` makes a full-history backup and proves that it restores.
- Quran: hand-maintained source lock (build refuses a changed source; download options recorded),
  byte-for-byte comparison of every generated file, allow-list of files, full copyright-block check.
- New `check_duplicates.py`, `verify_upstream.py`, `release_gate.py` (gates G1–G8) and an 83-case
  tamper/negative test suite; `check_sources.py` also enforces a top-level allow-list, size caps, front-matter
  agreement with the register and a clearance-wording lint; riwaya text requires an explicit licence.
- `.github/CODEOWNERS` for sources, Quran metadata, scripts, tests and workflows.
- CI: register reproducibility (whole tree), duplicates, tests, release gate on tags; full git history so the
  166 `last_published` fingerprints are checked against the git objects.
- Release gate: G8 reads only the GitHub Actions `validate` check run (app 15368) for the commit, in the fixed
  repository othoth77/islam on github.com, and the most recent such run decides; no environment variable, git
  remote or fork can satisfy it. Only completed runs count, so the gate also works inside the tag's own run.
  G6 needs a visible `## [version]` heading (not in a code block, `<pre>` or comment).
- Leak check: what git stores or would add: every blob in HEAD and in the index, read from the object store
  (so attributes, filters, skip-worktree or a deleted working copy cannot hide it), plus the working copy of
  every indexed file and every untracked file git does not ignore; local outputs that git ignores, such as a
  built search index, are not part of the tree and are not read. Submodules, an empty index and attributes
  that rewrite content (working-tree-encoding, filter, ident) are errors. Each file read is compared with the 166 quarantined files as last published, as runs of
  Arabic letters, tree files both as written and with HTML comments and tags removed (entities decoded, Unicode NFKC, letter variants folded, every other character and every
  separator removed) in 48-letter passages; Quran passages are ignored; limits per file and across the tree.
  Files outside published works must be UTF-8. Review records must sit in `sources/reviews/` with front matter.
- Independent review A2 (2026-12-20) findings F1–F7 fixed; F8 accepted (no secrets in the logs). The
  re-review of those fixes found F2-R1..R4, F3-R1, F4-R1, F5-R1 and F1-R1, and its later rounds N1–N13
  (seven rounds); all fixed except N5/N12 (paraphrase and short excerpts, documented with
  figures in QUALITY_POLICY §4) and N9 (look-alike letters, visible), see `audits/2026-12-20/`.
- Leak check, stack review 2026-12-21: encoding, size and Arabic-letter limits now hold for HEAD and index blobs, not
  only working copies (L1); control characters are refused, because a whole volume saved as UTF-16 without a
  byte-order mark passed as valid UTF-8 even in a fresh clone; local `git replace` refs are ignored; file and
  folder names must be plain ASCII (L2).
- Audit evidence in `audits/2026-12-19/`.

## [0.1.0] — 2026-12-19 (initial import on `main`; never tagged)

- Quran, Hafs 'an 'Asim, Uthmani script, from Tanzil v1.1: 114 surah files, full file, surah and structure metadata; automated integrity checks.
- 27 classical works imported from OpenITI (CC BY-NC-SA 4.0), status pending review: 7 hadith collections, 4 tafsirs, 4 aqeedah texts, 8 fiqh texts (4 Maliki), 1 seerah, 2 history, 1 biographical dictionary.
- Qalun and Warsh researched; not imported (no licence from KFGQPC).
- Source register, bibliography, validators and GitHub Actions workflow.
