"""Lancement avec Windows (clé Run de l'utilisateur, sans droits admin)."""
import sys
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "CompagnonBureau"


def _command() -> str:
    pythonw = Path(sys.executable).with_name("pythonw.exe")  # sans console
    main = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{pythonw}" "{main}"'


def is_enabled() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            winreg.QueryValueEx(k, NAME)
        return True
    except OSError:
        return False


def set_enabled(enabled: bool):
    if winreg is None:
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, _command())
        elif is_enabled():
            winreg.DeleteValue(k, NAME)
