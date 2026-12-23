#!/usr/bin/env python3
"""Tamper harness: for each scenario, make a throwaway local clone of <clone> at 5df8462,
apply the tamper (a bash snippet run in the copy), optionally commit, then run the CI checks
exactly as .github/workflows/validate.yml does (verify_upstream offline, no cache: it skips
quarantined downloads but still checks the register). Prints one line per check: rc + last line.
Usage: harness.py <clone> <scenarios.json> [name ...]"""
import json, subprocess, sys, shutil, os
from pathlib import Path
SRC = sys.argv[1]; SCEN = json.load(open(sys.argv[2])); ONLY = set(sys.argv[3:])
BASE = Path(os.environ.get("TAMPER_BASE", "/var/tmp/a2r-tamper"))
CHECKS = [
 ("validate_quran", "python3 scripts/validate_quran.py"),
 ("build_quran+diff", "python3 scripts/build_quran.py >/dev/null && git diff --exit-code --stat -- quran/"),
 ("validate_markdown", "python3 scripts/validate_markdown.py"),
 ("build_register+diff", "python3 scripts/build_register.py >/dev/null && git diff --exit-code --stat && test -z \"$(git status --porcelain)\""),
 ("check_sources", "python3 scripts/check_sources.py"),
 ("check_duplicates", "python3 scripts/check_duplicates.py"),
 # verify_upstream omitted: offline without the 158 MB cache it always fails on the 27 quarantined works; it does not read last_published or editorial files
 ("unittest", "python3 -m unittest discover -s tests -q"),
]
def sh(cmd, cwd):
    p = subprocess.run(["bash", "-c", cmd], cwd=cwd, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)
for s in SCEN:
    if ONLY and s["name"] not in ONLY: continue
    d = BASE / s["name"]
    shutil.rmtree(d, ignore_errors=True); BASE.mkdir(exist_ok=True)
    subprocess.run(["git", "clone", "-q", "--no-local", SRC, str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "-c", "advice.detachedHead=false", "checkout", "-q", os.environ.get("REV", "5df8462e1f121e3d9bba5e9012f2a3129b3a96fa")], check=True)
    rc, out = sh(s["tamper"].replace("<A2r>", os.path.dirname(os.path.abspath(__file__))), d)
    print(f"=== {s['name']}: {s['desc']}")
    if rc: print(f"  TAMPER FAILED rc={rc}: {out[-500:]}"); continue
    if s.get("commit", True):
        sh("git add -A && git -c user.name=t -c user.email=t@t commit -qm tamper", d)
    caught = []
    for name, cmd in s.get("checks_override") and [c for c in CHECKS if c[0] in s["checks_override"]] or CHECKS:
        rc, out = sh(cmd, d)
        errs = [l for l in out.splitlines() if l.startswith(("ERROR", "FAIL", "REFUSED")) or "Error" in l]
        last = (errs[:2] if errs else out.strip().splitlines()[-1:]) if out.strip() else [""]
        print(f"  {name:26s} rc={rc}  {' | '.join(x[:230] for x in last)}")
        if rc: caught.append(name)
        sh("git checkout -q -- . && git clean -fdq", d)  # undo rebuild side effects before next check
    print(f"  => {'CAUGHT by ' + ', '.join(caught) if caught else 'NOT CAUGHT'}")
    if not os.environ.get("KEEP"): shutil.rmtree(d, ignore_errors=True)
