from types import SimpleNamespace
import cv2
import numpy as np

from hand_input.geometry import PadMapper
from hand_input.settings import Settings
from hand_input.hand_select import HandSelector
from hand_input.vision import VisionTracker
from test_geometry import markers, lock


def make_tracker(settings=None):
    settings = settings or Settings()
    settings.calibration.stable_frames = 1
    tracker = VisionTracker.__new__(VisionTracker)
    tracker.settings = settings
    tracker.mapper = PadMapper(settings.calibration, settings.pad)
    lock(tracker.mapper, markers())
    tracker.detector = SimpleNamespace(detectMarkers=lambda frame: ([], None, []))
    tracker.last_timestamp = -1
    tracker.selector = HandSelector(settings.tracking)
    tracker.held = None
    return tracker


def hand(x, y=0.5):
    points = [SimpleNamespace(x=0, y=0, z=0) for _ in range(21)]
    points[8] = SimpleNamespace(x=x, y=y, z=0)
    return points


def detect(*hands):
    """hands: (x, y, label, score) per detected hand."""
    return SimpleNamespace(
        hand_landmarks=[hand(x, y) for x, y, _, _ in hands],
        gestures=[[SimpleNamespace(category_name="None", score=0.9)]] * len(hands),
        handedness=[
            [SimpleNamespace(category_name=l, score=s)] for _, _, l, s in hands
        ],
    )


IMAGE = np.zeros((600, 800, 3), np.uint8)
# Pad region in camera pixels: x 100..700, y 100..500 (800 x 600 frame).


def run(tracker, result, t):
    tracker.landmarker = SimpleNamespace(recognize_for_video=lambda image, ts: result)
    return tracker.process(IMAGE, t)[0]


def test_right_index_only_and_hand_loss():
    settings = Settings()
    settings.tracking.hold_ms = 0
    tracker = make_tracker(settings)

    result = SimpleNamespace(
        hand_landmarks=[hand(0.2), hand(0.5)],
        gestures=[[SimpleNamespace(category_name="None", score=0.9)]] * 2,
        handedness=[
            [SimpleNamespace(category_name="Left", score=0.99)],
            [SimpleNamespace(category_name="Right", score=0.99)],
        ],
    )
    tracker.landmarker = SimpleNamespace(recognize_for_video=lambda image, t: result)
    image = IMAGE
    data, _ = tracker.process(image, 1)
    assert abs(data["position"]["x"] - 29.5) < 1e-5
    result.hand_landmarks = [hand(0.2)]
    result.handedness = [[SimpleNamespace(category_name="Left", score=0.99)]]
    tracker.selector.reset()
    data, _ = tracker.process(image, 2)
    assert data["position"] is None
    assert data["reason"] == "preferred_hand_not_found"
    result.hand_landmarks = [hand(0.5)]
    result.handedness = [[SimpleNamespace(category_name="Right", score=0.55)]]
    tracker.selector.reset()
    data, _ = tracker.process(image, 3)
    assert data["position"] is None


def test_left_hand_toggle():
    tracker = make_tracker()
    both = detect((0.25, 0.5, "Left", 0.99), (0.75, 0.5, "Right", 0.99))
    data = run(tracker, both, 1)
    assert data["tracked_hand"] == "right"
    assert data["camera_position"]["x"] == 600
    tracker.settings.tracking.preferred_hand = "left"
    data = run(tracker, both, 2)
    assert data["tracked_hand"] == "left"
    assert data["camera_position"]["x"] == 200
    assert [h["selected"] for h in data["detected_hands"]] == [True, False]


def test_two_same_hands_pick_the_one_nearest_the_pad():
    tracker = make_tracker()
    # One right hand far off the pad, one on it: no longer "ambiguous_hands".
    data = run(
        tracker, detect((0.05, 0.05, "Right", 0.99), (0.5, 0.5, "Right", 0.95)), 1
    )
    assert data["tracking"] == "valid"
    assert data["camera_position"] == {"x": 400, "y": 300}
    # Both off the pad: the one just outside wins and is pinned to the edge.
    tracker.selector.reset()
    tracker.held = None
    data = run(
        tracker, detect((0.01, 0.5, "Right", 0.99), (0.9, 0.5, "Right", 0.99)), 2
    )
    assert data["camera_position"]["x"] == 720
    assert data["position"]["x"] == 59


def test_edge_margin_keeps_tracking_just_outside():
    tracker = make_tracker()
    # 30 px left of the pad = 5% of its 600 px width: pinned to column 0.
    data = run(tracker, detect((70 / 800, 0.5, "Right", 0.99)), 1)
    assert data["tracking"] == "valid"
    assert data["position"]["x"] == 0
    assert data["reason"] is None
    # Far outside the margin: lost once the hold expires.
    tracker.held = None
    data = run(tracker, detect((0.01, 0.01, "Right", 0.99)), 2)
    assert data["tracking"] == "lost"
    assert data["reason"] == "outside_pad"


def test_short_dropout_holds_the_last_position():
    tracker = make_tracker()
    data = run(tracker, detect((0.5, 0.5, "Right", 0.99)), 1000)
    held = data["position"]
    data = run(tracker, detect(), 1200)
    assert data["tracking"] == "valid"
    assert data["hand_detected"] is True
    assert data["position"] == held
    assert data["reason"] == "holding_last_position"
    data = run(tracker, detect(), 1400)
    assert data["tracking"] == "lost"
    assert data["hand_detected"] is False


def test_label_flicker_keeps_following_the_same_hand():
    tracker = make_tracker()
    run(tracker, detect((0.5, 0.5, "Right", 0.99)), 1)
    # The same fingertip is briefly labelled Left (or with a low score).
    data = run(tracker, detect((0.51, 0.5, "Left", 0.8)), 2)
    assert data["tracking"] == "valid"
    assert data["reason"] is None
    data = run(tracker, detect((0.52, 0.5, "Right", 0.4)), 3)
    assert data["tracking"] == "valid"


def test_toggle_drops_the_held_track():
    tracker = make_tracker()
    run(tracker, detect((0.5, 0.5, "Right", 0.99)), 1)
    tracker.settings.tracking.preferred_hand = "left"
    data = run(tracker, detect((0.5, 0.5, "Right", 0.99)), 2)
    assert data["tracking"] == "lost"
    assert data["reason"] == "preferred_hand_not_found"


def test_tracked_hand_api():
    from fastapi.testclient import TestClient
    from hand_input.app import create_app

    app = create_app()
    with TestClient(app) as client:
        assert client.get("/tracking").json()["tracked_hand"] == "right"
        reply = client.post("/tracking/hand", json={"hand": "left"}).json()
        assert reply["tracked_hand"] == "left"
        assert app.state.settings.tracking.preferred_hand == "left"
        assert client.get("/tracking").json()["tracked_hand"] == "left"
        assert client.post("/tracking/hand", json={"hand": "both"}).status_code == 422
