"""Depuis combien de temps le clavier et la souris sont inactifs (rien n'est lu)."""


def idle_seconds() -> float:
    try:
        import ctypes

        class Info(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]

        info = Info()
        info.size = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000
    except (AttributeError, OSError):
        return 0.0


class BreakWatch:
    """Compte les minutes de présence ; une vraie absence remet à zéro."""

    def __init__(self, minutes: int):
        self.limit, self.worked = max(1, minutes), 0

    def tick(self, idle: float) -> bool:
        """À appeler chaque minute. Vrai quand une pause est due."""
        self.worked = 0 if idle >= 300 else self.worked + 1
        if self.worked >= self.limit:
            self.worked = 0
            return True
        return False
