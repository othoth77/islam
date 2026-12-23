# Security

## Scope

A local command-line tool, a Python library and a read-only HTTP API on loopback ([API.md](API.md)). The engine
makes no outgoing connection, uses no credentials and has no third-party packages. Nothing is deployed. The table covers the
engine and the maintenance scripts that delete, download or copy; the API's own threat model is in API.md.

| Risk | Control |
|---|---|
| Modification of the canonical Quran text | Source opened read-only; sha256 checked against the engine constant and `source-lock.json` before parsing; output refused inside the repository except `build/`; test compares a digest of `quran/` before and after a build |
| Tampered or stale index | `search.open_index` opens the database read-only (`mode=ro`, path percent-encoded) and verifies it: recorded source sha256, schema and normalisation versions, 6,236 ayat, every ayah against its stored sha256, and a digest of every (surah, ayah, text) against `ayah_text_sha256` in `index-lock.json`. A changed character, or two swapped ayah numbers, is refused even if the stored hashes are changed too (tested). Derived tables and the full-text index are checked only with `verify="full"` (about 0.7 s), which recomputes `content_sha256` and runs SQLite's integrity check and the FTS5 integrity check on an in-memory copy; the default check covers the Quran text and its references, not the search data, so open an index you did not build yourself with `verify="full"`. Both levels refuse an index whose tables, indexes, views or triggers differ from the engine's schema (tested with a view in place of the `ayah` table whose rows change with the clock) |
| Writes outside `build/` | Index and manifest paths are refused if they are symbolic links (checked before resolving) or resolve inside the repository outside `build/`; both are written to a new temporary file and moved into place with `os.replace`, which replaces a hard link instead of writing through it (tested: symlinks into and out of the repository, hard links) |
| Query injection | Queries are passed as bound SQL parameters; FTS5 query strings are built from quoted, escaped terms only, so FTS operators in user input are not interpreted (tested) |
| XML attacks | Input is the pinned file only (sha256 checked before parsing); `xml.etree` does not fetch external entities |
| Supply chain | Standard library only, enforced by a test |
| Downloads (`scripts/verify_upstream.py`, not part of the engine) | https only, redirects included; at most 64 MB per file; 60 s per read and 300 s per attempt, headers and redirects included; the sha256 decides. Only transient network errors are retried (at most 3 attempts per file, 10 retries per run, each one printed); a wrong hash, HTTP 4xx and a file that is too large fail at once (tested without network) |
| Files outside the scratch folder (`verify_upstream.py`, `import_openiti.py`) | Upstream file names must be plain names, destinations must be work folders, not sections, without symbolic links. The importer empties an existing folder only if every entry is a regular file that looks like its own earlier output: a `README.md` that contains the importer's hash label (not tied to one work), or a volume whose front matter starts with that `work_id`. A hand-written page that quotes the label, and later edits inside such files, are not noticed (tested) |
| Backups | They hold the texts of the quarantined works, so the backup folder is readable by its owner only (tested); a copy made elsewhere gets the permissions you give it. `restore-test` runs scripts from the bundle: use it on your own backups only |
| Search text in crash files | A core dump could hold what people searched for. The example systemd unit asks for none (`LimitCORE=0`), but where `kernel.core_pattern` pipes to a program, that program is still started and decides what it keeps: check it on the machine |
| Secrets | None used or stored; the repository's existing checks apply |

## Rules for later phases

- **Models (P4):** ONNX or safetensors only, never pickle (`.bin`/`.pt`) weights; pinned by Hugging Face
  commit and sha256; `trust_remote_code` forbidden; download and conversion in an isolated container
  without network for the conversion step; no hosted embedding or LLM service by default.
- **API (P5):** read-only, bound to `127.0.0.1` by default; not exposed publicly before an independent
  security review; no generated interpretation; every answer cites `surah:ayah` with the verbatim text.
  Implemented in [api.py](api.py) (see [API.md](API.md) for the threat model and measured defences):
  `--allow-remote` requires `--allowed-host`, so the Host check is never disabled; value-level closed
  schemas on every route; index file pinned by identity (503 if it changes); exact-mode cost bounds;
  total connection deadline, connection limit, cross-site and same-site browser requests refused. Independent review
  (two rounds) is in `audits/2026-12-20/`, a later internal one in `audits/2026-12-23/build-round/security-review.md`;
  neither is a review for public exposure.
- **Dependencies:** each added package is pinned with hashes and recorded in [DATA_SOURCES.md](DATA_SOURCES.md)
  with its licence; no GPL in `engine/`.

## Reporting

Open an issue on the repository, or contact the owner privately for anything sensitive.
