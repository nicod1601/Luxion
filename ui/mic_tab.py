"""Onglet Micro : vérifier que Luxion t'entend."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QLabel, QProgressBar, QPushButton, QVBoxLayout,
                               QWidget)


class MicTab(QWidget):
    start = Signal()
    stop = Signal()
    device_chosen = Signal(str)

    def __init__(self):
        super().__init__()
        self.testing = False
        self.peak = 0
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Micro utilisé :"))
        self.devices = QComboBox()
        self.devices.activated.connect(
            lambda i: self.device_chosen.emit(self.devices.itemData(i)))
        box.addWidget(self.devices)
        self.button = QPushButton("🎙️ Tester mon micro")
        self.button.clicked.connect(lambda: self.stop.emit() if self.testing else self.start.emit())
        box.addWidget(self.button)
        self.meter = QProgressBar(maximum=100, textVisible=False)
        self.meter.setFixedHeight(16)
        box.addWidget(self.meter)
        self.verdict = QLabel()
        self.heard = QLabel()
        for label in (self.verdict, self.heard):
            label.setWordWrap(True)
            label.setTextFormat(Qt.PlainText)
            box.addWidget(label)
        box.addStretch()
        self.timer = QTimer(self, singleShot=True, interval=30_000, timeout=self.stop.emit)

    def set_devices(self, names: list, current: str):
        self.devices.clear()
        self.devices.addItem("Celui de Windows (par défaut)", "")
        for name in names:
            self.devices.addItem(name, name)
        self.devices.setCurrentIndex(max(0, self.devices.findData(current)))

    def begin(self):
        self.testing, self.peak = True, 0
        self.button.setText("⏹ Arrêter le test")
        self.verdict.setText("Parle normalement. Dis par exemple « OK Luxion, quelle heure est-il ».")
        self.heard.setText("")
        self.timer.start()

    def end(self, reason: str = ""):
        if not self.testing:
            return
        self.testing = False
        self.timer.stop()
        self.meter.setValue(0)
        self.button.setText("🎙️ Tester mon micro")
        self.verdict.setText(reason or self.summary())

    def summary(self) -> str:
        if self.peak < 8:
            return ("❌ Aucun son reçu. Choisis un autre micro, ou vérifie Windows : "
                    "Paramètres > Confidentialité > Microphone.")
        if self.peak < 35:
            return "⚠️ Je t'entends, mais très bas. Rapproche le micro ou monte son volume."
        return "✅ Je t'entends bien."

    def notice(self, message: str):
        self.verdict.setText(message)
        if self.testing:
            self.timer.start()  # la préparation ne compte pas dans les 30 s

    def set_level(self, value: int):
        if self.testing:
            self.peak = max(self.peak, value)
            self.meter.setValue(value)
            self.verdict.setText(self.summary())

    def show_heard(self, text: str, final: bool = False, woke: bool = False):
        if self.testing and text:
            start = "J'ai compris" if final else "J'entends"
            end = "  ✅ appel « OK Luxion » reconnu" if woke else ""
            self.heard.setText(f"{start} : « {text} »{end}")

    def hideEvent(self, _):  # quitter l'onglet arrête le test
        if self.testing:
            self.stop.emit()
