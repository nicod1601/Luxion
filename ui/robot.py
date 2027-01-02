"""Le drone : fenêtre transparente, dessin, mouvements et bulle."""
import html
import math
import random

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QGuiApplication, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QLabel, QWidget

from ui import avatar, effects
from ui.theme import LABELS, STATES

FLAGS = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool


class Bubble(QLabel):
    """Barre au-dessus de Luxion : ce qu'il dit, jamais ce qu'il entend."""

    def __init__(self):
        super().__init__(None, FLAGS)
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(True)
        self.setFixedWidth(320)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)  # ne vole pas le clavier
        self.message, self.state = "", "calme"

    def refresh(self):
        color = STATES[self.state]
        lines = self.message.split("\n")
        if len(lines) > 7:  # le reste est dans la discussion
            lines = lines[:6] + ["…"]
        message = "\n".join(lines)
        if len(message) > 300:
            message = message[:300] + "…"
        text = html.escape(message).replace("\n", "<br>")
        body = "#8a98b8" if self.state == "veille" else "#e8f6ff"
        self.setStyleSheet(f"color:{body}; padding:10px 14px; font-size:13px;")
        self.setText(f"<span style='color:{color}; font-size:11px'><b>● LUXION · "
                     f"{LABELS[self.state].upper()}</b></span><br>{text}")
        self.adjustSize()
        self.update()

    def paintEvent(self, e):
        # une fenêtre transparente ne dessine pas le fond de sa feuille de style
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(STATES[self.state]), 1))
        p.setBrush(QColor(13, 18, 32, 240))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        p.end()
        super().paintEvent(e)


