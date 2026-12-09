"""Map learned gesture classes to the application's hand poses."""

import math
from .fist import _angle, _distance

POSES = {"Closed_Fist": "fist", "Pointing_Up": "pointing", "Open_Palm": "open"}


def classify_overhead(points):
    """Projected finger folding for an overhead camera; ignore inferred depth."""
    if len(points) != 21 or any(
        len(p) != 2 or not all(math.isfinite(v) for v in p) for p in points
    ):
        return "unknown", []
    palm = _distance(points[0], points[9])
    width = _distance(points[5], points[17])
    if palm < 12 or not 0.45 <= width / palm <= 2:
        return "unknown", []
    folded, extended, metrics = [], [], []
    for m, p, d, t in [
        (5, 6, 7, 8),
        (9, 10, 11, 12),
        (13, 14, 15, 16),
        (17, 18, 19, 20),
    ]:
        lengths = [_distance(points[a], points[b]) for a, b in [(m, p), (p, d), (d, t)]]
        if min(lengths) < 1:
            # A collapsed joint projects a finger curled straight down under the palm.
            folded.append(True)
            extended.append(False)
            metrics.append(
                {"finger": m, "collapsed": True, "folded": True, "extended": False}
            )
            continue
        bend = _angle(points[m], points[p], points[d])
        span = _distance(points[m], points[t]) / palm
        reach = _distance(points[m], points[t]) / sum(lengths)
        # Dorsal fists project the distal joints back over the proximal finger.
        is_folded = span <= 0.65 and bend <= 125 and reach <= 0.75
        is_extended = span >= 0.7 and bend >= 150 and reach >= 0.9
        folded.append(is_folded)
        extended.append(is_extended)
        metrics.append(
            {
                "finger": m,
                "bend": round(bend, 1),
                "span": round(span, 3),
                "reach": round(reach, 3),
                "folded": is_folded,
                "extended": is_extended,
            }
        )
    if all(folded):
        return "fist", metrics
    # Tightly curled fingers hide their tips and the model guesses them, so they
    # rarely pass the folded test; any finger that is not extended counts as down.
    if extended[0] and not any(extended[1:]):
        return "pointing", metrics
    if all(extended):
        return "open", metrics
    return "unknown", metrics


def classify_gesture(categories, threshold):
    # Keep competing classes (including None); an allowlist would hide rejection.
    valid = [c for c in categories if math.isfinite(c.score) and 0 <= c.score <= 1]
    if not valid:
        return "unknown", "None", 0.0
    best = max(valid, key=lambda c: c.score)
    pose = (
        POSES.get(best.category_name, "unknown")
        if best.score >= threshold
        else "unknown"
    )
    return pose, best.category_name, float(best.score)
