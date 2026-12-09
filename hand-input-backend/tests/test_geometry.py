import cv2
import numpy as np
import pytest

from hand_input.geometry import PadMapper
from hand_input.settings import CalibrationSettings, PadSettings


def markers():
    # Four upright markers surrounding an active 600 x 400 camera-plane rectangle.
    return {
        0: np.float32([[60, 60], [100, 60], [100, 100], [60, 100]]),
        1: np.float32([[700, 60], [740, 60], [740, 100], [700, 100]]),
        2: np.float32([[60, 500], [100, 500], [100, 540], [60, 540]]),
        3: np.float32([[700, 500], [740, 500], [740, 540], [700, 540]]),
    }


def mapper(**kwargs):
    return PadMapper(CalibrationSettings(stable_frames=2, **kwargs), PadSettings())


def lock(m, found):
    m.update(found)
    m.update(found)


def test_ids_corners_center_and_outside():
    m = mapper()
    m.update(markers())
    assert m.map_point((400, 300)) is None
    m.update(markers())
    for p, expected in [
        ((100, 100), (0, 0)),
        ((700, 100), (59, 0)),
        ((100, 500), (0, 39)),
        ((700, 500), (59, 39)),
        ((400, 300), (29.5, 19.5)),
    ]:
        result = m.map_point(p)
        assert result is not None
        assert (result["x"], result["y"]) == pytest.approx(expected)
    assert m.map_point((90, 300)) is None


def test_perspective_mapping():
    transform = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [800, 0], [800, 600], [0, 600]]),
        np.float32([[100, 20], [720, 80], [790, 550], [50, 500]]),
    )
    found = {
        i: cv2.perspectiveTransform(p[None], transform)[0] for i, p in markers().items()
    }
    m = mapper()
    lock(m, found)
    point = cv2.perspectiveTransform(np.float32([[[400, 300]]]), transform)[0, 0]
    result = m.map_point(point)
    assert (result["x"], result["y"]) == pytest.approx((29.5, 19.5), abs=1e-4)


def test_occlusion_keeps_calibration_movement_requires_explicit_reset():
    m = mapper(movement_frames=1, auto_relock=False)
    lock(m, markers())
    m.update({})
    assert m.reason == "locked_markers_occluded"
    assert m.map_point((400, 300)) is not None
    moved = {0: markers()[0] + [20, 0]}
    m.update(moved)
    assert m.map_point((400, 300)) is None
    lock(m, markers())
    assert m.matrix is None
    m.reset()
    lock(m, markers())
    assert m.version == 2


def test_brief_marker_jitter_keeps_calibration():
    # A hand partly covering a marker can shift its corners for a few frames.
    m = mapper(movement_frames=5)
    lock(m, markers())
    glitch = {**markers(), 0: markers()[0] + [30, 0]}
    for _ in range(4):
        m.update(glitch)
        assert m.map_point((400, 300)) is not None
    assert m.reason == "locked_marker_jitter"
    m.update({1: markers()[1]})
    assert m.reason == "locked_markers_occluded"
    for _ in range(4):
        m.update(glitch)
    assert m.map_point((400, 300)) is not None


def test_confirmed_move_relocks_automatically():
    m = mapper(movement_frames=3)
    lock(m, markers())
    moved = {i: c + [25, 0] for i, c in markers().items()}
    for _ in range(3):
        m.update(moved)
    assert m.matrix is None and m.reason == "markers_moved_recalibrate"
    lock(m, moved)
    assert m.reason == "locked" and m.version == 2
    assert m.map_point((425, 300))["x"] == pytest.approx(29.5)


def test_lock_survives_camera_restart_while_markers_hidden():
    m = mapper()
    lock(m, markers())
    saved = m.export_lock()
    restarted = mapper()
    restarted.restore_lock(saved)
    restarted.update({})
    assert restarted.map_point((400, 300))["x"] == pytest.approx(29.5)
    assert mapper().export_lock() is None


def test_active_bounds_exclude_marker_frame_margins():
    m = mapper(active_bounds=(0.1, 0.1, 0.9, 0.9))
    lock(m, markers())
    assert m.map_point((110, 110)) is None
    assert m.map_point((400, 300))["x"] == pytest.approx(29.5)


def test_invalid_quad_cannot_calibrate():
    found = markers()
    found[1], found[2] = found[2], found[1]
    m = mapper()
    lock(m, found)
    assert m.matrix is None


def test_generated_marker_images_are_detectable():
    from hand_input.vision import VisionTracker

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    image = np.full((800, 1000), 255, np.uint8)
    for i, (x, y) in enumerate([(100, 100), (700, 100), (100, 500), (700, 500)]):
        image[y : y + 120, x : x + 120] = cv2.aruco.generateImageMarker(
            dictionary, i, 120
        )
    detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())
    _, ids, _ = detector.detectMarkers(image)
    assert set(ids.flatten()) == {0, 1, 2, 3}
