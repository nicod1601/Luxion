"""Fichiers : limité aux dossiers personnels, suppression vers la Corbeille."""
import fnmatch
import os
import re
import shutil
from pathlib import Path

from PySide6.QtCore import QStandardPaths as Q

from core.config import ROOT

FOLDERS = {name: Path(Q.writableLocation(loc)).resolve() for name, loc in (
    ("bureau", Q.DesktopLocation), ("documents", Q.DocumentsLocation),
    ("téléchargements", Q.DownloadLocation), ("images", Q.PicturesLocation),
    ("vidéos", Q.MoviesLocation), ("musique", Q.MusicLocation))}
TYPES = {"Images": "jpg jpeg png gif webp bmp", "Documents": "pdf doc docx txt odt xlsx csv pptx",
         "Vidéos": "mp4 mkv avi mov", "Musique": "mp3 wav flac", "Archives": "zip rar 7z",
         "Installateurs": "exe msi"}


def folder(name):
    name = re.sub(r"^(?:(?:le |la |les |mes |mon )?(?:dossier )?)", "", name.strip().lower())
    return FOLDERS.get({"telechargements": "téléchargements", "videos": "vidéos"}.get(name, name))


def allowed(path):
    real = path.resolve()
    return (not path.is_symlink() and not path.name.startswith(".")
            and real not in FOLDERS.values() and real != ROOT
            and ROOT not in real.parents and real not in ROOT.parents
            and any(r in real.parents for r in FOLDERS.values() if r != Path.home()))


def find(pattern, where=None, limit=50):
    """Noms exacts (ou joker *.tmp), sur 3 niveaux au plus."""
    pattern, found = pattern.lower(), []
    for root in [where] if where else FOLDERS.values():
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in dirs + files:
                low = name.lower()
                path = Path(base, name)
                if (fnmatch.fnmatch(low, pattern) or path.stem.lower() == pattern) and allowed(path):
                    found.append(path)
                    if len(found) >= limit:
                        return found
            if len(Path(base).relative_to(root).parts) >= 2:
                dirs.clear()
    return found


def targets(text):
    """« tout dans X », « fichier Y dans X » -> liste de chemins."""
    text = text.strip().strip('"')
    if m := re.match(r"^(?:tout |le contenu )(?:dans |de |du )(.+)$", text, re.I):
        where = folder(m[1])
        return [p for p in where.iterdir() if allowed(p)] if where else []
    where = None
    if m := re.match(r"^(.+) (?:dans|de|du) (.+)$", text, re.I):
        if folder(m[2]):
            text, where = m[1], folder(m[2])
    text = re.sub(r"^(?:(?:le|la|les|mon|ma|mes) )?(?:(?:fichiers?|dossiers?) )?", "", text, flags=re.I)
    return find(text, where) if text.strip("*?. ") else []


def sortable(where):
    return [p for p in where.iterdir() if p.is_file() and allowed(p)
            and any(p.suffix[1:].lower() in t.split() for t in TYPES.values())]


def trash(path):
    from send2trash import send2trash
    if not allowed(path):
        raise PermissionError(path)
    send2trash(str(path))


def sort(path):
    kind = next(k for k, t in TYPES.items() if path.suffix[1:].lower() in t.split())
    (path.parent / kind).mkdir(exist_ok=True)
    dest, n = path.parent / kind / path.name, 1
    while dest.exists():
        n += 1
        dest = path.parent / kind / f"{path.stem} ({n}){path.suffix}"
    shutil.move(str(path), str(dest))
