#!/bin/bash
# Local CI run of othoth77/islam at a fixed SHA, using MLCI Direct's isolation primitives
# (shared heavy lock, I/O-pressure gate, rootless podman CI image, no credentials mounted).
# The repo is not in the MLCI Direct registry; this script changes no Local CI setting.
set -u
SHA_WANT=${1:?sha}; BRANCH=${2:?branch}; PRN=${3:?pr}
TS=$(date -u +%Y%m%dT%H%M%SZ)
BASE=/var/tmp/lci-islam/$TS-engine
LOG=$BASE/local-ci.log
IMG=localhost/mlci-py314-candidate:1222
mkdir -p "$BASE"
exec > >(tee -a "$LOG") 2>&1
say() { echo "[$(date -u +%T)] $*"; }
declare -A RC
HDIR=<harness dir>
say "harness sha256: $(sha256sum $0 $HDIR/g8_classify.sh $HDIR/engine_checks.sh $HDIR/c1_tamper.sh $HDIR/tamper_more.v2.sh | cut -c1-16 | tr '\n' ' ')"

say "Local CI run for othoth77/islam, requested SHA $SHA_WANT"
say "host: redacted; image $IMG id $(podman image inspect $IMG --format '{{.Id}}' | cut -c1-12)"
say "mlci-direct status (read-only):"; mlci-direct status 2>&1 | grep -E '"(enabled|timer_enabled|timer_active|heavy_lock|mem_available_mib)":'

