#!/bin/bash
# The postponed rows that the workflow does not cover: D-03 backup and restore, D-05 merge rehearsal with eight PRs, D-11 benchmark.
# usage: post.sh HEAD_SHA   (needs integration/build-round on GitHub at that commit). One turn of the shared heavy lock.
H=$1; D=$(dirname "$(readlink -f "$0")"); B=/var/tmp/lci-islam/$(date -u +%Y%m%dT%H%M%SZ)-pr9post; umask 077; mkdir -p $B; exec > >(tee -a $B/summary.log) 2>&1
export PYTHONDONTWRITEBYTECODE=1; say() { echo "[$(date -u +%T)] $*"; }; step() { local n=$1; shift; say "-- $n"; bash -c "$1" > $B/$n.log 2>&1;   # its own process: "set -e" has no effect inside a function called before ||
  local c=$?; echo "STEP $n exit=$c: $(tail -1 $B/$n.log | cut -c1-200)"; return $c; }
say "output $B, head $H"
rehearse() ( set -e; cd $B; git clone -q https://github.com/othoth77/islam rehearsal; cd rehearsal; [ "$(git rev-parse origin/integration/build-round)" = $H ]
 git config user.name rehearsal; git config user.email rehearsal@example.invalid; git checkout -q --detach origin/main
 changes() { git diff --no-ext-diff --no-color --no-renames --binary "$1" "$2" | grep -v '^index ' || true; }; fix=$(changes 22f2a37^ 22f2a37); ok=0
 for b in v1-trust-audit engine/p1-core engine/p2-p3-quality-stats engine/p5-api engine/p4-semantic-eval engine/implementation-report integration/v1-completion integration/build-round; do
  git merge -q --no-ff -m "rehearsal: $b" "origin/$b"; case "$(changes "origin/$b" HEAD)" in "") echo "$b same"; ok=$((ok+1));; "$fix") echo "$b workflow lines only"; ok=$((ok+1));; *) echo "$b TREE DIFFERS"; exit 1;; esac
  python3 scripts/check_sources.py | tail -1; python3 scripts/validate_quran.py | tail -1; done
 [ $ok = 8 ]; echo "8 of 8 merges as expected" )
backup() ( set -e; mkdir -p $B/backup; cd $B/rehearsal; git checkout -q --detach $H; python3 scripts/backup.py create $B/backup; b=$(ls $B/backup/*/islam.bundle); sha256sum $b
 python3 scripts/backup.py verify $b; TMPDIR=$B python3 scripts/backup.py restore-test $b
 # the restore checklist: mirror, publish to a local empty repository as OPERATIONS.md says, fresh clone, all checks
 git clone -q --mirror $b $B/islam.git; git init -q --bare $B/new.git; git -C $B/islam.git push -q $B/new.git 'refs/remotes/origin/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
 git clone -q --branch integration/build-round $B/new.git $B/restored; cd $B/restored; [ "$(git rev-parse HEAD)" = $H ]; echo "restored head = $H"
 for s in validate_quran check_sources check_duplicates; do python3 scripts/$s.py | tail -1; done; python3 -m engine.build_index --check | tail -1; python3 -m engine.build_index | tail -1; python3 -m engine.provenance --all | head -1
 sha256sum quran/metadata/source/tanzil-quran-uthmani-v1.1.xml | grep ^8c5aeae20363a98f6963720d29fce040ca8b56a8e75f8b564c257fce7f6d0417
 # damage must be found
 mkdir $B/bad; cp $(dirname $b)/* $B/bad/; printf X | dd of=$B/bad/islam.bundle bs=1 seek=100000 conv=notrunc status=none; if python3 scripts/backup.py verify $B/bad/islam.bundle; then echo "DAMAGE NOT FOUND"; exit 1; else echo "damaged copy refused"; fi
 echo "backup, restore and checklist done" )
bench() ( set -e; cd $B/restored && python3 $D/api_load.py bench )
unit() ( set -e; cp $B/restored/engine/deploy/quran-engine.service.example $B/quran-engine.service; systemd-analyze verify $B/quran-engine.service && systemd-analyze security --offline=true $B/quran-engine.service | tail -1 )
export B D H; export -f rehearse backup bench unit
exec 9>/var/tmp/lci/heavy.lock; say "waiting for the shared lock"; flock -w 14400 9 || { say "no slot: nothing run"; exit 75; }; say "lock acquired"
f=0; step rehearsal rehearse || f=1; step backup backup || f=1; step bench bench || f=1; step unit unit || f=1
flock -u 9; say "lock released"; cat $B/rehearsal.log $B/bench.log; cd $B && sha256sum *.log | grep -v summary > SHA256SUMS; say "done fail=$f"; exit $f
