"""Couleurs et style communs."""
BG, CARD, LINE = "#0d1220", "#171f33", "#2a3654"
ACCENT, TEXT, MUTED = "#4fd1c5", "#e8f6ff", "#8a98b8"
STATES = {"calme": "#4fd1c5", "ecoute": "#ff6fae", "parle": "#ffc857", "pense": "#9d8cff", "veille": "#5b6478"}
LABELS = {"calme": "En attente", "ecoute": "À l'écoute", "parle": "Parle",
          "pense": "Réfléchit", "veille": "Éteint"}

STYLE = f"""
QWidget {{ color:{TEXT}; font-family:'Segoe UI'; font-size:13px; }}
#fond {{ background:{BG}; border:1px solid {LINE}; border-radius:18px; }}
#titre {{ font-size:18px; font-weight:700; color:{ACCENT}; }}
QLineEdit, QPlainTextEdit, QListWidget {{ background:{CARD}; border:1px solid {LINE};
    border-radius:10px; padding:7px; }}
QLineEdit:focus {{ border-color:{ACCENT}; }}
QPushButton {{ background:{CARD}; border:1px solid {LINE}; border-radius:10px; padding:8px 12px; }}
QPushButton:hover {{ border-color:{ACCENT}; background:#1f2a45; }}
QTabWidget::pane {{ border:0; }}
QTabBar::tab {{ color:{MUTED}; padding:8px 14px; border-bottom:2px solid transparent; }}
QTabBar::tab:selected {{ color:{TEXT}; border-bottom:2px solid {ACCENT}; }}
QListWidget::item {{ padding:5px; border-radius:6px; }}
QListWidget::item:selected {{ background:#243253; }}
"""
