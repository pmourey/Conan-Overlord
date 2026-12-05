# Conan Overlord

Deux interfaces expérimentales permettent de jouer au **même duel simplifié à
zones** : une version Python/Arcade et une version Godot/GDScript. Leurs
moteurs sont indépendants, mais utilisent le même scénario et sont comparés
action par action par des tests de conformité. Ce duel n'est **pas** encore une
adaptation complète ni une simulation fidèle des règles officielles de Conan.

## Prérequis et données Companion

- Python 3.10 ou plus récent ; les commandes ci-dessous utilisent `python3`.
- Godot 4.6 pour la version Godot (version déclarée dans `godot/project.godot`).
- Données et images du Conan Companion dans `godot/data/companion/` et
  `godot/assets/companion/`. Le duel utilise le plateau `Pict_Village`.

Depuis la racine du projet :

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tools/companion_sync.py --lang fr --only maps heroes tiles equipments spells tokens rules --download-images
```

La synchronisation nécessite une connexion et peut signaler des téléchargements
en échec ; vérifier sa sortie. Elle récupère les jeux de données nécessaires au
navigateur Godot, en plus du plateau utilisé par le duel. L'application signale
si le plateau ou son image sont absents. Après une synchronisation, ouvrir ou
rouvrir le projet dans l'éditeur Godot pour importer les images.

Les données, illustrations et règles du Companion ou du jeu peuvent être
protégées par des droits de tiers. Vérifier les autorisations applicables avant
de les partager ou de distribuer une version du jeu qui les contient. Les
fichiers du dossier local `Règles/` sont exclus de Git.

## Lancer la version Python/Arcade

Depuis la racine, avec l'environnement virtuel activé :

```bash
python main_zones.py
```

Deux joueurs se relaient sur le même écran. Cliquer sur une zone surlignée pour
se déplacer ; `A` attaque l'adversaire dans la même zone, `O` ramasse l'objet,
`E` termine la phase
et `R` recommence. Les personnages sont indiqués en vert et en rouge.

## Lancer la version Godot

1. Ouvrir Godot 4.6, importer le projet en sélectionnant
   `godot/project.godot`, puis attendre la fin de l'import des ressources.
2. Lancer le projet avec **F5** pour démarrer la scène principale
   `scenes/ZoneDuel.tscn`.
3. Cliquer sur une zone surlignée pour se déplacer ; utiliser les boutons pour
   attaquer, ramasser l'objet, terminer le tour ou recommencer. Le bouton **Ouvrir le navigateur
   Companion** donne accès aux plateaux, héros, tuiles, équipements et sorts ;
   **Retour au duel** revient à la partie.

En ligne de commande, si `godot` désigne Godot 4.6 :

```bash
godot --path godot --editor
godot --path godot
```

Le scénario est dans `res://data/scenarios/`, donc ne dépend pas d'un fichier
extérieur au projet Godot. Pour un export, configurer les modèles d'export
Godot et inclure les fichiers `*.json` dans les ressources non reconnues de
l'onglet Ressources du préréglage d'export ; vérifier également les droits de
distribution et les images réellement incluses. Aucun export n'est fourni.

## Fonctionnalités et limites

| Fonctionnalité | Python/Arcade | Godot/GDScript |
|---|---|---|
| Duel synchronisé | `main_zones.py` et `engine/zone_game.py` | `scenes/ZoneDuel.tscn` et `scripts/zone_game.gd` |
| Plateau Companion et zones | Image, polygones et pions | Image, polygones et pions |
| Règles du duel | Déplacement, attaque, objet à récupérer, phases et victoire | Les mêmes, testées contre Python |
| Navigateur des données Companion | Non | Plateaux, lignes de vue en surimpression, héros, tuiles, équipements et sorts |
| Anciens prototypes | `main.py` : Arcade sur grille avec IA et scénario Ymira ; un éventuel `main_simple.py` local est indépendant | Ancien écran de partie masqué ; navigateur conservé |

Dans le duel synchronisé, Conan et un garde ont chacun 3 points de vie. Le camp
actif dispose de 3 actions par phase : un déplacement entre deux zones reliées
ou une attaque dans la même zone coûte une action ; une attaque inflige un
point de dégât fixe. Conan peut aussi dépenser une action pour ramasser l'objet
en zone 13, puis gagne en l'apportant à la sortie en zone 1. Le garde ne peut
pas ramasser l'objet. Le premier camp à éliminer l'autre gagne également.
Terminer une phase rend les actions au camp suivant ; le tour avance après la
phase Overlord.
Les déplacements possibles sont **uniquement** les routes explicites du
scénario `godot/data/scenarios/zone_duel.json` ; elles sont fictives et ne
prétendent pas représenter les frontières ou restrictions officielles du
plateau.

Les deux anciens prototypes Python ne sont pas synchronisés avec ce duel.
L'ancienne partie Godot a été masquée car ses règles différaient. Dans le
duel commun, les dés, la ligne de vue, les attaques à distance, les gemmes,
la rivière de tuiles, les compétences, l'IA et les objectifs de scénario
officiels ne sont pas encore implémentés. L'overlay de ligne de vue du navigateur est
uniquement visuel. Le scénario Ymira existant est sur grille et n'a pas été
converti automatiquement en zones.

## Vérification de la synchronisation

```bash
python -m unittest discover -s tests -v
```

Pour comparer chaque réponse et chaque état Python à Godot, fournir le chemin
de l'exécutable Godot. Par exemple sur macOS :

```bash
GODOT_BIN="/Applications/Godot.app/Contents/MacOS/Godot" python -m unittest discover -s tests -v
"/Applications/Godot.app/Contents/MacOS/Godot" --headless --path godot --script res://scripts/zone_ui_smoke.gd
```

Sans `GODOT_BIN`, le test de comparaison entre moteurs est ignoré ; les tests
Python restent exécutés. Les scénarios de test sont dans
`godot/data/scenarios/zone_duel_cases.json`.

## Suite de la migration

Définir explicitement les zones et placements d'un véritable scénario, puis
ajouter progressivement règles de gemmes, dés, combat, phases, rivière,
objectifs et IA. Pour chaque règle : préciser sa référence, l'implémenter dans
les deux moteurs, enrichir les mêmes scénarios de conformité et ne l'exposer
dans les interfaces qu'une fois les comportements comparables. L'import des
données Companion ne suffit pas à lui seul à établir les règles de déplacement
ou de ligne de vue.
