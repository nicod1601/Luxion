"""Interprète les ordres tapés. Ne dépend pas de l'interface."""
import re
from dataclasses import dataclass

from services.reminders import START


@dataclass
class Command:
    action: str
    arg: str = ""


PATTERNS = [
    (r"^(?:(?:mets?|mais)[- ]toi [àa] jour|mets? [àa] jour luxion)$", "maj_luxion"),
    (r"^v[ée]rifie[rz]? (?:ta|tes) (?:version|mises? [àa] jour)$", "version"),
    (r"^(?:aide|help)(?:[- ]moi)?(?: (.+?))?\s*\??$", "aide"),
    (r"^(?:qu'est[- ]ce que tu sais faire|que sais[- ]tu faire|tu sais faire quoi)\s*\??$", "aide"),
    (r"^viens(?: ici)?$", "venir"),
    (r"^va (?:en |au |à )?(haut|bas|gauche|droite|centre)$", "aller"),
    (r"^(?:reste|stop|pause)$", "rester"),
    (r"^(?:ferme[- ]toi|éteins[- ]toi|dors)$", "dormir"),
    (r"^(?:allume|réveille)[- ]toi$", "reveiller"),
    (r"^(?:balade|promène[- ]toi)$", "balade"),
    (r"^note (.+)$", "noter"),
    (r"^(?:mes )?notes$", "notes"),
    (r"^(?:mes )?rappels$", "rappels"),
    (r"^(?:annule|efface|supprime) (?:mes |les |tous les )?rappels$", "sans_rappel"),
    (r"^(?:efface[sr]?|supprime[sr]?)(?:[- ]moi)? (.+)$", "effacer"),
    (r"^vide (?!la corbeille)(.+)$", "vider"),
    (r"^(?:range|trie) (.+)$", "ranger"),
    (r"^(?:trouve|où est) (?:le fichier |le dossier )?(.+?)\s*\??$", "trouver"),
    (r"^verrouille (?:le |mon )?(?:pc|ordi(?:nateur)?)$", "verrouiller"),
    (r"^(?:mode )?concentration(?: (\d+))?(?: ?min(?:utes)?)?$", "concentration"),
    (r"^(?:résumé|bilan|qu'est[- ]ce que j'ai fait)\s*\??$", "bilan"),
    (r"^(?:état|etat) (?:du )?pc$", "etat"),
    (r"^(?:quitte|au revoir)$", "quitter"),
    (r"^v[ée]rifie[rz]? .*mises? [àa] jour.*$", "maj"),
    (r"^(?:mets?|mettre|mais) (?:[àa] jour)(?: .*)?$", "installer"),
    (r"^(?:(?:fais|lance|installe) )?(?:(?:les|mes) )?mises? [àa] jour(?: .*)?$", "installer"),
    (r"^apprends? (?:mon appel|ma voix)$", "apprendre"),
    (r"^(?:ouvre (?:le )?)?(?:panneau|menu)$", "panneau"),
    (r"^(?:tais[- ]toi|silence)$", "silence"),
    (r"^parle$", "parler"),
    (r"^(?:ouvr(?:e|es|ir)|lance[sr]?|démarre[sr]?)(?:[- ]moi)? (.+)$", "ouvrir"),
]


# « cherche », « fais-moi une recherche », « google »…
SEARCH = re.compile(
    r"^(?:(?P<nom>(?:(?:fais|fait|faire|fasses|lances?|lancer)(?:[- ]moi)? )?(?:une )?recherche)"
    r"|(?:re)?cherche[rsz]?(?:[- ]moi)?|google)(?![\w-])(?P<reste>.*)$", re.I)
WHERE = r"(?:(?:sur|dans) (?:google|internet|le web|le net)|google)"


def parse_search(text: str):
    """Renvoie ce qu'il faut chercher (« » si rien n'est précisé), sinon None."""
    match = SEARCH.match(text)
    if not match:
        return None
    query = re.sub(rf"^\s*{WHERE}(?![\w-])", "", match["reste"], flags=re.I).strip()
    if match["nom"]:  # « une recherche sur les chats » -> « les chats »
        query = re.sub(r"^(?:sur|de|pour|à propos de)(?: |$)", "", query, flags=re.I)
    query = re.sub(r"(?:^| )(?:sur|dans) (?:google|internet|le web|le net)$", "", query, flags=re.I)
    return query.strip()


def parse(text: str) -> Command:
    text = text.strip()
    text = re.sub(r"^(?:(?:est[- ]ce que )?(?:tu )?(?:peux|pourrais)(?:[- ]tu)?"
                  r"|je (?:veux|voudrais) que tu) (?:m'(?=ouvr)|me (?=fa|cherche|recherche|lance))?",
                  "", text, flags=re.I)
    text = re.sub(r" (?:s'il te pla[iî]t|stp)$", "", text, flags=re.I)
    if START.match(text):
        return Command("rappel", text)
    query = parse_search(text)
    if query is not None:
        return Command("chercher", query)
    for pattern, action in PATTERNS:
        match = re.match(pattern, text, re.IGNORECASE)
        if match:
            return Command(action, "|".join(g or "" for g in match.groups()))
    return Command("inconnu", text)
