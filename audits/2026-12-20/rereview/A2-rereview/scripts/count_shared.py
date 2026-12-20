#!/usr/bin/env python3
"""Count 12-word shingles shared between files and lumat-itiqad vol-01, using check_sources' own
normalisation. Usage: count_shared.py <clone> file..."""
import sys, subprocess; sys.path.insert(0, sys.argv[1] + "/scripts")
import check_sources as c
blob = subprocess.run(["git", "-C", sys.argv[1], "show", "23535ce:aqeedah/texts/lumat-itiqad/vol-01.md"], capture_output=True).stdout.decode()
q = c.shingles(c.arabic_words(c.quarantined_body(blob)))
tot = set()
for f in sys.argv[2:]:
    s = c.shingles(c.arabic_words(open(f, encoding="utf-8", errors="replace").read())) & q; tot |= s
    print(f, len(s))
print("distinct total", len(tot))
