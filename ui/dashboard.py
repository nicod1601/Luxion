"""Tableau de bord : jauges du PC et temps par application."""
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ui.theme import ACCENT, CARD, LINE, MUTED, STATES, TEXT


class Dashboard(QWidget):
    def __init__(self, tracker):
        super().__init__()
        self.tracker = tracker
        self.gauges, self.apps = [], []
        self.timer = QTimer(self, interval=2000, timeout=self.refresh)

    def showEvent(self, _):  # ne mesure que lorsqu'on le regarde
        self.refresh()
        self.timer.start()

    def hideEvent(self, _):
        self.timer.stop()

    def refresh(self):
        try:
            import psutil
            self.gauges = [("Processeur", psutil.cpu_percent()),
                           ("Mémoire", psutil.virtual_memory().percent),
                           ("Disque", psutil.disk_usage(__file__).percent)]
        except (ImportError, OSError):
            self.gauges = []
        self.apps = self.tracker.top()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = self.width() / 3
        for i, (label, value) in enumerate(self.gauges):
            box = QRectF(i * width + width / 2 - 45, 14, 90, 90)
            p.setPen(QPen(QColor(LINE), 9, Qt.SolidLine, Qt.RoundCap))
            p.drawEllipse(box)
            color = STATES["efface"] if value >= 85 else ACCENT
            p.setPen(QPen(QColor(color), 9, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(box, 90 * 16, -int(value * 3.6 * 16))
            p.setPen(QColor(TEXT))
            p.setFont(QFont("Segoe UI", 13, QFont.Bold))
            p.drawText(box, Qt.AlignCenter, f"{value:.0f} %")
            p.setPen(QColor(MUTED))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(i * width, 112, width, 20), Qt.AlignCenter, label)

        p.setPen(QColor(TEXT))
        p.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p.drawText(8, 164, "Aujourd'hui")
        p.setFont(QFont("Segoe UI", 9))
        if not self.apps:
            p.setPen(QColor(MUTED))
            p.drawText(8, 190, "Rien d'observé pour l'instant.")
            return
        longest = max(self.apps[0][1], 1)
        bar = self.width() - 16
        for row, (name, seconds) in enumerate(self.apps):
            y = 178 + row * 40
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(8, y, bar - 70, 18), Qt.AlignVCenter, name.removesuffix(".exe"))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(8, y, bar, 18), Qt.AlignRight | Qt.AlignVCenter,
                       f"{seconds // 3600} h {seconds % 3600 // 60:02d}")
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(CARD))
            p.drawRoundedRect(QRectF(8, y + 22, bar, 8), 4, 4)
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(QRectF(8, y + 22, max(8, bar * seconds / longest), 8), 4, 4)
