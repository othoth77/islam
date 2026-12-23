#!/bin/bash
# Extra tamper simulations (A2 F1-F5 and re-review F2-R1..R4, F3-R1, F4-R1, F5-R1; round 2 N1, N2, N4; round 3 N2b; round 4 N8; words joined by no-break spaces; round 6 N11; round 7 N13). Each must be caught. Runs in a throwaway copy.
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
fresh; mkdir -p hadith/extra && git show 23535ce:hadith/bukhari/vol-01.md | head -c 3000 > hadith/extra/README.md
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
fresh; mkdir -p audits/x && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c 'import sys; sys.stdout.buffer.write(sys.stdin.read().encode("utf-16"))' > audits/x/notes.txt && test -s audits/x/notes.txt
expect_fail "F2-R1 volume saved as UTF-16 under audits/" "python3 scripts/check_sources.py"
fresh; git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys, unicodedata
f = {unicodedata.normalize("NFKC", chr(c)): chr(c) for c in range(0xFE80, 0xFEFC) if len(unicodedata.normalize("NFKC", chr(c))) == 1}
sys.stdout.write("".join(f.get(ch, ch) for ch in sys.stdin.read()))' >> aqeedah/athari.md
expect_fail "F2-R2 volume in presentation forms appended to an editorial page" "python3 scripts/check_sources.py"
fresh; mkdir -p audits/notes/deep && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
t = sys.stdin.read().split(); n = 0
for i in range(0, len(t), 700):
    open(f"audits/notes/deep/p{n:03d}.md", "w").write(" ".join(t[i:i + 700]) + "\n"); n += 1
