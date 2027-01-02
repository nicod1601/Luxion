"""Carnet Discord : amis, serveurs et salons, gardé sur ce PC dans data/ (jamais envoyé sur GitHub).

Trois sources : les conversations que tu ouvres (titre de la fenêtre), ce que tu
ajoutes, et l'export officiel « Mes données » de Discord. Aucun message n'est lu
et ton compte n'est jamais utilisé.
"""
import difflib
import functools
import json
import re
import unicodedata
import zipfile

from core.config import DATA_DIR


@functools.lru_cache(maxsize=50_000)
def norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.casefold()).replace("-", " ").replace("_", " ")
    return " ".join("".join(c for c in plain if c.isalnum() or c.isspace()).split())


def parse_title(title: str):
    """Titre de Discord -> (« ami » ou « salon », nom, serveur), sinon None."""
    title = re.sub(r"^\(\d+\)\s*", "", title.strip())
    title = re.sub(r"^Discord \| | [-|] Discord$", "", title).strip()
    if title.startswith("@") and len(title) > 1:
        return "ami", title[1:].strip(), ""
    if title.startswith("#") and len(title) > 1:
        name, _, server = title[1:].partition(" | ")
        return "salon", name.strip(), server.strip()
    return None


def parse_target(text: str):
    """« le salon général du serveur Minecraft » -> (« salon », « général », « Minecraft »)."""
    text = re.sub(r"^(?:dans |sur |au )", "", text.strip(), flags=re.I)
    if m := re.match(r"^(?:le )?serveur (.+)$", text, re.I):
        return "serveur", m[1], ""
    if m := re.match(r"^(?:le )?(?:salon|canal) (.+)$", text, re.I):
        rest = m[1]
        parts = re.split(r" (?:du|sur le|dans le) serveur ", rest, maxsplit=1, flags=re.I)
        if len(parts) == 1:
            parts = re.split(r" (?:de|sur|dans) (?!.* (?:de|sur|dans) )", rest, maxsplit=1, flags=re.I)
        return "salon", parts[0], parts[1] if len(parts) > 1 else ""
    if m := re.match(r"^(.+?) (?:du|sur le|dans le) serveur (.+)$", text, re.I):
        return "salon", m[1], m[2]
    if m := re.match(r"^(?:mon ami |mon amie |mon pote |mon contact |la conversation (?:de |avec ))(.+)$",
                     text, re.I):
        return "ami", m[1], ""
    return None, text.lstrip("#@"), ""


class Contacts:
    def __init__(self, path=None):
        self.path = path or DATA_DIR / "contacts.json"
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.items = []
        for item in self.items:  # carnet d'une version précédente
            item.setdefault("server", "")

    def save(self):
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1),
                             encoding="utf-8")

    @staticmethod
    def names(contact) -> list:
        return [norm(n) for n in [contact["name"], *contact["aliases"]]]

    def of(self, kind: str) -> list:
        return sorted((c for c in self.items if c["kind"] == kind),
                      key=lambda c: (-c["uses"], c["name"].casefold()))

    def server_of(self, name: str):
        """La fiche du serveur portant ce nom ou ce surnom."""
        return next((c for c in self.of("serveur") if norm(name) in self.names(c)), None)

    def channels(self, server: str) -> list:
        entry = self.server_of(server)
        wanted = norm(entry["name"] if entry else server)
        return [c for c in self.of("salon") if norm(c["server"]) == wanted]

    def add(self, name: str, kind: str = "ami", ident: str = "", server: str = "",
            save: bool = True):
        name, server = name.strip(), server.strip()
        if not norm(name):
            return None
        if kind == "salon" and server:
            entry = self.server_of(server)
            server = entry["name"] if entry else self.add(server, "serveur", save=False)["name"]
        same = [c for c in self.items if c["kind"] == kind]
        # deux salons « général » de serveurs différents restent distincts
        contact = next((c for c in same if ident and c["id"] == ident), None) or next(
            (c for c in same if norm(name) in self.names(c)
             and (kind != "salon" or norm(c["server"]) in ("", norm(server)))), None)
        if contact:
            contact["id"] = contact["id"] or ident
            contact["server"] = contact["server"] or server
        else:
            contact = {"name": name, "kind": kind, "id": ident, "server": server,
                       "aliases": [], "uses": 0}
            self.items.append(contact)
        if save:
            self.save()
        return contact

    def matches(self, name: str, kind=None, server: str = "") -> list:
        """Un seul résultat : c'est lui. Plusieurs : il faut préciser."""
        wanted = norm(name)
        if not wanted:
            return []
        pool = [c for c in self.items if kind is None or c["kind"] == kind]
        if server:
            entry = self.server_of(server) or next(iter(self.matches(server, "serveur")), None)
            where = norm(entry["name"] if entry else server)
            pool = [c for c in pool if norm(c["server"]) == where]
        found = [c for c in pool if wanted in self.names(c)]
        if not found:
            names = [(n, c) for c in pool for n in self.names(c)]
            found = [c for n, c in names if len(wanted) >= 3 and n.startswith(wanted)]
            if not found:
                close = difflib.get_close_matches(wanted, [n for n, _ in names], n=3, cutoff=0.75)
                found = [c for n, c in names if n in close]
            found = list({id(c): c for c in found}.values())
        return sorted(found, key=lambda c: -c["uses"])

    def nickname(self, name: str, nickname: str, kind=None) -> bool:
        found = self.matches(name, kind)
        if len(found) != 1 or not norm(nickname):
            return False
        # un surnom ne désigne qu'une seule chose de ce type
        for contact in self.of(found[0]["kind"]):
            contact["aliases"] = [a for a in contact["aliases"] if norm(a) != norm(nickname)]
        found[0]["aliases"].append(nickname.strip())
        self.save()
        return True

    def used(self, contact):
        contact["uses"] += 1
        self.save()

    def learn(self, title: str):
        parsed = parse_title(title)
        if parsed:
            kind, name, server = parsed
            before = (len(self.items), sum(bool(c["server"]) for c in self.items))
            self.add(name, kind, server=server, save=False)
            if (len(self.items), sum(bool(c["server"]) for c in self.items)) != before:
                self.save()

    def import_package(self, path: str) -> int:
        """Lit seulement les listes (index.json) des conversations et des serveurs."""
        with zipfile.ZipFile(path) as archive:
            def read(end):
                name = next((n for n in archive.namelist() if n.lower().endswith(end)), None)
                return json.loads(archive.read(name).decode("utf-8")) if name else None

            index = read("messages/index.json")
            servers = read("servers/index.json") or {}
        if index is None:
            raise ValueError("index.json absent")
        before = len(self.items)
        for ident, name in servers.items():
            if isinstance(name, str):
                self.add(name, "serveur", ident, save=False)
        for ident, label in index.items():
            if not isinstance(label, str):
                continue
            direct = re.match(r"^Direct Message with (.+?)(?:#0|#\d{4})?$", label)
            if direct:
                who = direct[1]
                if not who.lower().startswith(("unknown", "deleted_user")):
                    self.add(who, "ami", ident, save=False)
            elif " in " in label:
                channel, server = label.split(" in ", 1)
                if channel.lower() != "unknown channel":
                    self.add(channel, "salon", ident, server, save=False)
        self.save()
        return len(self.items) - before
