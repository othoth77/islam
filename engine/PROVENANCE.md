# Source evidence (`engine/provenance.py`)

Answers one question about an ayah the engine returns: *where does this text come from, and do all copies of it still
agree with the pinned source?* The reference is always the Tanzil XML, never the index.

```
python3 -m engine.provenance 2:255 [--json]        # one ayah
python3 -m engine.provenance --all [--json]        # all 6,236 ayat (a few seconds)
python3 -m engine.provenance --query TEXT [--mode phrase] [--limit 20] [--json]
```

Exit code: `0` verified; `1` a check failed, or a search had no result to verify; `2` no evidence could be produced
(bad reference or query, no index file, or no room for the temporary index of `--all`). `--all` refuses a folder for temporary
files (`TMPDIR`) that lies inside the repository. The index must exist (`python3 -m engine.build_index`).

From Python: `provenance(con, surah, ayah, root)` and `evidence_report(con, response, root)`, where `response` comes
from `engine.search.search`. For many ayat, create one `Evidence(con, root)` and call `record`, `report` or `verify_all`:
it reads the files and the index once, so later changes on disk are not seen by that object.

## Status

| Status | Meaning |
|---|---|
| `VERIFIED` | every check is `PASS` |
| `FAILED` | at least one check is `FAIL` or `NOT_RUN`; the check gives the expected and the found value |
| `NOTHING_TO_VERIFY` | search report only: the common checks passed, but there was no result |

One changed byte in a shared input (the XML, the index, a lock) fails every ayah, also the ayat it does not touch. A changed
Markdown file fails every ayah it holds; `--all` lists first the ayat whose own line or index row differs.
`text_original` always comes from the XML. A copy that differs is described by its sha256 and is not printed. The same holds
for every expected or found value: only hashes, version numbers, counts and fixed words are shown, because altered
Quran text could stand in any field.

A damaged index, or one built by another version, gives a `FAILED` record (exit code 1), also when the search itself
breaks down on it (`search.completed`).

If the XML is not the pinned file (`engine.QURAN_XML_SHA256`), it is not parsed: no text and no attribution block is given,
comparisons with it are `NOT_RUN`, and the status is `FAILED`, even if every hash recorded in the repository was changed
to match.

## What is compared

| Check | Comparison |
|---|---|
| `source.sha256.*` | sha256 of the XML's bytes with five recorded values: the engine's constant, `quran/metadata/source-lock.json`, `engine/index-lock.json`, `sources/source-register.json`, the index |
| `metadata.sha256.*` | the same for `tanzil-quran-data-v1.0.xml`; its constant is in `engine/provenance.py` |
| `source.count`, `source.ayah_text_sha256` | 114 surahs and 6,236 ayat; digest of all references and texts in the XML with the lock |
| `source.text` | the text from the XML parser with the raw bytes at `location.byte_start:byte_end` |
| `index.text`, `index.text_sha256` | the stored text's bytes, and the stored sha256, with the XML text; exactly one row |
| `index.ayah_text_sha256`, `index.content_sha256` | digests recomputed from the index with `engine/index-lock.json` |
| `index.basmalas` | the unnumbered basmala stored for each surah with the XML |
| `index.rebuilt` | `--all` only: the index's digest with that of an index built now, in a temporary folder, from the pinned XML files |
| `index.tanzil_notice` | the copyright block in the index with the block in the XML |
| `markdown.*.line` | the whole line (anchor, text, ayah number) in `quran/surahs/NNN.md` and in `quran/quran-full.md` with the line written from the XML; exactly one line has the anchor |
| `markdown.*.file` | every byte of the file with what `scripts/build_quran.py` writes from the pinned XML files: basmala, copyright block, comments and added lines included. `scripts/validate_quran.py` uses the same function |
| `markdown.*.sha256` | the file's sha256 with the register |
| `generated.no_extra_files` | `--all` only: `quran/surahs/` holds the generated files and nothing else |
| `generated.files` | `--all` only: the same whole-file comparison for every generated file under `quran/` |
| `versions.*` | engine, schema and normalisation versions in the index and the lock with this engine |
| `licence.licenses_md`, `licence.register` | the row for the Quran text in `LICENSES.md`, and the source and licence fields of the register, with the copies pinned in `engine/provenance.py`. Only the pinned copies are printed. A reviewed change of either file needs the same change there |
| `*.references` | `--all` only: the index and the Markdown files list the XML's references, in order, and no others |
| `result.*` | search report only: reference, text, sha256 and every match span of each result with the XML; at least one match; no result twice; no unknown field |
| `response.*` | search report only: no unknown field, the engine's own notices word for word, a total between the results shown and 6,236 |

The location can be checked without this code: the bytes `byte_start` to `byte_end` (end excluded) of the XML have the
sha256 given as `text_sha256`.

## Search modes

A report accepts responses of `word`, `phrase`, `prefix`, `exact`, `ranked` (`engine/rank.py`) and `modern`
(`engine/spelling.py`), as the search function returns them, before fields are added. Any other mode, such as the heuristic `affix` or `family`, is refused with
an error. For `ranked` and `modern` only the common part (reference, text, sha256, spans) is verified, and the report says so
under `not_checked`; `rank.validate_rank` and `spelling.validate_spelling` check the rest.

`claims` repeats the response's query, mode and total. They are not verified: a changed query passes.

## What it does not show

* That Tanzil's file is free of errors. The record shows agreement with the pinned file only.
* That a search returned every ayah it should, that its results belong to the query, or that a match is relevant.
* For one ayah or a search report: that the index's derived words are right if `engine/index-lock.json` was changed to match
  them. The verbatim texts and basmalas are compared with the XML in every record; the derived data only by `--all`.
* That the full-text (FTS5) tables are intact: they hold no verbatim text and are outside `content_sha256`. Use
  `engine.search.open_index(path, verify="full")`.
* That no other file was added elsewhere under `quran/`: `scripts/validate_quran.py` checks that.
* That `scripts/build_quran.py` lays the text out well. The copy next to the engine is used, never one from the examined
  tree. Without that script no evidence is produced.
* Protection against someone who can change the engine's code: the constant and this module can then be changed together.
* Anything legal. Attribution and licence are quoted from the XML, `LICENSES.md` and the register, as recorded there when they were last pinned.
