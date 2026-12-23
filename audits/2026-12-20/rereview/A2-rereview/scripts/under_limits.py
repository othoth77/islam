#!/usr/bin/env python3
"""stdin = quarantined text. Writes N audits/ files, each with 38 separate verbatim passages of exactly
12 Arabic words (14 words apart), so each passage yields exactly one shared 12-word shingle.
Usage: under_limits.py N   (N=3 -> 114 passages, under both limits; N=4 -> 152 > 150 total)"""
import sys, re, os
t = sys.stdin.read().split("#META#Header#End#", 1)[-1]
W = [m.span() for m in re.finditer(r"[ء-غف-يٱ-ۓۺ-ۿؐ-ؚـً-ٰٟ]+", t)]
os.makedirs("audits/2026-12-21", exist_ok=True)
nfiles = int(sys.argv[1]) if len(sys.argv) > 1 else 3
i = 0
for f in range(nfiles):
    out = []
    for _ in range(38):
        out.append(re.sub(r"\s+", " ", t[W[i][0]:W[i + 11][1]])); i += 14
    open(f"audits/2026-12-21/u{f}.md", "w", encoding="utf-8").write("\n\n".join(out) + "\n")
print(f"{nfiles*38} passages, {nfiles*38*12} Arabic words", file=sys.stderr)
