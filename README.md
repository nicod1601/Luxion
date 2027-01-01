# Compagnon de bureau (Windows)

## Installation
1. Installer Python 3.10+ (python.org).
2. Décompresser le dossier à un endroit définitif.
3. Double-cliquer sur `installer.bat`.
4. Clic droit sur l'icône près de l'horloge > « Lancer au démarrage ».

## Utilisation
Glisse le drone pour le déplacer, clique dessus pour ouvrir le panneau.

## Voix
Clique sur 🎤 puis parle. La reconnaissance est faite sur ton PC (Vosk).
Pour l'appeler par son nom, mets `"mot_reveil": true` dans `config.json` :
le micro reste alors ouvert en permanence. `"voix": false` le rend muet.

## Architecture
- `main.py` : démarrage
- `core/` : réglages, commandes, coordination
- `ui/` : drone, barre de commande, icône
- `services/` : actions, applications, mises à jour, voix, notes, activité, démarrage auto
- `config.json` : nom, taille, vitesse, observation, pauses

## Données
Nom des applications actives et durées, plus tes notes, dans `data/` sur ton PC.
Rien n'est envoyé. L'observation se coupe depuis l'icône.

## Limites
Les ordres sont des phrases prévues à l'avance (pas encore d'IA).
Les rappels sont perdus si tu quittes.
