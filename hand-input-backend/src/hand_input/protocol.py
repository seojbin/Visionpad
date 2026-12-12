"""Tracking messages and interaction event schemas."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class PadPosition(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x: float = Field(ge=0)
    y: float = Field(ge=0)


class TrackingPosition(PadPosition):
    dot_x: int = Field(ge=0)
    dot_y: int = Field(ge=0)


class SwipeEvent(BaseModel):
    id: int
    type: Literal["swipe"] = "swipe"
    direction: Literal["up", "down", "left", "right"]
    captured_at_ms: float
    start: PadPosition
    end: PadPosition
    distance_dots: float
    duration_ms: float


class FistOpenEvent(BaseModel):
    id: int
    type: Literal["fist_open"] = "fist_open"
    captured_at_ms: float
    duration_ms: float
    position: PadPosition


class TrackingFrame(BaseModel):
    type: Literal["tracking"] = "tracking"
    protocol_version: Literal[1] = 1
    session_id: str
    sequence: int
    captured_at_ms: float | None
    camera: Literal[
        "not_started", "starting", "running", "stopping", "stopped", "error"
    ]
    tracking: Literal["valid", "lost"]
    position: TrackingPosition | None
    camera_position: dict[str, float] | None
    hand_detected: bool
    detected_hands: list[dict]
    marker_ids: list[int]
    calibrated: bool
    calibration_status: str
    calibration_version: int
    mode: Literal["explore"] = "explore"
    event: None = None
    reason: str | None
    error: str | None
    pad: dict[str, int]
    swipe_enabled: bool = True
    fist_enabled: bool = True
    hand_pose: Literal["unknown", "open", "fist", "pointing"] = "unknown"
    tracked_hand: Literal["left", "right"] = "right"
    palm_position: TrackingPosition | None = None
    fist_state: Literal["waiting_fist", "waiting_open"] = "waiting_fist"
    gesture_event: SwipeEvent | FistOpenEvent | None = None
    last_gesture: SwipeEvent | FistOpenEvent | None = None
    gesture_history: list[SwipeEvent | FistOpenEvent] = Field(default_factory=list)


class InputFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protocol_version: Literal[1] = 1
    type: Literal["input"] = "input"
    session_id: str
    sequence: int = Field(ge=0)
    captured_at_ms: float = Field(ge=0, allow_inf_nan=False)
    calibration_version: int = Field(ge=0)
    track_id: str | None = None
    position: PadPosition | None = None
    tracking: Literal["valid", "uncertain", "lost"]
    mode: Literal["explore", "ready", "active", "paused"]
    event: Literal["move", "activate", "begin", "update", "end", "cancel"] | None = None
    reason: str | None = None
