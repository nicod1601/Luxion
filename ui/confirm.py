"""Carte « oui / non » avant toute action qui compte."""
from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.theme import STYLE


class Confirm(QWidget):
    closed = Signal(bool)  # True si accepté

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedWidth(360)
        self.action = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(objectName="fond")
        root.addWidget(frame)
        box = QVBoxLayout(frame)
        self.title = QLabel(objectName="titre")
        self.body = QLabel()
        self.body.setTextFormat(Qt.PlainText)
        for label in (self.title, self.body):
            label.setWordWrap(True)
            box.addWidget(label)
        row = QHBoxLayout()
        yes, no = QPushButton("✔ Oui"), QPushButton("✖ Non")
        yes.clicked.connect(lambda: self.answer(True))
        no.clicked.connect(lambda: self.answer(False))
        row.addWidget(yes)
        row.addWidget(no)
        box.addLayout(row)
        self.timer = QTimer(self, singleShot=True, interval=30_000,
                            timeout=lambda: self.answer(False))

    def ask(self, title: str, body: str, action, near):
        self.action = action
        self.title.setText(title)
        self.body.setText(body)
        self.adjustSize()
        # au milieu de l'écran, et sous la bulle si elle s'y trouve
        area = near.area()
        spot = QRect(0, 0, self.width(), self.height())
        spot.moveCenter(area.center())
        bubble = near.bubble.geometry()
        if near.bubble.isVisible() and spot.intersects(bubble):
            below = bubble.bottom() + 10
            above = bubble.top() - spot.height() - 10
            spot.moveTop(below if below + spot.height() <= area.bottom() else max(area.top(), above))
        self.move(spot.topLeft())
        self.show()
        self.raise_()
        self.timer.start()

    def answer(self, yes: bool):
        action, self.action = self.action, None
        self.timer.stop()
        self.hide()
        if action is None:
            return
        self.closed.emit(yes)
        if yes:
            action()
