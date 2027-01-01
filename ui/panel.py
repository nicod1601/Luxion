"""Panneau de contrôle : ordres, applications, mises à jour."""
from PySide6.QtCore import QFileInfo, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QFileIconProvider, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from ui.theme import STYLE


class Panel(QWidget):
    submitted = Signal(str)
    mic = Signal()
    launch = Signal(str)
    check_updates = Signal()
    install_updates = Signal()
    windows_update = Signal()

    def __init__(self, name: str):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.resize(420, 500)
        self.drag = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(objectName="fond")
        root.addWidget(frame)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 14, 16, 16)

        header = QHBoxLayout()
        header.addWidget(QLabel(name.upper(), objectName="titre"))
        header.addStretch()
        header.addWidget(self._button("✕", self.hide))
        box.addLayout(header)

        self.tabs = QTabWidget()
        box.addWidget(self.tabs)
        self.tabs.addTab(self._home(name), "Accueil")
        self.tabs.addTab(self._apps(), "Applications")
        self.tabs.addTab(self._updates(), "Mises à jour")

        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setDuration(180)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)

    def _button(self, label, slot):
        button = QPushButton(label)
        button.clicked.connect(lambda: slot())
        return button

    def _home(self, name):
        page = QWidget()
        box = QVBoxLayout(page)
        self.log = QPlainTextEdit(readOnly=True)
        box.addWidget(self.log)
        grid = QGridLayout()
        quick = [("📊 Mon bilan", "bilan"), ("💻 État du PC", "état pc"),
                 ("📝 Mes notes", "notes"), ("🧭 Balade", "balade"),
                 ("✋ Reste", "reste"), ("❔ Aide", "aide")]
        for i, (label, order) in enumerate(quick):
            grid.addWidget(self._button(label, lambda o=order: self.submitted.emit(o)),
                           i // 3, i % 3)
        box.addLayout(grid)
        row = QHBoxLayout()
        self.entry = QLineEdit(placeholderText=f"Un ordre pour {name}…")
        self.entry.returnPressed.connect(self._send)
        row.addWidget(self.entry)
        row.addWidget(self._button("🎤", self.mic.emit))
        box.addLayout(row)
        return page

    def _apps(self):
        page = QWidget()
        box = QVBoxLayout(page)
        self.search = QLineEdit(placeholderText="Rechercher une application…")
        self.search.textChanged.connect(self._filter)
        self.list = QListWidget()
        self.list.itemActivated.connect(lambda item: self.launch.emit(item.text()))
        box.addWidget(self.search)
        box.addWidget(self.list)
        box.addWidget(QLabel("Double-clic pour lancer"))
        return page

    def _updates(self):
        page = QWidget()
        box = QVBoxLayout(page)
        self.report = QPlainTextEdit(readOnly=True)
        self.report.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.report.setFont(QFont("Consolas", 9))
        box.addWidget(self.report)
        box.addWidget(self._button("🔍 Vérifier les applications", self.check_updates.emit))
        box.addWidget(self._button("⬇ Tout installer", self._confirm))
        box.addWidget(self._button("🪟 Ouvrir Windows Update", self.windows_update.emit))
        return page

    def _confirm(self):
        answer = QMessageBox.question(
            self, "Mises à jour", "Mettre à jour toutes les applications avec winget ?\n"
            "Ferme d'abord ton travail en cours.")
        if answer == QMessageBox.Yes:
            self.install_updates.emit()

    def set_apps(self, apps: dict):
        provider = QFileIconProvider()
        self.list.clear()
        for name, path in apps.items():
            self.list.addItem(QListWidgetItem(provider.icon(QFileInfo(path)), name))
        self._filter(self.search.text())

    def _filter(self, text):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def add_line(self, who: str, text: str):
        self.log.appendPlainText(f"{who} : {text}\n")

    def _send(self):
        text = self.entry.text().strip()
        self.entry.clear()
        if text:
            self.submitted.emit(text)

    def open_near(self, robot):
        area = robot.area()
        x = robot.x() - self.width()
        if x < area.left():
            x = robot.x() + robot.width()
        x = max(area.left(), min(x, area.right() - self.width()))
        y = max(area.top(), min(robot.y() - 300, area.bottom() - self.height()))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.entry.setFocus()
        self.fade.start()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()

    def mousePressEvent(self, e):
        self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, _):
        self.drag = None
