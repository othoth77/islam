#!/usr/bin/env bash
# F3: G8 (release_gate.github_ci) is redirected by GH_REPO, by the clone's git remote, and by ISLAM_ROOT.
# Read-only GitHub GETs only. Usage: f3_demo.sh <clone>
set -u
CLONE=$1; T=/var/tmp/a2r-f3
echo "--- 1. real repo, HEAD 5df8462:"
( cd "$CLONE" && python3 -c "import sys;sys.path.insert(0,'scripts');import release_gate as g;print(g.github_ci(False))" )
rm -rf "$T"; git clone -q --no-local "$CLONE" "$T"
# Stand-in for 'a fork that shares the SHA and has Actions enabled': any public repo whose commit has a
# successful 'validate' check run from app 15368. SchemaStore/schemastore@900a72c is one (checked 2026-12-20).
git -C "$T" fetch -q --depth 1 --filter=blob:none https://github.com/SchemaStore/schemastore 900a72c47bc8fe9ffc26a086242e1400cb0d8e08
git -C "$T" -c advice.detachedHead=false checkout -q FETCH_HEAD
echo "--- 2. GH_REPO env var + ISLAM_ROOT env var:"
( cd "$CLONE" && ISLAM_ROOT=$T GH_REPO=SchemaStore/schemastore python3 -c "import sys;sys.path.insert(0,'scripts');import release_gate as g;print(g.github_ci(False))" )
echo "--- 3. no env var: only the local .git/config remote changed:"
git -C "$T" remote set-url origin https://github.com/SchemaStore/schemastore
( cd "$CLONE" && env -u GH_REPO ISLAM_ROOT=$T python3 -c "import sys;sys.path.insert(0,'scripts');import release_gate as g;print(g.github_ci(False))" )
rm -rf "$T"
