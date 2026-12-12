"""One shared capture worker; clients read only its latest snapshot."""

from copy import deepcopy
import base64
import json
from pathlib import Path
import threading
import time
from uuid import uuid4

from .settings import Settings
from .swipe import SwipeDetector
from .fist import FistOpenDetector

# While the pad box is missing, restart the marker search this often.
MARKER_RETRY_MS = 500


class TrackingService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.lock = threading.Lock()
        self.lifecycle_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.reset_event = threading.Event()
        self.thread = None
        self.jpeg = None
        self.updated_at = 0.0
        self.matrix = None
        # Marker lock kept across camera restarts (fixed camera).
        self.marker_lock = None
        self.frame_size = None
        self.region_generation = 0
        self.region_event = threading.Event()
        self.capture = None
        self.swipe = SwipeDetector(settings.swipe)
        self.swipe_calibration_version = None
        self.fist = FistOpenDetector(settings.fist)
        self.fist_calibration_version = None
        self.zoom = self._fit_zoom(settings.camera.zoom, *settings.camera.zoom_center)
        self.data = self._empty("not_started")

    def _empty(self, camera, error=None):
        return {
            "type": "tracking",
            "protocol_version": 1,
            "session_id": str(uuid4()),
            "sequence": 0,
            "captured_at_ms": None,
            "camera": camera,
            "tracking": "lost",
            "position": None,
            "camera_position": None,
            "hand_detected": False,
            "detected_hands": [],
            "marker_ids": [],
            "calibrated": False,
            "calibration_status": "waiting_for_markers",
            "calibration_version": 0,
            "mode": "explore",
            "event": None,
            "reason": "no_frame",
            "error": error,
            "pad": self.settings.pad.model_dump(),
            "swipe_enabled": self.settings.swipe.enabled,
            "gesture_event": None,
            "last_gesture": None,
            "gesture_history": [],
            "fist_enabled": self.settings.fist.enabled,
            "hand_pose": "unknown",
            "tracked_hand": self.settings.tracking.preferred_hand,
            "palm_position": None,
            "fist_state": "waiting_fist",
        }

    def _reset_gestures(self):
        self.swipe.reset()
        self.fist.reset()
        self.data.update(gesture_event=None, fist_state="waiting_fist")

    def set_fist_enabled(self, enabled):
        with self.lock:
            self.settings.fist.enabled = enabled
            self._reset_gestures()
            self.data["fist_enabled"] = enabled

    def _record_gesture(self, event):
        last = self.data["last_gesture"]
        event["id"] = 1 if last is None else last["id"] + 1
        self.data["gesture_event"] = event
        self.data["last_gesture"] = event
        self.data["gesture_history"] = (self.data["gesture_history"] + [event])[-32:]

    def _update_fist(self, data, timestamp_ms):
        if self.fist_calibration_version != data["calibration_version"]:
            self.fist.reset()
            self.fist_calibration_version = data["calibration_version"]
        valid = data.get("hand_detected", False) and data["calibrated"]
        event = self.fist.update(
            data.get("hand_pose") if valid else None,
            data.get("palm_position") if valid else None,
            timestamp_ms,
        )
        self.data["fist_state"] = self.fist.phase
        if event:
            self._record_gesture(event)
        return event

    def set_tracked_hand(self, hand: str):
        """Track the left or the right hand from the next frame on."""
        with self.lock:
            self.settings.tracking.preferred_hand = hand
            # A gesture half made with the other hand must not complete.
            self._reset_gestures()
            self.data["tracked_hand"] = hand

    def set_swipe_enabled(self, enabled: bool):
        with self.lock:
            self.settings.swipe.enabled = enabled
            self.swipe.reset()
            self.data.update(swipe_enabled=enabled, gesture_event=None)

    def _update_swipe(self, data, timestamp_ms):
        # Called with self.lock held, after camera and calibration validity checks.
        if self.swipe_calibration_version != data["calibration_version"]:
            self.swipe.reset()
            self.swipe_calibration_version = data["calibration_version"]
        position = (
            data["position"]
            if data["calibrated"] and data["tracking"] == "valid"
            else None
        )
        if data.get("hand_pose") == "fist" or self.fist.phase == "waiting_open":
            position = None
        event = self.swipe.update(position, timestamp_ms)
        if event is not None:
            self._record_gesture(event)

    def snapshot(self):
        with self.lock:
            data = deepcopy(self.data)
            if data["camera"] == "running" and time.monotonic() - self.updated_at > 1:
                data.update(
                    tracking="lost",
                    position=None,
                    camera_position=None,
                    hand_detected=False,
                    hand_pose="unknown",
                    palm_position=None,
                    fist_state="waiting_fist",
                    gesture_event=None,
                    reason="frame_timeout",
                )
            return data

    def preview(self):
        with self.lock:
            return self.jpeg

    def capture_calibration(self):
        with self.lock:
            if (
                self.data["camera"] != "running"
                or not self.data["calibrated"]
                or self.matrix is None
                or self.jpeg is None
                or time.monotonic() - self.updated_at > 1
                or self.reset_event.is_set()
            ):
                raise ValueError(
                    "카메라를 시작하고 네 마커의 보정이 완료된 후 다시 시도하세요."
                )
            token = str(uuid4())
            self.capture = {
                "token": token,
                "matrix": self.matrix.copy(),
                "size": self.frame_size,
                "session_id": self.data["session_id"],
                "version": self.data["calibration_version"],
            }
            return {
                "token": token,
                "image": base64.b64encode(self.jpeg).decode("ascii"),
                "width": self.frame_size[0],
                "height": self.frame_size[1],
            }

    def save_region(self, token, points):
        import cv2
        import numpy as np
        from .settings import CalibrationSettings

        with self.lock:
            capture = self.capture
            if (
                capture is None
                or token != capture["token"]
                or self.data["camera"] != "running"
                or not self.data["calibrated"]
                or self.data["session_id"] != capture["session_id"]
                or self.data["calibration_version"] != capture["version"]
                or self.reset_event.is_set()
                or self.region_event.is_set()
                or time.monotonic() - self.updated_at > 1
            ):
                raise ValueError(
                    "보정 화면이 만료됐습니다. 카메라와 패드를 고정하고 다시 영역을 지정하세요."
                )
            quad = np.asarray(points, dtype=np.float32)
            w, h = capture["size"]
            if (
                quad.shape != (4, 2)
                or not np.isfinite(quad).all()
                or (quad[:, 0] < 0).any()
                or (quad[:, 0] >= w).any()
                or (quad[:, 1] < 0).any()
                or (quad[:, 1] >= h).any()
                or not cv2.isContourConvex(quad)
                or cv2.contourArea(quad, oriented=True) < 100
            ):
                raise ValueError(
                    "실제 배열의 왼쪽 위 → 오른쪽 위 → 오른쪽 아래 → 왼쪽 아래 순서로 지정하세요."
                )
            relative = cv2.perspectiveTransform(quad[None], capture["matrix"])[
                0
            ].tolist()
            config = CalibrationSettings.model_validate(
                {**self.settings.calibration.model_dump(), "active_quad": relative}
            )
            profile = Path(config.profile_path)
            profile.parent.mkdir(parents=True, exist_ok=True)
            temporary = profile.with_suffix(profile.suffix + ".tmp")
            try:
                temporary.write_text(
                    json.dumps(
                        {
                            "layout": {
                                "dictionary": config.dictionary,
                                "marker_ids": list(config.marker_ids),
                                "pad": self.settings.pad.model_dump(),
                            },
                            "active_quad": relative,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                temporary.replace(profile)
            finally:
                temporary.unlink(missing_ok=True)
            # Preserve the config object used by the running mapper.
            self.settings.calibration.active_quad = config.active_quad
            self.region_generation += 1
            self.region_event.set()
            self.capture = None
            self.data.update(
                position=None, tracking="lost", reason="active_region_updated"
            )
            self._reset_gestures()
            self.data["gesture_event"] = None
            return {"saved": True, "active_quad": relative}

    def start(self):
        with self.lifecycle_lock:
            if self.thread and self.thread.is_alive():
                return
            self.stop_event.clear()
            self.reset_event.clear()
            self.region_event.clear()
            with self.lock:
                self.data = self._empty("starting")
                self.jpeg = None
                self.matrix = self.capture = None
                self._reset_gestures()
                self.swipe.blocked_until = 0
                self.swipe_calibration_version = None
                self.fist_calibration_version = None
            self.thread = threading.Thread(
                target=self._run, name="hand-input-camera", daemon=True
            )
            self.thread.start()

    def stop(self):
        with self.lifecycle_lock:
            self.stop_event.set()
            if self.thread:
                self.thread.join(timeout=3)
            with self.lock:
                self.data.update(
                    camera=(
                        "stopping"
                        if self.thread and self.thread.is_alive()
                        else "stopped"
                    ),
                    tracking="lost",
                    position=None,
                    camera_position=None,
                    hand_detected=False,
                    reason="camera_stopped",
                )
                self._reset_gestures()
                self.data["gesture_event"] = None
                self.data.update(hand_pose="unknown", palm_position=None)
                self.jpeg = None
                self.capture = None

    def select_camera(self, index, backend, device):
        """Open another camera from now on; a running camera restarts on it."""
        with self.lifecycle_lock:
            running = bool(self.thread and self.thread.is_alive())
        if running:
            self.stop()
        camera = self.settings.camera
        camera.index, camera.backend, camera.device = index, backend, device
        with self.lock:
            # Another camera sees the pad from elsewhere: find the markers again.
            self.marker_lock = None
        if running:
            self.start()

    def recalibrate(self):
        self.reset_event.set()
        with self.lock:
            self.marker_lock = None
            self.data.update(
                position=None,
                tracking="lost",
                calibrated=False,
                reason="recalibration_requested",
            )
            self.capture = None
            self._reset_gestures()
            self.data["gesture_event"] = None

    @staticmethod
    def _fit_zoom(zoom, center_x, center_y):
        # Keep the crop inside the frame.
        half = 0.5 / zoom
        return (
            zoom,
            min(max(center_x, half), 1 - half),
            min(max(center_y, half), 1 - half),
        )

    def zoom_state(self):
        zoom, center_x, center_y = self.zoom
        return {"zoom": zoom, "center_x": center_x, "center_y": center_y}

    def set_zoom(self, zoom, center_x, center_y):
        self.zoom = self._fit_zoom(zoom, center_x, center_y)
        # Marker pixels move with the crop, so the pad box must be found again.
        self.recalibrate()
        return self.zoom_state()

    def _apply_zoom(self, cv2, frame):
        zoom, center_x, center_y = self.zoom
        if zoom <= 1:
            return frame
        height, width = frame.shape[:2]
        w, h = round(width / zoom), round(height / zoom)
        x = min(max(round(center_x * width - w / 2), 0), width - w)
        y = min(max(round(center_y * height - h / 2), 0), height - h)
        return cv2.resize(
            frame[y : y + h, x : x + w], (width, height), interpolation=cv2.INTER_LINEAR
        )

    def _configure(self, cv2, cap):
        c = self.settings.camera
        for key, value in [
            (cv2.CAP_PROP_FRAME_WIDTH, c.width),
            (cv2.CAP_PROP_FRAME_HEIGHT, c.height),
            (cv2.CAP_PROP_FPS, c.fps),
            (cv2.CAP_PROP_BUFFERSIZE, 1),
        ]:
            cap.set(key, value)

    def _open_v4l2(self, cv2):
        # /dev/videoN numbers include metadata nodes and loopback devices, so
        # camera.index counts only nodes that deliver frames, in device order.
        device = self.settings.camera.device
        if device:
            cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
            if cap.isOpened():
                self._configure(cv2, cap)
                if cap.read()[0]:
                    return cap
            cap.release()
            raise RuntimeError(f"Camera {device} delivers no frames yet")
        index = self.settings.camera.index
        nodes = sorted(
            int(p.name[5:])
            for p in Path("/dev").glob("video*")
            if p.name[5:].isdigit()
        )
        found = []
        for n in nodes:
            cap = cv2.VideoCapture(n, cv2.CAP_V4L2)
            if cap.isOpened():
                self._configure(cv2, cap)
                if cap.read()[0]:
                    if len(found) == index:
                        return cap
                    found.append(f"/dev/video{n}")
            cap.release()
        raise RuntimeError(
            f"Camera {index} not found; cameras delivering frames: "
            f"{', '.join(found) or 'none'}"
        )

    def _run(self):
        cap = tracker = None
        try:
            import cv2
            from .vision import VisionTracker

            tracker = VisionTracker(self.settings)
            with self.lock:
                tracker.mapper.restore_lock(self.marker_lock)
            c = self.settings.camera
            if c.backend == "v4l2":
                cap = self._open_v4l2(cv2)
            else:
                backend = {
                    "auto": cv2.CAP_ANY,
                    "dshow": cv2.CAP_DSHOW,
                    "msmf": cv2.CAP_MSMF,
                }[c.backend]
                cap = cv2.VideoCapture(c.index, backend)
                if not cap.isOpened():
                    raise RuntimeError(
                        f"Cannot open camera {c.index}; check permission, index and backend"
                    )
                self._configure(cv2, cap)
            sequence, failures, box_seen_ms = 0, 0, 0.0
            while not self.stop_event.is_set():
                ok, frame = cap.read()
                captured_at_ms = time.monotonic_ns() / 1_000_000
                if not ok:
                    failures += 1
                    with self.lock:
                        self.data.update(
                            tracking="lost",
                            position=None,
                            camera_position=None,
                            hand_detected=False,
                            reason="camera_read_failed",
                        )
                        self._reset_gestures()
                        self.data["gesture_event"] = None
                        self.data.update(hand_pose="unknown", palm_position=None)
                    if failures >= 30:
                        raise RuntimeError("Camera stopped returning frames")
                    self.stop_event.wait(0.03)
                    continue
                failures = 0
                frame = self._apply_zoom(cv2, frame)
                if self.reset_event.is_set():
                    tracker.mapper.reset()
                    with self.lock:
                        self.marker_lock = None
                    self.reset_event.clear()
                if tracker.mapper.matrix is not None:
                    box_seen_ms = captured_at_ms
                elif (
                    captured_at_ms - box_seen_ms >= MARKER_RETRY_MS
                    and tracker.mapper.reason != "stabilizing"
                ):
                    # Whatever removed the box, search again; a lock in progress is left alone.
                    tracker.mapper.reset()
                    box_seen_ms = captured_at_ms
                with self.lock:
                    generation = self.region_generation
                    if self.region_event.is_set():
                        tracker.mapper.version += 1
                        self.region_event.clear()
                data, display = tracker.process(frame, int(captured_at_ms))
                ok_jpeg, encoded = cv2.imencode(
                    ".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, 75]
                )
                sequence += 1
                with self.lock:
                    if self.stop_event.is_set():
                        break
                    if (
                        self.reset_event.is_set()
                        or generation != self.region_generation
                    ):
                        data.update(
                            position=None,
                            tracking="lost",
                            calibrated=False,
                            reason="recalibration_requested",
                        )
                    self.data.update(
                        data,
                        camera="running",
                        sequence=sequence,
                        captured_at_ms=captured_at_ms,
                        error=None,
                    )
                    self.data["gesture_event"] = None
                    if self._update_fist(data, captured_at_ms) is None:
                        self._update_swipe(data, captured_at_ms)
                    else:
                        self.swipe.reset()
                    self.updated_at = time.monotonic()
                    self.jpeg = encoded.tobytes() if ok_jpeg else None
                    self.matrix = (
                        tracker.mapper.matrix.copy()
                        if tracker.mapper.matrix is not None
                        else None
                    )
                    if not self.reset_event.is_set():
                        self.marker_lock = tracker.mapper.export_lock()
                    self.frame_size = (frame.shape[1], frame.shape[0])
        except Exception as error:
            with self.lock:
                self.data.update(
                    camera="error",
                    tracking="lost",
                    position=None,
                    camera_position=None,
                    hand_detected=False,
                    calibrated=False,
                    error=str(error),
                    reason="worker_error",
                )
                self.jpeg = None
                self._reset_gestures()
                self.data["gesture_event"] = None
                self.data.update(hand_pose="unknown", palm_position=None)
        finally:
            if cap is not None:
                cap.release()
            if tracker is not None:
                tracker.close()
