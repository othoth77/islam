#!/bin/bash
# SPDX-License-Identifier: MIT
# Download the pinned model files listed in models.json (data only; nothing is executed) and verify each
# one against the sha256 and byte size recorded there. Exits non-zero on any mismatch; a file that does
# not verify is left as NAME.bad and never used.
# usage: fetch_models.sh [MODELS_JSON]   (default: models.json next to this script)
set -euo pipefail
J=${1:-$(dirname "$(readlink -f "$0")")/models.json}
B=/var/tmp/islam-p4; M=$B/models
[ -e "$B" ] || [ -L "$B" ] || mkdir -m 700 "$B"
# The area is in a world-writable directory: refuse a symbolic link, another user's directory, and one that
# group or others can write to. Its mode is reported, never changed here.
if [ -L "$B" ] || [ ! -d "$B" ] || [ ! -O "$B" ]; then
  echo "refusing $B: missing, a symbolic link, or not owned by the current user" >&2; exit 4
fi
if [ -n "$(find "$B" -maxdepth 0 -perm /022)" ]; then
  echo "refusing $B: group or others can write to it. Check its content, then run: chmod go-w $B" >&2; exit 4
fi
# end of the guard
python3 -I - "$J" <<'PY' | while IFS=$'\t' read -r repo rev file size sum; do
import json, re, sys
for m in json.load(open(sys.argv[1], encoding="utf-8"))["models"]:
    assert re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", m["repo"]) and re.fullmatch(r"[0-9a-f]{40}", m["revision"])
    for f, v in m["files"].items():
        assert re.fullmatch(r"[A-Za-z0-9_./-]+", f) and ".." not in f and re.fullmatch(r"[0-9a-f]{64}", v["sha256"])
        print(m["repo"], m["revision"], f, int(v["bytes"]), v["sha256"], sep="\t")
PY
  d="$M/${repo//\//_}@$rev"; mkdir -p "$(dirname "$d/$file")"
  [ -s "$d/$file" ] || { curl -sSfL --retry 3 --proto '=https' --proto-redir '=https' --max-filesize "$size" \
    --connect-timeout 30 --speed-limit 1024 --speed-time 60 -o "$d/$file.part" "https://huggingface.co/$repo/resolve/$rev/$file" && mv "$d/$file.part" "$d/$file"; }
  got=$(sha256sum "$d/$file" | cut -d' ' -f1); n=$(stat -c %s "$d/$file")
  if [ "$got" = "$sum" ] && [ "$n" = "$size" ]; then echo "OK   $got  $repo@$rev/$file  $n"
  else echo "FAIL $got  $repo@$rev/$file  $n (expected $sum, $size)"; mv "$d/$file" "$d/$file.bad"; exit 1; fi
done
echo DONE
