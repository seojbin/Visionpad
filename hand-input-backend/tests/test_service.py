import time
from fastapi.testclient import TestClient

from hand_input.app import create_app
from hand_input.service import TrackingService
from hand_input.settings import Settings, load_settings


def test_server_and_websocket_do_not_start_camera():
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/health").json()["ok"]
        assert client.get("/").status_code == 200
        assert client.get("/preview.jpg").status_code == 204
        assert client.get("/tracking").json()["position"] is None
        assert (
            client.get("/protocol/schema").json()["properties"]["type"]["const"]
            == "tracking"
        )
        with client.websocket_connect("/ws/input") as socket:
            assert socket.receive_json()["camera"] == "not_started"
            socket.send_json({"type": "ping"})
            messages = [socket.receive_json(), socket.receive_json()]
            assert any(m["type"] == "pong" for m in messages)
        assert app.state.tracker.thread is None


def test_stale_data_and_recalibration_do_not_return_old_position():
    service = TrackingService(Settings())
    service.data.update(
        camera="running",
        tracking="valid",
        position={"x": 2, "y": 3},
        hand_detected=True,
    )
    service.updated_at = time.monotonic() - 2
    assert service.snapshot()["position"] is None
    service.updated_at = time.monotonic()
    service.recalibrate()
    assert service.snapshot()["position"] is None
    service.stop()
    assert service.snapshot()["camera"] == "stopped"


def test_config_model_path_is_relative_to_config(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[tracking]\nmodel_path="models/test.task"', encoding="utf-8")
    assert load_settings(path).tracking.model_path == str(
        tmp_path / "models" / "test.task"
    )


def test_zoom_crops_inside_the_frame_and_requests_recalibration():
    import cv2
    import numpy as np

    service = TrackingService(Settings())
    assert service.set_zoom(2, 0.9, 0.1) == {
        "zoom": 2,
        "center_x": 0.75,
        "center_y": 0.25,
    }
    assert service.reset_event.is_set()
    frame = np.zeros((40, 80, 3), np.uint8)
    frame[:20, 40:] = 255  # top-right quarter
    zoomed = service._apply_zoom(cv2, frame)
    assert zoomed.shape == frame.shape and zoomed.min() == 255
