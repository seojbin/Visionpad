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
        # if min(lengths) < 1:
        #     return "unknown", metrics
        bend = _angle(points[m], points[p], points[d])
        # A zero-length segment (bend is then None) counts as folded.
        if min(lengths) == 0 or bend is None:
            folded.append(True)
            extended.append(False)
            metrics.append({"finger": m, "zero_length": True, "folded": True, "extended": False})
            continue
        span = _distance(points[m], points[t]) / palm
        reach = _distance(points[m], points[t]) / sum(lengths)
        # Dorsal fists project the distal joints back over the proximal finger.
        is_folded = span <= 0.65 and bend <= 125 and reach <= 0.75
        # The index finger needs less span and reach than the others to count as extended.
        index = m == 5
        is_extended = (
            span >= (0.5 if index else 0.7)
            and bend >= 150
            and reach >= (0.8 if index else 0.9)
        )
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
    if extended[0] and all(folded[1:]):
        return "pointing", metrics
    if all(extended):
        return "open", metrics
    return "unknown", metrics


def pose_from(model_pose, overhead_pose):
    """Final pose and its source ("overhead" or "model").

    The four-finger overhead rule decides whenever it can. Pointing comes only from that rule,
    which ignores the thumb: the model's Pointing_Up judges the whole hand, thumb included, so a
    model-only "pointing" is reported as "unknown".
    """
    if overhead_pose != "unknown":
        return overhead_pose, "overhead"
    return ("unknown" if model_pose == "pointing" else model_pose), "model"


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
