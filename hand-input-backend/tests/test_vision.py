from types import SimpleNamespace
import cv2
import numpy as np

from hand_input.geometry import PadMapper
from hand_input.settings import Settings
from hand_input.vision import VisionTracker
from test_geometry import markers, lock


def test_right_index_only_and_hand_loss():
    settings = Settings()
    settings.calibration.stable_frames = 1
    tracker = VisionTracker.__new__(VisionTracker)
    tracker.settings = settings
    tracker.mapper = PadMapper(settings.calibration, settings.pad)
    lock(tracker.mapper, markers())
    tracker.detector = SimpleNamespace(detectMarkers=lambda frame: ([], None, []))
    tracker.last_timestamp = -1

    def hand(x):
        points = [SimpleNamespace(x=0, y=0, z=0) for _ in range(21)]
        points[8] = SimpleNamespace(x=x, y=0.5, z=0)
        return points

    result = SimpleNamespace(
        hand_landmarks=[hand(0.2), hand(0.5)],
        gestures=[[SimpleNamespace(category_name="None", score=0.9)]] * 2,
        handedness=[
            [SimpleNamespace(category_name="Left", score=0.99)],
            [SimpleNamespace(category_name="Right", score=0.99)],
        ],
    )
    tracker.landmarker = SimpleNamespace(recognize_for_video=lambda image, t: result)
    image = np.zeros((600, 800, 3), np.uint8)
    data, _ = tracker.process(image, 1)
    assert abs(data["position"]["x"] - 29.5) < 1e-5
    result.hand_landmarks = [hand(0.2)]
    result.handedness = [[SimpleNamespace(category_name="Left", score=0.99)]]
    data, _ = tracker.process(image, 2)
    assert data["position"] is None
    assert data["reason"] == "preferred_hand_not_found"
    result.hand_landmarks = [hand(0.5)]
    result.handedness = [[SimpleNamespace(category_name="Right", score=0.55)]]
    data, _ = tracker.process(image, 3)
    assert data["position"] is None
