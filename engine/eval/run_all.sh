#!/bin/bash
# SPDX-License-Identifier: MIT
# Sequential model runs; each one takes and releases the shared heavy lock itself (run_model.sh).
# Run fetch_models.sh first (it verifies every file against models.json). bge-m3: passages are scored by
# MaxP over its ayah vectors only (--skip-qpc-direct), to keep the run short.
# Note (review round 1, N10): the logged runs were started from an equivalent scratch script that also
# waited for the bge-m3 download and grepped its sha256; the model commands and options were these.
set -e
trap 'echo "failed: rc=$? at line $LINENO" >&2' ERR
B=/var/tmp/islam-p4
# The area is in a world-writable directory: refuse a symbolic link, another user's directory, and one that
# group or others can write to. Its mode is reported, never changed here.
if [ -L "$B" ] || [ ! -d "$B" ] || [ ! -O "$B" ]; then
  echo "refusing $B: missing, a symbolic link, or not owned by the current user" >&2; exit 4
fi
if [ -n "$(find "$B" -maxdepth 0 -perm /022)" ]; then
  echo "refusing $B: group or others can write to it. Check its content, then run: chmod go-w $B" >&2; exit 4
fi
# end of the guard
H=$B/harness; L=$B/logs
$H/run_model.sh e5-small intfloat_multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3 mean e5 > $L/run-e5-small.log 2>&1; echo "e5-small rc=$?"
$H/run_model.sh e5-base intfloat_multilingual-e5-base@d128750597153bb5987e10b1c3493a34e5a4502a mean e5 > $L/run-e5-base.log 2>&1; echo "e5-base rc=$?"
$H/run_model.sh bge-m3 BAAI_bge-m3@5617a9f61b028005a4858fdac845db406aefb181 cls none --batch 8 --skip-qpc-direct > $L/run-bge-m3.log 2>&1; echo "bge-m3 rc=$?"
