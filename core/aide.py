"""Catalogue des ordres : sert à l'aide, aux suggestions et à la saisie automatique."""
import difflib
from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    category: str
    usage: str        # ce qu'on affiche
    description: str
    text: str         # ce qu'on met dans la zone de saisie
    run: bool = True  # False : il faut compléter, ou confirmer avec Entrée


ENTRIES = [
    Entry("Recherche et applis", "cherche <texte>", "Recherche sur Google", "cherche ", False),
    Entry("Recherche et applis", "ouvre <appli ou site>", "Appli ou site web", "ouvre ", False),
    Entry("Recherche et applis", "lance <appli>", "Lance une application", "lance ", False),
    Entry("Recherche et applis", "actualise mes applications", "Après une installation",
          "actualise mes applications"),
    Entry("VS Code", "mes projets", "Les projets récents", "mes projets"),
    Entry("VS Code", "ouvre le projet <nom>", "Dans VS Code", "ouvre le projet ", False),
    Entry("VS Code", "enregistre tout", "Tous les fichiers", "enregistre tout"),
    Entry("VS Code", "formate le code", "Fichier affiché", "formate le code"),
    Entry("VS Code", "affiche le terminal", "Affiche ou masque", "affiche le terminal"),
    Entry("VS Code", "exécute le code", "Débogage (F5)", "exécute le code", False),
    Entry("VS Code", "commente la sélection", "Aussi : décommente", "commente la sélection"),
    Entry("VS Code", "nouveau fichier", "Fichier vide", "nouveau fichier"),
    Entry("VS Code", "ferme l'onglet", "Fichier affiché", "ferme l'onglet"),
    Entry("VS Code", "cherche dans le projet <texte>", "Tous les fichiers", "cherche dans le projet ", False),
    Entry("VS Code", "va au fichier <nom>", "Ouverture rapide", "va au fichier ", False),
    Entry("VS Code", "va à la ligne <numéro>", "Saute à la ligne", "va à la ligne ", False),
    Entry("VS Code", "état git", "Fichiers modifiés", "état git"),
    Entry("VS Code", "commit <message>", "Après ton « oui »", "commit ", False),
    Entry("VS Code", "explique ce code", "Sélection, IA locale (Ollama)", "explique ce code"),
    Entry("VS Code", "cherche cette erreur", "Sélection, sur Google", "cherche cette erreur"),
    Entry("Voix", "voix naturelle", "Aussi : voix locale, voix windows", "voix naturelle", False),
    Entry("Voix", "quelle est ta voix", "Celle qu'il utilise", "quelle est ta voix"),
    Entry("Pratique", "météo à <ville>", "Temps du jour", "météo à ", False),
    Entry("Pratique", "combien font <calcul>", "Calculatrice", "combien font ", False),
    Entry("Pratique", "quelle heure est-il", "L'heure", "quelle heure est-il"),
    Entry("Pratique", "minuteur 5 minutes", "Compte à rebours", "minuteur 5 minutes", False),
    Entry("Pratique", "capture d'écran", "Dans Images/Luxion", "capture d'écran"),
    Entry("Pratique", "mode <nom>", "Ta routine (config.json)", "mode ", False),
    Entry("Musique et son", "monte le son", "Aussi : baisse, coupe", "monte le son"),
    Entry("Musique et son", "mets en pause", "Pause ou lecture", "mets en pause"),
    Entry("Musique et son", "musique suivante", "Aussi : précédente", "musique suivante"),
    Entry("Mon PC", "tableau de bord", "Jauges et temps", "tableau de bord"),
    Entry("Mon PC", "bilan semaine", "Les 7 derniers jours", "bilan semaine"),
    Entry("Discord", "coupe mon micro", "Micro coupé ou remis", "coupe mon micro"),
    Entry("Discord", "coupe le casque", "Sourdine", "coupe le casque"),
    Entry("Discord", "va voir mon ami <nom>", "Conversation privée", "va voir mon ami ", False),
    Entry("Discord", "va sur le serveur <nom>", "Ouvre un serveur", "va sur le serveur ", False),
    Entry("Discord", "va dans le salon <nom> de <serveur>", "Salon précis", "va dans le salon ", False),
    Entry("Discord", "envoie dans le salon <nom> de <serveur> que …", "Après ton « oui »",
          "envoie dans le salon ", False),
    Entry("Discord", "mes amis", "Tes contacts", "mes amis"),
    Entry("Discord", "mes serveurs", "Tes serveurs", "mes serveurs"),
    Entry("Discord", "salons de <serveur>", "Salons d'un serveur", "salons de ", False),
    Entry("Discord", "envoie à <ami> que <message>", "Un « oui » et ça part", "envoie à ", False),
    Entry("Discord", "message à <nom>", "Fenêtre d'envoi", "message à ", False),
    Entry("Discord", "mes contacts", "Ton carnet", "mes contacts"),
    Entry("Discord", "ajoute <nom> à mes contacts", "Nouveau contact", "ajoute ", False),
    Entry("Discord", "surnom de <nom> est <surnom>", "Nom plus facile à dire", "surnom de ", False),
    Entry("Fenêtres", "passe sur <appli>", "Affiche sa fenêtre", "passe sur ", False),
    Entry("Fenêtres", "réduis tout", "Montre le bureau", "réduis tout"),
    Entry("Fenêtres", "mets <appli> à gauche", "Aussi : à droite", "mets ", False),
    Entry("Fenêtres", "<appli> en plein écran", "Agrandit", "agrandis ", False),
    Entry("Fenêtres", "réduis <appli>", "Cache la fenêtre", "réduis ", False),
    Entry("Fenêtres", "ferme <appli>", "Après ton accord", "ferme ", False),
    Entry("Fenêtres", "écris <texte>", "Dans la fenêtre active", "écris ", False),
    Entry("Mon PC", "éteins le pc dans 30 min", "Après ton accord", "éteins le pc dans 30 min", False),
    Entry("Mon PC", "redémarre le pc", "Après ton accord", "redémarre le pc", False),
    Entry("Mon PC", "annule l'extinction", "Annule l'arrêt", "annule l'extinction"),
    Entry("Mon PC", "mets le pc en veille", "Après ton accord", "mets le pc en veille", False),
    Entry("Pratique", "ouvre téléchargements", "Ouvre un dossier", "ouvre téléchargements"),
    Entry("Voix", "teste mon micro", "Vérifie qu'il t'entend", "teste mon micro"),
    Entry("Luxion", "quand je dis <phrase>, fais <ordre>", "Lui apprendre ta façon",
          "quand je dis ", False),
    Entry("Luxion", "oublie ce que tu as appris", "Efface tes phrases",
          "oublie ce que tu as appris", False),
    Entry("Voix", "répète", "Redit la dernière phrase", "répète"),
    Entry("Voix", "parle plus vite", "Aussi : plus lentement", "parle plus vite"),
    Entry("Déplacement", "viens", "Vient vers la souris", "viens"),
    Entry("Déplacement", "va à gauche", "Aussi : haut, bas", "va à gauche"),
    Entry("Déplacement", "va à droite", "Côté droit", "va à droite"),
    Entry("Déplacement", "va au centre", "Milieu de l'écran", "va au centre"),
    Entry("Déplacement", "reste", "Ne bouge plus", "reste"),
    Entry("Déplacement", "balade", "Se promène", "balade"),
    Entry("Notes et rappels", "note <texte>", "Garde une note", "note ", False),
    Entry("Notes et rappels", "notes", "Les dernières notes", "notes"),
    Entry("Notes et rappels", "rappelle-moi dans 10 min", "Ajoute ton texte",
          "rappelle-moi dans 10 min ", False),
    Entry("Notes et rappels", "rappels", "Rappels prévus", "rappels", True),
    Entry("Notes et rappels", "annule les rappels", "Tout annuler", "annule les rappels", False),
    Entry("Notes et rappels", "concentration 25", "Minuteur de travail", "concentration 25", False),
    Entry("Fichiers", "efface <nom> dans <dossier>", "Vers la Corbeille", "efface ", False),
    Entry("Fichiers", "vide téléchargements", "Tout, après accord", "vide téléchargements", False),
    Entry("Fichiers", "range téléchargements", "Trie par type", "range téléchargements", False),
    Entry("Fichiers", "trouve <nom>", "Cherche un fichier", "trouve ", False),
    Entry("Mon PC", "verrouille le pc", "Verrouille la session", "verrouille le pc", False),
    Entry("Luxion", "mets-toi à jour", "Depuis GitHub", "mets-toi à jour", False),
    Entry("Luxion", "vérifie ta version", "Nouveauté sur GitHub ?", "vérifie ta version"),
    Entry("Mon PC", "état pc", "Processeur, mémoire", "état pc"),
    Entry("Mon PC", "bilan", "Temps par appli", "bilan"),
    Entry("Mon PC", "vérifie les mises à jour", "Sans installer",
          "vérifie les mises à jour"),
    Entry("Mon PC", "mets à jour", "Installe tout", "mets à jour", False),
    Entry("Voix", "silence", "Ne parle plus à voix haute", "silence"),
    Entry("Voix", "parle", "Réactive sa voix", "parle"),
    Entry("Voix", "apprends mon appel", "Ton « OK Luxion »",
          "apprends mon appel"),
    Entry("Luxion", "dors", "Met Luxion en veille", "dors"),
    Entry("Luxion", "réveille-toi", "Sort de la veille", "réveille-toi"),
    Entry("Luxion", "aide <sujet>", "Ouvre cette aide", "aide"),
    Entry("Luxion", "quitte", "Ferme le programme", "quitte", False),
]

VOICE_HELP = ("À la voix : « OK Luxion » puis ton ordre · « Stop Luxion » pour le faire taire · "
              "« Luxion, ferme-toi » pour la veille.")


def search(query: str) -> list[Entry]:
    """Entrées dont la catégorie, l'ordre ou la description contient la recherche."""
    query = query.lower().strip()
    return [e for e in ENTRIES
            if query in f"{e.category} {e.usage} {e.description}".lower()]


def suggest(text: str):
    """L'ordre le plus proche d'une phrase incomprise, sinon None."""
    words = text.lower().split()
    if not words:
        return None
    first_words = {}
    for entry in ENTRIES:
        first_words.setdefault(entry.text.split()[0], entry)
    close = difflib.get_close_matches(words[0], first_words, n=1, cutoff=0.7)
    return first_words[close[0]] if close else None