class Robot(QWidget):
    clicked = Signal()
    right_clicked = Signal()
    state_changed = Signal(str)

    def __init__(self, size: int, speed: int):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(size, size)
        self.speed = max(1, speed)
        self.target = None
        self.wandering = False
        self.phase = 0.0
        self.state = "calme"
        self.effect, self.effect_frame = None, 0
        self.mood, self.mood_frames = None, 0
        self.tilt, self.last_x = 0.0, 0
        self.drag_offset = None
        self.dragged = False
        self.bubble = Bubble()
        self.picture = None  # ton image, à la place du drone
        area = self.area()
        self.move(area.right() - size - 40, area.bottom() - size - 40)
        self.timer = QTimer(self, interval=30, timeout=self.tick)
        self.timer.start()

    def area(self):
        screen = QGuiApplication.screenAt(self.geometry().center())
        return (screen or QGuiApplication.primaryScreen()).availableGeometry()

    # --- mouvements
    def move_to(self, center: QPoint):
        self.wandering = False
        self.target = center - QPoint(self.width() // 2, self.height() // 2)

    def go(self, where: str):
        a, c = self.area(), self.geometry().center()
        m = self.width()
        points = {"gauche": QPoint(a.left() + m, c.y()),
                  "droite": QPoint(a.right() - m, c.y()),
                  "haut": QPoint(c.x(), a.top() + m),
                  "bas": QPoint(c.x(), a.bottom() - m),
                  "centre": a.center()}
        self.move_to(points[where])

    def stay(self):
        self.wandering, self.target = False, None

    def wander(self):
        self.wandering = True

    def tick(self):
        self.phase += 0.08
        if self.wandering and self.target is None:
            a = self.area()
            self.target = QPoint(
                random.randint(a.left(), max(a.left(), a.right() - self.width())),
                random.randint(a.top(), max(a.top(), a.bottom() - self.height())))
        if self.target is not None and self.drag_offset is None:
            delta = self.target - self.pos()
            dist = math.hypot(delta.x(), delta.y())
            if dist <= self.speed:
                self.move(self.target)
                self.target = None
            else:
                self.move(self.pos() + QPoint(round(delta.x() * self.speed / dist),
                                              round(delta.y() * self.speed / dist)))
        self.animate()
        self.place_bubble()
        self.update()

    # --- vie
    def animate(self):
        if self.effect:
            self.effect_frame += 1
            if self.effect_frame >= effects.DURATION:
                self.effect = None
        if self.mood:
            self.mood_frames -= 1
            if self.mood_frames <= 0:
                self.mood = None
        # se penche dans le sens où il vole
        speed = self.x() - self.last_x
        self.last_x = self.x()
        self.tilt += (max(-14, min(14, speed * 2)) - self.tilt) * 0.2
        # de temps en temps, un petit air content quand il ne fait rien
        if self.state == "calme" and not self.mood and random.random() < 0.002:
            self.feel("content", 30)

    def act(self, name: str):
        """Lance l'animation d'une action."""
        self.effect, self.effect_frame = name, 0

    def feel(self, mood: str, frames: int = 60):
        self.mood, self.mood_frames = mood, frames

    # --- barre de texte
    def say(self, text: str):
        self.bubble.message = text
        self.bubble.refresh()
        self.place_bubble()
        self.bubble.show()

    def place_bubble(self):
        a = self.area()
        x = self.x() + self.width() // 2 - self.bubble.width() // 2
        y = self.y() - self.bubble.height()
        if y < a.top():
            y = self.y() + self.height()
        x = max(a.left(), min(x, a.right() - self.bubble.width()))
        self.bubble.move(x, y)

    # --- souris
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_offset = e.globalPosition().toPoint() - self.pos()
            self.press_at = e.globalPosition().toPoint()
            self.dragged = False

    def mouseMoveEvent(self, e):
        if self.drag_offset is not None:
            here = e.globalPosition().toPoint()
            if (here - self.press_at).manhattanLength() > 6:
                self.dragged = True
                self.target = None
                self.move(here - self.drag_offset)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.RightButton:
            self.right_clicked.emit()
        elif e.button() == Qt.LeftButton:
            self.drag_offset = None
            if not self.dragged:
                self.clicked.emit()

    def set_state(self, state: str):
        self.state = self.bubble.state = state
        if state == "veille":
            self.bubble.message = "Dis « OK Luxion » ou clique sur moi."
        self.bubble.refresh()
        self.place_bubble()
        self.update()
        self.state_changed.emit(state)

    def set_picture(self, pixmap):
        """None : retour au drone d'origine."""
        self.picture = pixmap
        self.update()

    # --- dessin (design original : drone à visière)
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width() / 150, self.height() / 150)
        if self.picture:
            avatar.draw(p, self.picture, self.state, QColor(STATES[self.state]), self.phase,
                        self.tilt, self.mood, self.mood_frames)
            self.paint_effects(p, QColor(STATES[self.state]))
            return
        asleep = self.state == "veille"
        t = 0.0 if asleep else self.phase
        p.setOpacity(0.6 if asleep else 1.0)
        color = QColor(STATES[self.state])
        bob = math.sin(t) * 5
        active = self.state not in ("calme", "veille")

        def faded(alpha):
            c = QColor(color)
            c.setAlpha(alpha)
            return c

        # halo et ombre
        glow = QRadialGradient(75, 72 + bob, 72)
        glow.setColorAt(0.35, faded(0 if asleep else 90 if active else 55))
        glow.setColorAt(1, faded(0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(75, 72 + bob), 72, 72)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(QPointF(75, 140), 28 - bob, 5)
        p.translate(0, bob)

        if not asleep:
            p.translate(75, 75)
            p.rotate(self.tilt + (math.sin(self.mood_frames * 0.9) * 6 if self.mood == "triste" else 0))
            p.translate(-75, -75)

        # anneau en rotation
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(faded(190), 2, Qt.SolidLine, Qt.RoundCap))
        spin = int(t * (90 if active else 30) * 16) % 5760
        for k in range(3):
            p.drawArc(QRectF(17, 14, 116, 116), spin + k * 1920, 800)

        # réacteur
        if not asleep:
            p.setPen(Qt.NoPen)
            p.setBrush(faded(150))
            p.drawEllipse(QPointF(75, 117), 12, 4 + abs(math.sin(t * 6)) * 3)

        # ailerons
        flap = math.sin(t * 3) * 4
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for side in (-1, 1):
            wing = QPainterPath(QPointF(75 + side * 38, 68))
            wing.quadTo(75 + side * 62, 55 + flap, 75 + side * 68, 42 + flap)
            wing.quadTo(75 + side * 64, 78, 75 + side * 39, 90)
            p.drawPath(wing)

        # coque
        shell = QLinearGradient(45, 35, 105, 115)
        shell.setColorAt(0, QColor("#6376a8"))
        shell.setColorAt(0.5, QColor("#2b3859"))
        shell.setColorAt(1, QColor("#0d1220"))
        p.setBrush(shell)
        p.setPen(QPen(faded(160), 1.5))
        p.drawRoundedRect(QRectF(36, 40, 78, 70), 32, 32)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 45))
        p.drawEllipse(QRectF(50, 44, 34, 11))

        # visière
        p.setBrush(QColor("#05070d"))
        p.drawRoundedRect(QRectF(44, 60, 62, 27), 13, 13)

        # les yeux suivent la souris
        delta = QCursor.pos() - self.geometry().center()
        dx = max(-5.0, min(5.0, delta.x() / 60))
        dy = max(-3.0, min(3.0, delta.y() / 60))
        p.setBrush(color)
        if asleep:
            for x in (59, 80):
                p.drawRoundedRect(QRectF(x, 74, 11, 3), 1.5, 1.5)
            p.setPen(color)
            p.drawText(QPointF(112, 44), "z")
            p.drawText(QPointF(122, 32), "Z")
        elif self.mood:  # yeux rieurs ^ ^ ou tristes
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color, 4, Qt.SolidLine, Qt.RoundCap))
            up = 1 if self.mood == "content" else -1
            for x in (59, 80):
                p.drawPolyline([QPointF(x, 73.5 + 4 * up), QPointF(x + 5.5, 73.5 - 4 * up),
                                QPointF(x + 11, 73.5 + 4 * up)])
            p.setPen(Qt.NoPen)
            p.setBrush(color)
        elif self.state == "ecoute":
            for i in range(7):
                h = 4 + abs(math.sin(t * 5 + i)) * 15
                p.drawRoundedRect(QRectF(53 + i * 6.7, 73.5 - h / 2, 4, h), 2, 2)
        else:
            blink = 2 if int(t * 10) % 45 == 0 else 12
            for x in (59, 80):
                p.drawRoundedRect(QRectF(x + dx, 73.5 - blink / 2 + dy, 11, blink), 5, 5)

        # bouche animée quand il parle
        if self.state == "parle":
            for i in range(5):
                h = 2 + abs(math.sin(t * 7 + i * 1.3)) * 8
                p.drawRoundedRect(QRectF(63 + i * 5.5, 98 - h / 2, 3, h), 1.5, 1.5)

        # antenne
        p.setPen(QPen(color, 2))
        p.drawLine(75, 40, 75, 27)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(75, 24), 4 + math.sin(t * 2), 4 + math.sin(t * 2))

        self.paint_effects(p, color)

    def paint_effects(self, p, color):
        """Confettis et animation de l'action en cours."""
        if self.state == "veille":
            return
        if self.mood == "content" and self.mood_frames > 20:
            effects.confetti(p, 60 - self.mood_frames, color)
        if self.effect:
            effects.draw(p, self.effect, self.effect_frame)
