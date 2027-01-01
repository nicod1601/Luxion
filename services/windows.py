"""Fenêtres et clavier (Windows). Les touches ne partent que vers la fenêtre attendue."""
from pathlib import Path

try:
    import psutil
    import win32api
    import win32con
    import win32gui
    import win32process
except ImportError:
    win32gui = None

VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D,
      "d": 0x44, "k": 0x4B, "m": 0x4D, "v": 0x56}


def _process(window) -> str:
    try:
        return psutil.Process(win32process.GetWindowThreadProcessId(window)[1]).name()
    except Exception:  # fenêtre fermée entre-temps, accès refusé...
        return ""


def current():
    return win32gui.GetForegroundWindow() if win32gui else None


def find(name: str):
    """Première fenêtre visible dont le programme ou le titre contient « name »."""
    if not win32gui or not name.strip():
        return None
    wanted, by_process, by_title = name.lower().strip(), [], []

    def visit(window, _):
        title = win32gui.GetWindowText(window)
        if win32gui.IsWindowVisible(window) and title:
            if wanted in Path(_process(window)).stem.lower():
                by_process.append(window)
            elif wanted in title.lower():
                by_title.append(window)

    win32gui.EnumWindows(visit, None)
    return (by_process + by_title or [None])[0]


def focus(window) -> bool:
    try:
        if win32gui.IsIconic(window):
            win32gui.ShowWindow(window, win32con.SW_RESTORE)
        press("alt")  # Windows n'autorise le changement de fenêtre qu'après une touche
        win32gui.SetForegroundWindow(window)
        return True
    except Exception:
        return False


def is_front(program: str) -> bool:
    return bool(win32gui) and _process(current()).lower() == program.lower()


def press(*keys: str):
    codes = [VK[k] for k in keys]
    for code in codes:
        win32api.keybd_event(code, 0, 0, 0)
    for code in reversed(codes):
        win32api.keybd_event(code, 0, win32con.KEYEVENTF_KEYUP, 0)


def show_desktop() -> bool:
    if not win32gui:
        return False
    press("win", "d")
    return True
