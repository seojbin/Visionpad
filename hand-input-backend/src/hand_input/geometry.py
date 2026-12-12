"""Marker-plane mapping; physical contact is not measured."""

import cv2
import numpy as np

from .settings import CalibrationSettings, PadSettings


class PadMapper:
    def __init__(self, config: CalibrationSettings, pad: PadSettings):
        self.config, self.pad = config, pad
        self.version = 0
        self.reset()

    def reset(self):
        self.matrix = None
        self.reference = {}
        self.candidate = None
        self.count = 0
        self.reason = "waiting_for_markers"
        self.needs_reset = False
        self.moved_frames = 0

    def export_lock(self):
        """Locked calibration to carry over a camera restart, or None."""
        if self.matrix is None:
            return None
        return {"matrix": self.matrix.copy(),
                "reference": {i: c.copy() for i, c in self.reference.items()}}

    def restore_lock(self, saved) -> None:
        # A fixed camera keeps its marker lock even if a hand covers the
        # markers when the camera restarts; real movement is still detected.
        if not saved:
            return
        self.matrix = saved["matrix"].copy()
        self.reference = {i: c.copy() for i, c in saved["reference"].items()}
        self.version += 1
        self.reason = "locked_markers_occluded"

    def update(self, markers: dict[int, np.ndarray]) -> None:
        ids = self.config.marker_ids
        if self.matrix is not None:
            displaced = any(
                np.linalg.norm(markers[marker_id] - old, axis=1).max()
                > self.config.movement_px
                for marker_id, old in self.reference.items()
                if marker_id in markers
            )
            self.moved_frames = self.moved_frames + 1 if displaced else 0
            if self.moved_frames >= self.config.movement_frames:
                self.matrix = None
                self.moved_frames = 0
                self.candidate = None
                self.count = 0
                self.needs_reset = not self.config.auto_relock
                self.reason = "markers_moved_recalibrate"
                return
            if displaced:
                # Keep the lock; one bad detection is not a moved camera.
                self.reason = "locked_marker_jitter"
                return
            self.reason = (
                "locked"
                if all(i in markers for i in ids)
                else "locked_markers_occluded"
            )
            return
        if self.needs_reset:
            return
        if not all(i in markers for i in ids):
            self.count = 0
            self.candidate = None
            self.reason = "waiting_for_markers"
            return
        tl, tr, bl, br = (markers[i] for i in ids)
        # All printed markers must be upright; choose the corners facing the pad.
        quad = np.float32([tl[2], tr[3], br[0], bl[1]])
        if (
            not np.isfinite(quad).all()
            or not cv2.isContourConvex(quad)
            or cv2.contourArea(quad, oriented=True) < 100
        ):
            self.count = 0
            self.reason = "invalid_marker_geometry"
            return
        if (
            self.candidate is None
            or np.linalg.norm(quad - self.candidate, axis=1).max()
            > self.config.stability_px
        ):
            self.candidate = quad.copy()
            self.count = 1
        else:
            self.count += 1
        self.reason = "stabilizing"
        if self.count < self.config.stable_frames:
            return
        self.matrix = cv2.getPerspectiveTransform(
            quad, np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
        )
        self.reference = {i: markers[i].copy() for i in ids}
        self.version += 1
        self.reason = "locked"

    def region_uv(self, point) -> tuple[float, float] | None:
        """Camera point in active-region coordinates (0..1 inside), or None."""
        if self.matrix is None or point is None:
            return None
        mapped = cv2.perspectiveTransform(np.float32([[point]]), self.matrix)[0, 0]
        active_transform = cv2.getPerspectiveTransform(
            self.region_points(), np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
        )
        u, v = cv2.perspectiveTransform(np.float32([[mapped]]), active_transform)[0, 0]
        if not np.isfinite([u, v]).all():
            return None
        return float(u), float(v)

    def region_distance(self, point) -> float:
        """How far outside the active region a point lies (0 inside, in region units)."""
        uv = self.region_uv(point)
        if uv is None:
            return float("inf")
        dx, dy = (max(-c, 0.0, c - 1) for c in uv)
        return float(np.hypot(dx, dy))

    def map_point(self, point, margin: float = 0.0) -> dict | None:
        """Pad position; within `margin` outside the region it is pinned to the edge."""
        uv = self.region_uv(point)
        if uv is None:
            return None
        u, v = uv
        # Permit floating-point roundoff at exact corner coordinates.
        low, high = -margin - 1e-6, 1 + margin + 1e-6
        if not (low <= u <= high and low <= v <= high):
            return None
        u, v = float(np.clip(u, 0, 1)), float(np.clip(v, 0, 1))
        x, y = u * (self.pad.width - 1), v * (self.pad.height - 1)
        return {
            "x": x,
            "y": y,
            "dot_x": int(np.floor(x + 0.5)),
            "dot_y": int(np.floor(y + 0.5)),
        }

    def active_quad(self):
        if self.matrix is None:
            return None
        points = self.region_points()[None]
        return cv2.perspectiveTransform(points, np.linalg.inv(self.matrix))[0]

    def region_points(self):
        if self.config.active_quad is not None:
            return np.float32(self.config.active_quad)
        x0, y0, x1, y1 = self.config.active_bounds
        return np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
