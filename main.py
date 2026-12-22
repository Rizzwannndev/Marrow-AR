"""X Ray — live augmented-reality scan windows for Windows."""
import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QSize
from PySide6.QtGui import QIcon, QPainter, QPainterPath, QPixmap, QColor, QPen, QShortcut, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLabel, QHBoxLayout, QFileDialog

from camera import Camera
from overlay import paint
from windows import Scans

PATHS = {
    'scan': 'M3 8V4Q3 3 4 3H8 M16 3H20Q21 3 21 4V8 M21 16V20Q21 21 20 21H16 M8 21H4Q3 21 3 20V16 M1 12H23 M8 10L11 6 M10 18L16 14 M14 10L16 7',
    'add': 'M6 3H18Q21 3 21 6V18Q21 21 18 21H6Q3 21 3 18V6Q3 3 6 3Z M8 12H16 M12 8V16',
    'undo': 'M9 4L3 10L9 16 M3 10H15A6 6 0 0 1 15 22H13',
    'clear': 'M3 6H21 M9 6V3H15V6 M5 6L6 20Q6 21 8 21H16Q18 21 18 20L19 6 M10 10V17 M14 10V17',
    'full': 'M3 9V4H8 M16 4H21V9 M21 15V20H16 M8 20H3V15',
    'exit': 'M8 3V9H2 M22 9H16V3 M16 21V15H22 M2 15H8V21',
    'help': 'M21.5 12A9.5 9.5 0 1 1 2.5 12A9.5 9.5 0 1 1 21.5 12 M9 9A3 3 0 1 1 13 12Q12 12.5 12 14 M12 17V17.2',
    'min': 'M5 12H19',
    'close': 'M6 6L18 18 M6 18L18 6',
}


def icon(key, color='#f5f0fa'):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
      <path d="{PATHS[key]}" stroke="{color}" stroke-width="1.65" fill="none"
       stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pixmap)


def panel(parent):
    bar = QWidget(parent)
    bar.setObjectName('panel')
    layout = QHBoxLayout(bar)
    layout.setContentsMargins(6, 5, 6, 5)
    layout.setSpacing(3)
    return bar


def button(bar, name, description, action):
    b = QPushButton(icon(name), '')
    b.setObjectName(name)
    b.setToolTip(description)
    b.setAccessibleName(description)
    b.setFixedSize(44, 44)
    b.setIconSize(QSize(20, 20))
    b.clicked.connect(action)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    bar.layout().addWidget(b)
    return b


