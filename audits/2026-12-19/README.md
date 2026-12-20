# V1 trust audit — 2026-12-19

> Follow-up release audit: [../2026-12-20/README.md](../2026-12-20/README.md).

Evidence collected for [Issue #1](https://github.com/othoth77/islam/issues/1). Four independent audits
were run by separate AI agents with no write access to the repository; their reports are kept here
unchanged except that local file paths were replaced by `<repo>` / `<scratch>`. An independent review
of the resulting changes is in [independent-review.md](independent-review.md).

These are working audits, not legal opinions and not scholarly reviews. Citations marked
"unverified" in them have not been checked.

| File | Scope |
|---|---|
| [openiti-provenance-memo.md](openiti-provenance-memo.md) | OpenITI licence and terms (quoted), method, per-work classification |
| [openiti-provenance-works.json](openiti-provenance-works.json) | Per work: pinned commit and URL, sha256 match, release match, editor, editorial material found, classification |
| [quran-audit.md](quran-audit.md) | Independent Hafs integrity audit, copyright block, tampering tests |
| [check_quran_independent.py](check_quran_independent.py) | The independent checker used for that audit |
| [riwayat-research.md](riwayat-research.md) | Qalun and Warsh sources and licences |
| [kfgqpc-permission-request.md](kfgqpc-permission-request.md) | Draft permission request to the King Fahd Complex (Arabic and English), not sent |
| [hadith-audit.md](hadith-audit.md) | Seven hadith collections: metadata, headings, numbering, gradings, defects |
| [grading-datasets.md](grading-datasets.md) | Hadith grading datasets and their licences |
| [sections-audit.md](sections-audit.md) | Fiqh, tafsir, aqeedah texts, seerah, history, tarajim: attribution, editions, defects |
| [aqeedah-pages-review.md](aqeedah-pages-review.md) | Claim-by-claim review of the project's aqeedah overview pages |
| [research-backlog-agent.md](research-backlog-agent.md) | Candidate works with OpenITI identifiers and rights flags |
| [independent-review-round1.md](independent-review-round1.md), [independent-review.md](independent-review.md), [independent-review-round3.md](independent-review-round3.md) | Independent reviews: round 1 REQUEST CHANGES; round 2 and round 3 (owner's quarantine decision) APPROVE WITH CONDITIONS, conditions addressed in addenda |
| [local-ci-evidence.txt](local-ci-evidence.txt) | Output of every check and the release gate on commit 0ed692b, plus the GitHub Actions billing-lock message |
| [local-ci-2026-12-20/](local-ci-2026-12-20/README.md) | Local CI run of PR #2 at e2a41a3: every check passes; release gate BLOCKED (G6, G8); full logs and harness |

## What was changed as a result

- Register schema 2 with five status dimensions; per-work assessments in `sources/rights-assessments.json`
  (produced by these AI-agent audits; no person has reviewed them yet).
- Quarantined (text removed from the tree, evidence kept): `umdat-fiqh`, `tafsir-qurtubi`, `tafsir-tabari`;
  `tafsir-ibn-kathir` added after the independent review (unresolved editorial restorations).
- Attribution fixes: al-Mudawwana (Sahnun, not Malik), Tafsir al-Jalalayn (al-Mahalli and al-Suyuti),
  Abu Shuja' death date flagged, al-Ibana recension note, Maqalat edition, truncated titles and editions.
- Converter: bare `#` lines and `[ج 0 …]` markers dropped; no text lines changed.
- Note: `check_quran_independent.py` reports 3 FAIL against this branch; all three come from deliberate
  changes made after the audit (new lock format, visible attribution line), not from text changes.
- Quran: hand-maintained source lock (the build refuses a changed source), byte-for-byte comparison of
  every generated file, allow-list of files under `quran/`, visible Tanzil attribution, download options recorded.

## Owner decision after the audit

On 2026-12-19 the owner quarantined all remaining classical works (23) pending a legal review. Only the Hafs
Quran is published. Their evidence stays in the register. Review of that change: [independent-review-round3.md](independent-review-round3.md).

## Findings not yet acted on

- Footnote-number markers whose footnote text was removed upstream remain in several works.
- Tafsir al-Jalalayn contains about 6,400 lines of web-layout residue (`> >`); Zad al-Mustaqni' lost most
  chapter headings; Tarikh al-Tabari has three markup leftovers; some hadith headings are malformed upstream.
- Aqeedah overview pages: wording suggestions (neutral voice, Imam Ahmad's place, scope of "Ahl al-Sunna").
- EI2 and other citations in the agent reports are unverified.
