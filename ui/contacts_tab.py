"""Onglet Contacts : carnet Discord et envoi de message."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QCompleter, QFileDialog, QHBoxLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)


class ContactsTab(QWidget):
    send = Signal(object, str)  # contact, message
    open = Signal(object)
    imported = Signal(str)

    def __init__(self, contacts):
        super().__init__()
        self.contacts = contacts
        box = QVBoxLayout(self)
        self.search = QLineEdit(placeholderText="Chercher un contact ou un salon…")
        self.search.textChanged.connect(self.refresh)
        box.addWidget(self.search)
        self.list = QListWidget()
        self.list.itemClicked.connect(lambda i: self.select(i.data(Qt.UserRole)))
        self.list.itemActivated.connect(lambda i: self.open.emit(i.data(Qt.UserRole)))
        box.addWidget(self.list)

        row = QHBoxLayout()
        self.name = QComboBox(editable=True)
        self.name.setInsertPolicy(QComboBox.NoInsert)
        self.name.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.name.completer().setFilterMode(Qt.MatchContains)
        self.name.lineEdit().setPlaceholderText("Destinataire")
        row.addWidget(self.name, 1)
        self._button(row, "➕ Ajouter", self.add)
        box.addLayout(row)
        self.message = QPlainTextEdit(placeholderText="Ton message…")
        self.message.setFixedHeight(70)
        box.addWidget(self.message)
        row = QHBoxLayout()
        self._button(row, "📨 Envoyer", self.submit)
        self._button(row, "📥 Importer mes données Discord", self.import_file)
        box.addLayout(row)
        self.refresh()

    def _button(self, row, label, slot):
        button = QPushButton(label)
        button.clicked.connect(lambda: slot())
        row.addWidget(button)

    def refresh(self, _=None):
        query = self.search.text().casefold()
        ordered = sorted(self.contacts.items, key=lambda c: (-c["uses"], c["name"].casefold()))
        current = self.name.currentText()
        self.list.clear()
        self.name.clear()
        for contact in ordered:
            label = ("👤 " if contact["kind"] == "ami" else "# ") + contact["name"]
            if contact["aliases"]:
                label += f"  ({', '.join(contact['aliases'])})"
            self.name.addItem(contact["name"], contact)
            if query in label.casefold():
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, contact)
                self.list.addItem(item)
        self.name.setCurrentIndex(-1)
        self.name.setEditText(current)

    def showEvent(self, _):  # les contacts appris entre-temps apparaissent
        self.refresh()

    def select(self, contact):
        self.name.setEditText(contact["name"])
        self.message.setFocus()

    def current(self):
        text = self.name.currentText().strip()
        index = self.name.currentIndex()
        if index >= 0 and self.name.itemText(index) == text:
            return self.name.itemData(index)
        found = self.contacts.matches(text)
        return found[0] if len(found) == 1 else None

    def add(self):
        name = self.name.currentText().strip()
        if name:
            kind = "salon" if name.startswith("#") else "ami"
            self.contacts.add(name.lstrip("#@"), kind)
            self.refresh()

    def submit(self):
        message = " ".join(self.message.toPlainText().split())
        contact = self.current()
        if contact is None:
            self.imported.emit("Choisis un destinataire dans la liste, ou ajoute-le.")
        elif message:
            self.send.emit(contact, message)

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
        self.imported.emit(f"J'ai ajouté {count} contacts et salons.")
