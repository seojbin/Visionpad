#!/bin/bash
# Put the shared demo save (demo/cheat_save.json) in Save 1. See demo/README.md.
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
[ -x "$PY" ] || PY=venv/bin/python
if [ ! -x "$PY" ]; then echo "먼저 install-mac.command를 실행해 주세요."; exit 1; fi
PYTHONUTF8=1 "$PY" engine/tools/demo_save.py install
