"""Comprend ce que tu veux dire, même sans les mots exacts.

Chaque règle transforme une tournure en un ordre que Luxion connaît déjà.
Les règles doivent couvrir TOUTE la phrase : un bout reconnu ne suffit pas.
"""
import difflib
import json
import re
import unicodedata

from core.config import DATA_DIR


def fold(text: str) -> str:
    """Minuscules sans accents, de même longueur que le texte (pour reprendre tes mots)."""
    out = []
    for char in text:
        base = unicodedata.normalize("NFD", char)[0].lower()[:1] or char
        out.append({"’": "'", "-": " "}.get(base, base))
    return "".join(out)


START = re.compile(
    r"^(?:(?:euh|heu|alors|bon|dis(?: moi)?(?= (?:tu|est|peux|luxion))|hey|he|ok|s'il te plait|stp|luxion)[ ,]+"
    r"|(?:est ce que )?(?:tu )?(?:peux|pourrais|pourras|veux bien|voudrais bien)(?: tu)? (?:me |m')?"
    r"|(?:j'aimerais|j'aimerai|je voudrais|je veux) (?:bien )?que tu (?:me |m')?"
    r"|(?:j'aimerais|j'aimerai|je voudrais) (?:bien )?(?=savoir|voir|aller|ecouter|parler|envoyer|ouvrir)"
    r"|il faut que tu |essaye de |essaie de )+")
END = re.compile(r"(?:[ ,]+(?:s'il te plait|stp|merci(?: beaucoup)?|luxion|pour moi|maintenant|"
                 r"tout de suite|vite fait)|[ ]*[?!.]+)+$")


# « tu peux monter le son » : après « tu peux », le verbe est à l'infinitif
VERBS = {"mettre": "mets", "monter": "monte", "augmenter": "augmente", "baisser": "baisse",
         "couper": "coupe", "ouvrir": "ouvre", "lancer": "lance", "fermer": "ferme", "dire": "dis",
         "donner": "donne", "eteindre": "éteins", "redemarrer": "redémarre", "envoyer": "envoie",
         "prendre": "prends", "faire": "fais", "verrouiller": "verrouille", "arreter": "arrête",
         "demarrer": "démarre", "chercher": "cherche", "trouver": "trouve", "prevenir": "préviens",
         "formater": "formate", "enregistrer": "enregistre", "expliquer": "explique",
         "commenter": "commente", "executer": "exécute", "actualiser": "actualise"}


def trim(text: str) -> str:
    """Retire politesse et hésitations au début et à la fin."""
    text = " ".join(text.split())
    for _ in range(3):
        start = START.match(fold(text))
        if start:
            asked = re.search(r"peux|pourr|veu|que tu|faut|essa", start[0])
            text = text[start.end():]
            first = fold(text).split(" ", 1)[0]
            if asked and first in VERBS:
                text = VERBS[first] + text[len(first):]
        end = END.search(fold(text))
        if end and end.start() > 0:
            text = text[:end.start()]
    return text


P = r"(?: un peu| encore| beaucoup)?"
SON = r"(?:le |la |du |de la |ce )?(?:son|volume|musique)"
MEDIA = r"(?:la |le |cette |ce )?(?:musique|video|chanson|son|film|piste|lecture)"
PC = r"(?:mon |le |l')?(?:pc|ordi|ordinateur|machine)"

