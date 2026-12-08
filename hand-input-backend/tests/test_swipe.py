import pytest
from fastapi.testclient import TestClient

from hand_input.app import create_app
from hand_input.service import TrackingService
from hand_input.settings import Settings, SwipeSettings
from hand_input.swipe import SwipeDetector


def feed(detector, points):
    return [
        event
        for t, x, y in points
        if (event := detector.update({"x": x, "y": y}, t)) is not None
    ]


@pytest.mark.parametrize(
    "dx,dy,direction", [(1, 0, "right"), (-1, 0, "left"), (0, 1, "down"), (0, -1, "up")]
)
def test_four_directions_once(dx, dy, direction):
    detector = SwipeDetector(SwipeSettings())
    events = feed(
        detector, [(40 * i, 25 + dx * 3 * i, 20 + dy * 3 * i) for i in range(6)]
    )
    assert len(events) == 1
    assert events[0]["direction"] == direction


def test_diagonal_and_slow_exploration_and_jitter_do_not_trigger():
    for points in [
        [(40 * i, 10 + 2 * i, 10 + 2 * i) for i in range(15)],
        [(100 * i, 10 + 0.5 * i, 15) for i in range(30)],
        [(40 * i, 20 + (i % 2) * 0.5, 20) for i in range(30)],
    ]:
        assert not feed(SwipeDetector(SwipeSettings()), points)


def test_loss_and_long_frame_gap_break_path():
    detector = SwipeDetector(SwipeSettings())
    assert not feed(detector, [(0, 10, 20), (40, 13, 20), (80, 16, 20)])
    detector.update(None, 100)
    assert not feed(
        detector, [(120, 25, 20), (160, 25, 20), (200, 25, 20), (240, 25, 20)]
    )
    detector.reset()
    assert not feed(
        detector,
        [
            (0, 10, 20),
            (40, 13, 20),
            (80, 16, 20),
            (600, 25, 20),
            (640, 25, 20),
            (680, 25, 20),
        ],
    )


def test_single_frame_spike_does_not_trigger():
    detector = SwipeDetector(SwipeSettings())
    assert not feed(
        detector,
        [
            (0, 10, 20),
            (33, 10, 20),
            (66, 55, 20),
            (99, 10, 20),
            (132, 10, 20),
            (165, 10, 20),
        ],
    )


def test_continuation_and_return_do_not_repeat_until_still():
    detector = SwipeDetector(SwipeSettings())
    events = feed(detector, [(40 * i, 10 + 3 * i, 20) for i in range(10)])
    events += feed(detector, [(400 + 40 * i, 37 - 3 * i, 20) for i in range(10)])
    assert len(events) == 1
    feed(detector, [(800 + 40 * i, 10, 20) for i in range(8)])
    events = feed(detector, [(1120 + 40 * i, 10 + 3 * i, 20) for i in range(6)])
    assert len(events) == 1


def test_resting_before_swipe_does_not_delay_detection():
    detector = SwipeDetector(SwipeSettings())
    assert not feed(detector, [(40 * i, 10, 20) for i in range(30)])
    assert len(feed(detector, [(1200 + 40 * i, 10 + 3 * i, 20) for i in range(5)])) == 1


def test_disabling_and_calibration_change_clear_motion():
    service = TrackingService(Settings())
    frame = {
        "calibrated": True,
        "tracking": "valid",
        "calibration_version": 1,
        "position": None,
    }
    for i in range(3):
        frame["position"] = {"x": 10 + 3 * i, "y": 20}
        service._update_swipe(frame, 40 * i)
    frame.update(calibration_version=2, position={"x": 25, "y": 20})
    service._update_swipe(frame, 120)
    assert service.data["last_gesture"] is None
    service.set_swipe_enabled(False)
    for i in range(8):
        frame["position"] = {"x": 10 + 3 * i, "y": 20}
        service._update_swipe(frame, 200 + 40 * i)
    assert service.data["last_gesture"] is None


def test_history_and_toggle_api():
    app = create_app()
    service = app.state.tracker
    frame = {
        "calibrated": True,
        "tracking": "valid",
        "calibration_version": 1,
        "position": None,
    }
    for i in range(6):
        frame["position"] = {"x": 10 + 3 * i, "y": 20}
        service._update_swipe(frame, 40 * i)
    assert service.data["last_gesture"]["id"] == 1
    assert len(service.data["gesture_history"]) == 1
    with TestClient(app) as client:
        assert client.get("/tracking").json()["last_gesture"]["direction"] == "right"
        assert (
            client.post("/gestures/swipe", json={"enabled": False}).json()[
                "swipe_enabled"
            ]
            is False
        )
        assert client.get("/status").json()["capabilities"]["swipe"] is True
