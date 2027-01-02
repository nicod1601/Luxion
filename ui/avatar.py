"""Apparence personnalisée : une image à toi à la place du drone, animée (repère 150 x 150)."""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QRadialGradient

SIDE = 512  # taille de travail : assez pour un affichage net


def cut_background(image: QImage, tolerance: int = 28) -> QImage:
    """Rend transparent le fond uni qui touche les bords (l'intérieur du sujet reste)."""
    image = image.convertToFormat(QImage.Format_ARGB32)
    width, height = image.width(), image.height()
    corners = [image.pixelColor(x, y) for x in (0, width - 1) for y in (0, height - 1)]
    if any(c.alpha() < 250 for c in corners):
        return image  # déjà détourée
    back = corners[0]
    red, green, blue = back.red(), back.green(), back.blue()
    todo = [(x, y) for x in range(width) for y in (0, height - 1)]
    todo += [(x, y) for y in range(height) for x in (0, width - 1)]
    seen = bytearray(width * height)
    while todo:
        x, y = todo.pop()
        if seen[y * width + x]:
            continue
        seen[y * width + x] = 1
        pixel = image.pixel(x, y)
        if max(abs((pixel >> 16 & 255) - red), abs((pixel >> 8 & 255) - green),
               abs((pixel & 255) - blue)) > tolerance:
            continue
        image.setPixel(x, y, 0)
        if x:
            todo.append((x - 1, y))
        if x < width - 1:
            todo.append((x + 1, y))
        if y:
            todo.append((x, y - 1))
        if y < height - 1:
            todo.append((x, y + 1))
    return image


def _bounds(image: QImage) -> QRect:
    """Le rectangle occupé par ce qui n'est pas transparent."""
    width, height = image.width(), image.height()
    rows = [y for y in range(height) if any(image.pixel(x, y) >> 24 for x in range(width))]
    cols = [x for x in range(width) if any(image.pixel(x, y) >> 24 for y in range(height))]
    if not rows:
        return image.rect()
    return QRect(cols[0], rows[0], cols[-1] - cols[0] + 1, rows[-1] - rows[0] + 1)


def prepare(source, destination: Path) -> bool:
    """Détoure, recadre en carré et enregistre l'image choisie."""
    image = QImage(str(source))
    if image.isNull():
        return False
    if max(image.width(), image.height()) > SIDE:
        image = image.scaled(SIDE, SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    image = cut_background(image)
    box = _bounds(image)
    side = max(box.width(), box.height())
    square = QImage(side, side, QImage.Format_ARGB32)
    square.fill(Qt.transparent)
    p = QPainter(square)
    p.drawImage(QPointF((side - box.width()) / 2, (side - box.height()) / 2), image, QRectF(box))
    p.end()
    destination.parent.mkdir(parents=True, exist_ok=True)
    return square.save(str(destination), "PNG")


def load(path: Path):
    pixmap = QPixmap(str(path)) if path.exists() else QPixmap()
    return None if pixmap.isNull() else pixmap


def draw(p: QPainter, pixmap: QPixmap, state: str, color: QColor, t: float, tilt: float,
         mood, mood_frames: int):
    """L'image flotte, se penche en volant et son halo dit ce qu'il fait."""
    asleep = state == "veille"
    t = 0.0 if asleep else t
    bob = math.sin(t) * 4 - (abs(math.sin(mood_frames * 0.35)) * 7 if mood == "content" else 0)

    def faded(alpha):
        c = QColor(color)
        c.setAlpha(max(0, min(255, int(alpha))))
        return c

    if not asleep:  # halo et ombre
        strength = {"ecoute": 150, "parle": 120 + 60 * abs(math.sin(t * 7)),
                    "pense": 110, "efface": 130}.get(state, 55)
        glow = QRadialGradient(75, 72 + bob, 74)
        glow.setColorAt(0.55, faded(strength))
        glow.setColorAt(1, faded(0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(75, 72 + bob), 74, 74)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 55))
    p.drawEllipse(QPointF(75, 141), 28 - bob, 5)

    p.save()
    p.translate(75, 73 + bob)
    wobble = math.sin(mood_frames * 0.9) * 7 if mood == "triste" else 0
    p.rotate(0 if asleep else tilt + wobble + math.sin(t * 0.6) * 2)
    # grossit au rythme de la parole
    beat = 1 + (abs(math.sin(t * 7)) * 0.045 if state == "parle" else 0)
    p.scale(beat, beat)
    p.setOpacity(0.45 if asleep else 1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(-52, -52, 104, 104), pixmap, QRectF(pixmap.rect()))
    p.restore()

    p.setBrush(Qt.NoBrush)
    if state == "ecoute":  # ondes qui reviennent vers lui
        for i in range(2):
            k = 1 - (t * 0.8 + i / 2) % 1
            p.setPen(QPen(faded(220 * (1 - k)), 2.5))
            p.drawEllipse(QPointF(75, 73 + bob), 55 + k * 18, 55 + k * 18)
    elif state in ("pense", "efface"):
        p.setPen(QPen(faded(220), 3, Qt.SolidLine, Qt.RoundCap))
        spin = int(t * 120 * 16) % 5760
        for i in range(3):
            p.drawArc(QRectF(12, 10 + bob, 126, 126), spin + i * 1920, 700)
    if asleep:
        p.setPen(color)
        p.drawText(QPointF(122, 40), "z")
        p.drawText(QPointF(132, 27), "Z")
