#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -f .venv/installed.ok ]; then
  echo "First start: setting up Seekwise..."
  $PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "Seekwise needs Python 3.10 or newer."; exit 1; }
  [ -x .venv/bin/python ] || $PY -m venv .venv
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/installed.ok
fi
exec .venv/bin/python run.py "$@"