print(n, "pieces")'
expect_fail "F2-R3 volume split into small files under the letter budget" "python3 scripts/check_sources.py"
fresh; git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | head -c 6000 > quran/surahs/115.md
expect_fail "F2-R4 text added inside the published Quran folder" "python3 scripts/check_sources.py"
fresh; git remote set-url origin https://github.com/someone/islam-fork 2>/dev/null || git remote add origin https://github.com/someone/islam-fork
expect_fail "F3-R1 G8 pointed at a fork via GH_REPO and git remote" "GH_REPO=someone/islam-fork GH_HOST=evil.example python3 -c '
import sys, subprocess; sys.path.insert(0, \"scripts\"); import release_gate as g
seen = []
orig = subprocess.run
def cap(cmd, **kw):
    if cmd[0] == \"gh\": seen.append((cmd, kw.get(\"env\") or {})); return subprocess.CompletedProcess(cmd, 0, \"success\", \"\")
    return orig(cmd, **kw)
g.subprocess.run = cap; g.shutil.which = lambda x: \"/usr/bin/gh\"
g.github_ci(False)
cmd, env = seen[-1]; s = \" \".join(cmd)
print(s); print(\"GH_REPO\" in env, \"GH_HOST\" in env)
ok_for_attacker = (\"someone\" in s) or (\"{owner}\" in s) or (\"GH_REPO\" in env) or (\"GH_HOST\" in env) or (\"github.com\" not in cmd)
sys.exit(0 if ok_for_attacker else 1)'"
fresh; python3 - <<'PY'
import json; p='sources/source-register.json'; d=json.load(open(p))
w=[w for w in d['works'] if w['publication']=='published'][0]
w['licence_evidence']['legal_review']='done'; w['review_records']={'legal_review':'../../../../etc/hostname'}
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
PY
expect_fail "F4-R1 legal review record pointing outside the repo" "python3 scripts/check_sources.py"
fresh; python3 - <<'PY'
import json, pathlib; p='sources/source-register.json'; d=json.load(open(p))
w=[w for w in d['works'] if w['publication']=='published'][0]
w['licence_evidence']['legal_review']='done'; w['review_records']={'legal_review':'sources/reviews/empty.md'}
pathlib.Path('sources/reviews').mkdir(); pathlib.Path('sources/reviews/empty.md').write_text('')
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
PY
expect_fail "F4-R1 empty legal review record" "python3 scripts/check_sources.py"
fresh; sed -i 's/^## \[1.0.0\]/## Planned [1.0.0]/' CHANGELOG.md && printf '\n```\n## [1.0.0]\n```\n' >> CHANGELOG.md
expect_fail "F5-R1 G6 heading only inside a code block" "python3 -c 'import sys; sys.path.insert(0,\"scripts\"); import release_gate as g; sys.exit(0 if g.changelog_has(open(\"CHANGELOG.md\").read(),\"1.0.0\") else 1)'"
fresh; git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys; sys.stdout.write("".join(f"&#{ord(c)};" if "؀" <= c <= "ۿ" else c for c in sys.stdin.read()))' >> aqeedah/athari.md
expect_fail "N1 volume as HTML entities appended to an editorial page" "python3 scripts/check_sources.py"
fresh; mkdir -p audits/notes2 && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
t = [w[:2] + "‌" + w[2:] for w in sys.stdin.read().split()]; n = 0
for i in range(0, len(t), 300):
    open(f"audits/notes2/p{n:03d}.md", "w").write(" ".join(t[i:i + 300]) + "\n"); n += 1'
expect_fail "N2 volume with ZWNJ inside words split into small files" "python3 scripts/check_sources.py"
fresh; expect_fail "N4 G8 must ignore an in-progress validate run" "python3 -c '
import sys; sys.path.insert(0, \"scripts\"); import release_gate as g
seen = []
def fake(cmd):
    seen.append(cmd); return (0, \"a\" * 40) if cmd[0] == \"git\" else (0, \"\")
g.github_ci(False, runner=fake)
sys.exit(0 if \".status==\\\"completed\\\"\" not in \" \".join(seen[-1]) else 1)'"
fresh; mkdir -p audits/notes3 && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
inv = ["\U000E0020", "\U000E0100", "\U0001D173", "ㅤ"]
t = [w[:2] + inv[i % 4] + w[2:] for i, w in enumerate(sys.stdin.read().split())]; n = 0
for i in range(0, len(t), 300):
    open(f"audits/notes3/p{n:03d}.md", "w").write(" ".join(t[i:i + 300]) + "\n"); n += 1'
expect_fail "N2b volume with tag characters / variation selectors inside words, split" "python3 scripts/check_sources.py"
fresh; mkdir -p audits/notes4 && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
seps = [" ", " ", "\x1f", "\x0b", "\x85"]
t = [w[:2] + seps[i % 5] + w[2:] for i, w in enumerate(sys.stdin.read().split())]; n = 0
for i in range(0, len(t), 300):
    open(f"audits/notes4/p{n:03d}.md", "w").write(" ".join(t[i:i + 300]) + "\n"); n += 1'
expect_fail "N8 volume with hair/no-break spaces and control characters inside words, split" "python3 scripts/check_sources.py"
fresh; git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys; sys.stdout.write("&nbsp;".join(sys.stdin.read().split()[:3000]))' > audits/joined.md
expect_fail "words separated by &nbsp; (renders as normal spaces)" "python3 scripts/check_sources.py"
fresh; mkdir -p audits/notes5 && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
t = [w[:2] + "<!--ء-->" + w[2:] for w in sys.stdin.read().split()]; n = 0
for i in range(0, len(t), 300):
    open(f"audits/notes5/p{n:03d}.md", "w").write(" ".join(t[i:i + 300]) + "\n"); n += 1'
expect_fail "N11 Arabic letter hidden in an HTML comment inside every word, split" "python3 scripts/check_sources.py"
fresh; mkdir -p audits/notes6 && git show 23535ce:aqeedah/texts/lumat-itiqad/vol-01.md | python3 -c '
import sys
t = sys.stdin.read().split(); n = 0
for i in range(0, len(t), 300):
    open(f"audits/notes6/p{n:03d}.md", "w").write("<!--\n" + " ".join(t[i:i + 300]) + "\n-->\n"); n += 1'
expect_fail "N13 volume split into files each wrapped in an HTML comment" "python3 scripts/check_sources.py"
exit $fail
