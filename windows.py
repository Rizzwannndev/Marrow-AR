"""Scan windows in camera pixels. Both the mouse and the pinch use the same drag."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QLineF


class Scans:
    def __init__(self, width, height):
        self.bounds = QRectF(0, 0, width, height)
        self.boxes = []
        self.cursor = None
        self.mouse = False
        self.missing = 0
        self.open_frames = 0
        self.original = None

    def add(self, rect):
        self.boxes = self.boxes[-2:] + [rect]

    def begin(self, point, mouse=False):
        self.mouse = mouse
        self.anchor = self.cursor = point
        self.original = None
        self.previous = self.boxes.copy()
        for box in reversed(self.boxes):
            corners = (box.topLeft(), box.topRight(), box.bottomRight(), box.bottomLeft())
            for i, corner in enumerate(corners):
                if QLineF(point, corner).length() < self.bounds.width()*.02:
                    self.anchor = corners[(i+2) % 4]
                    self.boxes.remove(box)
                    self.add(box)
                    return
            if box.contains(point):
                self.original = box
                self.boxes.remove(box)
                self.add(box)
                return
        self.add(QRectF(point, point))

    def drag(self, point):
        self.cursor = point
        if self.original is None:
            self.boxes[-1] = QRectF(self.anchor, point).normalized().intersected(self.bounds)
        else:
            box = self.original.translated(point-self.anchor)
            box.moveLeft(max(0, min(box.x(), self.bounds.width()-box.width())))
            box.moveTop(max(0, min(box.y(), self.bounds.height()-box.height())))
            self.boxes[-1] = box

    def finish(self, cancel=False):
        if self.cursor is not None:
            last = self.boxes[-1]
            if cancel or min(last.width(), last.height()) < self.bounds.width()*.025:
                self.boxes = self.previous
        self.cursor = None
        self.mouse = False
        self.missing = 0
        self.open_frames = 0

    def track(self, hands):
        if self.mouse:
            return
        closest = None
        distance = float('inf')
        for p in hands:
            span = max(1, np.linalg.norm(p[0]-p[9]))
            gap = np.linalg.norm(p[4, :2]-p[8, :2]) / span
            point = QPointF(*((p[4, :2]+p[8, :2])*.5))
            if self.cursor is None:
                if gap < .30 and self.bounds.contains(point):
                    self.begin(point)
                    return
            else:
                d = QLineF(point, self.cursor).length()
                reach = .34 if self.missing or self.open_frames else .22
                if d < distance and d < self.bounds.width()*reach:
                    closest, distance = (gap, point), d

        if self.cursor is None:
            return
        if closest is None:
            self.missing += 1
            if self.missing >= 3:
                self.finish()
            return
        self.missing = 0
        gap, point = closest
        if gap > .55:
            # A single occluded fingertip can look like an open hand.
            self.open_frames += 1
            if self.open_frames >= 2:
                self.finish()
        else:
            self.open_frames = 0
            weight = .35 if distance < self.bounds.width()*.012 else .83
            self.drag(self.cursor + (point-self.cursor)*weight)
