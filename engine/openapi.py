# SPDX-License-Identifier: MIT
"""OpenAPI 3.1 description of the local API, served by engine/api.py as /openapi.json.

``document(routes, modes, errors)`` builds it from the tables the handlers use (api.ROUTES, api.SEARCH_MODES,
api.ERRORS): paths, parameters, limits, defaults and error codes are not written a second time here. The response
schemas are written here, and each one names the closed key set its validator checks (engine/assistant.py): a
difference raises SchemaDrift, so the server does not start with a description that disagrees with it. Tests check
real responses of every route against these schemas.

The document contains no Quran text.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from . import AYAH_COUNT, SURAH_COUNT, __version__, assistant, family, rank, spelling
from .search import DERIVED_NOTICE, LEVEL_NAME, MODES
from .stats import STATS_VERSION

# Codes any GET request may get; a route lists only what it adds (Route.errors).
COMMON_ERRORS = ("bad_request", "bad_target", "bad_encoding", "bad_query", "bad_character", "body_not_allowed",
                 "duplicate_header", "unknown_parameter", "duplicate_parameter", "cross_site", "target_too_long",
                 "bad_host", "internal_error", "busy")


class SchemaDrift(Exception):
    pass


def _obj(properties: dict, keys: Iterable[str], optional: tuple[str, ...] = (), **more) -> dict:
    """A closed object. ``keys`` is the validator's key set; it must be exactly the described one."""
    if set(properties) != set(keys):
        raise SchemaDrift(f"schema and validator differ in {sorted(set(properties) ^ set(keys))}")
    return {"type": "object", "properties": properties, "required": [k for k in properties if k not in optional],
            "additionalProperties": False, **more}


def _ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def _list(items: dict, **more) -> dict:
    return {"type": "array", "items": items, **more}


STR = {"type": "string"}
COUNT = {"type": "integer", "minimum": 0}
SHA256 = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
REF = {"type": "string", "pattern": "^[1-9][0-9]{0,2}:[1-9][0-9]{0,2}$"}
ANY_REF = {"type": "string", "pattern": "^[0-9]{1,3}:[0-9]{1,3}$"}  # as asked for: may not exist
SURAH_NUMBER = {"type": "integer", "minimum": 1, "maximum": SURAH_COUNT}
AYAH_NUMBER = {"type": "integer", "minimum": 1}
FIXED = {"notice": {"const": DERIVED_NOTICE}, "attribution": {"const": assistant.TANZIL_ATTRIBUTION}}
VERBATIM = {"type": "string", "description": "verbatim Quran text; compare it with text_sha256 (UTF-8)"}
METADATA = {"number": SURAH_NUMBER, "name_ar": STR, "name_translit": STR, "name_en": STR,
            "revelation": {"enum": ["Meccan", "Medinan"]}, "revelation_order": SURAH_NUMBER, "ayah_count": AYAH_NUMBER}
AYAH = {"ref": REF, "surah": SURAH_NUMBER, "ayah": AYAH_NUMBER, "text_original": VERBATIM, "text_sha256": SHA256}
MATCH = {"start": COUNT, "end": {"type": "integer", "minimum": 1}, "form_original": STR}
NAMED_AYAH = {**AYAH, "surah_name_ar": STR}


# What the optional search modes add (api.SEARCH_MODES passes these on): fields of the response, result and match.
_WORDS = _list(STR)
_RULES = _list({"enum": list(spelling.RULES)}, minItems=1)
_FORM = _obj({"form_original": STR, "rules": _RULES}, ("form_original", "rules"))
RANKED = {
    "schema": {
        "ranked": {"const": True}, "rank_version": {"const": rank.RANK_VERSION},
        "match_level": {"enum": [*LEVEL_NAME.values(), "mixed", None],
                        "description": "null, like query_norm, when no word of the query can occur in the text"},
        "ignored_words": _WORDS, "only_stopwords": {"type": "boolean"}, "unmatchable_words": _WORDS,
        "rank_notice": {"const": rank.RANK_NOTICE}},
    "result_schema": {
        "rank": {"type": "integer", "minimum": 1},
        "score": {"type": "number", "minimum": 0, "description": "lexical closeness, comparable within one answer only"},
        "matched_words_norm": _list(STR, minItems=1)}}
FAMILY = {
    "schema": {
        "ranked": {"const": True}, "derived": {"const": True}, "family_version": {"const": family.FAMILY_VERSION},
        "match_level": {"enum": [LEVEL_NAME["loose"], None],
                        "description": "null, like query_norm, when no word of the query can occur in the text"},
        "ignored_words": _WORDS, "only_stopwords": {"type": "boolean"}, "unmatchable_words": _WORDS,
        "family_notice": {"const": family.FAMILY_NOTICE}},
    "result_schema": {**RANKED["result_schema"], "derived": {"const": True}},
    "match_schema": {"how": {"enum": list(family.LEVELS), "description": "the same word, the same stem, or only the same "
                             "consonants of the stem"}}}