# (tournure, ordre). {0}, {1} reprennent tes propres mots.
RULES = [
    # phrases qui contiennent une négation : elles passent avant le filtre
    (r"(?:on |je )?n'?(?:y )?entends? (?:rien|pas assez)(?: du tout)?", "monte le son"),
    (r"(?:je (?:ne )?veux )?(?:plus|pas) qu'on m'entende", "coupe mon micro"),
    (r"n'oublie pas (?:de me |de )?(.+) (dans \d+ ?(?:min(?:utes?)?|h(?:eures?)?)|(?:demain )?a \d{1,2} ?h ?\d*)",
     "rappelle-moi de {0} {1}"),
    (r"(?:n'oublie pas|retiens|souviens toi|garde en tete|pense a noter) (?:que |qu'|de )?(.+)", "note {0}"),
]
RULES += [(r"(?:bouge (?:pas|plus)|ne bouge (?:pas|plus))", "reste")]
NEGATIVE_RULES = len(RULES)
RULES += [
    # --- Discord (avant les règles générales)
    (r"(?:dis|previens|ecris|repond[s]?|envoie) (?:a )?(?!moi\b|nous\b)(.+?) (?:que |qu'|: ?)(.+)",
     "envoie à {0} que {1}"),
    (r"(?:parler|discuter|tchater|chatter) (?:a|avec) (.+)", "va voir mon ami {0}"),
    (r"(?:je veux |on va )(?:parler|discuter) (?:a|avec) (.+)", "va voir mon ami {0}"),
    (r"(?:ouvre|montre)(?: moi)? (?:la |ma )?(?:conversation|discussion|discut) (?:de|avec) (.+)",
     "va voir mon ami {0}"),
    (r"(?:mute|demute|rends)[ ]?(?:moi)?(?: muet)?(?: sur discord)?|(?:coupe|ferme) moi le micro",
     "coupe mon micro"),
    (r"(?:je veux |)(?:plus )?(?:entendre personne|les entendre)|mets? moi en sourdine", "coupe le casque"),
    # --- son et musique
    (rf"(?:(?:mets?|monte|augmente|remonte|pousse)(?: moi)?{P} )?(?:{SON}{P} )?plus fort{P}"
     rf"|(?:monte|augmente|remonte|pousse)(?: moi)?{P} {SON}{P}|c'est (?:trop )?(?:bas|faible)", "monte le son"),
    (rf"(?:(?:mets?|baisse|diminue)(?: moi)?{P} )?(?:{SON}{P} )?moins fort{P}"
     rf"|(?:baisse|diminue|reduis)(?: moi)?{P} {SON}{P}|c'est (?:beaucoup )?trop fort|(?:ca )?fait trop de bruit",
     "baisse le son"),
    (rf"(?:coupe|desactive|eteins|enleve)(?: moi)? {SON}|silence total", "coupe le son"),
    (rf"(?:(?:mets?|met)(?: moi)? )?(?:{MEDIA} )?(?:en )?pause(?: {MEDIA})?"
     rf"|(?:arrete|stoppe|stop|relance|reprends?|remets?|continue|joue|lance)(?: moi)? {MEDIA}", "mets en pause"),
    (rf"(?:passe|change|saute|zappe)(?: de| a la| au)? ?{MEDIA}(?: suivante?)?|(?:la )?suivante"
     rf"|{MEDIA} d'apres", "musique suivante"),
    (rf"(?:reviens a |remets? )?{MEDIA} (?:d'avant|precedente?)", "musique précédente"),
    # --- infos
    (r"(?:(?:donne|dis)(?: moi)? |t'as |tu as |avoir |savoir )?l'heure|il est quelle heure|quelle heure",
     "quelle heure est-il"),
    (r"(?:(?:donne|dis)(?: moi)? )?(?:la date|quel jour)(?: (?:on est|sommes nous|d'aujourd'hui))?"
     r"|on est le combien", "quel jour on est"),
    (r"(?:est ce qu'il |il )?(?:va (?:t il )?(?:pleuvoir|neiger|faire (?:beau|chaud|froid))|fait (?:t )?(?:il )?(?:beau|chaud|froid|quel temps))"
     r"(?: aujourd'hui)?(?: (?:a|sur) (.+))?", "météo à {0}"),
    (r"(?:(?:donne|montre|dis)(?: moi)? |ouvre )?(?:la )?meteo(?: (?:a|de|pour) (.+))?", "météo à {0}"),
    (r"(?:(?:donne|dis)(?: moi)? )?combien (?:ca )?(?:font|fait) (.+)", "combien font {0}"),
    # --- PC
    (rf"{PC} (?:rame|est lent|bug|lague|chauffe)(?: beaucoup)?|comment (?:va|se porte) {PC}"
     r"|(?:c'est quoi )?(?:l'etat|la batterie)(?: .*)?|il (?:me )?reste combien de batterie", "état pc"),
    (r"(?:j'ai passe |ca fait )?combien de temps (?:sur|que|j'ai passe).*|qu'est ce que j'ai fait.*"
     r"|(?:montre|donne)(?: moi)? (?:mon )?(?:bilan|resume)(?: du jour)?", "bilan"),
    (r"(?:prends?|fais)(?: moi)? (?:une )?(?:photo|image|copie|capture) (?:de )?(?:mon |l')?ecran"
     r"|screenshot|screen", "capture d'écran"),
    (r"(?:cache|ferme|reduis|vire|enleve) (?:tout(?:es les fenetres)?|les fenetres)|je veux voir (?:le|mon) bureau",
     "réduis tout"),
    (rf"(?:eteins|arrete|coupe) (?:tout|{PC})|je vais (?:me coucher|dormir) eteins.*", "éteins le pc"),
    (rf"(?:redemarre|relance|reboot) {PC}", "redémarre le pc"),
    (rf"(?:verrouille|bloque) (?:tout|{PC}|l'ecran|la session)", "verrouille le pc"),
    (rf"mets? (?:{PC} |tout )?en veille", "mets le pc en veille"),
    # --- notes, rappels, fichiers
    (r"(?:fais|fait) moi penser (?:a |de )?(.+) (dans .+|(?:demain )?a \d.*)", "rappelle-moi de {0} {1}"),
    (r"(?:previens|avertis|reveille)(?: moi)? (dans .+?|(?:demain )?a \d{1,2} ?h ?\d*)(?: (?:de|pour|que) (.+))?",
     "rappelle-moi {0} {1}"),
    (r"(?:ecris|ajoute|mets|marque)(?: moi)?(?: ca)? dans mes notes ?(?:que |: ?)?(.+)"
     r"|(?:prends|fais) (?:une )?note ?(?:que |de |: ?)?(.+)", "note {0}{1}"),
    (r"(?:j'ai perdu|je (?:ne )?trouve (?:plus|pas)|retrouve(?: moi)?|cherche)"
     r" (?:mon |le |ma )?(?:fichier|dossier|document) (.+)", "trouve {0}"),
    (r"(?:fais|trie|range|nettoie|organise)(?: moi)?(?: le menage dans)? (?:mes |les |le dossier )(telechargements)",
     "range téléchargements"),
    (r"(?:(?:redis|repete)(?: moi)?.*|qu'est ce que tu (?:as|viens de) di(?:s|t)|pardon|quoi|hein)", "répète"),
    # --- internet et applis
    (r"(?:je (?:veux|voudrais) savoir|savoir) (.+)", "cherche {0}"),
    (r"((?:c'est quoi|qu'est ce (?:que|qu')|qui est|qui etait|comment (?:faire|on fait)|pourquoi) .+)",
     "cherche {0}"),
    (r"(?:trouve|regarde)(?: moi)? (.+) sur (?:internet|google|le net|le web)", "cherche {0}"),
    (r"(?:voir|regarder|ecouter) (?:un |une |des )?(.+) sur youtube", "cherche {0} youtube"),
    (r"(?:va|aller|emmene moi|mets? moi|amene moi) sur (.+\.[a-z]{2,})", "ouvre {0}"),
    (r"(?:va|aller|emmene moi|mets? moi|amene moi) sur (youtube|google|twitch|netflix|spotify)",
     "ouvre {0}.com"),
    (r"(?:j'ai envie de |je veux )?(?:jouer a|lancer|ouvrir) (.+)", "ouvre {0}"),
    (r"(?:demarre|allume|execute|mets? moi|sors moi)(?: l'appli(?:cation)?)? (.+)", "ouvre {0}"),
    (r"(?:arrete|quitte|ferme moi|vire) (?:l'appli(?:cation)? )?(?!luxion)(.+)", "ferme {0}"),
    # --- Luxion lui-même
    (r"(?:ramene toi|approche(?: toi)?|viens (?:la|me voir|par la)|rapplique)", "viens"),
    (r"(?:bouge|pousse toi|degage|va ailleurs|tu me genes)(?: de la)?", "va à gauche"),
    (r"(?:arrete de bouger|reste (?:la|tranquille)|stop la balade)", "reste"),
    (r"(?:va te promener|fais un tour|promene toi un peu)", "balade"),
    (r"(?:va dormir|repose toi|laisse moi(?: tranquille)?|bonne nuit)", "dors"),
    (r"(?:comment (?:tu marches|ca marche)|qu'est ce que je peux (?:te )?dire|besoin d'aide|aide moi)", "aide"),
]
COMPILED = [re.compile(pattern) for pattern, _ in RULES]
NEGATION = re.compile(r"\b(?:ne|pas|jamais)\b|\bn'")

