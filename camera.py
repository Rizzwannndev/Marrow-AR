import time
import traceback
from contextlib import closing

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from overlay import projection


class Camera(QThread):
    ready = Signal(object, object, object, object)
    failed = Signal(str)

    def __init__(self, index):
        super().__init__()
        self.index = index
        self.video_path = None
        self.scanning = False

    def run(self):
        cap = None
        try:
            from anatomy import Anatomy
            from tracking import Tracker
            if self.video_path:
                cap = cv2.VideoCapture(self.video_path)
                ok, frame = cap.read()
                if not ok:
                    self.failed.emit("Can’t read this video\nChoose a local MP4, MOV or AVI file.")
                    return
                fps = cap.get(cv2.CAP_PROP_FPS) or 30
                period = 1 / max(1, min(120, fps))
            else:
                for backend in (cv2.CAP_DSHOW, cv2.CAP_ANY):
                    if self.isInterruptionRequested():
                        return
                    cap = cv2.VideoCapture(self.index, backend)
                    if cap.isOpened():
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                        ok, frame = cap.read()
                        if ok:
                            break
                    cap.release()
                else:
                    self.failed.emit("Camera unavailable\nConnect a webcam or start your virtual camera.")
                    return

            h, w = frame.shape[:2]
            ratio = min(1280/w, 720/h, 1)
            h, w = round(h*ratio), round(w*ratio)
            if min(h, w) < 32:
                raise ValueError("Video resolution is too small.")
            with Tracker() as tracker, closing(Anatomy(w, h)) as renderer:
                while not self.isInterruptionRequested():
                    if frame.shape[:2] != (h, w):
                        frame = cv2.resize(frame, (w, h))
                    if not self.video_path:
                        frame = cv2.flip(frame, 1)
                    timestamp = time.monotonic_ns() // 1_000_000
                    face, hands = tracker.track(frame, timestamp)
                    light = None
                    if self.scanning and (face or hands):
                        light = projection(renderer.render(face, hands))
                    image = QImage(frame.data, w, h, frame.strides[0], QImage.Format.Format_BGR888)
                    self.ready.emit(image.copy(), face, hands, light)
                    if self.video_path:
                        remaining = period - (time.monotonic() - timestamp/1000)
                        if remaining > 0:
                            time.sleep(remaining)
                        else:
                            for _ in range(min(5, int(-remaining/period + .5))):
                                if not cap.grab():
                                    break
                    ok, frame = cap.read()
                    if not ok and self.video_path:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ok, frame = cap.read()
                        if not ok:
                            self.failed.emit("Playback stopped\nChoose another video.")
                            return
                    if not ok:
                        self.failed.emit("Camera disconnected\nReconnect your camera and try again.")
                        return
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(f"Couldn’t start tracking\n{exc}")
        finally:
            if cap is not None:
                cap.release()
