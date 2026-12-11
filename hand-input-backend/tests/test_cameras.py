import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from hand_input import app as app_module
from hand_input import cameras
from hand_input.service import TrackingService
from hand_input.settings import CameraSettings, Settings

spec = importlib.util.spec_from_file_location(
    "bridge", Path(__file__).parents[1] / "visionpad_bridge.py"
)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

LISTED = [
    {"id": "dshow:0", "name": "Webcam", "device_name": "Webcam", "index": 0, "backend": "dshow", "device": ""},
    {
        "id": "dshow:1",
        "name": "OBS Virtual Camera",
        "device_name": "OBS Virtual Camera",
        "index": 1,
        "backend": "dshow",
        "device": "",
    },
]


def test_v4l2_lists_capture_nodes_in_order_and_skips_metadata(tmp_path):
    for number, index, name in [(10, "0", "Loopback"), (1, "1", "Webcam"), (0, "0", "Webcam")]:
        node = tmp_path / f"video{number}"
        node.mkdir()
        (node / "index").write_text(index + "\n")
        (node / "name").write_text(name + "\n")
    assert cameras.v4l2_devices(tmp_path) == [
        ("/dev/video0", "Webcam"),
        ("/dev/video10", "Loopback"),
    ]


def test_other_platforms_offer_numbered_cameras():
    listed = cameras.list_cameras("darwin")
    assert [c["id"] for c in listed] == ["auto:0", "auto:1", "auto:2", "auto:3"]
    assert listed[2]["index"] == 2 and listed[2]["backend"] == "auto"


def test_selected_id_follows_the_settings():
    assert cameras.selected_id(CameraSettings(backend="v4l2", device="/dev/video10")) == "/dev/video10"
    assert cameras.selected_id(CameraSettings(backend="v4l2")) is None


def test_select_while_stopped_changes_settings_without_starting():
    service = TrackingService(Settings())
    service.marker_lock = {"old": True}
    service.select_camera(1, "dshow", "")
    assert (service.settings.camera.index, service.settings.camera.backend) == (1, "dshow")
    assert service.marker_lock is None
    assert service.thread is None


def test_select_while_running_restarts_on_the_new_camera():
    service = TrackingService(Settings())
    calls = []

    class Alive:
        def is_alive(self):
            return True

    service.thread = Alive()
    service.stop = lambda: calls.append(("stop", service.settings.camera.index))
    service.start = lambda: calls.append(("start", service.settings.camera.index))
    service.select_camera(1, "dshow", "")
    assert calls == [("stop", 0), ("start", 1)]


def test_api_lists_and_selects_listed_cameras_only(monkeypatch, tmp_path):
    monkeypatch.setattr(app_module, "list_cameras", lambda: LISTED)
    monkeypatch.setattr(app_module, "selected_id", lambda c: f"dshow:{c.index}")
    app = app_module.create_app(Settings(), choice_file=tmp_path / "camera_choice.json")
    with TestClient(app) as client:
        listed = client.get("/camera/devices").json()
        assert listed["devices"] == LISTED
        assert listed["selected"] == "dshow:0"
        assert listed["camera"] == "not_started"
        chosen = client.post("/camera/select", json={"id": "dshow:1"}).json()
        assert chosen["selected"] == "dshow:1"
        assert app.state.settings.camera.backend == "dshow"
        assert app.state.tracker.thread is None
        missing = client.post("/camera/select", json={"id": "/dev/sda"})
        assert missing.status_code == 404
        assert "Refresh" in missing.json()["detail"]
        assert app.state.settings.camera.index == 1


def test_bridge_derives_the_camera_server_address():
    assert bridge.http_base("ws://127.0.0.1:8766/ws/input") == "http://127.0.0.1:8766"
    assert bridge.http_base("wss://pad.local:9000/ws/input") == "https://pad.local:9000"


def test_bridge_camera_commands_report_list_and_state(monkeypatch):
    calls = []
    listing = {"devices": LISTED, "selected": "dshow:1", "camera": "running", "error": None}

    def fake(base, method, path, body=None, timeout=10):
        calls.append((method, path, body))
        return True, listing if path == "/camera/devices" else {}

    monkeypatch.setattr(bridge, "backend_call", fake)
    reply = bridge.camera_command("http://x", {"type": "camera", "action": "select", "id": "dshow:1"})
    assert calls == [("POST", "/camera/select", {"id": "dshow:1"}), ("GET", "/camera/devices", None)]
    assert reply["ok"] and reply["selected"] == "dshow:1" and reply["camera"] == "running"
    calls.clear()
    assert bridge.camera_command("http://x", {"action": "start"})["ok"]
    assert calls[0] == ("POST", "/camera/start", None)
    assert bridge.camera_command("http://x", {"action": "format"})["error"] == "unsupported_camera_action"


def test_bridge_reports_the_command_error_before_the_camera_error(monkeypatch):
    listing = {"devices": [], "selected": None, "camera": "error", "error": "Cannot open camera 0"}

    def fake(base, method, path, body=None, timeout=10):
        if path == "/camera/devices":
            return True, listing
        return False, "That camera is no longer connected. Refresh the list."

    monkeypatch.setattr(bridge, "backend_call", fake)
    reply = bridge.camera_command("http://x", {"action": "select", "id": "dshow:5"})
    assert not reply["ok"]
    assert reply["error"].startswith("That camera")
    assert reply["camera"] == "error"


def test_bridge_passes_camera_error_to_visionpad():
    message = bridge.convert({"camera": "error", "error": "Cannot open camera 1", "tracking": "lost"})
    assert message["camera"] == "error"
    assert message["camera_error"] == "Cannot open camera 1"
