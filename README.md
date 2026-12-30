# Sous-bois

Une hêtraie française d'octobre, humide et brumeuse, en 3D temps réel dans le navigateur. On s'y promène à la première personne ; la météo tourne toute seule, le ruisseau coule vraiment, et tout le son est spatialisé.

**Voir le site : <https://mablr.github.io/nature/>**

Il faut un navigateur avec WebGPU (Chrome ou Edge récents, Safari 26) et une vraie carte graphique. La page charge environ 65 Mo. Casque conseillé.

| Touche | Action |
| --- | --- |
| Flèches | marcher et tourner |
| Souris | regarder (cliquer pour la capturer) |
| Maj | presser le pas |
| C | promenade filmée |
| 1 à 6 | brume, éclaircie, vent, pluie, orage, rayons |
| 0 | météo libre |
| F, M, H | plein écran, silence, aide |

## Ce qu'il y a dedans

Aucun moteur de jeu : three.js r188 (`WebGPURenderer` et TSL), un graphe de rendu maison, aucune étape de compilation.

- **Eau** (`src/riviere.js`) : équations de Saint-Venant résolues sur GPU, mailles de 5 cm, schéma TVD, lit sec ou mouillé, frottement de Manning. Le débit se conserve : l'eau accélère où le lit se resserre, contourne les rochers, forme des ressauts et des contre-courants. La turbulence et l'écume sont transportées par le courant. La pluie fait monter le niveau, les bottes poussent l'eau, les feuilles flottent.
- **Lumière** (`src/shade.js`, `src/canopy.js`, `src/frame.js`) : carte de canopée cisaillée le long du soleil avec pénombre du disque solaire, volume de visibilité du ciel précalculé, transmission des feuilles, rebond et occlusion en espace écran par masque de visibilité (SSILVB), ombres de contact, brume volumétrique.
- **Reflets** : caméra miroir pour l'eau et les flaques, floutée selon la rugosité, réfraction jusqu'au vrai fond, caustiques, reflet du soleil GGX.
- **Végétation** (`src/instances.js`, `src/materials.js`, `src/wind.js`) : tri et niveaux de détail sur GPU, vent hiérarchique avec vélocités exactes, feuilles frappées par la pluie.
- **Image** : reconstruction temporelle avec détection du scintillement, exposition et balance des blancs automatiques, courbe type GT7, flou de bougé, bruit de capteur.
- **Son** (`src/audio.js`) : oiseaux, vent, pluie, tonnerre, pas selon le sol, ruisseau dont le volume suit le courant.

Les choix sont expliqués dans [docs/ETAT_DE_L_ART.md](docs/ETAT_DE_L_ART.md).

## Lancer en local

```bash
npx http-server . -p 8080
```

Puis ouvrir <http://localhost:8080>. Paramètres utiles : `?q=basse`, `?q=haute`, `?meteo=pluie`.

## Outils

`tools/` contient les scripts qui ont fabriqué la forêt : arbres, relief, sons, cuisson de la lumière, et le solveur de rivière hors ligne. Ils lisent des sources brutes de plusieurs gigaoctets (`raw/`) qui ne sont pas dans ce dépôt ; les fichiers d'`assets/` sont le résultat prêt à l'emploi.

```bash
python3 tools/world.py && node tools/riviere_roches.mjs && python3 tools/riviere.py 60
```

## Crédits

Textures et ciels : Poly Haven et ambientCG (CC0). Enregistrements sonores : licences CC0, CC BY et CC BY-SA, auteurs et liens dans [assets/credits.txt](assets/credits.txt), aussi accessibles depuis la page d'accueil. three.js et meshoptimizer : MIT.
