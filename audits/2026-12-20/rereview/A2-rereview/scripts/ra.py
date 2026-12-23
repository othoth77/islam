#!/usr/bin/env python3
"""Edit sources/rights-assessments.json (or another JSON file) in cwd with a Python statement.
Usage: ra.py '<stmt using d (the parsed JSON) and w=d["works"]>' [file]"""
import json, sys
p = sys.argv[2] if len(sys.argv) > 2 else "sources/rights-assessments.json"
d = json.load(open(p, encoding="utf-8")); w = d.get("works") if isinstance(d, dict) else None
exec(sys.argv[1])
open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
