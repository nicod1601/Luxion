"""Panneau de contrôle : discussion, aide, applications, mises à jour."""
from datetime import datetime

from PySide6.QtCore import QFileInfo, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QFileIconProvider, QFrame, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QPushButton, QScrollArea, QTabWidget,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import aide
from ui.dashboard import Dashboard
from ui.mic_tab import MicTab
from ui.command_bar import OrderInput
from ui.contacts_tab import ContactsTab
from ui.theme import ACCENT, LABELS, MUTED, STATES, STYLE


class Panel(QWidget):
    submitted = Signal(str)
    mic = Signal()
    launch = Signal(str)
    check_updates = Signal()
    install_updates = Signal()
    windows_update = Signal()

    def __init__(self, name: str, tracker, contacts):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.resize(560, 620)
        self.drag = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(objectName="fond")
        root.addWidget(frame)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 14, 16, 16)

        header = QHBoxLayout()
        header.addWidget(QLabel(name.upper(), objectName="titre"))
        self.status = QLabel()
        self.set_state("calme")
        header.addWidget(self.status)
        header.addStretch()
        header.addWidget(self._button("✕", self.hide))
        box.addLayout(header)

        self.name = name
        self.waiting_icons = []
        self.tabs = QTabWidget()
        box.addWidget(self.tabs)
        self.chat_page = self._chat(name)
        self.help_page = self._help()
        self.updates_page = self._updates()
        self.tabs.addTab(self.chat_page, "Discussion")
        self.dashboard = Dashboard(tracker)
        self.tabs.addTab(self.dashboard, "Tableau")
        self.contacts = ContactsTab(contacts)
        self.tabs.addTab(self.contacts, "Discord")
        self.mic_test = MicTab()
        self.tabs.addTab(self.mic_test, "Micro")
        self.tabs.addTab(self.help_page, "Aide")
        self.apps_page = self._apps()
        self.tabs.addTab(self.apps_page, "Applis")
        self.tabs.currentChanged.connect(lambda _: self._load_icons())
        self.tabs.addTab(self.updates_page, "MàJ")

        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setDuration(180)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)

    def _button(self, label, slot):
        button = QPushButton(label)
        button.clicked.connect(lambda: slot())
        return button

    def _chat(self, name):
        page = QWidget()
        box = QVBoxLayout(page)
        self.scroll = QScrollArea(widgetResizable=True, objectName="discussion")
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget(objectName="messages")
        self.messages = QVBoxLayout(content)
        self.messages.addStretch()
        self.scroll.setWidget(content)
        # reste en bas quand un message arrive
        bar = self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _, maximum: bar.setValue(maximum))
        box.addWidget(self.scroll)

        quick = [[("🔎 Chercher", "cherche ", False), ("📝 Noter", "note ", False),
                  ("⏰ Rappel", "rappelle-moi dans 10 min ", False)],
                 [("📊 Bilan", "bilan", True), ("💻 État PC", "état pc", True),
                  ("🧭 Balade", "balade", True), ("✋ Reste", "reste", True)]]
        for line in quick:
            row = QHBoxLayout()
            for label, order, run in line:
                chip = self._button(label, lambda o=order, r=run: self._use(o, r))
                chip.setObjectName("puce")
                row.addWidget(chip)
            box.addLayout(row)

        row = QHBoxLayout()
        self.entry = OrderInput(f"Écris à {name}…")
        self.entry.setToolTip("Entrée : envoyer · ↑ ↓ : anciens ordres")
        self.entry.submitted.connect(self.submitted.emit)
        row.addWidget(self.entry)
        send = self._button("➤", self.entry.send)
        send.setToolTip("Envoyer")
        row.addWidget(send)
        mic = self._button("🎤", self.mic.emit)
        mic.setToolTip("Parler sans dire « OK Luxion »")
        row.addWidget(mic)
        box.addLayout(row)
        return page

    def _help(self):
        page = QWidget()
        box = QVBoxLayout(page)
        self.help_search = QLineEdit(placeholderText="Chercher un ordre (note, voix, pc…)")
        self.help_search.textChanged.connect(self._fill_help)
        box.addWidget(self.help_search)
        self.help_tree = QTreeWidget()
        self.help_tree.setColumnCount(2)
        self.help_tree.setHeaderHidden(True)
        self.help_tree.setIndentation(10)
        self.help_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.help_tree.itemActivated.connect(self._use_help)
        box.addWidget(self.help_tree)
        hint = QLabel("Double-clic pour utiliser un ordre.\n" + aide.VOICE_HELP, objectName="discret")
        hint.setWordWrap(True)
        box.addWidget(hint)
        self._fill_help("")
        return page

    def _fill_help(self, query: str):
        self.help_tree.clear()
        groups = {}
        for entry in aide.search(query):
            group = groups.get(entry.category)
            if group is None:
                group = groups[entry.category] = QTreeWidgetItem(self.help_tree, [entry.category])
                group.setFirstColumnSpanned(True)
                group.setForeground(0, QColor(ACCENT))
                group.setExpanded(True)
            item = QTreeWidgetItem(group, [entry.usage, entry.description])
            item.setForeground(1, QColor(MUTED))
            item.setToolTip(0, entry.usage)
            item.setToolTip(1, entry.description)
            item.setData(0, Qt.UserRole, entry)
        if not groups:
            QTreeWidgetItem(self.help_tree, ["Aucun ordre trouvé"])

    def _use_help(self, item):
        entry = item.data(0, Qt.UserRole)
        if entry:
            self._use(entry.text, entry.run)

    def _use(self, order: str, run: bool):
        """Exécute un ordre, ou le met dans la saisie pour le compléter."""
        self.tabs.setCurrentWidget(self.chat_page)
        if run:
            self.submitted.emit(order)
        else:
            self.entry.prefill(order)

    def show_help(self, subject: str = ""):
        subject = subject.strip()
        self.help_search.setText(subject if aide.search(subject) else "")
        self.tabs.setCurrentWidget(self.help_page)

    def show_dashboard(self):
        self.tabs.setCurrentWidget(self.dashboard)

    def show_contacts(self, name: str = "", servers: bool = False):
        self.tabs.setCurrentWidget(self.contacts)
        self.contacts.refresh()
        self.contacts.views.setCurrentIndex(1 if servers else 0)
        if name:
            self.contacts.name.setEditText(name)
            self.contacts.message.setFocus()

    def show_mic_test(self):
        self.tabs.setCurrentWidget(self.mic_test)

    def show_updates_tab(self):
        self.tabs.setCurrentWidget(self.updates_page)

    def set_state(self, state: str):
        self.status.setText(f"● {LABELS[state]}")
        self.status.setStyleSheet(f"color:{STATES[state]}; font-size:12px;")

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
        box.addWidget(self._button("⬇ Tout mettre à jour", self.install_updates.emit))
        box.addWidget(self._button("🪟 Ouvrir Windows Update", self.windows_update.emit))
        return page

    def set_apps(self, apps: dict):
        self.list.clear()
        self.waiting_icons = []
        for name, path in apps.items():
            item = QListWidgetItem(name)
            self.list.addItem(item)
            if "://" not in path and not path.startswith("shell:"):
                self.waiting_icons.append((item, path))
        self._filter(self.search.text())
        self._load_icons()

    def _load_icons(self):
        """Les icônes sont lentes à lire : jamais au démarrage, et par petits paquets."""
        if self.tabs.currentWidget() is not self.apps_page or not self.isVisible():
            return
        provider = QFileIconProvider()
        for item, path in self.waiting_icons[:12]:
            item.setIcon(provider.icon(QFileInfo(path)))
        del self.waiting_icons[:12]
        if self.waiting_icons:
            QTimer.singleShot(10, self._load_icons)

    def showEvent(self, e):
        super().showEvent(e)
        self._load_icons()

    def _filter(self, text):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def add_line(self, who: str, text: str):
        mine = who == "Toi"
        bubble = QLabel(text, self.messages.parentWidget(), objectName="moi" if mine else "lui")
        bubble.setTextFormat(Qt.PlainText)
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bubble.setToolTip(f"{who} · {datetime.now():%H:%M}")
        # largeur selon le texte, pour que les messages courts restent compacts
        bubble.ensurePolished()
        metrics = bubble.fontMetrics()
        widest = max(metrics.horizontalAdvance(line) for line in text.split("\n"))
        bubble.setFixedWidth(min(320, widest + 28))
        row = QHBoxLayout()
        if mine:
            row.addStretch()
        row.addWidget(bubble)
        if not mine:
            row.addStretch()
        holder = QWidget()
        row.setContentsMargins(0, 0, 0, 0)
        holder.setLayout(row)
        self.messages.addWidget(holder)
        if self.messages.count() > 101:  # 1 ressort + 100 messages
            self.messages.takeAt(1).widget().deleteLater()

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
