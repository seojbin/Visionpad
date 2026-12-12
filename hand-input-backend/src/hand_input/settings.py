from pathlib import Path
import tomllib

from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ServerSettings(StrictModel):
    host: str = "127.0.0.1"
    port: int = Field(default=8766, ge=1, le=65535)


class CameraSettings(StrictModel):
    index: int = Field(default=0, ge=0)
    width: int = Field(default=1280, gt=0)
    height: int = Field(default=720, gt=0)
    fps: int = Field(default=30, gt=0)
    backend: Literal["auto", "dshow", "msmf", "v4l2"] = "dshow"
    # v4l2 only: open this node (e.g. "/dev/video10") instead of counting by index.
    device: str = ""
    # Software zoom: crop 1/zoom of the frame around zoom_center (0..1) and
    # scale it back up before markers and hands are detected.
    zoom: float = Field(default=1.0, ge=1, le=4, allow_inf_nan=False)
    zoom_center: tuple[float, float] = (0.5, 0.5)

    @model_validator(mode="after")
    def validate_zoom(self):
        if not all(0 <= v <= 1 for v in self.zoom_center):
            raise ValueError("zoom_center must be inside 0..1")
        return self


class PadSettings(StrictModel):
    width: int = Field(default=60, ge=2)
    height: int = Field(default=40, ge=2)


class CalibrationSettings(StrictModel):
    dictionary: Literal["DICT_4X4_50", "DICT_5X5_50", "DICT_6X6_50"] = "DICT_4X4_50"
    # top-left, top-right, bottom-left, bottom-right
    marker_ids: tuple[int, int, int, int] = (0, 1, 2, 3)
    stable_frames: int = Field(default=5, ge=1)
    stability_px: float = Field(default=3, gt=0, allow_inf_nan=False)
    movement_px: float = Field(default=12, gt=0, allow_inf_nan=False)
    # Fixed camera: a marker must stay displaced this many consecutive frames
    # (about 0.5 s at 30 fps) before calibration is dropped. Single-frame errors
    # from a hand partly covering a marker are ignored.
    movement_frames: int = Field(default=15, ge=1)
    # After a confirmed move, lock again automatically once all four markers are
    # stable, instead of waiting for a manual recalibration.
    auto_relock: bool = True
    active_bounds: tuple[float, float, float, float] = (0, 0, 1, 1)
    # Clockwise TL, TR, BR, BL in normalized marker-plane coordinates.
    active_quad: (
        tuple[
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
        ]
        | None
    ) = None
    profile_path: str = "calibration.local.json"

    @model_validator(mode="after")
    def validate_geometry(self):
        if len(set(self.marker_ids)) != 4 or any(
            i < 0 or i >= 50 for i in self.marker_ids
        ):
            raise ValueError("marker_ids must be four distinct IDs in 0..49")
        x0, y0, x1, y1 = self.active_bounds
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError("active_bounds must satisfy 0 <= min < max <= 1")
        if self.active_quad is not None:
            points = self.active_quad
            if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in points):
                raise ValueError(
                    "active_quad points must be inside the marker rectangle"
                )
            for i in range(4):
                a, b, c = points[i], points[(i + 1) % 4], points[(i + 2) % 4]
                cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
                if cross <= 1e-6:
                    raise ValueError(
                        "active_quad must be convex in TL, TR, BR, BL order"
                    )
        return self


class TrackingSettings(StrictModel):
    max_hands: int = Field(default=2, ge=1, le=2)
    preferred_hand: Literal["left", "right"] = "right"
    model_path: str = "models/hand_landmarker.task"
    gesture_model_path: str = "models/gesture_recognizer.task"
    min_gesture_score: float = Field(default=0.6, ge=0, le=1)
    min_detection_confidence: float = Field(default=0.5, ge=0, le=1)
    min_tracking_confidence: float = Field(default=0.5, ge=0, le=1)
    min_handedness_score: float = Field(default=0.7, ge=0, le=1)
    swap_handedness: bool = False
    # A fingertip this far outside the array (fraction of the array's width or
    # height) still tracks, pinned to the nearest edge; farther out is lost.
    edge_margin: float = Field(default=0.15, ge=0, le=1, allow_inf_nan=False)
    # Keep the last position this long when the hand drops out for a few frames.
    hold_ms: int = Field(default=300, ge=0)
    # The tracked hand keeps being followed while its fingertip moves less than
    # this (camera pixels) per frame, even if its left/right label flickers.
    continuity_px: float = Field(default=80, ge=0, allow_inf_nan=False)


