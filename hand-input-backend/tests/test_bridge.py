import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('bridge', Path(__file__).parents[1] / 'visionpad_bridge.py')
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


def test_pointing_pose_survives_bridge_without_click_event():
    message = bridge.convert(dict(tracking='valid', calibrated=True, hand_detected=True,
        camera='running', position=dict(x=10, y=12, dot_x=10, dot_y=12), hand_pose='pointing'))
    assert message['hand_input']['hand_pose'] == 'pointing'
    assert message['pad']['x'] == 10
    assert 'press' not in message and 'gesture' not in message


def test_lost_tracking_has_no_position_for_detail_input():
    message = bridge.convert(dict(tracking='lost', hand_pose='pointing', position=None))
    assert message['pad'] is None
    assert message['tracking_quality'] == 'lost'
