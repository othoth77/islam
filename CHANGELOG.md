# Changelog

## [Unreleased] — V1 trust audit (Issue #1)

Not tagged: `scripts/release_gate.py v1.0.0` reports BLOCKED (see the PR description for the gate output).

**Status model**
- Register schema 2: five separate dimensions (provenance, licence, integrity, human comparison, scholarly
  review) plus publication state; the single `imported-verified` label is removed.
- New `sources/rights-assessments.json` (per-work assessment) and generated `CONTENT_STATUS.md`.
- New QUALITY_POLICY.md, ROADMAP.md, RESEARCH_BACKLOG.md; LICENSES.md now states what OpenITI's licence
  does and does not cover.

**Content**
- Quarantined (text removed from the tree, evidence kept): 'Umdat al-Fiqh, Tafsir al-Qurtubi, Tafsir al-Tabari,
  Tafsir Ibn Kathir (after independent review).
- All 23 published OpenITI works pinned to upstream commits (byte-identical to release v2025.1.9) and re-derivable
  byte-for-byte from them (`scripts/verify_upstream.py`).
- Attribution fixes: al-Mudawwana (Sahnun from Ibn al-Qasim, not Malik), Tafsir al-Jalalayn (al-Mahalli and
  al-Suyuti), notes on Abu Shuja', Khalil, Ibn Hisham, al-Ibana; Maqalat and Siyar editions; full titles
  for Muslim, al-Tirmidhi, al-Nasa'i.
- Converter: 2,876 empty `#` lines and one `[ج 0 …]` marker dropped; no text line changed.
- Aqeedah pages: neutral wording, "verbatim" overclaim removed.
- Quran: visible Tanzil attribution in every file; front matter status split into dimensions; ayah text unchanged.

**Checks**
- Quran: hand-maintained source lock (build refuses a changed source; download options recorded),
  byte-for-byte comparison of every generated file, allow-list of files, full copyright-block check.
- New `check_duplicates.py`, `verify_upstream.py`, `release_gate.py` (gates G1–G8) and a 49-case
  tamper/negative test suite; `check_sources.py` also enforces a top-level allow-list, size caps, front-matter
  agreement with the register and a clearance-wording lint; riwaya text requires an explicit licence.
- `.github/CODEOWNERS` for sources, Quran metadata, scripts, tests and workflows.
- CI: register reproducibility, duplicates, tests, release gate on tags.
- Audit evidence in `audits/2026-12-19/`.

## 0.1.0 — 2026-12-19

- Quran, Hafs 'an 'Asim, Uthmani script, from Tanzil v1.1: 114 surah files, full file, surah and structure metadata; automated integrity checks.
- 27 classical works imported from OpenITI (CC BY-NC-SA 4.0), status pending review: 7 hadith collections, 4 tafsirs, 4 aqeedah texts, 8 fiqh texts (4 Maliki), 1 seerah, 2 history, 1 biographical dictionary.
- Qalun and Warsh researched; not imported (no licence from KFGQPC).
- Source register, bibliography, validators and GitHub Actions workflow.
