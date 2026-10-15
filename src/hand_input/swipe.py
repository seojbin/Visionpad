"""Time-based directional motion detector, independent of camera and transport."""

from collections import deque
import math

from .settings import SwipeSettings


class SwipeDetector:
    def __init__(self, config: SwipeSettings):
        self.config = config
        self.blocked_until = 0.0
        self.reset()

    def reset(self):
        self.samples = deque()
        self.previous = None
        self.armed = True
        self.quiet = None

    def update(self, position: dict | None, timestamp_ms: float) -> dict | None:
        c = self.config
        if not c.enabled or position is None or not math.isfinite(timestamp_ms):
            self.reset()
            return None
        x, y = float(position["x"]), float(position["y"])
        if not math.isfinite(x) or not math.isfinite(y):
            self.reset()
            return None
        point = (timestamp_ms, x, y)
        if self.previous is not None:
            elapsed = timestamp_ms - self.previous[0]
            step = math.hypot(x - self.previous[1], y - self.previous[2])
            if (
                elapsed <= 0
                or elapsed > c.max_gap_ms
                or step / (elapsed / 1000) > c.max_speed_dots_sec
            ):
                # Discontinuities must not contribute a long, artificial motion segment.
                self.reset()
                self.previous = point
                self.samples.append(point)
                return None
        self.previous = point
        if not self.armed:
            if (
                self.quiet is None
                or math.hypot(x - self.quiet[1], y - self.quiet[2])
                > c.still_radius_dots
            ):
                self.quiet = point
            if (
                timestamp_ms >= self.blocked_until
                and timestamp_ms - self.quiet[0] >= c.rearm_still_ms
            ):
                self.armed = True
                self.samples.clear()
                self.samples.append(point)
                self.quiet = None
            return None
        self.samples.append(point)
        while self.samples and timestamp_ms - self.samples[0][0] > c.max_duration_ms:
            self.samples.popleft()
        # Drop a stationary prefix so a swipe after resting is not averaged with idle time.
        if timestamp_ms - self.samples[0][0] >= c.rearm_still_ms and all(
            math.hypot(x - p[1], y - p[2]) <= c.still_radius_dots for p in self.samples
        ):
            self.samples.clear()
            self.samples.append(point)
        if timestamp_ms < self.blocked_until or len(self.samples) < c.min_samples:
            return None
        start = self.samples[0]
        duration = timestamp_ms - start[0]
        dx, dy = x - start[1], y - start[2]
        distance = math.hypot(dx, dy)
        if duration < c.min_duration_ms or distance < c.min_distance_dots:
            return None
        if distance / (duration / 1000) < c.min_speed_dots_sec:
            return None
        if abs(dx) >= c.direction_ratio * abs(dy):
            direction = "right" if dx > 0 else "left"
        elif abs(dy) >= c.direction_ratio * abs(dx):
            direction = "down" if dy > 0 else "up"
        else:
            return None
        samples = list(self.samples)
        path_length = sum(
            math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(samples, samples[1:])
        )
        if path_length <= 0 or distance / path_length < c.min_straightness:
            return None
        self.armed = False
        self.blocked_until = timestamp_ms + c.cooldown_ms
        self.quiet = point
        self.samples.clear()
        return {
            "type": "swipe",
            "direction": direction,
            "captured_at_ms": timestamp_ms,
            "start": {"x": start[1], "y": start[2]},
            "end": {"x": x, "y": y},
            "distance_dots": distance,
            "duration_ms": duration,
        }
