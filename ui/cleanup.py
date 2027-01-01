"""Animation : le drone vise chaque fichier au laser et l'envoie à destination."""
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from ui.theme import STATES, STYLE

ROW, TOP = 34, 70


class Cleanup(QWidget):
    finished = Signal(str)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedSize(420, 400)
        self.timer = QTimer(self, interval=30, timeout=self.tick)
        self.ok = QPushButton("", self, clicked=self.start)
        self.no = QPushButton("Annuler", self, clicked=self.cancel)
        self.ok.setGeometry(20, 350, 260, 36)
        self.no.setGeometry(290, 350, 110, 36)

    def ask(self, paths, action, verb, dest, robot):
        """Montre la liste ; rien ne bouge avant confirmation."""
        self.paths, self.action, self.verb, self.dest = list(paths), action, verb, dest
        self.index = self.errors = self.t = 0
        self.ok.setText(f"{verb} {len(self.paths)} élément(s)")
        self.ok.show()
        self.no.setText("Annuler")
        area = robot.area()
        self.move(area.center() - QPoint(210, 120))
        robot.move_to(QPoint(area.center().x(), self.y() - robot.height() // 2))
        self.show()

    def start(self):
        if self.isVisible() and not self.timer.isActive() and self.index == 0:
            self.ok.hide()
            self.no.setText("Arrêter")
            self.timer.start()

    def cancel(self):
        if not self.isVisible():
            return
        self.timer.stop()
        self.hide()
        self.finished.emit(f"Arrêté : {self.index - self.errors} élément(s) traité(s).")

    def tick(self):
        self.t += 0.04 if len(self.paths) < 15 else 0.1
        if self.t >= 1:  # l'action réelle a lieu à la fin de son animation
            try:
                self.action(self.paths[self.index])
            except Exception:
                self.errors += 1
            self.index, self.t = self.index + 1, 0
            if self.index >= len(self.paths):
                self.timer.stop()
                self.hide()
                fail = f" {self.errors} échec(s)." if self.errors else ""
                self.finished.emit(f"Terminé : {self.index - self.errors} élément(s).{fail}")
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        red = QColor(STATES["efface"])
        p.setPen(QPen(red, 1))
        p.setBrush(QColor(13, 18, 32, 245))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)
        p.setPen(QColor("#e8f6ff"))
        p.drawText(20, 28, f"{self.index}/{len(self.paths)}  vers : {self.dest}")
        running = self.timer.isActive()
        for row, path in enumerate(self.paths[self.index:self.index + 6]):
            y = TOP + row * ROW
            text = ("📁 " if path.is_dir() else "📄 ") + f"{path.name}  ({path.parent.name})"
            text = p.fontMetrics().elidedText(text, Qt.ElideMiddle, 360)
            p.save()
            if row == 0 and running and self.t > 0.4:  # aspiré vers la corbeille
                k = (self.t - 0.4) / 0.6
                p.translate(30 + k * 170, y + k * (310 - y))
                p.rotate(k * 220)
                p.scale(1 - 0.85 * k, 1 - 0.85 * k)
                p.setOpacity(1 - 0.6 * k)
            else:
                p.translate(30, y)
            p.setPen(red if row == 0 and running else QColor("#e8f6ff"))
            p.drawText(0, 0, text)
            p.restore()
        if running and self.t < 0.6:  # laser depuis le drone
            hit = QPointF(40, TOP - 5)
            for width, alpha in ((9, 60), (3, 255)):
                p.setPen(QPen(QColor(red.red(), red.green(), red.blue(), alpha), width))
                p.drawLine(QPointF(210, 0), hit)
            p.setBrush(red)
            p.drawEllipse(hit, 6 + self.t * 12, 6 + self.t * 12)
        p.setPen(QColor("#e8f6ff"))
        font = p.font()
        font.setPointSize(24)
        p.setFont(font)
        p.drawText(QRectF(0, 290, 420, 50), Qt.AlignCenter, "🗑️" if self.verb == "Supprimer" else "🗂️")
