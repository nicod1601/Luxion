# Compagnon de bureau (Windows)

## Installation
1. Installer Python 3.10+ (python.org).
2. Décompresser le dossier à un endroit définitif.
3. Double-cliquer sur `installer.bat`.
4. Clic droit sur l'icône près de l'horloge > « Lancer au démarrage ».

## Utilisation
- Glisse le drone pour le déplacer.
- Clic : ouvre le panneau (discussion, aide, applications, mises à jour).
- Clic droit : barre de saisie rapide (Échap pour la fermer).
- Dans la saisie : propositions pendant la frappe, ↑ ↓ pour les anciens ordres.
- La barre au-dessus du drone affiche ce qu'il dit, pas ce qu'il entend.

## Aide
Écris « aide » ou « aide notes », ou ouvre l'onglet Aide. Double-clic sur un ordre pour l'utiliser.

## Recherche Google
« cherche les horaires du musée », « fais-moi une recherche sur les volcans »,
ou « fais une recherche » : il demande alors quoi chercher.
Les résultats s'ouvrent dans ton navigateur.

## Voix
- « OK Luxion » puis ton ordre (dans les 8 s), ou « OK Luxion, lance code ».
- « Stop Luxion » : il se tait.
- « Luxion, ferme-toi » : veille. « OK Luxion » ou un clic le rallume.
- Le micro reste ouvert (`"ecoute": false` pour le couper). Tout reste sur ton PC.
- Un mot mal compris ? Mets `"afficher_entendu": true` dans `config.json` pour voir ce qu'il
  entend, puis ajoute un alias : `"alias": {"vé es code": "vscode"}`.
- Voix masculine : Windows « Microsoft Paul » (pack de langue français).

## Son apparence
Clic droit sur l'icône près de l'horloge > « Changer son apparence… » et choisis une image.
Le fond uni est retiré tout seul. L'image reste dans `data/`, sur ton PC (jamais sur GitHub).
« Reprendre le drone d'origine » annule.

## Sa voix
- `voix naturelle` : la plus humaine. **En ligne** : ce qu'il dit à voix haute est envoyé à Microsoft
  (y compris tes notes ou messages quand il les lit). Désactivée par défaut.
- `voix locale` : Tom (Piper), sur ton PC. `voix windows` : celle du système.
- `quelle est ta voix` : dit laquelle il utilise vraiment.
- Une **vraie** voix : `.venv\Scripts\python enregistrer_voix.py` enregistre tes phrases dans
  `voix_perso/`. Elles remplacent la synthèse pour les phrases fixes.
- Autre voix en ligne : `"voix_nom": "fr-FR-HenriNeural"` dans `config.json`.

## Applications
Menu Démarrer, Microsoft Store, bureau, Steam et Epic. La liste est gardée et relue en arrière-plan.
- `actualise mes applications` après une installation.
- Logiciel portable : icône > « Ajouter une application… », ou dans `config.json` :
  `"dossiers_applis": ["D:/Portables"]`.

## VS Code
- `mes projets`, `ouvre le projet <nom>` (ceux que tu as déjà ouverts dans VS Code).
- `enregistre tout`, `formate le code`, `affiche le terminal`, `exécute le code`, `commente la sélection`,
  `nouveau fichier`, `ferme l'onglet`.