CHAT = (
    (r"(?:salut|bonjour|coucou|bonsoir|hello|yo)(?: toi| a toi)?",
     ("Salut ! Qu'est-ce que je fais pour toi ?", "Coucou ! Je suis là.")),
    (r"(?:merci|super|genial|parfait|bravo|nickel|top)(?: .*)?", ("Avec plaisir.", "Quand tu veux.")),
    (r"(?:(?:salut |coucou )?(?:comment )?(?:ca va|tu vas bien|vas tu)(?: bien)?)",
     ("Ça va bien, merci. Et toi ?",)),
    (r"(?:qui es tu|t'es qui|tu es qui|comment tu t'appelles)",
     ("Je suis Luxion, ton compagnon de bureau.",)),
)


def interpret(text: str):
    """L'ordre que tu voulais sans doute donner, sinon None."""
    text = trim(text)
    plain = fold(text)
    negative = NEGATION.search(plain)
    for index, regex in enumerate(COMPILED):
        if negative and index >= NEGATIVE_RULES:
            return None  # « n'ouvre pas chrome » ne doit rien ouvrir
        match = regex.fullmatch(plain)
        if match:
            # reprend tes mots d'origine (accents, majuscules)
            words = [text[slice(*match.span(i))] if match[i] else ""
                     for i in range(1, regex.groups + 1)]
            command = RULES[index][1].format(*words)
            return " ".join(command.split()).removesuffix(" à")
    return None


