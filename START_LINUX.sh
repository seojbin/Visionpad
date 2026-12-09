#!/usr/bin/env bash
# One terminal runs the phone camera, hand tracking and the game (launcher/start.py).
# Ctrl+C or closing the terminal stops all of them.
set -eu
cd "$(dirname "$0")"
# A sourced ROS (or other) PYTHONPATH would leak into the launcher.
unset PYTHONPATH
for candidate in python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1 \
    && "$candidate" -c "import sys,struct; assert sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8" 2>/dev/null; then
    exec "$candidate" launcher/start.py "$@"
  fi
done
echo "Install Python 3.12 or 3.11 64-bit, then run this file again."
exit 1
