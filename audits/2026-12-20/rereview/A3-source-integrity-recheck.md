# A3: source integrity recheck on `5df8462` (2026-12-20)

**Commit:** `5df8462e1f121e3d9bba5e9012f2a3129b3a96fa`, in a fresh clone from GitHub. The same checker scripts
as the first A3 run were used ([../A3-quran-source-validation.md](../A3-quran-source-validation.md)). The only
change: the positive control now reads each work at its own `last_published` commit (23535ce, f09c6d4 or 02dad7f).
The commits after `5df8462` (`b9c4bff` to the final head) change only scripts, tests, documentation, one note in
`sources/rights-assessments.json` and `audits/`. `git diff --stat 5df8462 <head> -- quran/` is empty.

| # | Check | Result |
|---|---|---|
| 1 | Fresh download from tanzil.net (Uthmani v1.1 with the recorded options, and quran-data.xml) | **PASS**: sha256 `8c5aeae2…0417` and `8867c1d8…c5c7a`, equal to `quran/metadata/source-lock.json`; `cmp` shows both byte-identical to the files in the repository |
| 2 | Source parse | **PASS**: 114 surahs (1–114), 6,236 ayat; regex and ElementTree agree; per-surah counts equal quran-data.xml |
| 3 | Published files against the source, raw bytes, no normalisation | **PASS**: 12,472 ayat compared (114 surah files and the full file), 0 differences, 0 missing, 0 duplicates, 0 extra; basmala handling as in the source |
| 4 | Metadata (surahs.json, structure.json, front matter) | **PASS**: no discrepancy; juz 30, hizb quarters 240, manzil 7, ruku 556, pages 604, sajdas 15 |
| 5 | Riwayat | **PASS**: `quran/riwayat/qalun` and `quran/riwayat/warsh` hold only README.md and manifest.json, with no Arabic text |
| 6 | The 27 quarantined works | **PASS**: 27/27 pinned upstream files re-downloaded, all sha256 equal to the register (164,638,803 bytes); none of their `paths` exists; 0 of 135 random 200-character snippets found among the 203 files of the tree; positive control 135/135 found at each work's `last_published` commit |

Not changed since the first A3 run: the Tanzil source fingerprint, 114 surahs and 6,236 ayat, and the 166
`last_published` fingerprints (also checked by Local CI against the git objects: 113 at 23535ce, 45 at f09c6d4
and 8 at 02dad7f).
