import math
from PySide6.QtCore import Qt, QPointF, QRectF, QLineF
from PySide6.QtGui import QColor, QPen, QPainter, QPainterPath, QImage, QFont, qRgb

PEARL = QColor('#fff4ff')
GUIDE = QColor(255, 242, 255, 144)
TICK = QColor(245, 232, 255, 102)
# Screen blend keeps skin and hair visible through the illuminated bone.
PALETTE = [qRgb(min(255, round(i*1.08)), i, min(255, round(i*1.36))) for i in range(256)]


def projection(light):
    h, w = light.shape
    image = QImage(light.data, w, h, w, QImage.Format.Format_Indexed8)
    image.setColorTable(PALETTE)
    return image.copy()


def markers(p, face):
    pts = face.points
    forehead, nose, chin, left, right, lip1, lip2 = [
        QPointF(*pts[i]) for i in (9, 1, 152, 234, 454, 61, 291)]
    eye1, eye2 = [QPointF(*pts[i]) for i in (468, 473)]
    axis = chin-forehead
    p.setPen(QPen(TICK, .85, Qt.PenStyle.DashLine))
    p.drawLine(forehead-axis*.68, forehead)
    p.drawLine(chin, chin+axis*.38)
    p.setPen(QPen(GUIDE, .8))
    p.drawLines([QLineF(eye1, eye2), QLineF(lip1, lip2), QLineF(forehead, nose),
                 QLineF(nose, chin)])
    for point in (forehead, nose, chin, left, right, lip1, lip2, eye1, eye2):
        rect = QRectF(point.x()-3.6, point.y()-3.6, 7.2, 7.2)
        p.setPen(QPen(QColor(32, 16, 44, 95), 2.6))
        p.drawRect(rect)
        p.setPen(QPen(PEARL, 1.25))
        p.drawRect(rect)


def frame(p, r):
    x, y, w, h = r.getRect()
    if w < 1 or h < 1:
        return
    p.setPen(QPen(GUIDE, .85))
    p.drawRect(r)
    ticks = []
    for i in range(1, math.ceil(w/12)):
        length = 8 if i % 5 == 0 else 3
        a = x+i*12
        ticks.extend([QLineF(a,y,a,y+length), QLineF(a,y+h,a,y+h-length)])
    for i in range(1, math.ceil(h/12)):
        length = 8 if i % 5 == 0 else 3
        b = y+i*12
        ticks.extend([QLineF(x,b,x+length,b), QLineF(x+w,b,x+w-length,b)])
    p.setPen(QPen(TICK, .8))
    p.drawLines(ticks)
    corners = []
    length = min(21, w*.27+3, h*.27+3)
    for a, dx in ((x-7, 1), (x+w+7, -1)):
        for b, dy in ((y-7, 1), (y+h+7, -1)):
            corners.extend([QLineF(a,b,a+dx*length,b), QLineF(a,b,a,b+dy*length)])
    p.setPen(QPen(QColor(35, 22, 57, 110), 4))
    p.drawLines(corners)
    p.setPen(QPen(PEARL, 2.3))
    p.drawLines(corners)


def readout(p, rect, face, bounds, unit):
    x = rect.right()+16
    if x+100 > bounds.width():
        x = max(8, rect.left()-111)
    y = min(rect.top()+10, bounds.height()-103)
    font = QFont('Consolas')
    font.setPixelSize(11)
    p.setFont(font)
    values = ['–']*5
    if face:
        yaw, pitch, roll, jaw = face.measurements()
        # Estimate for a 90-degree horizontal field of view, uncalibrated.
        cm = bounds.width() / (20*unit*max(.01, face.scale))
        values = [f'{-yaw:+05.1f}', f'{-pitch:+05.1f}', f'{roll:+05.1f}',
                  f'{jaw:.0%}', f'{cm:.0f} CM']
    values.append(f'{rect.width()/unit:.0f}x{rect.height()/unit:.0f}')
    wave = QPainterPath(QPointF(x,y))
    for i in range(1, 96):
        wave.lineTo(x+i, y+math.sin(i*.69)*(1.5+math.sin(.16*i)*.6))
    p.setPen(QPen(PEARL, 1))
    p.drawPath(wave)
    for i, (name, value) in enumerate(zip(('YAW','PITCH','ROLL','JAW','RANGE','SIZE'), values)):
        pos = QPointF(x, y+19+i*14)
        line = f'{name:<5}{value:>10}'
        p.setPen(QColor(24, 11, 32, 190))
        p.drawText(pos+QPointF(0, 1), line)
        p.setPen(PEARL)
        p.drawText(pos, line)


def paint(p, video, face, light, scans):
    p.drawImage(0, 0, video)
    p.save()
    p.scale(video.width()/1280, video.width()/1280)
    unit = 1280/video.width()
    bounds = QRectF(0, 0, 1280, video.height()*unit)
    rects = [QRectF(r.topLeft()*unit, r.size()*unit) for r in scans.boxes]
    if rects:
        p.save()
        mask = QPainterPath()
        mask.setFillRule(Qt.FillRule.WindingFill)
        for r in rects:
            mask.addRect(r)
        p.setClipPath(mask, Qt.ClipOperation.IntersectClip)
        p.fillRect(bounds, QColor(30, 16, 48, 54))
        if light is not None:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.drawImage(bounds, light)
        p.restore()
    if face:
        p.save()
        p.scale(unit, unit)
        markers(p, face)
        p.restore()
    for rect in rects:
        frame(p, rect)
    if rects:
        readout(p, rects[-1], face, bounds, unit)
    if scans.cursor is not None:
        pos = scans.cursor*unit
        p.setPen(QPen(PEARL, 1.2))
        p.drawEllipse(pos, 13, 13)
        p.setBrush(PEARL)
        p.drawEllipse(pos, 3, 3)
    p.restore()