MODERN = {
    "schema": {
        "query_norm": STR, "match_level": {"enum": [*LEVEL_NAME.values(), "mixed"]},
        "phrase": {"const": False}, "derived": {"const": True},
        "spelling_version": {"const": spelling.SPELLING_VERSION},
        "exact_word_total_ayat": {**COUNT, "description": "ayat word mode finds; total_ayat is not that count"},
        "matched_forms": {"type": "object", "additionalProperties": _list(_FORM),
                          "description": "query word -> the verbatim forms it matched, with the rules used"},
        "spelling_notice": {"const": spelling.SPELLING_NOTICE}},
    "result_schema": {"rules": _RULES, "derived": {"const": True}},
    "match_schema": {"rules": _RULES}}


def _search_schema(names: list[str], fields: Mapping[str, dict], result_fields: Mapping[str, dict],
                   match_fields: Mapping[str, dict]) -> dict:
    match = _obj({**MATCH, **match_fields}, assistant.MATCH_KEYS | set(match_fields)) if match_fields else _ref("Match")
    result = {**NAMED_AYAH, "matches": _list(match, minItems=1), **result_fields}
    return _obj({"query": STR, "query_norm": {"type": ["string", "null"]}, "mode": {"enum": names},
                 "match_level": {"enum": [*LEVEL_NAME.values(), "mixed", "verbatim"]},
                 "word_levels": _list(_ref("WordLevel")), "total_ayat": COUNT, "offset": COUNT, "limit": COUNT,
                 "results": _list(_obj(result, assistant.SEARCH_RESULT_KEYS | set(result_fields))), **FIXED, **fields},
                assistant.SEARCH_KEYS | set(fields))


def _search_schemas(modes: Mapping) -> dict[str, dict]:
    """"Search" for the modes of engine.search, "Search_<mode>" for each optional mode."""
    for name, m in modes.items():
        if (m.validate is None) != (name in MODES):
            raise SchemaDrift(f"search mode {name!r}: engine.search's own modes use the common validator, others their own")
        if m.validate is None and (m.schema or m.result_schema or m.match_schema):
            raise SchemaDrift(f"search mode {name!r}: the common validator allows no other fields")
    return {"Search": _search_schema([n for n, m in modes.items() if m.validate is None], {}, {}, {}),
            **{f"Search_{n}": _search_schema([n], m.schema, m.result_schema, m.match_schema)
               for n, m in modes.items() if m.validate is not None}}


def _schemas(modes: Mapping, errors: Mapping) -> dict[str, dict]:
    a = assistant
    counts = {k: COUNT for k in a.STATS_COUNTS}
    group = _obj({"surahs": COUNT, **counts}, ("surahs", *a.STATS_COUNTS))
    surah = _obj({**METADATA, "bismillah_original": {"type": ["string", "null"]}}, a.SURAH_KEYS)
    citation = {"ref": REF, "retrieved_by": _list({"enum": sorted(a.RETRIEVED_BY)}, minItems=1),
                "matched_words_norm": _list(STR), "matches": _list(_ref("Match"))}
    derived = {
        "references_requested": _list(ANY_REF, maxItems=a.MAX_REFS), "references_not_found": _list(ANY_REF),
        "references_truncated": _list(ANY_REF), "query_words_norm": _list(STR), "word_levels": _list(_ref("WordLevel")),
        "ignored_words": _list(STR), "retrieval_method": {"enum": [*sorted(a.METHODS), None]},
        "total_ayat_lexical": {"type": ["integer", "null"], "minimum": 0}, "returned": COUNT,
        "truncated": {"type": "boolean"}, "citations": _list(_obj(citation, a.CITATION_KEYS))}
    error = {"status": {"enum": sorted({s for statuses, _ in errors.values() for s in statuses})},
             "code": {"enum": list(errors)}, "message": STR}
    return {
        "Error": _obj({"error": _obj(error, ("status", "code", "message")), **FIXED}, ("error", *FIXED)),
        "Match": _obj(MATCH, a.MATCH_KEYS, description="text_original[start:end], in code points"),
        "WordLevel": _obj({"word": STR, "level": {"enum": sorted(a.WORD_LEVELS)}}, a.WORD_LEVEL_KEYS),
        **_search_schemas(modes),
        "Answer": _obj({"question": STR, "quran": _list(_obj(NAMED_AYAH, a.QURAN_ITEM_KEYS)),
                        "derived": _obj(derived, a.DERIVED_KEYS), "policy": {"const": a.POLICY}, **FIXED},
                       a.RESPONSE_KEYS),
        "Ayah": _obj({"ayah": _obj(NAMED_AYAH, a.QURAN_ITEM_KEYS), **FIXED}, ("ayah", *FIXED)),
        "Surahs": _obj({"surahs": _list(_obj(METADATA, a.SURAH_LIST_KEYS), minItems=SURAH_COUNT, maxItems=SURAH_COUNT),
                        "metadata_source": {"const": a.METADATA_SOURCE}, **FIXED},
                       ("surahs", "metadata_source", *FIXED)),
        "Surah": _obj({"surah": surah, "ayat": _list(_obj(AYAH, a.SURAH_AYAH_KEYS), minItems=1),
                       "range": _obj({"from": AYAH_NUMBER, "to": AYAH_NUMBER}, ("from", "to"),
                                     description="only when from or to was given"),
                       "tanzil_notice": STR, **FIXED}, ("surah", "ayat", "range", "tanzil_notice", *FIXED), ("range",)),
        "Stats": _obj({"stats_version": {"const": STATS_VERSION}, "engine_version": {"const": __version__},
                       "index": _obj({k: SHA256 if k.endswith("sha256") else STR for k in a.STATS_INDEX_KEYS},
                                     a.STATS_INDEX_KEYS),
                       "definitions": _obj({k: {"const": v} for k, v in a.STATS_DEFINITIONS.items()},
                                           a.STATS_DEFINITIONS),
                       "totals": _obj({k: COUNT for k in a.STATS_TOTALS}, a.STATS_TOTALS),
                       "revelation": _obj({"Meccan": group, "Medinan": group}, ("Meccan", "Medinan")),
                       "surahs": _list(_obj({**{k: v for k, v in METADATA.items() if k in a.STATS_SURAH_KEYS}, **counts},
                                            a.STATS_SURAH_KEYS), minItems=SURAH_COUNT, maxItems=SURAH_COUNT),
                       **FIXED}, a.STATS_KEYS),
        "Health": _obj({"status": {"const": "ok"}, "engine_version": {"const": __version__},
                        "read_only": {"const": True},
                        "index": _obj({"surahs": {"const": SURAH_COUNT}, "ayat": {"const": AYAH_COUNT},
                                       "source_sha256": SHA256, "schema_version": STR, "normalization_version": STR,
                                       "verified_at_startup": {"const": "full"}}, a.HEALTH_INDEX_KEYS),
                        "tanzil_notice": STR, **FIXED}, a.HEALTH_KEYS),
        "OpenApi": {"type": "object", "description": "an OpenAPI 3.1 document"},
    }


