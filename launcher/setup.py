"""Install the camera and game into separate Python environments (Windows and Linux)."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = ".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python"


def run(command, cwd):
    print("Running:", subprocess.list2cmdline([str(x) for x in command]), flush=True)
    subprocess.run(
        [str(x) for x in command],
        cwd=cwd,
        check=True,
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": ""},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera-only", action="store_true")
    args = parser.parse_args()
    if (
        not (sys.platform == "win32" or sys.platform.startswith("linux"))
        or sys.version_info[:2] not in ((3, 11), (3, 12))
        or struct.calcsize("P") != 8
    ):
        raise RuntimeError(
            "Use Windows or Linux with 64-bit Python 3.11 or 3.12 for this package."
        )
    backend = ROOT / "hand-input-backend"
    python = backend / VENV_PYTHON
    if not python.exists():
        if (backend / ".venv").exists():
            raise RuntimeError(
                "hand-input-backend/.venv was made for another system. Rename it and retry."
            )
        run([sys.executable, "-m", "venv", backend / ".venv"], backend)
    run(
        [
            python,
            "-c",
            "import sys,struct; assert sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8, 'Recreate .venv with Python 3.11/3.12 x64'",
        ],
        backend,
    )
    run([python, "-m", "pip", "install", "--upgrade", "pip"], backend)
    run([python, "-m", "pip", "install", "-e", ".[vision]"], backend)
    run([python, "-m", "pip", "check"], backend)
    run(
        [
            python,
            "-c",
            'import cv2, mediapipe, websockets; assert hasattr(cv2, "aruco"); assert hasattr(mediapipe.tasks.vision, "GestureRecognizer")',
        ],
        backend,
    )
    run([python, "-m", "hand_input.setup_assets"], backend)
    if not args.camera_only:
        game = ROOT
        run(
            [sys.executable, game / "engine/launcher/setup_game.py", "--with-pad"], game
        )
    print("Setup complete.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Setup failed: {error}", file=sys.stderr)
        raise SystemExit(1)