say "== SHA before: local checkout and GitHub"
LOCAL=<local clone>
echo "local HEAD:      $(git -C $LOCAL rev-parse HEAD)"
echo "local porcelain: '$(git -C $LOCAL status --porcelain | head -5)'"
ORIGIN_BEFORE=$(git ls-remote https://github.com/othoth77/islam refs/heads/$BRANCH | cut -f1); echo "origin branch:   $ORIGIN_BEFORE"
echo "PR head:           $(gh pr view $PRN -R othoth77/islam --json headRefOid --jq .headRefOid)"

say "== fresh clone from GitHub into $BASE/src"
git clone -q https://github.com/othoth77/islam "$BASE/src" && git -C "$BASE/src" fetch -q origin "$BRANCH" && git -C "$BASE/src" -c advice.detachedHead=false checkout -q "$SHA_WANT"
SHA_BEFORE=$(git -C "$BASE/src" rev-parse HEAD)
echo "checked out: $SHA_BEFORE"
[ "$SHA_BEFORE" = "$(git -C "$BASE/src" rev-parse "$SHA_WANT")" ] || { echo "SHA mismatch"; exit 2; }
echo "porcelain before: '$(git -C "$BASE/src" status --porcelain)'"

ctr() {  # ctr <network> <name> <command>
  local net=$1 name=$2 cmd=$3
  say "-- $name (network=$net)"
  systemd-run --user --pipe --wait --quiet podman run --rm --network="$net" --userns=keep-id --user 1000:1000 \
    --cap-drop=ALL --security-opt=no-new-privileges --pull=never --memory=4g --memory-swap=4g --cpus=4 --pids-limit=512 \
    -v "$BASE/src":/work:rw -v "$HDIR":/harness:ro -w /work --tmpfs /tmp:rw,size=512m -e HOME=/tmp \
    "$IMG" bash -c "set -o pipefail; git config --global --add safe.directory /work; $cmd"
  RC[$name]=$?
  echo "exit=${RC[$name]}"
}

say "== waiting for /var/tmp/lci/heavy.lock (shared with other agents)"
exec 9>/var/tmp/lci/heavy.lock
# Wait for low pressure WITHOUT holding the lock; take it, re-check, release it if the pressure is back. Give up after 3 h.
gate() { a=$(awk '/^some/{split($3,x,"=");print x[2]}' /proc/pressure/io); m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  awk -v a="$a" -v m="$m" 'BEGIN{exit !(a<=20 && m>=4096)}'; }
END=$((SECONDS + 10800))
while :; do
  [ $SECONDS -lt $END ] || { say "no free slot in 3 h: aborting"; exit 75; }
  if gate && flock -w 600 9; then
    if gate; then say "gate: io psi avg60=$a mem=${m}MiB load1=$(cut -d' ' -f1 /proc/loadavg)"; break; fi
    flock -u 9; say "pressure back (io psi avg60=$a mem=${m}MiB): lock released"
  fi
  sleep 20
done
say "lock acquired"

ctr none validate_quran        "python3 scripts/validate_quran.py"
ctr none validate_markdown     "python3 scripts/validate_markdown.py"
ctr none build_quran_rebuild   "python3 scripts/build_quran.py && git diff --exit-code --stat && test -z \"\$(git status --porcelain)\""
ctr none build_register_rebuild "python3 scripts/build_register.py && git diff --exit-code --stat && test -z \"\$(git status --porcelain)\""
ctr none check_sources         "python3 scripts/check_sources.py"
ctr none check_duplicates      "python3 scripts/check_duplicates.py"
ctr pasta verify_upstream_online "python3 scripts/verify_upstream.py"
ctr none unittest              "python3 -m unittest discover -s tests -v"
ctr none c1_section_indexes    "python3 - <<'EOF'
import sys, pathlib
sys.path.insert(0, 'scripts'); import build_register as b
exp = b.section_indexes(b.build_works()); bad = [p for p, t in exp.items() if pathlib.Path(p).read_text(encoding='utf-8') != t]
print(len(exp), 'generated section indexes;', len(bad), 'differ:', bad)
links = [p for p in exp if '](' in pathlib.Path(p).read_text() and any(l in pathlib.Path(p).read_text() for l in ('/README.md)',)) and 'منشور |' in pathlib.Path(p).read_text().replace('غير منشور','')]
print('indexes listing a published work:', links)
sys.exit(1 if bad or links else 0)
EOF
test \$? -eq 0 || exit 1
bash /harness/c1_tamper.sh"
ctr none engine_checks        "bash /harness/engine_checks.sh"
ctr none tamper_more           "bash /harness/tamper_more.v2.sh"
ctr none c2_last_published     "python3 - <<'EOF'
import json, re, sys
reg = json.load(open('sources/source-register.json', encoding='utf-8'))
q = [w for w in reg['works'] if w['publication'] == 'quarantined']
by = {}; bad = []
for w in q:
    lp = w.get('last_published') or {}
    ok = re.fullmatch(r'[0-9a-f]{40}', lp.get('commit', '')) and lp.get('sha256') and all(re.fullmatch(r'[0-9a-f]{64}', h) for h in lp['sha256'].values())
    if not ok: bad.append(w['id'])
    by[lp.get('commit', '?')[:7]] = by.get(lp.get('commit', '?')[:7], 0) + len(lp.get('sha256', {}))
print('quarantined:', len(q), 'hashes by commit:', by, 'total:', sum(by.values()), 'invalid:', bad)
sys.exit(0 if len(q) == 27 and sum(by.values()) == 166 and not bad else 1)
EOF"
flock -u 9; exec 9>&-
say "lock released"

say "== C2 cross-check on the host: every last_published hash equals the file in that commit"
( cd "$BASE/src" && python3 - <<'EOF'
import json, hashlib, subprocess, sys
reg = json.load(open('sources/source-register.json', encoding='utf-8'))
n = bad = 0
for w in reg['works']:
    lp = w.get('last_published')
    if not lp: continue
    for path, h in lp['sha256'].items():
        data = subprocess.run(['git', 'show', f"{lp['commit']}:{path}"], capture_output=True).stdout
        n += 1; bad += hashlib.sha256(data).hexdigest() != h
print(f'{n} last_published hashes checked against git objects, {bad} mismatch(es)'); sys.exit(1 if bad or n != 166 else 0)
EOF
); RC[c2_hashes_vs_git]=$?; echo "exit=${RC[c2_hashes_vs_git]}"

say "== release_gate v1.0.0 on the host (G8 needs read-only gh API; no token enters a container)"
( cd "$BASE/src" && python3 scripts/release_gate.py v1.0.0 ) > "$BASE/release_gate.out" 2>&1; RC[release_gate]=$?; cat "$BASE/release_gate.out"; echo "exit=${RC[release_gate]}"
say "== G8 classification (reads the gate lines above and GitHub's check-run annotations; changes no result)"
. "$HDIR/g8_classify.sh"; g8_classify "$BASE/release_gate.out" "$SHA_BEFORE"; echo "release_gate state: $RG_STATE ($RG_WHY)"

say "== SHA and tree after"
SHA_AFTER=$(git -C "$BASE/src" rev-parse HEAD)
echo "clone HEAD after: $SHA_AFTER"; echo "porcelain after: '$(git -C "$BASE/src" status --porcelain)'"
echo "local HEAD after: $(git -C $LOCAL rev-parse HEAD); local porcelain: '$(git -C $LOCAL status --porcelain | head -5)'"
ORIGIN_AFTER=$(git ls-remote https://github.com/othoth77/islam refs/heads/$BRANCH | cut -f1); echo "origin after:     $ORIGIN_AFTER"
[ "$SHA_BEFORE" = "$SHA_AFTER" ] && echo "SHA unchanged" || echo "SHA CHANGED"
[ "$ORIGIN_BEFORE" = "$SHA_BEFORE" ] && [ "$ORIGIN_AFTER" = "$SHA_BEFORE" ] && { echo "origin branch = tested SHA before and after"; RC[origin_sha_match]=0; } || { echo "ORIGIN BRANCH MOVED OR DIFFERS FROM TESTED SHA"; RC[origin_sha_match]=1; }

say "== summary (exit codes as returned; nothing set by hand)"
for k in validate_quran validate_markdown build_quran_rebuild build_register_rebuild check_sources check_duplicates verify_upstream_online unittest engine_checks c1_section_indexes tamper_more c2_last_published c2_hashes_vs_git origin_sha_match release_gate; do
  if [ $k = release_gate ]; then printf '%-24s %s\n' "$k" "$RG_STATE (exit ${RC[$k]:-not run}; $RG_WHY)"; continue; fi
  printf '%-24s %s\n' "$k" "$([ "${RC[$k]:-x}" = 0 ] && echo "PASS (exit 0)" || echo "FAIL (exit ${RC[$k]:-not run})")"; done
echo "GitHub Actions: not run by this harness and never counted as passed; G8 is read from GitHub only" 
echo "log: $LOG"