class Window(QWidget):
    def __init__(self, camera_index):
        super().__init__(None, Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle('X Ray')
        self.setWindowIcon(icon('scan', '#dfcaff'))
        self.art = QPixmap(str(Path(__file__).parent / 'assets' / 'scan.png'))
        self.setMinimumSize(480, 320)
        self.setMouseTracking(True)
        self.setStyleSheet("""
            QWidget { color: #fff8ff; font: 14px "Segoe UI"; }
            #panel, #note { background: rgba(31, 27, 36, 232); border-radius: 16px;
                           border: 1px solid rgba(236, 222, 255, 44); }
            #note { padding: 9px 16px; border-radius: 12px; }
            #brand { font: 600 15px "Segoe UI"; padding: 0 12px 0 5px; }
            #title { font: 600 23px "Segoe UI"; }
            #status { color: #cec7d9; }
            QPushButton { border: 2px solid transparent; border-radius: 11px; }
            QPushButton:hover, QPushButton:checked { background: #514859; }
            QPushButton:pressed { background: #746185; }
            QPushButton:focus { border-color: #ddc2ff; }
            QPushButton#close:hover { background: #b53752; }
            QPushButton#retry { background: #e3d2fd; color: #211e26; font-weight: 600; }
            QPushButton#retry:hover { background: #f1eaff; }
            QPushButton#retry:focus { border-color: #977abb; }
            QPushButton#file { border: 1px solid #70677b; }
            QPushButton#file:focus { border: 2px solid #ddc2ff; }
            QToolTip { background: #211e26; color: white; padding: 4px; border: 0; }
        """)
        self.video = self.face = self.light = None
        self.scans = Scans(1280, 720)
        self.camera = Camera(camera_index)
        self.camera.ready.connect(self.receive)
        self.camera.failed.connect(self.error)
        self.title = QLabel(self)
        self.title.setObjectName('title')
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status = QLabel(self)
        self.status.setObjectName('status')
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.retry = QPushButton('Retry camera', self)
        self.retry.setObjectName('retry')
        self.retry.setFixedSize(124, 44)
        self.retry.clicked.connect(lambda: self.start())
        self.retry.hide()
        self.file = QPushButton('Open video', self)
        self.file.setObjectName('file')
        self.file.setFixedSize(124, 44)
        self.file.clicked.connect(self.choose_file)
        self.file.hide()
        self.chrome = panel(self)
        button(self.chrome, 'min', 'Minimize', self.showMinimized)
        button(self.chrome, 'close', 'Close  ·  Alt+F4', self.close)
        self.bar = panel(self)
        mark = QLabel()
        mark.setPixmap(self.windowIcon().pixmap(24, 24))
        mark.setContentsMargins(10, 0, 0, 0)
        self.bar.layout().addWidget(mark)
        brand = QLabel('X-ray')
        brand.setObjectName('brand')
        self.bar.layout().addWidget(brand)
        for name, label, action in [('add', 'Add centered window  ·  Space', self.add),
                                    ('undo', 'Remove latest window  ·  Backspace', self.undo),
                                    ('clear', 'Clear windows  ·  C', self.clear),
                                    ('help', 'Gesture guide  ·  H', self.guide),
                                    ('full', 'Full screen  ·  F', self.full)]:
            if name in ('add', 'help'):
                line = QWidget()
                line.setFixedSize(1, 23)
                line.setStyleSheet('background: #62576b')
                self.bar.layout().addWidget(line)
            control = button(self.bar, name, label, action)
            if name == 'help':
                self.help = control
                control.setCheckable(True)
            if name == 'full':
                self.expand = control
        self.note = QLabel(self)
        self.note.setObjectName('note')
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.note.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.note.hide()
        self.bar.hide()
        for key, action in [('Space', self.add), ('Backspace', self.undo), ('C', self.clear),
                            ('F', self.full), ('F11', self.full), ('H', self.help.click),
                            ('Esc', self.escape)]:
            QShortcut(key, self, activated=action)
        screen = self.screen().availableGeometry()
        w = min(1280, int(screen.width()*.84), int(screen.height()*1.45))
        self.resize(w, round(w*9/16))
        self.move(screen.center()-self.rect().center())

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open video', '', 'Videos (*.mp4 *.mov *.avi *.mkv)')
        if path:
            self.start(path)

    def start(self, path=None):
        if self.camera.isRunning():
            return
        self.retry.hide()
        self.file.hide()
        self.camera.video_path = path
        self.title.setText('Opening video…' if path else 'Opening camera…')
        self.status.clear()
        self.camera.start()

    def error(self, message):
        self.video = None
        title, _, detail = message.partition('\n')
        self.title.setText(title)
        self.title.show()
        self.status.setText(detail)
        self.status.show()
        self.retry.show()
        self.file.show()
        self.bar.hide()
        self.note.hide()
        self.update()

    def receive(self, image, face, hands, light):
        if self.video is None:
            self.title.hide()
            self.status.hide()
            self.bar.show()
            self.scans = Scans(image.width(), image.height())
            self.help.setChecked(False)
            self.note.setText('Pinch and drag to draw a window. Release to set it.')
            self.note.show()
            self.position_controls()
        self.video, self.face, self.light = image, face, light
        self.scans.track(hands)
        self.refresh()

    def refresh(self):
        self.camera.scanning = bool(self.scans.boxes)
        if self.camera.scanning and not self.help.isChecked():
            self.note.hide()
        self.update()

    def add(self):
        if self.video is None:
            return
        self.scans.finish()
        size = self.video.height()*.55
        box = QRectF(0, 0, size, size)
        box.moveCenter(self.scans.bounds.center())
        self.scans.add(box)
        self.refresh()

    def undo(self):
        self.scans.finish()
        if self.scans.boxes:
            self.scans.boxes.pop()
        self.refresh()

    def clear(self):
        self.scans.finish()
        self.scans.boxes.clear()
        self.refresh()

    def guide(self):
        self.note.setText('Pinch thumb and index finger, then drag to draw.\n'
                          'Pinch inside to move or at a corner to resize.\n'
                          'Mouse drags work too. Keep up to three windows.\n'
                          'Space adds one. Backspace removes it. C clears all.')
        self.note.setVisible(self.help.isChecked() and self.video is not None)
        self.position_controls()

    def full(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.chrome.setVisible(not self.isFullScreen())
        self.expand.setIcon(icon('exit' if self.isFullScreen() else 'full'))
        self.expand.setAccessibleName('Exit full screen' if self.isFullScreen() else 'Full screen')
        self.expand.setToolTip(self.expand.accessibleName()+'  ·  F')

    def escape(self):
        if self.scans.cursor is not None:
            self.scans.finish(cancel=True)
        elif self.note.isVisible():
            self.help.setChecked(False)
            self.note.hide()
        elif self.isFullScreen():
            self.full()
        else:
            self.close()
        self.refresh()

    def position_controls(self):
        w, h = self.width(), self.height()
        baseline = round(.61*h)
        self.title.setGeometry(16, baseline-26, w-32, 34)
        self.status.setGeometry(20, baseline+8, w-40, 46)
        self.retry.move(w//2-130, baseline+61)
        self.file.move(w//2+6, baseline+61)
        for widget in (self.chrome, self.bar, self.note):
            widget.adjustSize()
        self.chrome.move(w-self.chrome.width()-14, 14)
        self.bar.move((w-self.bar.width())//2, h-self.bar.height()-18)
        self.note.move((w-self.note.width())//2, self.bar.y()-self.note.height()-10)

    def resizeEvent(self, event):
        self.position_controls()

    def viewport(self):
        bounds = self.scans.bounds
        factor = min(self.width()/bounds.width(), self.height()/bounds.height())
        origin = (QPointF(self.width(), self.height())-bounds.bottomRight()*factor)*.5
        return origin, factor

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        outline = QPainterPath()
        radius = 0 if self.isFullScreen() else 22
        outline.addRoundedRect(rect, radius, radius)
        p.fillPath(outline, QColor('#17141d'))
        if self.video is not None:
            p.save()
            p.setClipPath(outline)
            origin, scale = self.viewport()
            p.translate(origin)
            p.scale(scale, scale)
            p.setClipRect(self.scans.bounds, Qt.ClipOperation.IntersectClip)
            paint(p, self.video, self.face, self.light, self.scans)
            p.restore()
        else:
            center = QPointF(self.width()/2, self.height()*.33)
            wash = QRadialGradient(center, self.height()*.75)
            wash.setColorAt(0, QColor('#3d334c'))
            wash.setColorAt(1, QColor('#17141d'))
            p.fillPath(outline, wash)
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.translate(center)
            scale = min((self.height()-80)/900, self.width()/1200)
            p.scale(scale, scale)
            p.drawPixmap(-640, -333, self.art)
            p.restore()
        if radius:
            p.setPen(QPen(QColor(250, 240, 255, 76), 1.6))
            p.drawPath(outline)
        p.end()

    def edges(self, pt):
        edges = Qt.Edge(0)
        if not self.isFullScreen():
            if pt.x() < 8:
                edges |= Qt.Edge.LeftEdge
            if pt.x() > self.width()-8:
                edges |= Qt.Edge.RightEdge
            if pt.y() < 8:
                edges |= Qt.Edge.TopEdge
            if pt.y() > self.height()-8:
                edges |= Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        if self.edges(pos):
            self.windowHandle().startSystemResize(self.edges(pos))
        elif pos.y() < 54 and not self.isFullScreen():
            self.windowHandle().startSystemMove()
        elif self.video is not None:
            origin, scale = self.viewport()
            point = (pos-origin)/scale
            if self.scans.bounds.contains(point):
                self.scans.finish()
                self.scans.begin(point, mouse=True)
                self.refresh()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self.scans.mouse:
            origin, scale = self.viewport()
            self.scans.drag((pos-origin)/scale)
            self.refresh()
            return
        edge = self.edges(pos)
        cursor = Qt.CursorShape
        if edge in (Qt.Edge.TopEdge, Qt.Edge.BottomEdge):
            self.setCursor(cursor.SizeVerCursor)
        elif edge in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge):
            self.setCursor(cursor.SizeHorCursor)
        elif edge:
            diagonal = edge in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
            self.setCursor(cursor.SizeFDiagCursor if diagonal else cursor.SizeBDiagCursor)
        elif pos.y() < 54 and not self.isFullScreen():
            self.setCursor(cursor.SizeAllCursor)
        else:
            self.setCursor(cursor.CrossCursor)

    def mouseReleaseEvent(self, event):
        if self.scans.mouse:
            self.scans.finish()
            self.refresh()

    def closeEvent(self, event):
        self.camera.requestInterruption()
        if self.camera.isRunning():
            event.ignore()
            self.hide()
            self.camera.finished.connect(self.close)
            if not self.camera.isRunning():
                QTimer.singleShot(0, self.close)
        else:
            event.accept()
            QApplication.quit()


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--camera', type=int, default=0, help='Camera index, starting at 0')
    args.add_argument('--video', help='Process a local video instead of using the webcam')
    app = QApplication(sys.argv)
    options = args.parse_args()
    window = Window(options.camera)
    window.show()
    window.start(options.video)
    sys.exit(app.exec())
