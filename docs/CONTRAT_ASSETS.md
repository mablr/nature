# Forêt — contrat technique et direction artistique

**But** : page web WebGPU (three.js r188, WebGPURenderer + TSL). Une forêt française humide d'octobre (hêtraie-chênaie-sapinière, type Vosges / Morvan) qu'on
confondrait avec une VIDÉO filmée au téléphone / caméra. Réalisme photographique avant tout : couleurs désaturées et naturelles (jamais « jeu vidéo »),
imperfections, irrégularité, matière mouillée, mousse, feuilles mortes de hêtre rousses, brume. Cible ≥30 fps sur Mac Apple Silicon.

## Conventions
- Mètres, Y haut, main droite, faces CCW. Objet : pied à l'origine (0,0,0), enfoncé de quelques cm sous y=0 si posé au sol.
- Maillages : `tools/meshio.py` -> `save(out, meshes)`, attributs pos, nor, uv, col, idx. Formats publiables : json, webp, mp3, js uniquement (PAS de glb/ktx2/bin).
- col (linéaire 0..1) : R = occlusion ambiante cuite (1 = dégagé), G = poids de vent (0 au tronc/pied .. 1 aux extrémités), B = phase aléatoire par branche/feuille/fronde, A = végétal : poids de flottement de feuille (bord libre 1, attache 0) ; écorce/pierre/bois : masque de mousse 0..1.
- Textures WebP, puissances de 2 : `X_c.webp` = albédo sRGB (RGB) + A opacité pour le feuillage ; `X_n.webp` = données linéaires : RG normale tangente (Y+ OpenGL), B rugosité, A hauteur (sol/écorce) ou AO (accessoires) ou transmission/épaisseur (feuillage). `meshio.tex(path, rgba, q)` ; q 88-92 couleur, 92-95 données. Albédo = valeur sèche, réaliste (0.03..0.5 linéaire), sans ombre ni reflet cuits.
- Feuillage : dilater la couleur sous l'alpha=0 (pas de liseré), rester 2 faces (une seule nappe de triangles, le shader gère le dos).
- LOD : suffixes `_L0` (<14 m), `_L1` (14-40 m), `_L2` (>40 m, dans la brume). Les silhouettes et teintes moyennes doivent coïncider entre LOD.
- Déterministe : graines fixes. Scripts dans `tools/`, téléchargements dans `raw/<sujet>/` (non publié), résultats dans `assets/`.
- Sources CC0 uniquement (Poly Haven, ambientCG) sauf audio (CC0 préféré, CC BY accepté avec crédit). Noter source+licence dans `assets/CREDITS_<sujet>.md`.
- Outils : python3 avec bpy 5.3 (Blender headless, Cycles CPU seulement, pas d'EEVEE), numpy, scipy, pillow, sharp, meshoptimizer. 4 cœurs partagés par ~5 agents : `scene.render.threads=2`, rendus de contrôle ≤ 960x540 et ≤ 48 spp + débruitage, commandes ≤ ~1 min chacune (sinon arrière-plan / découpe).
- Ne pas toucher à index.html, src/ (sauf mention), ni aux fichiers d'un autre lot. Pas de publication. Ne rien supprimer hors de ses propres fichiers.
- TOUJOURS regarder ses rendus (outil Read sur les PNG, dans shots/<lot>/) et itérer jusqu'à ce que ce soit photographiquement crédible, comparé mentalement à une vraie photo de forêt.
