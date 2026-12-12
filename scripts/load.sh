#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
else
  PY=python3
fi

"$PY" scripts/load.py | tee /tmp/lovaspont-load-output.txt
echo "load finished at $(date -Is)"