class SwipeSettings(StrictModel):
    enabled: bool = True
    min_distance_dots: float = Field(default=8, gt=0, allow_inf_nan=False)
    min_duration_ms: int = Field(default=80, ge=0)
    max_duration_ms: int = Field(default=650, gt=0)
    min_speed_dots_sec: float = Field(default=18, gt=0, allow_inf_nan=False)
    max_speed_dots_sec: float = Field(default=300, gt=0, allow_inf_nan=False)
    direction_ratio: float = Field(default=1.8, gt=1, allow_inf_nan=False)
    min_straightness: float = Field(default=0.8, gt=0, le=1)
    min_samples: int = Field(default=4, ge=3)
    max_gap_ms: int = Field(default=180, gt=0)
    cooldown_ms: int = Field(default=400, ge=0)
    rearm_still_ms: int = Field(default=180, gt=0)
    still_radius_dots: float = Field(default=1.5, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_timings(self):
        if self.min_duration_ms >= self.max_duration_ms:
            raise ValueError("min_duration_ms must be smaller than max_duration_ms")
        if self.min_speed_dots_sec >= self.max_speed_dots_sec:
            raise ValueError(
                "min_speed_dots_sec must be smaller than max_speed_dots_sec"
            )
        return self


class FistSettings(StrictModel):
    enabled: bool = True
    hold_ms: int = Field(default=150, ge=0)
    max_cycle_ms: int = Field(default=2500, gt=0)
    max_gap_ms: int = Field(default=180, gt=0)
    max_unknown_ms: int = Field(default=400, gt=0)
    curled_angle_deg: float = Field(default=115, gt=0, lt=180)
    extended_angle_deg: float = Field(default=155, gt=0, lt=180)
    compact_span_ratio: float = Field(default=0.55, gt=0, lt=1, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_thresholds(self):
        if self.curled_angle_deg >= self.extended_angle_deg:
            raise ValueError("curled_angle_deg must be smaller than extended_angle_deg")
        if self.hold_ms * 2 >= self.max_cycle_ms:
            raise ValueError("max_cycle_ms must allow both stable poses")
        return self


class Settings(StrictModel):
    server: ServerSettings = Field(default_factory=ServerSettings)
    camera: CameraSettings = Field(default_factory=CameraSettings)
    pad: PadSettings = Field(default_factory=PadSettings)
    tracking: TrackingSettings = Field(default_factory=TrackingSettings)
    calibration: CalibrationSettings = Field(default_factory=CalibrationSettings)
    swipe: SwipeSettings = Field(default_factory=SwipeSettings)
    fist: FistSettings = Field(default_factory=FistSettings)


def load_settings(path: Path | None = None) -> Settings:
    if path is None:
        return Settings()
    with path.open("rb") as stream:
        settings = Settings.model_validate(tomllib.load(stream))
    model_path = Path(settings.tracking.model_path)
    if not model_path.is_absolute():
        settings.tracking.model_path = str((path.parent / model_path).resolve())
    gesture_path = Path(settings.tracking.gesture_model_path)
    if not gesture_path.is_absolute():
        settings.tracking.gesture_model_path = str(
            (path.parent / gesture_path).resolve()
        )
    profile = Path(settings.calibration.profile_path)
    if not profile.is_absolute():
        profile = (path.parent / profile).resolve()
    settings.calibration.profile_path = str(profile)
    if profile.is_file():
        import json

        data = json.loads(profile.read_text(encoding="utf-8"))
        expected = {
            "dictionary": settings.calibration.dictionary,
            "marker_ids": list(settings.calibration.marker_ids),
            "pad": settings.pad.model_dump(),
        }
        if data.get("layout") != expected:
            raise ValueError(f"Calibration profile layout mismatch: {profile}")
        settings.calibration = CalibrationSettings.model_validate(
            {**settings.calibration.model_dump(), "active_quad": data["active_quad"]}
        )
    return settings
