# Security

## Scope of v0.1.0

Local command-line tool and Python library. No server, no network access, no credentials, no
third-party packages.

| Risk | Control |
|---|---|
| Modification of the canonical Quran text | Source opened read-only; sha256 checked against the engine constant and `source-lock.json` before parsing; output refused inside the repository except `build/`; test compares a digest of `quran/` before and after a build |
| Tampered or stale index | `search.open_index` opens the database read-only (`mode=ro`) and refuses an index whose recorded source sha256, schema version or normalisation version differs |
| Query injection | Queries are passed as bound SQL parameters; FTS5 query strings are built from quoted, escaped terms only, so FTS operators in user input are not interpreted (tested) |
| XML attacks | Input is the pinned file only (sha256 checked before parsing); `xml.etree` does not fetch external entities |
| Supply chain | Standard library only, enforced by a test |
| Secrets | None used or stored; the repository's existing checks apply |

## Rules for later phases

- **Models (P4):** ONNX or safetensors only, never pickle (`.bin`/`.pt`) weights; pinned by Hugging Face
  commit and sha256; `trust_remote_code` forbidden; download and conversion in an isolated container
  without network for the conversion step; no hosted embedding or LLM service by default.
- **API (P5):** read-only, bound to `127.0.0.1` by default; not exposed publicly before an independent
  security review; no generated interpretation; every answer cites `surah:ayah` with the verbatim text.
- **Dependencies:** each added package is pinned with hashes and recorded in [DATA_SOURCES.md](DATA_SOURCES.md)
  with its licence; no GPL in `engine/`.

## Reporting

Open an issue on the repository, or contact the owner privately for anything sensitive.
