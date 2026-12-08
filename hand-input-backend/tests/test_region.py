import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from hand_input.app import create_app
from hand_input.geometry import PadMapper
from hand_input.service import TrackingService
from hand_input.settings import Settings, load_settings
from test_geometry import markers, lock


def prepared_service(tmp_path):
    settings = Settings()
    settings.calibration.stable_frames = 1
    settings.calibration.profile_path = str(tmp_path / "calibration.local.json")
    mapper = PadMapper(settings.calibration, settings.pad)
    lock(mapper, markers())
    service = TrackingService(settings)
    service.data.update(
        camera="running", calibrated=True, calibration_version=mapper.version
    )
    service.updated_at = time.monotonic()
    service.matrix = mapper.matrix.copy()
    service.frame_size = (800, 600)
    service.jpeg = cv2.imencode(".jpg", np.zeros((600, 800, 3), np.uint8))[1].tobytes()
    return service, mapper


def test_save_actual_array_with_skew_and_exclude_enclosure(tmp_path):
    service, mapper = prepared_service(tmp_path)
    image_points = [[160, 150], [640, 160], [630, 450], [150, 440]]
    capture = service.capture_calibration()
    assert capture["width"] == 800
    assert service.save_region(capture["token"], image_points)["saved"]
    for point, expected in zip(image_points, [(0, 0), (59, 0), (59, 39), (0, 39)]):
        result = mapper.map_point(point)
        assert (result["x"], result["y"]) == pytest.approx(expected, abs=1e-4)
    assert mapper.map_point((110, 300)) is None
    assert service.snapshot()["position"] is None
    # The saved shape is marker-relative, so re-registering a shifted camera view works.
    mapper.reset()
    lock(mapper, {i: p + [10, 20] for i, p in markers().items()})
    assert mapper.map_point((170, 170))["x"] == pytest.approx(0, abs=1e-4)
    config = tmp_path / "config.toml"
    config.write_text("", encoding="utf-8")
    loaded = load_settings(config)
    assert loaded.calibration.active_quad == service.settings.calibration.active_quad


def test_moved_or_restarted_capture_rejected(tmp_path):
    service, _ = prepared_service(tmp_path)
    capture = service.capture_calibration()
    service.data["calibration_version"] += 1
    with pytest.raises(ValueError, match="만료"):
        service.save_region(
            capture["token"], [[160, 150], [640, 150], [640, 450], [160, 450]]
        )
    assert not (tmp_path / "calibration.local.json").exists()


@pytest.mark.parametrize(
    "points",
    [
        [[160, 150], [160, 450], [640, 450], [640, 150]],  # reversed winding
        [[160, 150], [640, 450], [640, 150], [160, 450]],  # crossing
        [[10, 10], [640, 150], [640, 450], [160, 450]],  # outside marker plane
        [[-1, 150], [640, 150], [640, 450], [160, 450]],  # outside frame
    ],
)
def test_invalid_region_does_not_write_profile(tmp_path, points):
    service, _ = prepared_service(tmp_path)
    capture = service.capture_calibration()
    with pytest.raises(ValueError):
        service.save_region(capture["token"], points)
    assert not (tmp_path / "calibration.local.json").exists()


def test_capture_requires_fresh_calibrated_frame(tmp_path):
    service, _ = prepared_service(tmp_path)
    service.updated_at -= 2
    with pytest.raises(ValueError):
        service.capture_calibration()


def test_capture_api_returns_error_without_running_camera():
    with TestClient(create_app()) as client:
        assert client.post("/calibration/capture").status_code == 409
        assert (
            client.post(
                "/calibration/region",
                json={"token": "old", "points": [[0, 0], [1, 0], [1, 1], [0, 1]]},
            ).status_code
            == 400
        )
