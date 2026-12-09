from types import SimpleNamespace

import pytest

from hand_input.pose import classify_gesture


def category(name, score):
    return SimpleNamespace(category_name=name, score=score)


@pytest.mark.parametrize(
    "name,pose",
    [("Closed_Fist", "fist"), ("Pointing_Up", "pointing"), ("Open_Palm", "open")],
)
def test_model_pose_mapping(name, pose):
    assert classify_gesture([category(name, 0.9)], 0.6) == (pose, name, 0.9)


def test_low_confidence_background_and_other_gestures_are_rejected():
    for categories in [
        [],
        [category("Closed_Fist", 0.4)],
        [category("None", 0.9), category("Closed_Fist", 0.7)],
        [category("Victory", 0.95)],
        [category("Closed_Fist", float("nan"))],
    ]:
        assert classify_gesture(categories, 0.6)[0] == "unknown"


from hand_input.pose import classify_overhead


def overhead_hand(extended=()):
    points = [(0.0, 0.0)] * 21
    for m, x in [(5, -30), (9, 0), (13, 20), (17, 40)]:
        points[m] = (x, -70)
        points[m + 1] = (x, -100)
        points[m + 2] = (x, -120) if m in extended else (x + 5, -90)
        points[m + 3] = (x, -145) if m in extended else (x + 8, -78)
    return points


@pytest.mark.parametrize(
    "fingers,expected",
    [
        ((), "fist"),
        ((5,), "pointing"),
        ((5, 9), "unknown"),
        ((9,), "unknown"),
        ((5, 9, 13, 17), "open"),
    ],
)
def test_overhead_folding_rotation_and_scale(fingers, expected):
    points = overhead_hand(fingers)
    for hand in [points, [(2 * y + 300, -2 * x + 200) for x, y in points]]:
        assert classify_overhead(hand)[0] == expected


def test_overhead_rejects_small_and_edge_on_hands():
    assert (
        classify_overhead([(x * 0.02, y * 0.02) for x, y in overhead_hand()])[0]
        == "unknown"
    )
    assert (
        classify_overhead([(x * 0.01, y) for x, y in overhead_hand()])[0] == "unknown"
    )
    assert classify_overhead([(0, 0)] * 21)[0] == "unknown"


from hand_input.pose import pose_from


def test_pointing_comes_only_from_the_four_finger_rule():
    """The thumb is ignored: the model's Pointing_Up (whole hand) never decides pointing."""
    assert pose_from("pointing", "unknown") == ("unknown", "model")
    assert pose_from("fist", "pointing") == ("pointing", "overhead")
    assert pose_from("fist", "unknown") == ("fist", "model")
    assert pose_from("open", "unknown") == ("open", "model")


def test_pointing_ignores_the_thumb_position():
    for thumb in [(-60.0, -40.0), (-90.0, -110.0), (10.0, -20.0)]:   # tucked, stretched, across the palm
        points = overhead_hand((5,))
        for i in range(1, 5):
            points[i] = (thumb[0] * i / 4, thumb[1] * i / 4)
        assert classify_overhead(points)[0] == "pointing"
