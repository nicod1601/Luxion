"""Animations qui montrent ce que Luxion est en train de faire (repère 150 x 150)."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

# nom : (symbole, couleur, mouvement)
EFFECTS = {
    "message": ("✉️", "#7c8cff", "envol"), "lancer": ("🚀", "#ffc857", "envol"),
    "chercher": ("🔍", "#4fd1c5", "orbite"), "musique": ("🎵", "#ff6fae", "notes"),
    "son": ("🔊", "#ff6fae", "ondes"), "micro": ("🎙️", "#ff6fae", "ondes"),
    "photo": ("📸", "#ffffff", "flash"), "ecrire": ("✏️", "#ffc857", "ecrit"),
    "rappel": ("⏰", "#ffc857", "secoue"), "meteo": ("⛅", "#7ec8ff", "orbite"),
    "fenetre": ("🪟", "#4fd1c5", "ecrit"), "reflexion": ("⚙️", "#9d8cff", "orbite"),
    "energie": ("⚡", "#ff5d4f", "ondes"), "fichier": ("📁", "#ffc857", "orbite"),
}
DURATION = 70  # images, environ 2 secondes


def draw(p: QPainter, name: str, frame: int):
    symbol, tint, motion = EFFECTS[name]
    k = frame / DURATION
    color = QColor(tint)
    p.save()
    font = QFont("Segoe UI Emoji")
    font.setPixelSize(24)
    p.setFont(font)

    def icon(x, y, alpha=1.0, angle=0.0):
        p.save()
        p.setOpacity(max(0.0, min(1.0, alpha)))
        p.translate(x, y)
        p.rotate(angle)
        p.setPen(color)
        p.drawText(QRectF(-18, -18, 36, 36), Qt.AlignCenter, symbol)
        p.restore()

    def ring(radius, alpha, width=2.5):
        c = QColor(color)
        c.setAlpha(int(255 * max(0.0, min(1.0, alpha))))
        p.setPen(QPen(c, width))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(75, 75), radius, radius)

    def spark(x, y, size, alpha):
        c = QColor(color)
        c.setAlpha(int(255 * max(0.0, min(1.0, alpha))))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(x, y), size, size)

    if motion == "envol":
        for i in range(8):  # traînée
            back = max(0.0, k - i * 0.035)
            spark(25 + back * 105, 115 - back * 100, 4 - i * 0.4, 1 - i / 8 - k * 0.5)
        icon(25 + k * 105, 115 - k * 100, 1.6 - k * 1.5, -20)
    elif motion == "orbite":
        for i in range(10):
            angle = k * math.tau * 2 - i * 0.18
            spark(75 + math.cos(angle) * 58, 75 + math.sin(angle) * 30, 3, 1 - i / 10)
        angle = k * math.tau * 2
        icon(75 + math.cos(angle) * 58, 75 + math.sin(angle) * 30)
    elif motion == "notes":
        for i in range(4):
            t = (k * 2 + i / 4) % 1
            icon(30 + i * 30 + math.sin(t * 6) * 6, 100 - t * 85, 1 - t, math.sin(t * 8) * 15)
    elif motion == "ondes":
        for i in range(3):
            t = (k * 2 + i / 3) % 1
            ring(30 + t * 42, 1 - t)
        icon(124, 30, 1.0)
    elif motion == "flash":
        if k < 0.3:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(220 * (1 - k / 0.3))))
            p.drawEllipse(QPointF(75, 75), 72, 72)
        icon(122, 32, 1.0)
    elif motion == "ecrit":
        x = 38 + (k * 3 % 1) * 74
        p.setPen(QPen(color, 3, Qt.SolidLine, Qt.RoundCap))
        for line in range(int(k * 3) + 1):
            end = 112 if line < int(k * 3) else x
            p.drawLine(QPointF(38, 120 + line * 7), QPointF(end, 120 + line * 7))
        icon(x + 8, 106 + int(k * 3) * 7, 1.0)
    elif motion == "secoue":
        icon(122, 32, 1.0, math.sin(frame * 1.2) * 25 * (1 - k))
        ring(20 + k * 52, (1 - k) * 0.7)
    p.restore()


def confetti(p: QPainter, frame: int, color: QColor):
    """Petite fête quand une action a réussi."""
    k = frame / 40
    p.setPen(Qt.NoPen)
    for i in range(14):
        angle, c = i * math.tau / 14, QColor(color if i % 2 else QColor("#ffc857"))
        c.setAlpha(int(255 * (1 - k)))
        p.setBrush(c)
        radius = 30 + k * 45
        p.drawEllipse(QPointF(75 + math.cos(angle) * radius,
                              72 + math.sin(angle) * radius + k * k * 20), 3, 3)
