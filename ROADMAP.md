# خارطة الطريق — Roadmap

Dates are not promised; each step has an entry condition. Status of every work:
[CONTENT_STATUS.md](CONTENT_STATUS.md). Rules: [QUALITY_POLICY.md](QUALITY_POLICY.md).

## V1 — trust baseline (this release line)

Goal: every text in the tree has recorded provenance, a licence basis and honest status labels.

- [x] Hafs Quran from Tanzil, byte-identical to the pinned source, with copyright blocks checked
- [x] Register schema 2: five status dimensions, publication state, quarantine with preserved evidence
- [x] OpenITI works pinned to upstream commits; each one assessed individually
- [x] Works with modern editorial material quarantined (text removed from the tree, evidence kept)
- [x] Owner decision 2026-12-19: all classical works quarantined pending legal review; limited scope = Hafs Quran
- [x] Validators with tamper tests; release gate script
- [x] Quran search engine ([engine/](engine/README.md)): index, search, statistics, loopback-only API; not deployed
- [ ] GitHub Actions running (blocked: the owner's GitHub account is locked for billing)
- [ ] Legal review of the quarantined OpenITI works, then a per-work owner decision to republish
- [ ] `v1.0.0` tag: only when `scripts/release_gate.py v1.0.0` prints `ALLOWED`

## V1.x — readings and review

- [ ] Qalun 'an Nafi' (priority for Tunisia) and Warsh 'an Nafi': only after written permission from
      the King Fahd Complex or another source with an explicit licence. Then add each as
      `quran/riwayat/<name>/` with its own source lock and validator (Madani count, 6,214 ayat
      to be confirmed from the source).
- [ ] Human comparison of republished works against their stated editions, recorded as review files
- [ ] Scholarly review of the aqeedah overview pages
- [ ] Lift or confirm each quarantine, using legal review or permission

## V2 — expansion (only after V1 gates hold)

- [ ] Missing foundational works listed in [RESEARCH_BACKLOG.md](RESEARCH_BACKLOG.md), Maliki first
- [ ] Hadith gradings, only from a dataset with an explicit licence, stored separately from the text
- [ ] Glossary
- [ ] Public exposure of the engine API: only after an independent security review ([engine/API.md](engine/API.md#security))
- [ ] Optional: per-hadith anchors and cross-references, when numbering is verified per edition
