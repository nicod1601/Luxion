"""Applications installées : menu Démarrer, Microsoft Store, bureau, Steam, Epic…

L'analyse se fait en arrière-plan et son résultat est gardé dans data/applis.json,
pour que Luxion connaisse tes applications dès son démarrage.
"""
import difflib
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
from pathlib import Path

from PySide6.QtCore import QObject, Signal

# raccourcis qui ne sont pas des applications
JUNK = re.compile(r"uninstall|d[ée]sinstall|unins\d|read ?me|release notes|documentation|"
                  r"website|site web|\blicen[cs]e\b|\bmanual\b|manuel d|vc_?redist|crashpad|"
                  r"crash ?(?:handler|report)|redistributable", re.I)
LINKS = {".lnk", ".url", ".appref-ms"}


def _add(found: dict, seen: set, name: str, target: str):
    """La première source qui connaît un nom gagne."""
    name = name.strip()
    key = _compact(name)
    if key and key not in seen and not JUNK.search(name):
        seen.add(key)
        found[name] = target


def _files(folder: Path, suffixes, depth: int | None = None):
    """Fichiers d'un dossier ; « depth » limite la profondeur."""
    for base, dirs, names in os.walk(folder):
        if depth is not None and len(Path(base).relative_to(folder).parts) >= depth:
            dirs.clear()
        for name in names:
            if Path(name).suffix.lower() in suffixes:
                yield Path(base, name)


def start_menu(env=os.environ):
    for key in ("APPDATA", "PROGRAMDATA"):
        if env.get(key):
            for link in _files(Path(env[key], "Microsoft/Windows/Start Menu/Programs"), LINKS):
                yield link.stem, str(link)


def desktop(folders):
    for folder in folders:
        for link in _files(Path(folder), LINKS, depth=0):
            yield re.sub(r" - (?:Raccourci|Shortcut)$", "", link.stem), str(link)


def store_apps():
    """Toutes les entrées de « Démarrer », Microsoft Store comprises (Windows 8+)."""
    if os.name != "nt":
        return []
    command = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
               "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress")
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return parse_store(done.stdout)


def parse_store(output: str):
    try:
        data = json.loads(output)
    except ValueError:
        return []
    entries = data if isinstance(data, list) else [data]
    return [(e["Name"], "shell:AppsFolder\\" + e["AppID"]) for e in entries
            if e.get("Name") and e.get("AppID")
            and not e["AppID"].lower().startswith(("http://", "https://"))]


def _steam_root():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            return Path(winreg.QueryValueEx(key, "SteamPath")[0])
    except (ImportError, OSError):
        return None


def steam_games(root=None):
    root = root or _steam_root()
    if not root:
        return
    libraries = [Path(root)]
    try:
        text = Path(root, "steamapps/libraryfolders.vdf").read_text(encoding="utf-8")
        libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    except OSError:
        pass
    for library in dict.fromkeys(libraries):
        for manifest in Path(library, "steamapps").glob("appmanifest_*.acf"):
            try:
                text = manifest.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            name = re.search(r'"name"\s+"([^"]+)"', text)
            number = re.search(r'"appid"\s+"(\d+)"', text)
            if name and number and not re.match(r"Steamworks|Proton|Steam Linux", name[1]):
                yield name[1], f"steam://rungameid/{number[1]}"


def epic_games(env=os.environ):
    base = env.get("PROGRAMDATA")
    if not base:
        return
    for item in Path(base, "Epic/EpicGamesLauncher/Data/Manifests").glob("*.item"):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
            name, app = data["DisplayName"], data["AppName"]
        except (OSError, ValueError, KeyError):
            continue
        yield name, f"com.epicgames.launcher://apps/{app}?action=launch&silent=true"


def extra_folders(folders):
    """Logiciels portables : les dossiers de « dossiers_applis » (config.json)."""
    for folder in folders:
        for path in _files(Path(os.path.expandvars(folder)), LINKS | {".exe"}, depth=2):
            if not re.search(r"setup|install|updat|helper", path.stem, re.I):
                yield path.stem, str(path)


def scan(desktops=(), extra=(), added=None) -> dict:
    """Nom -> ce qu'il faut ouvrir. Une source en panne n'empêche pas les autres."""
    found, seen = {}, set()
    for source in (lambda: (added or {}).items(), start_menu, lambda: desktop(desktops),
                   store_apps, steam_games, epic_games, lambda: extra_folders(extra)):
        try:
            for name, target in source():
                _add(found, seen, name, target)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            print(f"Applications : une source est indisponible ({error})")
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def start(target: str):
    """Ouvre une application trouvée par scan()."""
    if target.startswith("shell:"):
        subprocess.Popen(["explorer.exe", target])
    else:
        os.startfile(target)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as error:
        print(f"Applications : impossible d'écrire {path.name} ({error})")


