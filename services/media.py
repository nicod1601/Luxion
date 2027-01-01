"""Volume et lecture : simule les touches multimédia du clavier."""
KEYS = {"plus_fort": (0xAF, 5), "moins_fort": (0xAE, 5), "muet": (0xAD, 1),
        "lecture": (0xB3, 1), "suivant": (0xB0, 1), "precedent": (0xB1, 1)}


def press(name: str) -> bool:
    try:
        from ctypes import windll
    except ImportError:
        return False
    key, times = KEYS[name]
    for _ in range(times):
        windll.user32.keybd_event(key, 0, 1, 0)
        windll.user32.keybd_event(key, 0, 3, 0)  # relâche
    return True
