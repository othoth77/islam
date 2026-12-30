#!/bin/bash
# D-14: /openapi.json checked by an independent OpenAPI 3.1 validator. Runs in a rootless container; the validator is installed from PyPI there.
set -euo pipefail; R=$1; O=$2; mkdir -p $O; cd $R
python3 -B -c "
import json; from engine import api
s,h,b=api.App().handle('GET','/openapi.json',[('Host','127.0.0.1')]); assert s==200; open('$O/openapi.json','wb').write(b)"
podman run --rm --pull=never --userns=keep-id --user 1000:1000 --cap-drop=ALL --security-opt=no-new-privileges --memory=1g --cpus=1 -e HOME=/tmp --tmpfs /tmp:rw,size=512m \
 -v $O:/o:ro localhost/mlci-py314-candidate:1222 bash -c 'python3 -m venv /tmp/v && /tmp/v/bin/pip -q install --disable-pip-version-check openapi-spec-validator==0.7.2 && /tmp/v/bin/pip freeze && /tmp/v/bin/python -m openapi_spec_validator /o/openapi.json'
