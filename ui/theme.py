"""Couleurs et style communs."""
BG, CARD, LINE = "#0d1220", "#171f33", "#2a3654"
ACCENT, TEXT, MUTED = "#4fd1c5", "#e8f6ff", "#8a98b8"
STATES = {"calme": "#4fd1c5", "ecoute": "#ff6fae", "parle": "#ffc857", "pense": "#9d8cff", "veille": "#5b6478", "efface": "#ff5d4f"}
LABELS = {"calme": "En attente", "ecoute": "À l'écoute", "parle": "Parle",
          "pense": "Réfléchit", "veille": "Éteint", "efface": "Au travail"}

STYLE = f"""
QWidget {{ color:{TEXT}; font-family:'Segoe UI'; font-size:13px; }}
#fond {{ background:{BG}; border:1px solid {LINE}; border-radius:18px; }}
#titre {{ font-size:18px; font-weight:700; color:{ACCENT}; }}
QLineEdit, QPlainTextEdit, QListWidget, QComboBox {{ background:{CARD}; border:1px solid {LINE};
    border-radius:10px; padding:7px; }}
QLineEdit:focus {{ border-color:{ACCENT}; }}
QPushButton {{ background:{CARD}; border:1px solid {LINE}; border-radius:10px; padding:8px 12px; }}
QPushButton:hover {{ border-color:{ACCENT}; background:#1f2a45; }}
QTabWidget::pane {{ border:0; }}
QTabBar::tab {{ color:{MUTED}; padding:8px 8px; border-bottom:2px solid transparent; }}
QTabBar::tab:selected {{ color:{TEXT}; border-bottom:2px solid {ACCENT}; }}
QListWidget::item {{ padding:5px; border-radius:6px; }}
QListWidget::item:selected {{ background:#243253; }}
QTreeWidget {{ background:{CARD}; border:1px solid {LINE}; border-radius:10px; padding:5px; }}
QTreeWidget::item {{ padding:4px 2px; }}
QTreeWidget::item:hover, QTreeWidget::item:selected {{ background:#243253; }}
QScrollArea#discussion {{ background:{CARD}; border:1px solid {LINE}; border-radius:10px; }}
#messages {{ background:{CARD}; }}
QLabel#lui {{ background:#243253; border-radius:10px; padding:7px 10px; }}
QLabel#moi {{ background:#1d5b5a; border-radius:10px; padding:7px 10px; }}
QLabel#discret {{ color:{MUTED}; font-size:12px; }}
QPushButton#puce {{ padding:5px 8px; font-size:12px; }}
QProgressBar {{ background:{CARD}; border:1px solid {LINE}; border-radius:8px; }}
QProgressBar::chunk {{ background:{ACCENT}; border-radius:7px; }}
QScrollBar:vertical {{ background:transparent; width:8px; }}
QScrollBar::handle:vertical {{ background:{LINE}; border-radius:4px; min-height:24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QAbstractItemView {{ background:{CARD}; border:1px solid {LINE}; selection-background-color:#243253; }}
"""
