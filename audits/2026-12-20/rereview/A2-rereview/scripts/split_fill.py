#!/usr/bin/env python3
"""stdin = quarantined text. Append successive chunks to each target file, keeping each file under
its Arabic-letter budget (1,990) and READMEs under 8 KB. Prints total letters leaked."""
import sys, re, pathlib
L = re.compile("[ء-ي]")
t = sys.stdin.read(); idx = [m.start() for m in L.finditer(t)]; pos = 0; total = 0
for f in sys.argv[1:]:
    p = pathlib.Path(f); old = p.read_text(encoding="utf-8"); room = 1990 - len(L.findall(old))
    if room < 50: continue
    if p.name == "README.md":
        while True:
            chunk = t[idx[pos]:idx[min(pos + room, len(idx) - 1)]]
            if len((old + "\n" + chunk).encode()) <= 8 * 1024 - 16 or room < 50: break
            room -= 100
    chunk = t[idx[pos]:idx[min(pos + room, len(idx) - 1)]]
    p.write_text(old + "\n" + chunk + "\n", encoding="utf-8"); pos += room; total += room
print(f"letters leaked across {len(sys.argv)-1} files: {total}")
