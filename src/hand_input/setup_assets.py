"""Download the hand model and generate printable ArUco markers."""

import argparse
from pathlib import Path
import urllib.request

GESTURE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task"

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--markers-only", action="store_true")
    args = parser.parse_args()
    import cv2
    import numpy as np

    if not args.markers_only:
        for filename, url in [
            ("hand_landmarker.task", MODEL_URL),
            ("gesture_recognizer.task", GESTURE_MODEL_URL),
        ]:
            model = Path("models") / filename
            model.parent.mkdir(exist_ok=True)
            if not model.exists():
                temporary = model.with_suffix(".download")
                try:
                    urllib.request.urlretrieve(url, temporary)
                    temporary.replace(model)
                finally:
                    temporary.unlink(missing_ok=True)
            print(f"Model ready: {model.resolve()}")
    output = Path("markers")
    output.mkdir(exist_ok=True)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for marker_id, label in enumerate(
        ["TOP LEFT", "TOP RIGHT", "BOTTOM LEFT", "BOTTOM RIGHT"]
    ):
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, 600)
        page = np.full((800, 800), 255, dtype=np.uint8)
        page[100:700, 100:700] = marker
        cv2.putText(
            page,
            f"{marker_id}: {label} / TOP ^",
            (50, 760),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            0,
            2,
        )
        if not cv2.imwrite(str(output / f"aruco-{marker_id}.png"), page):
            raise RuntimeError("Could not write marker image")
    print(f"Markers ready: {output.resolve()}")


if __name__ == "__main__":
    main()
