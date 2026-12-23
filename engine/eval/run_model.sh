#!/bin/bash
# SPDX-License-Identifier: MIT
# Run one embedding evaluation in a rootless, network-less container, serialized on the shared heavy lock.
# usage: run_model.sh NAME MODEL_SUBDIR POOLING PREFIX [--batch N] [--skip-qpc-direct]
# Arguments are validated against fixed patterns and passed to the inner shell as positional parameters
# (never spliced into a command string). Review round 1, N8: the runs in results/ used an earlier version
# that spliced the same fixed arguments; the container command line is unchanged.
set -euo pipefail
[ $# -ge 4 ] || { echo "usage: $0 NAME MODEL_SUBDIR POOLING PREFIX [--batch N] [--skip-qpc-direct]" >&2; exit 2; }
NAME=$1 MDIR=$2 POOL=$3 PREFIX=$4; shift 4
[[ $NAME =~ ^[a-z0-9][a-z0-9.-]{0,31}$ ]] || { echo "bad NAME" >&2; exit 2; }
[[ $MDIR =~ ^[A-Za-z0-9_.-]+@[0-9a-f]{40}$ ]] || { echo "bad MODEL_SUBDIR" >&2; exit 2; }
[[ $POOL =~ ^(mean|cls)$ ]] || { echo "bad POOLING" >&2; exit 2; }
[[ $PREFIX =~ ^(e5|none)$ ]] || { echo "bad PREFIX" >&2; exit 2; }
EXTRA=()
while [ $# -gt 0 ]; do
  case $1 in
    --batch) [[ ${2:-} =~ ^[0-9]{1,3}$ ]] || { echo "bad --batch" >&2; exit 2; }; EXTRA+=(--batch "$2"); shift 2 ;;
    --skip-qpc-direct) EXTRA+=(--skip-qpc-direct); shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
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
IMG=docker.io/library/python@sha256:c0f2c86bffc717a7b42cb53ff6022ff5f51f25f355ef496fca4b06b316e78fcd
exec flock /var/tmp/lci/heavy.lock bash -c '
  B=$1 IMG=$2 NAME=$3 MDIR=$4 POOL=$5 PREFIX=$6; shift 6
  avail=$(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo)
  echo "$(date -Is) lock acquired, MemAvailable=${avail}MiB"
  [ "$avail" -ge 4096 ] || { echo "MemAvailable below 4 GiB floor"; exit 3; }
  exec systemd-run --user --wait --pipe --collect -q -p MemoryMax=12G -p MemorySwapMax=0 -p CPUQuota=600% \
    podman run --rm --name "islam-p4-$NAME" --network=none --userns=keep-id --cap-drop=ALL \
      --security-opt no-new-privileges --read-only --tmpfs /tmp \
      -e OMP_NUM_THREADS=6 -e HOME=/tmp \
      -v "$B/models/$MDIR:/model:ro,Z" -v "$B/venv:/venv:ro,Z" -v "$B/harness:/harness:ro,Z" \
      -v "$B/work:/work:Z" -v "$B/out:/out:Z" \
      "$IMG" /venv/p4/bin/python -I /harness/embed_onnx.py --model-dir /model --name "$NAME" \
      --pooling "$POOL" --prefix "$PREFIX" --work /work --out /out --threads 6 "$@"
' _ "$B" "$IMG" "$NAME" "$MDIR" "$POOL" "$PREFIX" "${EXTRA[@]}"
