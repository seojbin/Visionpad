#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Keep sourced ROS paths from leaking into the venv.
unset PYTHONPATH
if [ ! -x ".venv/bin/python" ]; then
  echo "First create .venv and install dependencies. See README.md."
  exit 1
fi

# Phone camera (adb) -> scrcpy -> v4l2loopback /dev/video10 (config.linux.toml camera.index = 10).
# Set ANDROID_SERIAL to pick a device when more than one is connected.
SCRCPY="${SCRCPY:-$HOME/.local/opt/scrcpy/scrcpy-linux-x86_64-v5.0.1/scrcpy}"
ADB_BIN="$(dirname "$SCRCPY")/adb"
API=http://127.0.0.1:8766
if [ ! -e /dev/video10 ]; then
  sudo modprobe v4l2loopback video_nr=10 card_label=PhoneCam exclusive_caps=1
fi

# The phone's USB link drops for about a second now and then, which ends scrcpy.
# Restart it as soon as the phone is back.
(
  child=
  trap 'kill "$child" 2>/dev/null; exit 0' TERM
  while true; do
    "$SCRCPY" --video-source=camera --camera-id=2 --camera-size=1280x720 --camera-fps=30 \
      --no-audio --v4l2-sink=/dev/video10 --window-title=PhoneCam &
    child=$!
    wait "$child" || true
    echo "scrcpy exited; restarting when the phone is back."
    "$ADB_BIN" wait-for-device &
    child=$!
    wait "$child" || true
    sleep 1
  done
) &
SCRCPY_LOOP_PID=$!

# Relay to Visionpad (ws://127.0.0.1:8765); it reconnects until the server below is up.
.venv/bin/python visionpad_bridge.py &
BRIDGE_PID=$!

# Keep the camera open instead of pressing Start Camera. /dev/video10 cannot be opened
# before scrcpy streams (exclusive_caps=1), and the backend stops when frames stop,
# so start it again whenever it is not running, and restart it after frames stall.
(
  stalled=0
  while true; do
    sleep 2
    state=$(curl -sf "$API/tracking") || continue
    if grep -q '"reason": *"frame_timeout"' <<<"$state"; then
      stalled=$((stalled + 1))
      if [ "$stalled" -ge 2 ]; then
        echo "Camera frames stopped; restarting the camera."
        curl -sf -X POST "$API/camera/stop" >/dev/null || true
        stalled=0
      fi
    elif grep -qE '"camera": *"(not_started|stopped|error)"' <<<"$state"; then
      stalled=0
      curl -sf -X POST "$API/camera/start" >/dev/null || true
    else
      stalled=0
    fi
  done
) &
WATCH_PID=$!
trap 'kill "$SCRCPY_LOOP_PID" "$BRIDGE_PID" "$WATCH_PID" 2>/dev/null || true' EXIT

echo "Open http://127.0.0.1:8766 to see the camera."
.venv/bin/python -m hand_input --config config.linux.toml