def _parameter(p, where: str) -> dict:
    if p.kind == "text":
        schema: dict = {"type": "string", "minLength": 1, "maxLength": p.hi}
    elif p.kind == "choice":
        schema = {"type": "string", "enum": list(p.choices)}
    else:
        schema = {"type": "integer", "minimum": p.lo, "maximum": p.hi}
    if p.default is not None:
        schema["default"] = p.default
    about = p.about
    if isinstance(p.choices, Mapping):
        about += ". " + "; ".join(f"{name}: {m.about}" for name, m in p.choices.items())
    return {"name": p.name, "in": where, "required": where == "path" or p.kind == "text", "description": about,
            "schema": schema}


def _operation(route, schemas: Mapping, errors: Mapping) -> dict:
    if route.response is None:
        content = {"text/html": {"schema": STR}}
    else:
        names = [n for n in schemas if n == route.response or n.startswith(route.response + "_")]
        content = {"application/json": {"schema": _ref(names[0]) if len(names) == 1 else
                                        {"oneOf": [_ref(n) for n in names]}}}
    responses = {"200": {"description": route.about, "content": content}}
    by_status: dict[int, list[str]] = {}
    for code in dict.fromkeys((*COMMON_ERRORS, *route.errors)):
        for status in errors[code][0]:
            by_status.setdefault(status, []).append(code)
    for status in sorted(by_status):
        codes = by_status[status]
        limited = {"properties": {"error": {"properties": {"status": {"const": status}, "code": {"enum": codes}}}}}
        responses[str(status)] = {"description": "; ".join(f"{c}: {errors[c][1]}" for c in codes),
                                  "content": {"application/json": {"schema": {"allOf": [_ref("Error"), limited]}}}}
    return {"operationId": route.handler.strip("_"), "summary": route.about,
            "parameters": [_parameter(p, "path") for p in route.path_params] +
                          [_parameter(p, "query") for p in route.params],
            "responses": responses}


def document(routes, modes: Mapping, errors: Mapping) -> dict:
    schemas = _schemas(modes, errors)
    return {
        "openapi": "3.1.0",
        "info": {"title": "Quran Research Engine: local read-only API", "version": __version__,
                 "description": "Loopback only, GET only; every other method gets 405 method_not_allowed. Quran text is "
                                "returned verbatim with its reference and sha256; everything else is derived search "
                                "data. No interpretation is given.",
                 "x-notice": DERIVED_NOTICE, "x-attribution": assistant.TANZIL_ATTRIBUTION},
        "servers": [{"url": "/"}],
        "paths": {r.path: {"get": _operation(r, schemas, errors)} for r in routes},
        "components": {"schemas": schemas},
    }