- `va à la ligne 42`, `va au fichier robot.py`, `cherche dans le projet paintEvent`.
- `état git`, `commit corrige la voix` (après ton « oui », rien n'est envoyé en ligne).
- `explique ce code` : sélectionne-le d'abord (IA locale Ollama). Dans le terminal, copie-le toi-même.
- `cherche cette erreur` : la dernière ligne de la sélection, sur Google, après ton « oui ».
- Les raccourcis sont ceux d'origine de VS Code : si tu les as changés, ces ordres suivront mal.

## Architecture
- `main.py` : démarrage
- `core/` : réglages, commandes, coordination
- `ui/` : drone, apparence, barre de commande, icône
- `services/` : actions, applications, VS Code, mises à jour, voix, notes, activité, démarrage auto
- `config.json` : nom, taille, vitesse, observation, pauses

## Données
Nom des applications actives et durées, plus tes notes, dans `data/` sur ton PC.
Rien n'est envoyé, sauf le texte d'une recherche que tu demandes (à Google), la ville d'une météo
(à Open-Meteo) et, si tu actives la voix naturelle, ce qu'il dit (à Microsoft).
L'observation se coupe depuis l'icône.

## Limites
Les ordres sont des phrases prévues à l'avance ; l'IA locale rattache les autres à l'une d'elles.
Les rappels sont sauvegardés et reviennent au redémarrage.

## Écoute précise
Après « OK Luxion », la phrase est relue par Whisper (sur ton PC). Relance `installer.bat`.
`"precision"` : `small` (précis), `base` (plus léger et rapide) ou `non`.
Whisper demande Python 3.14 ou plus ancien.

## Discord
`coupe mon micro`, `coupe le casque`, `va sur général sur discord`,
`envoie à Paul que j'arrive`. Le message est préparé, tu appuies sur Entrée.
Luxion affiche Discord et utilise ses raccourcis clavier, sans accès à ton compte.

Aussi : `passe sur chrome`, `réduis tout`, `répète`, `parle plus vite`,
et plusieurs ordres : « ouvre discord et monte le son ».

## Amis, serveurs et salons
- **Ami** : « va voir mon ami Paul », « envoie à Paul que salut ».
- **Serveur** : « va sur le serveur Les Potes », « salons de Les Potes ». On n'écrit pas à un serveur.
- **Salon** : « envoie dans le salon général de Les Potes que salut ».
- S'il y a plusieurs « général », Luxion demande lequel. Un message dans un salon ne part que si
  Discord affiche ce salon **et** ce serveur.

## Contacts et messages
- Onglet **Contacts** : recherche, destinataire, message, bouton Envoyer.
- À la voix : « envoie à Paul que j'arrive », puis « oui ».
- Il apprend les conversations que tu ouvres (option « Observer mon activité »).
- Pour tout avoir : Discord > Paramètres > Données et confidentialité > Demander mes données,
  puis bouton « Importer » (seule la liste des conversations est lue).
- `surnom de paulo_93 est Paul` : Luxion comprend le surnom et peut vérifier le destinataire.
- Les contacts restent dans `data/contacts.json`, non envoyé sur GitHub.

## Fenêtres et PC
`mets chrome à gauche`, `agrandis code`, `réduis discord`, `ferme brave`, `écris bonjour`,
`ouvre téléchargements`, `éteins le pc dans 30 min`, `annule l'extinction`.
Fermer, éteindre, redémarrer et mettre en veille demandent ton accord.

## Test du micro
Onglet **Micro** (ou `teste mon micro`) : niveau sonore, ce que Luxion comprend et choix du micro.
Pendant le test, aucun ordre n'est exécuté. Il s'arrête seul après 30 s.

Discord trop rapide pour ton PC ? Mets `"lenteur_discord": 1.5` dans `config.json`.

« Failed to create a model » : Luxion répare le modèle vocal seul (connexion nécessaire) et
contourne les chemins avec accents. Le modèle réparé est rangé dans `%LOCALAPPDATA%\Luxion`.

## Parle naturellement
« tu peux mettre plus fort », « il va pleuvoir à Rouen ? », « dis à Paul que j'arrive »,
« fais-moi penser à sortir le chien dans 10 min », « c'est quoi un trou noir ».

Une phrase à toi ? `quand je dis mode nuit, fais baisse le son` (gardé dans `data/appris.json`).

### IA locale (gratuite)
`installer.bat` installe [Ollama](https://ollama.com) et un modèle choisi selon ton PC :
`qwen3.5:2b` (moins de 8 Go de mémoire), `qwen3.5:4b` (le cas courant) ou `qwen3.5:9b`
(16 Go et carte NVIDIA de 8 Go). Compte jusqu'à 13 Go de disque. Rien n'est envoyé sur internet.
Elle comprend les phrases libres et explique ton code. Ce qu'elle propose est confirmé avant
toute action qui compte. `"ia": false` : ni installée ni utilisée. `"ia_modele"` impose un modèle.

## Nouveautés
- `météo à Rouen` (seul le nom de la ville est envoyé, à Open-Meteo).
- `combien font 12 fois 7`, `quelle heure est-il`, `minuteur 5 minutes`.
- `monte le son`, `mets en pause`, `musique suivante`.
- `capture d'écran` : dans Images/Luxion, uniquement quand tu le demandes.
- `tableau de bord`, `bilan semaine`.
- `mode travail` : routines définies dans `config.json`.
- Le rappel de pause et le bilan ignorent les moments où tu es absent.

## Rappels et fichiers
- `rappelle-moi de boire dans 10 min`, `dans 1h30`, `à 18h30`, `demain à 9h`. Les rappels sont sauvegardés.
- `efface test.txt dans bureau`, `efface *.tmp`, `vide téléchargements`, `range téléchargements`, `trouve facture`.
- Rien n'est touché avant ton « oui ». Suppression vers la Corbeille, dossiers personnels uniquement.
- `concentration 25`, `verrouille le pc`.

Après mise à jour : relance `installer.bat` (nouvelle dépendance `send2trash`).