class Library(QObject):
    """Les applications connues, les ajouts à la main et les habitudes."""

    changed = Signal()
    _scanned = Signal(dict)  # du fil d'analyse vers l'interface

    def __init__(self, data_dir: Path, desktops=(), extra=()):
        super().__init__()
        self.desktops, self.extra = desktops, extra
        self.cache_file = data_dir / "applis.json"
        self.added_file = data_dir / "applis_ajoutees.json"
        self.usage_file = data_dir / "applis_usage.json"
        self.added = _read_json(self.added_file)
        self.usage = _read_json(self.usage_file)
        self.apps = {**_read_json(self.cache_file), **self.added}
        self.scanning = False
        self.scanned_at = 0.0
        self._scanned.connect(self._done)

    def refresh(self):
        if self.scanning:
            return
        self.scanning = True
        added = dict(self.added)

        def work():
            try:
                found = scan(self.desktops, self.extra, added)
            except Exception as error:  # ne jamais rester bloqué sur « analyse en cours »
                print(f"Analyse des applications impossible : {error}")
                found = {}
            self._scanned.emit(found)

        threading.Thread(target=work, daemon=True).start()

    def _done(self, found: dict):
        self.scanning = False
        self.scanned_at = time.monotonic()
        if found:
            self.apps = {**found, **self.added}
            _write_json(self.cache_file, self.apps)
        self.changed.emit()

    def add(self, path: str) -> str:
        name = Path(path).stem
        self.added[name] = self.apps[name] = path
        _write_json(self.added_file, self.added)
        self.changed.emit()
        return name

    def used(self, name: str):
        self.usage[name] = self.usage.get(name, 0) + 1
        _write_json(self.usage_file, self.usage)

    def favorites(self) -> list:
        """Les plus lancées d'abord (aide la reconnaissance vocale)."""
        return sorted(self.apps, key=lambda n: -self.usage.get(n, 0))

    def find(self, name: str):
        return find(name, self.apps, self.usage)


def _words(text: str) -> list:
    plain = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain)


def _score(words: list, query: str, name: str) -> float:
    parts = _words(name)
    compact = "".join(parts)
    if not compact:
        return 0
    if compact == query:
        return 100
    if len(query) < 3:
        return 0
    if all(any(p.startswith(w) for p in parts) for w in words):  # « word », « obs stu »
        return 80
    if any("".join(parts[i:]).startswith(query) for i in range(len(parts))):
        return 75
    if len(parts) > 2 and query == "".join(p[0] for p in parts):  # initiales
        return 65
    if len(query) >= 4 and query in compact:
        return 60
    close = difflib.SequenceMatcher(None, query, compact).ratio()
    if len(words) == 1 and len(query) >= 5:  # un mot mal entendu dans un nom long
        close = max([close] + [difflib.SequenceMatcher(None, query, p).ratio() * 0.95 for p in parts])
    return close * 60 if close >= 0.75 else 0


def find(name: str, apps: dict, usage: dict | None = None):
    """Le nom de l'application qui correspond le mieux, sinon None."""
    words = _words(name)
    query = "".join(words)
    if not query:
        return None
    usage = usage or {}
    best = max(((_score(words, query, n), usage.get(n, 0), -len(n), n) for n in apps),
               default=(0, 0, 0, None))
    return best[3] if best[0] > 0 else None


# Différentes façons de dire la même application (comparées sans espaces ni accents)
ALIASES = {
    "vscode": "vscode vs code vesecode visualstudiocode visualcode vecode cote vscote",
    "chrome": "chrome googlechrome crome",
    "edge": "edge microsoftedge",
    "calculatrice": "calculatrice calculette",
    "explorateur": "explorateur explorateurdefichiers fichiers",
    "bloc-notes": "blocnotes blocnote notepad",
    "discord": "discord discorde",
    "terminal": "terminal invitedecommande",
}
FULL_NAMES = {"vscode": "visual studio code", "chrome": "google chrome", "edge": "microsoft edge"}


def _compact(text: str) -> str:
    return "".join(_words(text))


def canonical(spoken: str, extra: dict | None = None) -> str:
    spoken = re.sub(r"^(?:le |la |les |l'|l |mon |ma )", "", spoken.lower().strip())
    key = _compact(spoken)
    for said, target in (extra or {}).items():
        if _compact(said) == key:
            return target
    if key == "code":
        return "vscode"
    for name, variants in ALIASES.items():
        if key in variants.split() or key == _compact(name):
            return name
    return spoken
