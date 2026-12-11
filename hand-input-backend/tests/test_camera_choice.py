"""The web page's camera choice: saved by name, used by launcher/start.py, reset to automatic."""

import importlib.util
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

from hand_input import app as app_module
from hand_input import cameras
from hand_input.settings import Settings

LAUNCHER = Path(__file__).resolve().parents[2] / "launcher"


def camera(index, name, backend="dshow", device=""):
    return {
        "id": device or f"dshow:{index}",
        "name": name,
        "device_name": name,
        "index": index,
        "backend": backend,
        "device": device,
    }


WEBCAM, OBS = camera(0, "USB2.0 FHD UVC WebCam"), camera(1, "OBS Virtual Camera")


@pytest.fixture
def start(monkeypatch):
    """launcher/start.py on Windows, with the camera list replaced by the test's."""
    monkeypatch.syspath_prepend(str(LAUNCHER))
    spec = importlib.util.spec_from_file_location("launcher_start", LAUNCHER / "start.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "WINDOWS", True)
    connected = []
    monkeypatch.setattr(module.dshow_cameras, "list_cameras", lambda: list(connected))
    monkeypatch.setattr(module.dshow_cameras, "video_devices", lambda: [c["name"] for c in connected])
    module.connected = connected
    yield module
    sys.modules.pop("dshow_cameras", None)


def test_choice_is_saved_by_name_and_backend_not_index(tmp_path):
    path = tmp_path / "camera_choice.json"
    assert cameras.save_choice(OBS, path) == {"name": "OBS Virtual Camera", "backend": "dshow"}
    assert json.loads(path.read_text(encoding="utf-8")) == {"name": "OBS Virtual Camera", "backend": "dshow"}
    # Plugged in differently: the same camera now has another index.
    moved = [camera(0, "OBS Virtual Camera"), camera(1, "USB2.0 FHD UVC WebCam")]
    assert cameras.find_choice(moved, cameras.load_choice(path))["index"] == 0


def test_cameras_without_a_name_or_a_stable_backend_are_not_saved(tmp_path):
    path = tmp_path / "camera_choice.json"
    assert cameras.save_choice(camera(2, ""), path) is None
    assert cameras.save_choice(cameras.list_cameras("darwin")[0], path) is None
    assert not path.exists()


@pytest.mark.parametrize("text", ["", "not json", "[]", '{"name": "", "backend": "dshow"}', '{"name": "x", "backend": "msmf"}'])
def test_a_broken_choice_file_counts_as_nothing_saved(tmp_path, text):
    path = tmp_path / "camera_choice.json"
    path.write_text(text, encoding="utf-8")
    assert cameras.load_choice(path) is None


def test_start_uses_the_saved_camera_when_it_is_connected(start, tmp_path, capsys):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(OBS, path)
    start.connected += [camera(0, "OBS Virtual Camera"), camera(1, "USB2.0 FHD UVC WebCam")]
    # The source alone would pick the webcam; the saved camera wins, at its current index.
    assert start.camera_arguments("webcam", path) == ["--camera-index", 0, "--camera-backend", "dshow"]
    assert "uses the saved camera: OBS Virtual Camera" in capsys.readouterr().out


def test_start_opens_a_saved_v4l2_camera_by_its_node(start, tmp_path):
    path = tmp_path / "camera_choice.json"
    saved = camera(0, "Webcam", "v4l2", "/dev/video2")
    cameras.save_choice(saved, path)
    start.connected.append(saved)
    assert start.camera_arguments("webcam", path) == [
        "--camera-backend", "v4l2", "--camera-device", "/dev/video2",
    ]


def test_start_falls_back_to_the_automatic_pick_when_the_saved_camera_is_missing(start, tmp_path, capsys):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(camera(3, "Logitech C920"), path)
    start.connected += [OBS, WEBCAM]
    assert start.camera_arguments("webcam", path) == ["--camera-index", 1, "--camera-backend", "dshow"]
    out = capsys.readouterr().out
    assert 'Saved camera "Logitech C920" (dshow) is not connected: choosing automatically.' in out
    assert "Hand tracking uses camera 1: USB2.0 FHD UVC WebCam" in out
    # The choice stays saved for when the camera is plugged in again.
    assert cameras.load_choice(path) == {"name": "Logitech C920", "backend": "dshow"}


def test_start_picks_automatically_without_a_saved_camera(start, tmp_path, capsys):
    start.connected += [OBS, WEBCAM]
    assert start.camera_arguments("webcam", tmp_path / "none.json") == ["--camera-index", 1, "--camera-backend", "dshow"]
    assert "saved camera" not in capsys.readouterr().out.lower()


def test_api_saves_the_chosen_camera_and_reset_returns_to_automatic(monkeypatch, tmp_path, start):
    path = tmp_path / "camera_choice.json"
    monkeypatch.setattr(app_module, "list_cameras", lambda: [WEBCAM, OBS])
    app = app_module.create_app(Settings(), choice_file=path)
    with TestClient(app) as client:
        assert client.get("/camera/devices").json()["saved"] is None
        chosen = client.post("/camera/select", json={"id": "dshow:1"}).json()
        assert chosen["saved"] == {"name": "OBS Virtual Camera", "backend": "dshow"}
        assert cameras.load_choice(path) == chosen["saved"]
        reset = client.post("/camera/reset").json()
        assert reset["saved"] is None and not path.exists()
        # The camera in use stays until the next start.
        assert app.state.settings.camera.index == 1
        assert client.post("/camera/reset").status_code == 200  # nothing saved: still fine
    # After the reset the launcher picks the camera from the source again.
    start.connected += [WEBCAM, OBS]
    assert start.camera_arguments("webcam", path) == ["--camera-index", 0, "--camera-backend", "dshow"]


def test_bridge_forwards_reset(monkeypatch):
    spec = importlib.util.spec_from_file_location("bridge", Path(__file__).parents[1] / "visionpad_bridge.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    calls = []

    def fake(base, method, path, body=None, timeout=10):
        calls.append((method, path))
        return True, {"devices": [], "selected": None, "saved": None, "camera": "running", "error": None}

    monkeypatch.setattr(bridge, "backend_call", fake)
    reply = bridge.camera_command("http://x", {"action": "reset"})
    assert reply["ok"] and reply["saved"] is None
    assert calls == [("POST", "/camera/reset"), ("GET", "/camera/devices")]


@pytest.mark.parametrize("source, phone", [("android", OBS), ("iphone", camera(1, "e2eSoft iVCam"))])
def test_a_connected_phone_wins_over_a_saved_camera_that_is_not_the_phone(start, tmp_path, capsys, source, phone):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(WEBCAM, path)
    start.connected += [WEBCAM, phone]
    assert start.camera_arguments(source, path) == ["--camera-index", phone["index"], "--camera-backend", "dshow"]
    out = capsys.readouterr().out
    assert 'Phone connected: ignoring saved camera "USB2.0 FHD UVC WebCam".' in out
    assert f"Hand tracking uses camera {phone['index']}: {phone['name']}" in out
    # Ignored for this start only: the choice stays for starts without the phone.
    assert cameras.load_choice(path)["name"] == "USB2.0 FHD UVC WebCam"


def test_a_saved_camera_that_is_the_phone_is_still_used(start, tmp_path, capsys):
    path = tmp_path / "camera_choice.json"
    second_obs = camera(1, "OBS Virtual Camera")
    cameras.save_choice(second_obs, path)
    start.connected += [WEBCAM, second_obs]
    assert start.camera_arguments("android", path) == ["--camera-index", 1, "--camera-backend", "dshow"]
    out = capsys.readouterr().out
    assert "uses the saved camera: OBS Virtual Camera" in out and "ignoring" not in out


def test_android_on_linux_keeps_a_saved_loopback_node(start, tmp_path, monkeypatch):
    path = tmp_path / "camera_choice.json"
    loopback = camera(0, "Dummy video device", "v4l2", start.phone_usb.V4L2_DEVICE)
    cameras.save_choice(loopback, path)
    start.connected.append(loopback)
    monkeypatch.setattr(start, "WINDOWS", False)
    assert start.camera_arguments("android", path) == [
        "--camera-backend", "v4l2", "--camera-device", start.phone_usb.V4L2_DEVICE,
    ]


def test_the_standalone_server_opens_the_saved_camera(monkeypatch, tmp_path):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(OBS, path)
    monkeypatch.setattr(cameras, "list_cameras", lambda: [camera(0, "OBS Virtual Camera"), WEBCAM])
    settings, said = Settings(), []
    assert cameras.apply_choice(settings.camera, path, log=said.append)
    assert (settings.camera.index, settings.camera.backend) == (0, "dshow")
    assert said == ["Hand tracking uses the saved camera: OBS Virtual Camera"]


def test_the_standalone_server_keeps_the_config_camera_when_the_saved_one_is_missing(monkeypatch, tmp_path):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(camera(4, "iVCam"), path)
    monkeypatch.setattr(cameras, "list_cameras", lambda: [WEBCAM])
    settings, said = Settings(), []
    before = (settings.camera.index, settings.camera.backend, settings.camera.device)
    assert not cameras.apply_choice(settings.camera, path, log=said.append)
    assert (settings.camera.index, settings.camera.backend, settings.camera.device) == before
    assert said == ['Saved camera "iVCam" (dshow) is not connected: using the camera in the config file.']
    # Nothing saved: nothing to say.
    said.clear()
    assert not cameras.apply_choice(settings.camera, tmp_path / "none.json", log=said.append)
    assert said == []


@pytest.fixture
def runner(monkeypatch):
    backend = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(backend))
    spec = importlib.util.spec_from_file_location("windows_runner", backend / "windows_runner.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def runner_args(**given):
    import argparse

    values = {"camera_index": None, "camera_backend": None, "camera_device": None, "ignore_saved_camera": False}
    return argparse.Namespace(**{**values, **given})


def test_the_runner_uses_the_saved_camera_only_without_launcher_arguments(runner, monkeypatch, tmp_path):
    path = tmp_path / "camera_choice.json"
    cameras.save_choice(OBS, path)
    monkeypatch.setattr(cameras, "list_cameras", lambda: [WEBCAM, OBS])
    # On its own: the saved camera.
    settings = Settings()
    runner.choose_camera(settings, runner_args(), path)
    assert (settings.camera.index, settings.camera.backend) == (1, "dshow")
    # From the launcher: its arguments, never the saved camera.
    settings = Settings()
    runner.choose_camera(settings, runner_args(camera_index=0, camera_backend="dshow", ignore_saved_camera=True), path)
    assert settings.camera.index == 0
    settings = Settings()
    before = settings.camera.index, settings.camera.backend
    runner.choose_camera(settings, runner_args(ignore_saved_camera=True), path)
    assert (settings.camera.index, settings.camera.backend) == before
