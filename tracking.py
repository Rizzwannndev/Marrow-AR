from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import math

import cv2
import mediapipe as mp
import numpy as np

ASSETS = Path(__file__).resolve().parent / "assets"
vision = mp.tasks.vision


@dataclass
class Face:
    points: np.ndarray
    rotation: np.ndarray
    scale: float
    jaw: float

    def measurements(self):
        r = self.rotation
        yaw = math.degrees(math.asin(np.clip(r[0, 2], -1, 1)))
        pitch = math.degrees(math.atan2(-r[1, 2], r[2, 2]))
        roll = math.degrees(math.atan2(r[1, 0], r[0, 0]))
        return yaw, pitch, roll, self.jaw


def points(landmarks, w, h):
    return np.array([(p.x*w, p.y*h, p.z*w) for p in landmarks], dtype='f')


def fit_face(result, w, h):
    if not result.face_landmarks or not result.facial_transformation_matrixes:
        return None
    p = points(result.face_landmarks[0], w, h)
    # MediaPipe camera coordinates have Y up, while our mesh has Y down.
    flip = np.diag([1., -1., 1.])
    r = flip @ result.facial_transformation_matrixes[0][:3, :3] @ flip
    width = np.linalg.norm(p[454] - p[234])
    eyes = np.linalg.norm(p[263] - p[33])
    scale = .55 * width / 143 + .45 * eyes / 91
    gap = np.linalg.norm(p[13] - p[14]) / max(scale, .01)
    jaw = float(np.clip((gap - 1.5) / 30, 0, 1))
    return Face(p[:, :2], r, scale, jaw)


class Tracker(ExitStack):
    def __init__(self):
        super().__init__()
        mode = vision.RunningMode.VIDEO
        with ExitStack() as stack:
            self.face = stack.enter_context(vision.FaceLandmarker.create_from_options(
                vision.FaceLandmarkerOptions(
                    mp.tasks.BaseOptions(model_asset_path=str(ASSETS / "face_landmarker.task")),
                    running_mode=mode, output_facial_transformation_matrixes=True)))
            self.hands = stack.enter_context(vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(
                    mp.tasks.BaseOptions(model_asset_path=str(ASSETS / "hand_landmarker.task")),
                    running_mode=mode, num_hands=2, min_hand_presence_confidence=.45)))
            self.pool = stack.enter_context(ThreadPoolExecutor(max_workers=1))
            self.enter_context(stack.pop_all())

    def track(self, frame, timestamp):
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (640, round(640*h/w))) if w > 640 else frame
        image = mp.Image(image_format=mp.ImageFormat.SRGB,
                         data=cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        face = self.pool.submit(self.face.detect_for_video, image, timestamp)
        hands = self.hands.detect_for_video(image, timestamp).hand_landmarks
        return fit_face(face.result(), w, h), [points(hand, w, h) for hand in hands]
