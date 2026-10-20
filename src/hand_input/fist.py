"""Hand pose classification and fist-to-open gesture detection."""

import math

from .settings import FistSettings


def _distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _angle(a, b, c):
    u, v = [x - y for x, y in zip(a, b)], [x - y for x, y in zip(c, b)]
    lengths = math.sqrt(sum(x * x for x in u) * sum(x * x for x in v))
    if lengths < 1e-12:
        return None
    cosine = max(-1, min(1, sum(x * y for x, y in zip(u, v)) / lengths))
    return math.degrees(math.acos(cosine))


def classify_hand(points, config: FistSettings) -> str:
    """21 equal-scale XYZ landmarks. Thumb is intentionally not required."""
    if len(points) != 21 or any(
        len(p) != 3 or not all(math.isfinite(v) for v in p) for p in points
    ):
        return "unknown"
    if _distance(points[5], points[17]) < 1e-9:
        return "unknown"
    curled = extended = compact = supported = 0
    extended_fingers, folded_fingers = [], []
    for mcp, pip, dip, tip in [
        (5, 6, 7, 8),
        (9, 10, 11, 12),
        (13, 14, 15, 16),
        (17, 18, 19, 20),
    ]:
        pip_angle = _angle(points[mcp], points[pip], points[dip])
        dip_angle = _angle(points[pip], points[dip], points[tip])
        if pip_angle is None or dip_angle is None:
            return "unknown"
        pip_radius = _distance(points[0], points[pip])
        tip_radius = _distance(points[0], points[tip])
        if pip_radius < 1e-9:
            return "unknown"
        ratio = tip_radius / pip_radius
        # Span/chain ratio supplements unreliable bend angles in occluded fingers.
        chain = sum(
            _distance(points[a], points[b])
            for a, b in [(mcp, pip), (pip, dip), (dip, tip)]
        )
        if chain < 1e-9:
            return "unknown"
        is_compact = (
            _distance(points[mcp], points[tip]) / chain <= config.compact_span_ratio
            and ratio < 1.1
        )
        compact += int(is_compact)
        is_curled = pip_angle <= config.curled_angle_deg and ratio < 1.1
        curled += int(is_curled)
        supported += int(is_curled or is_compact)
        is_extended = (
            pip_angle >= config.extended_angle_deg
            and dip_angle >= config.extended_angle_deg
            and ratio > 1.15
        )
        extended += int(is_extended)
        extended_fingers.append(is_extended)
        folded_fingers.append(is_curled or is_compact)
    if (
        extended_fingers[0]
        and all(folded_fingers[1:])
        and not any(extended_fingers[1:])
    ):
        return "pointing"
    # Reject pointing poses; each finger must have evidence of folding.
    if curled == 4 or (
        extended == 0 and supported == 4 and (compact == 4 or curled >= 3)
    ):
        return "fist"
    if extended == 4:
        return "open"
    return "unknown"


class FistOpenDetector:
    def __init__(self, config: FistSettings):
        self.config = config
        self.reset()

    def reset(self):
        self.phase = "waiting_fist"
        self.previous_time = None
        self.candidate = None
        self.candidate_since = None
        self.closed_since = None
        self.unknown_since = None
        self.blocked = False

    def update(self, pose, position, timestamp_ms):
        c = self.config
        if (
            not c.enabled
            or pose is None
            or position is None
            or not math.isfinite(timestamp_ms)
        ):
            self.reset()
            return None
        if self.previous_time is not None and not (
            0 < timestamp_ms - self.previous_time <= c.max_gap_ms
        ):
            self.reset()
        self.previous_time = timestamp_ms
        if (
            self.closed_since is not None
            and timestamp_ms - self.closed_since > c.max_cycle_ms
        ):
            self.reset()
            self.blocked = True
            self.previous_time = timestamp_ms
        if pose not in ("fist", "open"):
            self.candidate = self.candidate_since = None
            if self.unknown_since is None:
                self.unknown_since = timestamp_ms
            if timestamp_ms - self.unknown_since > c.max_unknown_ms:
                self.reset()
            return None
        self.unknown_since = None
        if pose != self.candidate:
            self.candidate, self.candidate_since = pose, timestamp_ms
        if timestamp_ms - self.candidate_since < c.hold_ms:
            return None
        if self.blocked:
            if pose == "open":
                self.reset()
                self.previous_time = timestamp_ms
            return None
        if self.phase == "waiting_fist" and pose == "fist":
            self.phase = "waiting_open"
            self.closed_since = self.candidate_since
        elif self.phase == "waiting_open" and pose == "open":
            event = {
                "type": "fist_open",
                "captured_at_ms": timestamp_ms,
                "duration_ms": timestamp_ms - self.closed_since,
                "position": {"x": position["x"], "y": position["y"]},
            }
            self.reset()
            self.previous_time = timestamp_ms
            return event
        return None
