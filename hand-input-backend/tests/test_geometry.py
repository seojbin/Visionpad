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
    m = mapper()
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
