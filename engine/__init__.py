# SPDX-License-Identifier: MIT
"""Quran Research Engine (MIT).

A read-only search layer over the canonical Hafs text (Tanzil Uthmani v1.1) pinned in this repository.
The engine never modifies the canonical source: it reads it, checks its sha256, and builds a separate,
derived SQLite index whose every search hit points back to the verbatim ayah.
"""
import os
from pathlib import Path

__version__ = "0.1.0"
INDEX_SCHEMA_VERSION = 2

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)

# The canonical source, pinned by the owner (mission brief 2026-12-20 and quran/metadata/source-lock.json).
QURAN_XML = "quran/metadata/source/tanzil-quran-uthmani-v1.1.xml"
QURAN_XML_SHA256 = "8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417"
METADATA_XML = "quran/metadata/source/tanzil-quran-data-v1.0.xml"
SOURCE_LOCK = "quran/metadata/source-lock.json"
SURAH_COUNT = 114
AYAH_COUNT = 6236

DEFAULT_INDEX = "build/quran-index.sqlite"