def chat(text: str):
    """Réponses pour « salut », « merci »… sinon None."""
    plain = fold(trim(text)) or fold(text.strip())
    for pattern, answers in CHAT:
        if re.fullmatch(pattern, plain):
            return answers
    return None


TEACH = re.compile(r"^(?:quand|lorsque) je (?:te )?dis (.+?)[ ,]+(?:tu )?(?:fais|fait|lance|veux dire)[ ,]+(.+)$"
                   r"|^apprends (?:que )?(.+?) veut dire (.+)$", re.I)


def teaching(text: str):
    """(ta phrase, l'ordre voulu) si tu es en train de lui apprendre quelque chose."""
    match = TEACH.match(text.strip())
    if not match:
        return None
    said, order = match[1] or match[3], match[2] or match[4]
    return said.strip(' «»",'), order.strip(' «»",.')


class Memory:
    """Tes phrases à toi, gardées sur ce PC (data/appris.json)."""

    def __init__(self, path=None):
        self.path = path or DATA_DIR / "appris.json"
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.items = {}

    @staticmethod
    def key(text: str) -> str:
        return " ".join(re.sub(r"[^a-z0-9 ]", " ", fold(trim(text))).split())

    def _save(self):
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8")

    def learn(self, said: str, order: str):
        if self.key(said):
            self.items[self.key(said)] = order
            self._save()

    def recall(self, text: str):
        key = self.key(text)
        if key in self.items:
            return self.items[key]
        # une petite différence d'écoute est tolérée, pas un autre sens
        close = difflib.get_close_matches(key, self.items, n=1, cutoff=0.92)
        return self.items[close[0]] if close else None

    def clear(self):
        self.items = {}
        self._save()
