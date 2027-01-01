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

## Architecture
- `main.py` : démarrage
- `core/` : réglages, commandes, coordination
- `ui/` : drone, barre de commande, icône
- `services/` : actions, applications, mises à jour, voix, notes, activité, démarrage auto
- `config.json` : nom, taille, vitesse, observation, pauses

## Données
Nom des applications actives et durées, plus tes notes, dans `data/` sur ton PC.
Rien n'est envoyé, sauf le texte d'une recherche que tu demandes (à Google). L'observation se coupe depuis l'icône.

## Limites
Les ordres sont des phrases prévues à l'avance (pas encore d'IA).
Les rappels sont perdus si tu quittes.

## Rappels et fichiers
- `rappelle-moi de boire dans 10 min`, `dans 1h30`, `à 18h30`, `demain à 9h`. Les rappels sont sauvegardés.
- `efface test.txt dans bureau`, `efface *.tmp`, `vide téléchargements`, `range téléchargements`, `trouve facture`.
- Rien n'est touché avant ton « oui ». Suppression vers la Corbeille, dossiers personnels uniquement.
- `concentration 25`, `verrouille le pc`.

Après mise à jour : relance `installer.bat` (nouvelle dépendance `send2trash`).
