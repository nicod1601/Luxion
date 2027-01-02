"""Onglet Discord : les amis d'un côté, les serveurs et leurs salons de l'autre."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QCompleter, QFileDialog, QHBoxLayout, QInputDialog,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)


def _button(row, label, slot):
    button = QPushButton(label)
    button.clicked.connect(lambda: slot())
    row.addWidget(button)


class ContactsTab(QWidget):
    send = Signal(object, str)  # destinataire, message
    open = Signal(object)
    imported = Signal(str)

    def __init__(self, contacts):
        super().__init__()
        self.contacts = contacts
        box = QVBoxLayout(self)
        self.search = QLineEdit(placeholderText="Chercher…")
        self.search.textChanged.connect(self.refresh)
        box.addWidget(self.search)
        self.views = QTabWidget()
        box.addWidget(self.views)

        page, layout = QWidget(), None
        layout = QVBoxLayout(page)
        self.friends = QListWidget()
        self.friends.itemClicked.connect(lambda i: self.select(i.data(Qt.UserRole)))
        self.friends.itemActivated.connect(lambda i: self.open.emit(i.data(Qt.UserRole)))
        layout.addWidget(self.friends)
        row = QHBoxLayout()
        _button(row, "➕ Ami", self.add_friend)
        layout.addLayout(row)
        self.views.addTab(page, "👤 Amis")

        page = QWidget()
        layout = QVBoxLayout(page)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(lambda i, _: self.select(i.data(0, Qt.UserRole)))
        self.tree.itemDoubleClicked.connect(lambda i, _: self.activate(i))
        layout.addWidget(self.tree)
        row = QHBoxLayout()
        _button(row, "➕ Serveur", self.add_server)
        _button(row, "➕ Salon", self.add_channel)
        _button(row, "↗ Ouvrir", lambda: self.activate(self.tree.currentItem()))
        layout.addLayout(row)
        self.views.addTab(page, "🏠 Serveurs")

        self.name = QComboBox(editable=True)
        self.name.setInsertPolicy(QComboBox.NoInsert)
        self.name.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.name.completer().setFilterMode(Qt.MatchContains)
        self.name.lineEdit().setPlaceholderText("Destinataire : un ami ou un salon")
        box.addWidget(self.name)
        self.message = QPlainTextEdit(placeholderText="Ton message…")
        self.message.setFixedHeight(60)
        box.addWidget(self.message)
        row = QHBoxLayout()
        _button(row, "📨 Envoyer", self.submit)
        _button(row, "📥 Importer mes données Discord", self.import_file)
        box.addLayout(row)
        self.refresh()

    @staticmethod
    def title(contact) -> str:
        if contact["kind"] == "ami":
            return f"👤 {contact['name']}"
        return f"# {contact['name']} — {contact['server'] or 'serveur inconnu'}"

    def refresh(self, _=None):
        query = self.search.text().casefold()

        def shown(contact):
            return query in " ".join([contact["name"], *contact["aliases"]]).casefold()

        def text(contact, icon):
            nick = f"  ({', '.join(contact['aliases'])})" if contact["aliases"] else ""
            return f"{icon} {contact['name']}{nick}"

        self.friends.clear()
        for friend in filter(shown, self.contacts.of("ami")):
            item = QListWidgetItem(text(friend, "👤"))
            item.setData(Qt.UserRole, friend)
            self.friends.addItem(item)

        self.tree.clear()
        servers = self.contacts.of("serveur")
        orphans = [c for c in self.contacts.of("salon") if not c["server"]]
        for server in servers + ([None] if orphans else []):
            rooms = self.contacts.channels(server["name"]) if server else orphans
            if server and not shown(server):
                rooms = list(filter(shown, rooms))
                if not rooms:
                    continue
            node = QTreeWidgetItem(self.tree, [text(server, "🏠") if server else "Serveur inconnu"])
            node.setData(0, Qt.UserRole, server)
            for room in rooms:
                QTreeWidgetItem(node, [text(room, "#")]).setData(0, Qt.UserRole, room)
            node.setExpanded(bool(query) or len(servers) <= 4)

        current = self.name.currentText()
        self.name.clear()
        for contact in self.contacts.of("ami") + self.contacts.of("salon"):
            self.name.addItem(self.title(contact), contact)
        self.name.setCurrentIndex(-1)
        self.name.setEditText(current)

    def showEvent(self, _):  # ce qui a été appris entre-temps apparaît
        self.refresh()

    def select(self, contact):
        if contact and contact["kind"] != "serveur":  # on n'écrit pas à un serveur
            self.name.setCurrentIndex(self.name.findText(self.title(contact)))
            self.message.setFocus()

    def activate(self, item):
        contact = item.data(0, Qt.UserRole) if item else None
        if contact:
            self.open.emit(contact)

    def current(self):
        text = self.name.currentText().strip()
        index = self.name.findText(text)
        if index >= 0:
            return self.name.itemData(index)
        found = self.contacts.matches(text, "ami")
        return found[0] if len(found) == 1 else None

    def _ask(self, question: str) -> str:
        text, ok = QInputDialog.getText(self, "Discord", question)
        return text.strip() if ok else ""

    def add_friend(self):
        if name := self._ask("Pseudo de ton ami :"):
            self.contacts.add(name.lstrip("@"), "ami")
            self.refresh()

    def add_server(self):
        if name := self._ask("Nom du serveur :"):
            self.contacts.add(name, "serveur")
            self.refresh()

    def add_channel(self):
        item = self.tree.currentItem()
        chosen = item.data(0, Qt.UserRole) if item else None
        if not chosen:
            self.imported.emit("Choisis d'abord le serveur dans la liste.")
            return
        server = chosen["name"] if chosen["kind"] == "serveur" else chosen["server"]
        if name := self._ask(f"Nom du salon dans {server} :"):
            self.contacts.add(name.lstrip("#"), "salon", server=server)
            self.refresh()

    def submit(self):
        message = " ".join(self.message.toPlainText().split())
        contact = self.current()
        if contact is None:
            self.imported.emit("Choisis un ami ou un salon dans la liste.")
        elif message:
            self.send.emit(dict(contact), message)

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Export Discord (package.zip)", "", "Zip (*.zip)")
        if not path:
            return
        try:
            count = self.contacts.import_package(path)
        except Exception:
            self.imported.emit("Je n'arrive pas à lire ce fichier. Choisis le zip envoyé par Discord.")
            return
        self.refresh()
        self.imported.emit(f"J'ai ajouté {count} amis, serveurs et salons.")
