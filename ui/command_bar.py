"""Petite barre pour taper les ordres."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLineEdit


class CommandBar(QLineEdit):
    submitted = Signal(str)

    def __init__(self, name: str):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setPlaceholderText(f"Un ordre pour {name}… (aide)")
        self.setFixedWidth(320)
        self.setStyleSheet("background:#1d2433; color:white; padding:8px;"
                           "border:2px solid #4fd1c5; font-size:14px;")
        self.returnPressed.connect(self.send)

    def open_near(self, robot):
        area = robot.area()
        x = max(area.left(), min(robot.x() - 100, area.right() - self.width()))
        y = min(robot.y() + robot.height(), area.bottom() - 45)
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def send(self):
        text = self.text()
        self.clear()
        self.hide()
        if text.strip():
            self.submitted.emit(text)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)
