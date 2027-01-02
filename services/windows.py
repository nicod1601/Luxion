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
      "a": 0x41, "d": 0x44, "k": 0x4B, "left": 0x25, "up": 0x26, "right": 0x27, "m": 0x4D, "v": 0x56,
      "c": 0x43, "f": 0x46, "g": 0x47, "j": 0x4A, "n": 0x4E, "p": 0x50, "s": 0x53, "u": 0x55,
      "w": 0x57, "f5": 0x74, "insert": 0x2D}


def _process(window) -> str:
    try:
        return psutil.Process(win32process.GetWindowThreadProcessId(window)[1]).name()
    except Exception:  # fenêtre fermée entre-temps, accès refusé...
        return ""


def current():
    return win32gui.GetForegroundWindow() if win32gui else None


def title(window) -> str:
    return win32gui.GetWindowText(window) if win32gui and window else ""


def program(window) -> str:
    return _process(window) if win32gui and window else ""


def close(window):
    """Demande la fermeture, comme la croix : l'appli peut proposer d'enregistrer."""
    win32gui.PostMessage(window, win32con.WM_CLOSE, 0, 0)


def minimize(window):
    win32gui.ShowWindow(window, win32con.SW_MINIMIZE)


def place(window, where: str) -> bool:
    """Range une fenêtre : « gauche », « droite » ou « plein »."""
    if not focus(window):
        return False
    if where == "plein":
        win32gui.ShowWindow(window, win32con.SW_MAXIMIZE)
    else:
        press("win", "left" if where == "gauche" else "right")
    return True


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


def find_program(*programs: str):
    """Première fenêtre visible d'un de ces programmes (« code.exe »)."""
    if not win32gui:
        return None
    wanted, found = {p.lower() for p in programs}, []

    def visit(window, _):
        if (win32gui.IsWindowVisible(window) and win32gui.GetWindowText(window)
                and _process(window).lower() in wanted):
            found.append(window)

    win32gui.EnumWindows(visit, None)  # dans l'ordre d'affichage : la plus récente d'abord
    return found[0] if found else None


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


def _scan(code: int):
    """(code matériel, drapeaux). « Inser » doit être la vraie touche, pas celle du pavé."""
    if code == VK["insert"]:
        return win32api.MapVirtualKey(code, 0), 1  # KEYEVENTF_EXTENDEDKEY
    return 0, 0


def press(*keys: str):
    codes = [VK[k] for k in keys]
    for code in codes:
        win32api.keybd_event(code, *_scan(code), 0)
    for code in reversed(codes):
        scan, flags = _scan(code)
        win32api.keybd_event(code, scan, flags | win32con.KEYEVENTF_KEYUP, 0)


def show_desktop() -> bool:
    if not win32gui:
        return False
    press("win", "d")
    return True
