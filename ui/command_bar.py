"""Zone de saisie des ordres et petite barre rapide."""
from PySide6.QtCore import QStringListModel, Qt, Signal
from PySide6.QtWidgets import QCompleter, QLineEdit

from core.aide import ENTRIES
from ui.theme import STYLE


class OrderInput(QLineEdit):
    """Saisie avec propositions et historique (flèches haut et bas)."""

    submitted = Signal(str)
    history: list = []  # partagé entre le panneau et la barre rapide

    def __init__(self, placeholder: str):
        super().__init__(placeholderText=placeholder)
        self.position = None
        self.draft = ""
        completer = QCompleter(self)
        completer.setModel(QStringListModel([e.text for e in ENTRIES], completer))
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.popup().setStyleSheet(STYLE)
        self.setCompleter(completer)
        self.returnPressed.connect(self.send)

    def prefill(self, text: str):
        self.setText(text)
        self.setFocus()

    def send(self):
        text = self.text().strip()
        self.position = None
        if not text:
            return
        if not self.history or self.history[-1] != text:
            self.history.append(text)
            del self.history[:-50]
        self.clear()
        self.submitted.emit(text)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Up and self.history:
            if self.position is None:
                self.draft, self.position = self.text(), len(self.history)
            self.position = max(0, self.position - 1)
            self.setText(self.history[self.position])
        elif e.key() == Qt.Key_Down and self.position is not None:
            self.position += 1
            if self.position >= len(self.history):
                self.position = None
                self.setText(self.draft)
            else:
                self.setText(self.history[self.position])
        else:
            super().keyPressEvent(e)


class CommandBar(OrderInput):
    def __init__(self, name: str):
        super().__init__(f"Un ordre pour {name}… (aide)")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(320)
        self.setStyleSheet("background:#171f33; color:#e8f6ff; padding:9px;"
                           "border:1px solid #4fd1c5; border-radius:14px; font-size:14px;")

    def open_near(self, robot):
        area = robot.area()
        x = robot.x() + robot.width() // 2 - self.width() // 2
        x = max(area.left(), min(x, area.right() - self.width()))
        y = min(robot.y() + robot.height(), area.bottom() - 45)
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def send(self):
        if self.text().strip():
            self.hide()
        super().send()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)
