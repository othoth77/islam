#!/bin/bash
# Local CI run of othoth77/islam #9 at the commit given as $1, and simulated main after all eight merges. One heavy-lock turn, max 4 one-CPU jobs.
# wf = the head's own validate.yml "run:" steps with only the workflow's own env; x = section indexes, 166 fingerprints, engine checks;
# g = release gate on the host; t0-2 = 27 tamper cases (strict harness). Python 3.14, not 3.12. NOT a GitHub Actions run.
[[ "$1" =~ ^[0-9a-f]{40}$ ]] || { echo "usage: final9.sh FULL_SHA"; exit 2; }
S=/var/tmp/lci-islam-harness; B=/var/tmp/lci-islam/$(date -u +%Y%m%dT%H%M%SZ)-pr9build; mkdir -p $B/logs $B/src $B/steps; exec > >(tee -a $B/summary.log) 2>&1
export B H=$S/lci-harness4 IMG=localhost/mlci-py314-candidate:1222
say() { echo "[$(date -u +%T)] $*"; }
say "output $B; harness $(cat $0 $S/extract2.py $H/* | sha256sum | cut -c1-16)"
PRS="2:22f2a3727fedbae9341862fc6cef79363fa85a6c 3:d59dfb4f6e71883bae1e635ab76e6c63bd334e12 5:663028a6d75675449b8d1b2c27fa877560ad8eb1 4:5f02368c6c3b396c8ce47c3e10c4595a03cb1669 6:91e73c9ce2211ae8fb5028f3062704799307538a 7:29f2227f1f72f69143381af93d629ff196747794 8:851d9b6e8f3ed84691c10b22ecc8a40b7a36625b 9:$1"
heads() { for p in $PRS; do h=$(gh pr view ${p%%:*} -R othoth77/islam --json headRefOid --jq .headRefOid); echo "PR #${p%%:*} head on GitHub: $h $([ "$h" = ${p#*:} ] && echo "= tested SHA" || echo DIFFERS)"; done; }
heads
git clone -q https://github.com/othoth77/islam $B/base || exit 2
mk() { git clone -q --local --no-checkout $B/base $B/src/$1 && git -C $B/src/$1 fetch -q $B/base '+refs/remotes/origin/*:refs/remotes/origin/*' && git -C $B/src/$1 checkout -q --detach $2 && [ -z "$(git -C $B/src/$1 status --porcelain)" ] || { say "bad clone $1"; exit 2; }; }
for p in ${PRS##* }; do n=${p%%:*}; for k in wf x g; do mk $n-$k ${p#*:}; done; done
for n in 9; do for k in t0 t1 t2; do mk $n-$k $(tr ' ' '\n' <<<"$PRS" | sed -n "s/^$n://p"); done; done
# simulated main: merge commits in order onto the real main, in a clone holding only that history
git clone -q --local --no-checkout $B/base $B/merge; git -C $B/merge fetch -q $B/base '+refs/remotes/origin/*:refs/remotes/origin/*'; git -C $B/merge checkout -q -B main origin/main; for p in $PRS; do git -C $B/merge -c user.name=sim -c user.email=sim@invalid merge -q --no-ff -m "sim merge #${p%%:*}" ${p#*:} || { say "MERGE CONFLICT #${p%%:*}"; exit 3; }; done
M=$(git -C $B/merge rev-parse HEAD); echo "simulated main after all eight: $M; differs from #9 by: $(git -C $B/merge diff --stat $1 HEAD | tail -1; echo '[end; empty = none]')"
for k in wf x; do git clone -q --single-branch --branch main --no-local $B/merge $B/src/m9-$k; [ "$(git -C $B/src/m9-$k rev-parse HEAD)" = $M ] || exit 3; done
for d in $B/src/*-wf; do n=$(basename $d); python3 -I $S/extract2.py $d/.github/workflows/validate.yml > $B/steps/$n.sh || exit 2; done
say "$(ls $B/src | wc -l) clones ready"
job() { local id=$1 n=${1%-*} k=${1#*-} d=$B/src/$1 net=none e="-e PYTHONDONTWRITEBYTECODE=1" cmd rc b; b=$(git -C $d rev-parse HEAD)
 if [ $k = g ]; then e=; [ $n = 2 ] && e="-E PYTHONDONTWRITEBYTECODE=1" # as its workflow sets it
  (cd $d && systemd-run --user --collect --pipe --wait --quiet --same-dir -p CPUQuota=100% -E PATH="$PATH" $e python3 scripts/release_gate.py v1.0.0) > $B/logs/$id.log 2>&1; rc=$?
 else case $k in
  wf) net=pasta; e=; cmd="env -u PYTHONDONTWRITEBYTECODE bash /steps/$id.sh" ;;
  x) cmd='f=0; r(){ n=$1; shift; echo "-- $n"; "$@"; c=$?; echo "STEP $n $c"; [ $c = 0 ] || f=1; }; r c1_section_indexes bash /harness/c1.sh; r c2_fingerprints python3 /harness/c2.py; [ -d engine ] && r engine_checks bash /harness/engine_checks.sh; exit $f' ;;
  t*) cmd="bash /harness/tamper_${k#t}.sh" ;; esac
  systemd-run --user --collect --pipe --wait --quiet podman run --rm --network=$net --userns=keep-id --user 1000:1000 --cap-drop=ALL --security-opt=no-new-privileges --pull=never --memory=2g --memory-swap=2g --cpus=1 --pids-limit=256 \
   -v $d:/work:rw -v $H:/harness:ro -v $B/steps:/steps:ro -w /work --tmpfs /tmp:rw,size=512m -e HOME=/tmp -e GITHUB_REF=refs/pull/$n/merge $e $IMG bash -c "git config --global --add safe.directory '*'; $cmd" > $B/logs/$id.log 2>&1; rc=$?
 fi; echo "[$(date -u +%T)] JOB $id exit=$rc sha=$([ $b = $(git -C $d rev-parse HEAD) ] && echo same || echo CHANGED) porcelain='$(git -C $d status --porcelain | head -3)'"; }
export -f job
exec 9>/var/tmp/lci/heavy.lock; END=$((SECONDS+36000)); say "waiting for low I/O pressure, then the shared lock"
g() { a=$(awk '/^some/{split($3,x,"=");print x[2]}' /proc/pressure/io); m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); awk -v a=$a -v m=$m 'BEGIN{exit !(a<=20&&m>=8192)}'; }
while :; do [ $SECONDS -lt $END ] || { say "no slot: nothing run"; exit 75; }; flock -w $((END-SECONDS)) 9 || continue
 for i in $(seq 18); do g && break 2; sleep 10; done; say "lock reached but machine busy (io=$a mem=$m): back to the queue"; flock -u 9; sleep 30; done
curl -sfo /dev/null -m 20 https://raw.githubusercontent.com/othoth77/islam/main/README.md && say 'network ok' || say 'NETWORK DOWN'
say "lock acquired, io avg60=$a mem=${m}MiB"; printf '%s\n' 9-wf 9-t{0,1,2} 9-x m9-x m9-wf 9-g | xargs -P4 -I{} bash -c 'job {}' 9>&-; flock -u 9; exec 9>&-; say "lock released"; curl -sfo /dev/null -m 20 https://raw.githubusercontent.com/othoth77/islam/main/README.md && say 'network ok' || say 'NETWORK DOWN'; heads
for n in 9 m9; do echo "== #$n: workflow steps ok $(grep -c '^WFSTEP exit=0' $B/logs/$n-wf.log)/$(grep -c '^echo .-- ' $B/steps/$n-wf.sh), failed: $(grep '^WFSTEP exit=[1-9]' $B/logs/$n-wf.log); $(grep -hE '^Ran|^OK|^FAILED' $B/logs/$n-wf.log | tr '\n' ' ')"; grep -hE '^STEP|fingerprints,' $B/logs/$n-x.log | tr '\n' ';'; echo; [ -f $B/logs/$n-g.log ] && echo "gate: $(grep -cE '^PASS +G' $B/logs/$n-g.log) PASS; $(grep -hE '^FAIL +G' $B/logs/$n-g.log | cut -c1-170)"; echo "gate lines inside the workflow preview: $(grep -hE '^(PASS|FAIL) +G' $B/logs/$n-wf.log | cut -c1-90 | tr '\n' ';')"; done
for n in 9; do echo "tamper #$n: caught $(cat $B/logs/$n-t?.log | grep -c '^caught:'), not caught $(cat $B/logs/$n-t?.log | grep -c '^NOT CAUGHT'), not run properly $(cat $B/logs/$n-t?.log | grep -c '^NOT RUN')"; done
(cd $B/logs && sha256sum *.log > ../SHA256SUMS); echo done
