#!/bin/bash
# Extra tamper simulations (A2 F1, F2, F3, F4). Each must be caught. Runs in a throwaway copy.
set -u
fail=0
fresh() { rm -rf /tmp/t2 && cp -a /work /tmp/t2 && cd /tmp/t2 || exit 2; }
expect_fail() { # name, command
  if bash -c "$2" > /tmp/out.txt 2>&1; then echo "NOT CAUGHT: $1"; fail=1; else echo "caught: $1 :: $(grep -m1 -E 'ERROR|FAIL|error' /tmp/out.txt | cut -c1-150)"; fi
}
fresh; python3 - <<'PY'
import json; p='sources/rights-assessments.json'; d=json.load(open(p))
k=next(iter(d['works']['lumat-itiqad']['last_published']['sha256'])); d['works']['lumat-itiqad']['last_published']['sha256'][k]='0'*64
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
PY
python3 scripts/build_register.py >/dev/null; git -c user.name=t -c user.email=t@t commit -qam t
expect_fail "F1 zeroed last_published hash" "python3 scripts/check_sources.py"
fresh; python3 - <<'PY'
import json; p='sources/rights-assessments.json'; d=json.load(open(p))
d['works']['lumat-itiqad']['last_published']['commit']=d['works']['umdat-fiqh']['last_published']['commit']
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
PY
python3 scripts/build_register.py >/dev/null; git -c user.name=t -c user.email=t@t commit -qam t
expect_fail "F1 last_published moved to another commit" "python3 scripts/check_sources.py"
fresh; git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md >> aqeedah/athari.md
expect_fail "F2 quarantined volume appended to an editorial page" "python3 scripts/check_sources.py"
fresh; mkdir -p hadith/extra && git show 23535ce:hadith/sahih-bukhari/vol-01.md | head -c 3000 > hadith/extra/README.md
expect_fail "F2 text in a new first-level folder" "python3 scripts/check_sources.py"
fresh; python3 - <<'PY'
import json; p='sources/rights-assessments.json'; d=json.load(open(p))
d['works']['lumat-itiqad']['publication']='published'
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
PY
expect_fail "F4 flip a quarantined work to published" "python3 scripts/build_register.py"
fresh; expect_fail "F3 G8 with GITHUB_ACTIONS env and no API access" "GITHUB_ACTIONS=true GITHUB_WORKFLOW=validate PATH=/usr/bin:/bin python3 -c 'import sys; sys.path.insert(0,\"scripts\"); import release_gate as g; ok,ev=g.github_ci(False); print(ev); sys.exit(0 if ok else 1)'"
fresh; sed -i 's/^## \[1.0.0\]/## Planned [1.0.0]/' CHANGELOG.md
expect_fail "F5 G6 without a heading" "python3 -c 'import sys; sys.path.insert(0,\"scripts\"); import release_gate as g; sys.exit(0 if g.changelog_has(open(\"CHANGELOG.md\").read(),\"1.0.0\") else 1)'"
exit $fail
