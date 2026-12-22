"""Local regression checks. No test opens the camera."""
from contextlib import closing
from pathlib import Path
import unittest

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from anatomy import Anatomy
from main import Window
from overlay import paint, projection
from tracking import Tracker
from windows import Scans


def hand(x, y, gap=15):
    p = np.zeros((21, 3))
    p[9, 1] = 100
    p[4, :2] = (x-gap/2, y)
    p[8, :2] = (x+gap/2, y)
    return p


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.s = Scans(1000, 600)

    def test_pinch_occlusion_release_move_resize(self):
        s = self.s
        s.track([hand(100, 100)])
        s.track([hand(200, 180, 90)])
        s.track([hand(300, 280)])
        s.track([hand(310, 300, 90)])
        s.track([hand(310, 300, 90)])
        self.assertIsNone(s.cursor)
        self.assertEqual(s.boxes[0].topLeft(), QPointF(100, 100))
        size = s.boxes[0].size()
        s.track([hand(170, 160)])
        s.track([hand(260, 230)])
        for _ in range(3):
            s.track([])
        self.assertEqual(len(s.boxes), 1)
        self.assertGreater(s.boxes[0].x(), 150)
        self.assertEqual(size, s.boxes[0].size())
        s.begin(s.boxes[0].bottomRight(), mouse=True)
        s.drag(QPointF(1100, 800))
        s.finish()
        self.assertEqual(s.boxes[0].bottomRight(), QPointF(1000, 600))

    def test_max_three_and_cancel(self):
        for x in (0, 110, 220):
            self.s.add(QRectF(x, 0, 100, 100))
        self.s.begin(QPointF(700, 200))
        self.s.finish()
        self.assertEqual(self.s.boxes[0].x(), 0)
        self.s.begin(QPointF(700, 200))
        self.s.drag(QPointF(550, 100))
        self.s.finish()
        self.assertEqual(len(self.s.boxes), 3)
        self.assertEqual(self.s.boxes[0].x(), 110)
        self.assertEqual(self.s.boxes[-1], QRectF(550, 100, 150, 100))


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_mask_and_window_controls(self):
        w = Window(0)
        blank = QImage(1280, 720, QImage.Format.Format_RGB32)
        blank.fill(0)
        light = projection(np.full((720, 1280), 180, np.uint8))
        w.receive(blank, None, [], light)
        w.add()
        w.scans.add(QRectF(380, 120, 350, 400))
        out = blank.copy()
        with QPainter(out) as painter:
            paint(painter, blank, None, light, w.scans)
        self.assertEqual(out.pixelColor(200, 300).red(), 0)
        self.assertGreater(out.pixelColor(620, 300).red(), 150)
        self.assertEqual(out.pixelColor(620, 300), out.pixelColor(405, 300))
        w.undo()
        self.assertEqual(len(w.scans.boxes), 1)
        w.clear()
        self.assertFalse(w.scans.boxes)
        w.resize(480, 320)
        self.assertEqual(w.grab().toImage().pixelColor(0, 0).alpha(), 0)
        w.close()

    def test_reference_tracking_and_jaw(self):
        if not Path(__file__).with_name('Inspo.mp4').exists():
            self.skipTest('reference video is not part of the repository')
        clip = cv2.VideoCapture(str(Path(__file__).with_name('Inspo.mp4')))
        try:
            ok, frame = clip.read()
            self.assertTrue(ok)
            with Tracker() as tracker, closing(Anatomy(1280, 720)) as model:
                face, hands = tracker.track(frame, 0)
                self.assertIsNotNone(face)
                self.assertTrue(hands)
                closed = model.render(face, hands)
                self.assertGreater(closed[210:480, 380:550].max(), 180)
                self.assertGreater(closed[190:450, 680:850].max(), 120)
                face.jaw = 1.
                opened = model.render(face, hands)
                self.assertGreater(np.count_nonzero(closed[395:555] != opened[395:555]), 500)
                np.testing.assert_array_equal(closed[:260], opened[:260])
        finally:
            clip.release()


if __name__ == '__main__':
    unittest.main()
