"""List Windows DirectShow video inputs in the order OpenCV's CAP_DSHOW numbers them,
and read the camera saved in the web page's camera list.

The enumeration lives in hand-input-backend (hand_input/cameras.py), which also
serves the camera list to the browser and saves the choice; it needs only ctypes,
so this launcher imports it without the backend's environment.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hand-input-backend" / "src"))

from hand_input.cameras import (  # noqa: E402
    CHOICE_FILE,
    find_choice,
    list_cameras,
    load_choice,
    video_devices,
)

__all__ = ["CHOICE_FILE", "find_choice", "list_cameras", "load_choice", "video_devices"]

if __name__ == "__main__":
    for index, name in enumerate(video_devices()):
        print(index, name)
