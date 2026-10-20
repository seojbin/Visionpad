import math
import pytest
from fastapi.testclient import TestClient

from hand_input.app import create_app
from hand_input.fist import classify_hand, FistOpenDetector
from hand_input.settings import FistSettings


def hand(pose):
    points = [(0.0, 0.0, 0.0) for _ in range(21)]
    for x, (mcp, pip, dip, tip) in zip(
        [-0.03, -0.01, 0.01, 0.03],
        [(5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)],
    ):
        points[mcp], points[pip] = (x, -0.04, 0), (x, -0.08, 0)
        if pose == "open":
            points[dip], points[tip] = (x, -0.105, 0), (x, -0.13, 0)
        else:
            points[dip], points[tip] = (x, -0.065, -0.02), (x, -0.035, -0.025)
    return points


@pytest.mark.parametrize("pose", ["open", "fist"])
def test_pose_geometry_rotation_and_scale(pose):
    c = FistSettings()
    points = hand(pose)
    assert classify_hand(points, c) == pose
    transformed = [(3 * z + 1, 3 * y - 2, -3 * x + 0.5) for x, y, z in points]
    assert classify_hand(transformed, c) == pose


def test_pointing_degenerate_and_nonfinite_are_not_fist_or_open():
    points = hand("fist")
    points[5:9] = hand("open")[5:9]
    assert classify_hand(points, FistSettings()) == "pointing"
    assert classify_hand([(0, 0, 0)] * 21, FistSettings()) == "unknown"
    points[8] = (math.nan, 0, 0)
    assert classify_hand(points, FistSettings()) == "unknown"


@pytest.mark.parametrize("uncertain_fingers", [1, 4])
def test_dorsal_fist_with_uncertain_pip_angles(uncertain_fingers):
    points = hand("fist")
    for m, p, d, t in [
        (5, 6, 7, 8),
        (9, 10, 11, 12),
        (13, 14, 15, 16),
        (17, 18, 19, 20),
    ][:uncertain_fingers]:
        x = points[m][0]
        points[p], points[d], points[t] = (x, -0.06, 0), (x, -0.07, 0), (x, -0.055, 0)
    for transformed in [points, [(2 * z + 1, -2 * y + 3, 2 * x) for x, y, z in points]]:
        assert classify_hand(transformed, FistSettings()) == "fist"
    points[5:9] = hand("open")[5:9]
    assert classify_hand(points, FistSettings()) == "pointing"


def test_dorsal_fallback_cycle_and_partial_hand_rejection():
    points = hand("fist")
    points[5:9] = hand("open")[5:9]
    points[9:13] = hand("open")[9:13]
    assert classify_hand(points, FistSettings()) == "unknown"
    d = FistOpenDetector(FistSettings())
    dorsal = hand("fist")
    x = dorsal[5][0]
    dorsal[6:9] = [(x, -0.06, 0), (x, -0.07, 0), (x, -0.055, 0)]
    poses = [
        (t, classify_hand(dorsal if p == "fist" else hand(p), FistSettings()))
        for t, p in cycle()
    ]
    assert len(feed(d, poses)) == 1


def feed(detector, poses):
    return [e for t, p in poses if (e := detector.update(p, {"x": 20, "y": 15}, t))]


def cycle(start=0):
    return [(start + t, "fist") for t in [0, 50, 100, 150]] + [
        (start + t, "open") for t in [200, 250, 300, 350]
    ]


def test_one_event_per_fist_open_cycle():
    d = FistOpenDetector(FistSettings())
    events = feed(d, cycle())
    assert len(events) == 1
    assert events[0]["type"] == "fist_open"
    assert not feed(d, [(400 + t, "open") for t in range(0, 500, 50)])
    assert len(feed(d, cycle(950))) == 1


