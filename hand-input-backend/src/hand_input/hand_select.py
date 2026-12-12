"""Which detected hand drives the pad position, and holding it through short dropouts."""

from dataclasses import dataclass
import math

from .settings import TrackingSettings


@dataclass
class Hand:
    label: str  # "left" or "right", after swap_handedness
    score: float
    tip: tuple[float, float]  # camera pixels
    palm: tuple[float, float]
    pose: str


class HandSelector:
    """Pick the hand to track: the one already followed, else the nearest to the pad.

    `distance(point)` returns how far a camera point is outside the pad region.
    """

    def __init__(self, settings: TrackingSettings):
        self.settings = settings
        self.reset()

    def reset(self):
        self.hand = None  # preferred hand the current track belongs to
        self.last_tip = None
        self.last_ms = None

    def _recent(self, now_ms):
        return self.last_tip is not None and now_ms - self.last_ms <= max(
            self.settings.hold_ms, 100
        )

    def choose(self, hands: list[Hand], distance, now_ms: float):
        """Return (hand or None, reason or None)."""
        s = self.settings
        if self.hand != s.preferred_hand:
            # Switched left/right: never carry the old track over.
            self.reset()
            self.hand = s.preferred_hand
        hands = [h for h in hands if all(math.isfinite(c) for c in h.tip)]
        chosen = None
        if hands and self._recent(now_ms):
            # Same hand as before, even if its left/right label flickers.
            nearest = min(hands, key=lambda h: math.dist(h.tip, self.last_tip))
            if math.dist(nearest.tip, self.last_tip) <= s.continuity_px:
                chosen = nearest
        if chosen is None:
            eligible = [
                h
                for h in hands
                if h.label == s.preferred_hand and h.score >= s.min_handedness_score
            ]
            if not eligible:
                return None, "preferred_hand_not_found"
            chosen = min(eligible, key=lambda h: distance(h.tip))
        self.last_tip, self.last_ms = chosen.tip, now_ms
        return chosen, None
