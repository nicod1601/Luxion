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
    (r"^(?:quelle heure (?:est[- ]il|il est)|il est quelle heure)\s*\??$", "heure"),
    (r"^(?:(?:on est|nous sommes) quel jour|quel jour (?:on est|sommes[- ]nous)|quelle est la date)\s*\??$", "date"),
    (r"^(?:(?:donne[- ]moi |quelle est )?la )?m[ée]t[ée]o(?: (?:à|a|de|pour) (.+?))?\s*\??$", "meteo"),
    (r"^quel temps (?:fait[- ]il|il fait)(?: (?:à|a) (.+?))?\s*\??$", "meteo"),
    (r"^(?:combien (?:font|fait)|calcule) (.+)$", "calcul"),
    (r"^(?:monte|augmente) (?:le )?(?:son|volume)$|^plus fort$", "plus_fort"),
    (r"^(?:baisse|diminue) (?:le )?(?:son|volume)$|^moins fort$", "moins_fort"),
    (r"^(?:coupe|remets?) le son$|^muet$", "muet"),
    (r"^(?:mets? (?:en )?pause|lecture|reprends? la musique|mets? la musique en pause)$", "lecture"),
    (r"^(?:(?:musique|chanson|piste) suivante|suivant)$", "suivant"),
    (r"^(?:(?:musique|chanson|piste) pr[ée]c[ée]dente|pr[ée]c[ée]dent)$", "precedent"),
    (r"^(?:(?:fais|prends)(?:[- ]moi)? une )?capture(?: d['’ ]? ?[ée]cran)?$", "capture"),
    (r"^(?:(?:mets?|lance) )?(?:un )?minuteur (?:de )?(\S+(?: \S+)?) ?(?:min(?:utes?)?)$", "minuteur"),
    (r"^(?:tableau de bord|stats|statistiques)$", "tableau"),
    (r"^(?:bilan|résumé) (?:de la |de )?semaine$", "bilan_semaine"),
    (r"^(?:(?:lance|active) (?:le )?)?mode (?!concentration)(.+)$", "routine"),
    (r"^(?:mes )?contacts(?: discord)?$", "contacts"),
    (r"^ajoute (?:le contact (.+)|(.+) (?:à|aux|dans) (?:mes )?contacts)$", "ajouter_contact"),
    (r"^(?:le )?surnom de (.+?) (?:est|c'est) (.+)$", "surnom"),
    (r"^(?:envoie|[ée]cris|pr[ée]pare|poste)(?: un)?(?: message)? (?:dans|sur) (?!discord\b)(.+?)(?: sur discord)? ?(?::| que )\s*(.+)$", "discord_message"),
    (r"^(?:va|emm[èe]ne[- ]moi|ouvre|affiche)(?: (?:sur|dans|au))? ((?:le )?(?:serveur|salon|canal) .+?)(?: (?:sur|dans) discord)?$", "discord_aller"),
    (r"^(?:va voir|ouvre (?=la conversation))(?: sur| dans)? ((?:mon ami|mon amie|mon pote|mon contact|la conversation (?:de|avec)) .+?)(?: sur discord)?$", "discord_aller"),
    (r"^(?:mes |liste (?:mes )?)serveurs(?: discord)?$", "serveurs"),
    (r"^(?:mes |liste (?:mes )?)amis(?: discord)?$", "amis"),
    (r"^(?:les |liste les )?salons (?:de|du serveur|sur(?: le serveur)?) (.+)$", "salons"),
    (r"^ajoute (le serveur|le salon|mon ami|mon amie) (.+)$", "ajouter_type"),
    (r"^(?:teste?[rz]? (?:mon |le )?micro|test (?:du |de mon )?micro|(?:est[- ]ce que )?tu m'entends)\s*\??$", "test_micro"),
    (r"^oublie (?:tout )?ce que (?:tu as|je t'ai) appris$", "oublier"),
    (r"^(?:coupe|remets?|active|d[ée]sactive)(?:[- ]moi)? (?:mon |le )?micro(?: (?:sur |de )?discord)?$", "discord_micro"),
    (r"^(?:(?:coupe|remets?|active|d[ée]sactive) (?:mon |le )?casque|(?:mode )?sourdine)(?: (?:sur |de )?discord)?$", "discord_casque"),
    (r"^(?:envoie|[ée]cris|pr[ée]pare)(?: un)?(?: message)?(?: sur discord)? (?:à|au(?= salon| canal)) (.+?)(?: sur discord)? ?(?::| que | pour (?:lui )?dire(?: que)? )\s*(.+)$", "discord_message"),
    (r"^(?:(?:envoie|[ée]cris|nouveau)(?: un)? )?message(?: (?:à|pour) (.+?))?(?: sur discord)?$", "composer"),
    (r"^discord (?:va sur|va voir|ouvre) (.+)$", "discord_aller"),
    (r"^(?:ouvre|va sur|va voir) (.+) (?:sur|dans) discord$", "discord_aller"),
    (r"^(?:r[ée]duis tout|affiche le bureau|montre le bureau)$", "bureau"),
    (r"^(?:affiche|passe (?:sur|à)|reviens (?:sur|à)) (.+)$", "afficher"),
    (r"^(?:r[ée]p[èe]te|redis)(?:[- ]moi)?(?: ça)?$", "repeter"),
    (r"^parle plus (?:vite|rapidement)$", "plus_vite"),
    (r"^parle plus (?:lentement|doucement)$", "moins_vite"),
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
    (r"^(?:mets?|place|range) (.+?) (?:à|a) (gauche|droite)$", "placer"),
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
    (r"^(?:mets? )?(.+?) en (?:plein [ée]cran|grand)$|^agrandis (.+)$", "agrandir"),
    (r"^(?:r[ée]duis|minimise) (.+)$", "reduire"),
    (r"^ferme (?!toi)(.+)$", "fermer"),
    (r"^[ée]cris (.+)$", "taper"),
    (r"^(?:[ée]teins|arr[êe]te) (?:le |mon )?(?:pc|ordi(?:nateur)?)(?: dans (\d+) ?min(?:utes?)?)?$", "eteindre"),
    (r"^red[ée]marre (?:le |mon )?(?:pc|ordi(?:nateur)?)$", "redemarrer"),
    (r"^annule (?:l'extinction|l'arr[êe]t|le red[ée]marrage)$", "annuler_arret"),
    (r"^(?:mets? (?:le |mon )?(?:pc|ordi(?:nateur)?) en veille|veille du pc)$", "veille_pc"),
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