def test_open_only_or_short_fist_does_not_trigger():
    d = FistOpenDetector(FistSettings())
    assert not feed(d, [(t, "open") for t in range(0, 400, 50)])
    assert not feed(
        d,
        [
            (400, "fist"),
            (450, "fist"),
            (500, "open"),
            (550, "open"),
            (600, "open"),
            (650, "open"),
        ],
    )


def test_loss_and_long_gap_discard_pending_fist():
    d = FistOpenDetector(FistSettings())
    feed(d, cycle()[:4])
    d.update(None, None, 180)
    assert not feed(d, cycle()[4:])
    feed(d, cycle(1000)[:4])
    assert not feed(d, [(1600 + t, "open") for t in [0, 50, 100, 150]])


def test_brief_transition_allowed_but_unknown_timeout_cancels():
    d = FistOpenDetector(FistSettings())
    assert len(feed(d, cycle()[:4] + [(180, "unknown")] + cycle()[4:])) == 1
    feed(d, cycle(1000)[:4])
    assert not feed(
        d,
        [(t, "unknown") for t in range(1200, 1750, 50)]
        + [(t, "open") for t in range(1800, 2000, 50)],
    )


def test_cycle_timeout_and_disabled():
    d = FistOpenDetector(FistSettings(max_cycle_ms=600))
    feed(d, [(t, "fist") for t in range(0, 1800, 50)])
    assert not feed(d, [(t, "open") for t in range(1800, 2000, 50)])
    d.config.enabled = False
    assert not feed(d, cycle(1200))


def test_service_schema_mixed_events_and_calibration_reset():
    app = create_app()
    s = app.state.tracker
    data = {
        "calibrated": True,
        "calibration_version": 1,
        "hand_detected": True,
        "hand_pose": "fist",
        "palm_position": {"x": 20, "y": 15},
    }
    for t, pose in cycle():
        data["hand_pose"] = pose
        s._update_fist(data, t)
    assert s.data["last_gesture"]["type"] == "fist_open"
    with TestClient(app) as client:
        assert client.get("/tracking").json()["last_gesture"]["type"] == "fist_open"
        assert (
            client.post("/gestures/fist", json={"enabled": False}).json()[
                "fist_enabled"
            ]
            is False
        )
        assert client.get("/status").json()["capabilities"]["fist_open"]
    s.settings.fist.enabled = True
    for t, pose in cycle(1000)[:4]:
        data["hand_pose"] = pose
        s._update_fist(data, t)
    s.recalibrate()
    assert s.fist.phase == "waiting_fist"
    data["calibration_version"] = 2
    for t, pose in cycle(1000)[4:]:
        data["hand_pose"] = pose
        s._update_fist(data, t)
    assert len(s.data["gesture_history"]) == 1


def test_fist_motion_cannot_generate_swipe():
    s = create_app().state.tracker
    data = {
        "calibrated": True,
        "tracking": "valid",
        "calibration_version": 1,
        "hand_pose": "fist",
        "position": None,
    }
    for i in range(8):
        data["position"] = {"x": 10 + 3 * i, "y": 20}
        s._update_swipe(data, 40 * i)
    assert s.data["last_gesture"] is None


@pytest.mark.parametrize("finger", [5, 9, 13, 17])
def test_only_index_extension_is_pointing(finger):
    points = hand("fist")
    points[finger : finger + 4] = hand("open")[finger : finger + 4]
    expected = "pointing" if finger == 5 else "unknown"
    for transformed in [
        points,
        [(3 * z + 1, 3 * y - 2, -3 * x + 0.5) for x, y, z in points],
    ]:
        assert classify_hand(transformed, FistSettings()) == expected


def test_pointing_is_reported_by_api_without_completing_fist():
    app = create_app()
    s = app.state.tracker
    s.data["hand_pose"] = "pointing"
    with TestClient(app) as client:
        assert client.get("/tracking").json()["hand_pose"] == "pointing"
    d = FistOpenDetector(FistSettings())
    feed(d, cycle()[:4])
    assert not feed(d, [(t, "pointing") for t in range(200, 800, 50)])
    assert d.phase == "waiting_fist"
