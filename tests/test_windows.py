"""Les saisies restent dans le panneau (les petites fenêtres passaient derrière)."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from services.contacts import Contacts
from ui.contacts_tab import ContactsTab


class Forms(unittest.TestCase):
    def test_add_friend_server_channel(self):
        app = QApplication.instance() or QApplication([])
        book = Contacts(Path(tempfile.mkdtemp()) / "c.json")
        tab = ContactsTab(book)
        tab.show()
        for button, text in ((tab.add_friend, "@Paul"), (tab.add_server, "Les Potes")):
            button()
            self.assertTrue(tab.form.isVisible())
            tab.form.entry.setText(text)
            tab.form.accept()
            self.assertFalse(tab.form.isVisible())
        tab.tree.setCurrentItem(tab.tree.topLevelItem(0))
        tab.add_channel()
        tab.form.entry.setText("#général")
        tab.form.accept()
        self.assertEqual([c["name"] for c in book.of("ami")], ["Paul"])
        self.assertEqual([c["name"] for c in book.channels("Les Potes")], ["général"])
        tab.add_friend()
        tab.form.cancel()
        self.assertEqual(len(book.of("ami")), 1)
        tab.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
