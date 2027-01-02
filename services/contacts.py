"""Carnet Discord, gardé sur ce PC dans data/ (jamais envoyé sur GitHub).

Trois sources : les conversations que tu ouvres (titre de la fenêtre), ce que tu
ajoutes, et l'export officiel « Mes données » de Discord. Aucun message n'est lu
et ton compte n'est jamais utilisé.
"""
import difflib
import json
import re
import unicodedata
import zipfile

from core.config import DATA_DIR


def norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in plain if c.isalnum() or c.isspace()).split())


def parse_title(title: str):
    """Titre de la fenêtre Discord -> (« ami » ou « salon », nom), sinon None."""
    title = re.sub(r"^\(\d+\)\s*", "", title.strip())
    title = re.sub(r"^Discord \| | [-|] Discord$", "", title).strip()
    if title.startswith("@") and len(title) > 1:
        return "ami", title[1:].strip()
    if title.startswith("#") and len(title) > 1:
        return "salon", title[1:].split(" | ")[0].strip()
    return None


class Contacts:
    def __init__(self, path=None):
        self.path = path or DATA_DIR / "contacts.json"
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.items = []

    def save(self):
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1),
                             encoding="utf-8")

    def _exact(self, name: str, kind=None):
        wanted = norm(name)
        return [c for c in self.items if (kind is None or c["kind"] == kind)
                and wanted in [norm(n) for n in [c["name"], *c["aliases"]]]]

    def add(self, name: str, kind: str = "ami", ident: str = "", save: bool = True):
        name = name.strip()
        if not norm(name):
            return None
        for contact in self.items:
            if ident and contact["id"] == ident:
                return contact
        found = self._exact(name, kind)
        if found:
            contact = found[0]
            contact["id"] = contact["id"] or ident
        else:
            contact = {"name": name, "kind": kind, "id": ident, "aliases": [], "uses": 0}
            self.items.append(contact)
        if save:
            self.save()
        return contact

    def matches(self, name: str) -> list:
        """Un seul résultat : c'est lui. Plusieurs : il faut préciser."""
        wanted = norm(name)
        if not wanted:
            return []
        found = self._exact(name)
        if not found:
            names = {norm(n): c for c in self.items for n in [c["name"], *c["aliases"]]}
            keys = [k for k in names if len(wanted) >= 3 and k.startswith(wanted)]
            keys = keys or difflib.get_close_matches(wanted, names, n=3, cutoff=0.75)
            found = list({id(names[k]): names[k] for k in keys}.values())
        return sorted(found, key=lambda c: -c["uses"])

    def nickname(self, name: str, nickname: str) -> bool:
        found = self.matches(name)
        if len(found) != 1 or not norm(nickname):
            return False
        # un surnom ne désigne qu'une personne
        for contact in self.items:
            contact["aliases"] = [a for a in contact["aliases"] if norm(a) != norm(nickname)]
        found[0]["aliases"].append(nickname.strip())
        self.save()
        return True

    def used(self, contact):
        contact["uses"] += 1
        self.save()

    def learn(self, title: str):
        parsed = parse_title(title)
        if parsed and not self._exact(parsed[1], parsed[0]):
            self.add(parsed[1], parsed[0])

    def import_package(self, path: str) -> int:
        """Lit seulement la liste des conversations (index.json) de l'export Discord."""
        with zipfile.ZipFile(path) as archive:
            name = next((n for n in archive.namelist()
                         if n.lower().endswith("messages/index.json")), None)
            if name is None:
                raise ValueError("index.json absent")
            index = json.loads(archive.read(name).decode("utf-8"))
        before = len(self.items)
        for ident, label in index.items():
            if not isinstance(label, str):
                continue
            direct = re.match(r"^Direct Message with (.+?)(?:#0|#\d{4})?$", label)
            if direct:
                who = direct[1]
                if not who.lower().startswith(("unknown", "deleted_user")):
                    self.add(who, "ami", ident, save=False)
            elif " in " in label:
                channel = label.split(" in ")[0]
                if channel.lower() != "unknown channel":
                    self.add(channel, "salon", ident, save=False)
        self.save()
        return len(self.items) - before
