#!/usr/bin/env python3
"""stdin -> stdout: map each basic Arabic letter to its isolated presentation form (U+FE80..),
using the NFKC decomposition table in reverse. Diacritics are dropped to keep forms valid."""
import sys, unicodedata
iso = {}
for cp in list(range(0xFB50, 0xFDFF)) + list(range(0xFE70, 0xFEFF)):
    ch = chr(cp); n = unicodedata.name(ch, "")
    if "ISOLATED FORM" in n:
        k = unicodedata.normalize("NFKC", ch)
        if len(k) == 1 and k not in iso: iso[k] = ch
t = sys.stdin.read()
sys.stdout.write("".join(iso.get(c, c) for c in t))
