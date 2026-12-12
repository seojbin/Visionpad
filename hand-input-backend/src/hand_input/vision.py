from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np

from .geometry import PadMapper
from .settings import Settings
from .pose import classify_gesture, classify_overhead, pose_from
from .hand_select import Hand, HandSelector


class VisionTracker:
    def __init__(self, settings: Settings):
        self.settings = settings
        dictionary = cv2.aruco.getPredefinedDictionary(
            getattr(cv2.aruco, settings.calibration.dictionary)
        )
        self.detector = cv2.aruco.ArucoDetector(
            dictionary, cv2.aruco.DetectorParameters()
        )
        self.mapper = PadMapper(settings.calibration, settings.pad)
        model = Path(settings.tracking.gesture_model_path)
        if not model.is_file():
            raise FileNotFoundError(
                f"Hand model not found: {model}. Run python -m hand_input.setup_assets"
            )
        self.landmarker = mp.tasks.vision.GestureRecognizer.create_from_options(
            mp.tasks.vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO,
                num_hands=settings.tracking.max_hands,
                min_hand_detection_confidence=settings.tracking.min_detection_confidence,
                min_tracking_confidence=settings.tracking.min_tracking_confidence,
            )
        )
        self.last_timestamp = -1
        self.selector = HandSelector(settings.tracking)
        self.held = None

    def close(self):
        self.landmarker.close()

    def process(self, frame, timestamp_ms: int):
        # Detectors see the original, unannotated and unmirrored frame.
        corners, ids, _ = self.detector.detectMarkers(frame)
        markers = (
            {}
            if ids is None
            else {int(i): c.reshape(4, 2) for i, c in zip(ids.flatten(), corners)}
        )
        self.mapper.update(markers)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        timestamp_ms = max(timestamp_ms, self.last_timestamp + 1)
        self.last_timestamp = timestamp_ms
        result = self.landmarker.recognize_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms
        )
        display = frame.copy()
        if ids is not None:
            cv2.aruco.drawDetectedMarkers(display, corners, ids)
        quad = self.mapper.active_quad()
        if quad is not None:
            cv2.polylines(display, [np.int32(quad)], True, (0, 220, 0), 2)
        height, width = frame.shape[:2]
        tracking = self.settings.tracking
        hands, labels = [], []
        for hand_index, (landmarks, categories) in enumerate(
            zip(result.hand_landmarks, result.handedness)
        ):
            category = categories[0]
            label = category.category_name
            if tracking.swap_handedness:
                label = {"Left": "Right", "Right": "Left"}.get(label, label)
            tip = (landmarks[8].x * width, landmarks[8].y * height)
            gestures = (
                result.gestures[hand_index] if hand_index < len(result.gestures) else []
            )
            pose, gesture_name, gesture_score = classify_gesture(
                gestures, tracking.min_gesture_score
            )
            overhead_pose, metrics = classify_overhead(
                [(p.x * width, p.y * height) for p in landmarks]
            )
            pose, source = pose_from(pose, overhead_pose)
            labels.append(
                {
                    "label": label,
                    "score": float(category.score),
                    "gesture": gesture_name,
                    "gesture_score": gesture_score,
                    "pose": pose,
                    "pose_source": source,
                    "finger_metrics": metrics,
                    "selected": False,
                }
            )
            palm = tuple(
                sum(getattr(landmarks[i], axis) for i in (0, 5, 9, 13, 17)) / 5 * scale
                for axis, scale in [("x", width), ("y", height)]
            )
            hands.append(Hand(label.lower(), float(category.score), tip, palm, pose))
        if self.mapper.matrix is None:
            chosen, reason = None, self.mapper.reason
        else:
            chosen, reason = self.selector.choose(
                hands, self.mapper.region_distance, timestamp_ms
            )
        position = palm_position = None
        if chosen is not None:
            labels[hands.index(chosen)]["selected"] = True
            position = self.mapper.map_point(chosen.tip, tracking.edge_margin)
            palm_position = self.mapper.map_point(chosen.palm, tracking.edge_margin)
            if position is None:
                reason = "outside_pad"
        if position is not None:
            self.held = {
                "position": position,
                "palm": palm_position,
                "pose": chosen.pose,
                "tip": chosen.tip,
                "at_ms": timestamp_ms,
                "hand": tracking.preferred_hand,
                "version": self.mapper.version,
            }
            tip, pose = chosen.tip, chosen.pose
        elif (
            self.held is not None
            and self.mapper.matrix is not None
            and self.held["hand"] == tracking.preferred_hand
            and self.held["version"] == self.mapper.version
            and timestamp_ms - self.held["at_ms"] <= tracking.hold_ms
        ):
            # Bridge a few lost frames instead of dropping the cursor.
            h = self.held
            position, palm_position, pose, tip = (
                h["position"],
                h["palm"],
                h["pose"],
                h["tip"],
            )
            reason = "holding_last_position"
        else:
            self.held = None
            tip, pose = None, "unknown"
        for hand, info in zip(hands, labels):
            if not all(np.isfinite(hand.tip)):
                continue
            p = tuple(int(round(a)) for a in hand.tip)
            color = (0, 200, 255) if info["selected"] else (255, 180, 0)
            cv2.circle(display, p, 9 if info["selected"] else 6, color, -1)
            cv2.putText(
                display,
                f"{'* ' if info['selected'] else ''}{info['label']} / {info['pose']} ({info['pose_source']})",
                (p[0] + 10, p[1] - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2,
            )
        if position is not None and reason != "holding_last_position":
            reason = None
        text = (
            f"XY: {position['x']:.2f}, {position['y']:.2f}"
            if position
            else f"No position: {reason}"
        )
        cv2.putText(
            display, text, (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2
        )
        return {
            "position": position,
            "camera_position": {"x": tip[0], "y": tip[1]} if tip else None,
            "hand_detected": tip is not None,
            "palm_position": palm_position,
            "hand_pose": pose,
            "tracked_hand": tracking.preferred_hand,
            "detected_hands": labels,
            "marker_ids": sorted(markers),
            "calibrated": self.mapper.matrix is not None,
            "calibration_status": self.mapper.reason,
            "calibration_version": self.mapper.version,
            "tracking": "valid" if position else "lost",
            "reason": reason,
        }, display
