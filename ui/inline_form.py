"""Petite saisie DANS le panneau : aucune fenêtre qui pourrait passer derrière."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


class InlineForm(QWidget):
    def __init__(self):
        super().__init__()
        self.action = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.question = QLabel()
        self.question.setWordWrap(True)
        box.addWidget(self.question)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.returnPressed.connect(self.accept)
        row.addWidget(self.entry, 1)
        for label, slot in (("✔ Ajouter", self.accept), ("✖", self.cancel)):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(button)
        box.addLayout(row)
        self.hide()

    def ask(self, question: str, action):
        """Affiche la question ; « action » reçoit le texte saisi."""
        self.action = action
        self.question.setText(question)
        self.entry.clear()
        self.show()
        self.entry.setFocus()

    def accept(self):
        text = self.entry.text().strip()
        if not text:
            self.entry.setFocus()
            return
        action = self.action
        self.cancel()
        if action:
            action(text)

    def cancel(self):
        self.action = None
        self.hide()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:  # ferme la saisie, pas tout le panneau
            self.cancel()
        else:
            super().keyPressEvent(e)
