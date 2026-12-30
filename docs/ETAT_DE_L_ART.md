# Plan « on dirait une vidéo » : synthèse pour l'auteur du moteur

**Preuves.**
- [V] : vérifié par moi (code r188 local, `src/` du projet, page ouverte ou calcul refait).
- [R] : repris d'un des cinq rapports, non revérifié.
- [P] : proposition à régler à l'œil.
- Tous les ms sont des **estimations M1/M2 à 1152×648 internes**. Rien n'a été mesuré sur Mac et les extraits ne sont pas testés.

J'ai lu `core, wind, shade, instances, materials, terrain.js` pendant leur écriture : ils ont pu changer depuis.

**Déjà bon [V], ne pas refaire :**
- vitesse avec le vent à t-1 (`P1`, `timePrev`, `gustP`, `windPrev`) ;
- MRT `color.a` = part ambiante ;
- volume SH et transmission par les deux faces ;
- fondu de LOD, reflets planaires.

## Contradictions tranchées

| Sujet | Décision |
|---|---|
| Brume : raymarch ½ rés. ou froxels | **Froxels.** Sur feuillage ajouré, l'upsampling bilatéral échoue aux discontinuités de profondeur. Gouttes et feuilles volantes lisent le même volume. |
| Canopée : 4096² + PCSS ou 2048² préfiltrée | **2048² RGBA préfiltrée, calculée au chargement** (n°5). |
| 2-3 cascades | **1 cascade proche + carte de canopée.** Garder la lointaine en option A/B. |
| Borner gHG à 0,93 | **Non** : j'ai recalculé, la phase passe de 21 à 60 × l'isotrope à 5°. Prendre la phase du n°10. |
| Mip bias (-1,74 / -1,2 / -0,74) | Écorce et sol **-1,0** ; couleur des feuilles **-0,7** ; alpha et normales **0**. |
| Poids TAAU (0,025 / 0,05-0,08) | **0,05** ; 0,08 sous orage. |
| Obturateur 180° ou variable | Temps de pose de la **caméra virtuelle** (n°3). |
| Auto-exposition (0,25 à 3 s) | 0,35 s si surexposé, 0,9 s si sous-exposé. |
| SSGI ou GTAO | **`ao()` d'abord** : r188 a une vraie épaisseur de rejet [V]. Pas de SSGI, le GI est cuit. |
| Vent : ressort avec état ou fonction pure | **Ressort sur le tronc seul**, avec état N et N-1 dans le même buffer. Le reste demeure pur. |
| Gouttes sur l'objectif | **Voile flou**, jamais de gouttes nettes. |

## Ordre du pipeline
Compute (culling, arbres, froxels) → ombre proche → reflet si flaque visible → **scène** (opaques sans discard, puis feuillage, puis eau) → AO + contact → composition brume (0,6) → TAAU → pluie en pleine résolution → flou + rolling shutter → DoF proche → voile/bloom → exposition → bruit → LUT → netteté.

---

## A. Socle : à faire avant de juger l'image

**1. Un seul appareil : téléphone 24-26 mm** — coût négatif
- `camera.fov = 43` (vertical). Sortie ≤ 1920×1080 agrandie en CSS, rendu interne à 60 %.
- 30 i/s verrouillées sur l'horodatage : `if (t - last < 33.3 - 4) return;`. Compter une rAF sur deux casse à 120 Hz.
- Piège : à 43°, tout paraît 1,47× plus grand qu'à 60°. Si les seuils 14/40 m ont été pensés à 60°, mettre `U.lodScale = 1.45` [V, calcul].
- Source : image [R].

**2. Caméra portée** — 0 ms
- Pilotée par la **distance** : pas de 0,62 m à 1,1 m/s.
- Vertical ±1,8 cm (+20 % d'harmonique 2) ; latéral ±2 cm à f/2 ; roulis ±0,35° et lacet ±0,4° à f/2 ; tangage ±0,3°.
- Talon : ressort 11 Hz, ζ 0,25, 0,08°. Dérive 0,1-3 Hz de 0,35° RMS. Tremblement 8-11 Hz de 0,02°.
- Regard → caméra : ω 5 rad/s, ζ 0,8. Recadrage de 2-9° toutes les 5-14 s, en *minimum jerk*.
- Piège : deux sinus purs se repèrent vite. Varier chaque pas de 4 %.
- Source : LMU et NASA, via mouvement [R].

**3. Exposition = temps de pose = ISO = bruit** — 0,2 ms
- Histogramme 64 bins sur un mip 1/8, pondéré vers le bas du cadre, moyenne entre percentiles 10 et 90.
```wgsl
let e = log2(0.49 / Lavg) - ev;                 // cible du n°4
if (abs(e) > 0.15) { ev += e*(1.0-exp(-dt/select(0.9,0.35,e<0.0))); }
let need = 6.7 * exp2(ev - evPluie);            // pluie : 1/60 s, ISO 400
let shutter = clamp(need/50.0, 0.001, 1.0/60.0);
let iso = clamp(need/shutter, 50.0, 3200.0);
```
- Retrancher 0,3 à 0,7 EV à la cible par temps sombre, sinon l'orage paraît gris clair.
- Balance des blancs corrigée à 60-70 % seulement, constante de 3 s.
- Piège : le ciel entre les branches **doit** cramer.

**4. Tone mapping GT7 en LUT 3D** — 0,1 ms
- Code MIT, Rec.2020 linéaire en entrée. LUT 48³ en `rgba16float`, entrée log2 de -10 à +6 EV.
- Courbe SDR (x linéaire) : sous x = 1,11, `mix(0.538*pow(x/0.538,1.28), x, smoothstep(0,0.538,x))` ; au-dessus, `2.96333 - 3.37335*exp(-0.539568*x)`. Écrêter à 2,5 puis diviser par 2,5 [V].
- Gris moyen à x = 0,49, soit 122/255 ; blanc à +2,9 EV [V]. Look : verts vers l'olive, saturation 0,9.
- Piège : cette courbe n'est pas GT7 complet. Cuire aussi le mélange 60 % ICtCp, sinon les teintes dérivent.
- Source : [code GT7](https://blog.selfshadow.com/publications/s2025-shading-course/pdi/supplemental/gt7_tone_mapping.cpp) [V].

**5. Carte de canopée cisaillée, calculée au chargement** — 0,1 ms/image, ~100 ms une fois. **Priorité « waouh » n°1**
- Pourquoi : `lightvol` est à 2 m [V]. Il ne peut donner ni rais fins ni taches de soleil.
- Une passe sur les arbres L1, UV `(P.xz - S.xz/S.y*P.y)/160`, avec copies ±160 m aux bords.
- Sortie : 8 tranches de hauteur au-dessus du sol (bornes 3, 5.5, 8, 11, 14.5, 18, 22, 26 m) dans les canaux de 2 RGBA8, blending `MaxEquation`.
- Puis, pour les récepteurs à h = 0, 3, 8, 18 m : `T = Π(1 - disque(tranche_j, r))`, `r = 0.00465*Δy/S.y`, étiré de `1/S.y` dans l'azimut, 32 taps.
- Soleil à 28,4° : un bouquet 15 m plus haut donne **29 cm de pénombre** [V]. Texel de 7,8 cm : suffisant.
```wgsl
fn canopy(p: vec3f) -> f32 {
  let uv = (p.xz - S.xz/S.y*p.y)/160.0 + sway(p);          // repeat
  let t = textureSampleLevel(canopyT, rep, uv, 0.0);
  let h = p.y - terrainH(p.xz);
  let a = mix(mix(mix(t.x,t.y,saturate(h/3.0)), t.z, saturate((h-3.0)/5.0)),
              t.w, saturate((h-8.0)/10.0));
  return mix(a, 1.0, smoothstep(18.0, 30.0, h)); }
```
- Brancher à la place de `baked` dans `sunShadow`, et dans les froxels. Une seconde carte sert à l'éclair (n°25).
- Piège : vérifier la couture torique et l'orientation UV sur une grille test.
- Source : synthèse lumière + atmosphère ; tranches au chargement [P].

**6. La lumière respire** — ≈0 ms
- `sway` = `windDir * 0.05..0.15 m * gust(xz) * sin(2π·0.25·t + phase)` / 160, plus ±15 % d'intensité à 0,5-2 Hz.
- Piège : **même** décalage pour le sol et la brume, sinon les rais se détachent de leurs taches.

**7. Ombres** — 2-2,5 ms au lieu de ~4
- Cascade proche 0-14 m chaque image : sous-bois, troncs et branches **sous 8 m**, multipliée par `canopy()`.
- Au-delà : `canopy()` seule, plus une ombre de contact.
- `makeVertex` calcule aussi le vent à t-1 dans la passe d'ombre [V]. Ajouter une option `prev:false`.
- Décaler l'échantillon de feuille **vers la lumière** : `n.mul(sign(dot(n, U.sunDir)))`. Aujourd'hui `Ng` regarde la caméra, donc une feuille à contre-jour risque de s'ombrer elle-même.
- Piège : double assombrissement des troncs dans la pénombre. Exclure le sous-bois de la carte.

**8. Restaurer le HSR d'Apple** — gain probable de plusieurs ms
- `barkMaterial` et `solidMaterial` appellent `dither()`, donc `Discard`, sur **toutes** les instances [V]. Pour Apple, tout shader avec discard quitte la catégorie « opaque ».
- Écorce et objets pleins : 2 variantes et 2 listes. `fade == 1` → matériau sans discard ; en transition seulement → matériau tramé.
- `renderOrder` : 0 opaque, 10 opaque tramé, 20 feuillage proche, 30 lointain, 100 eau. three ne trie que par `renderOrder`, puis z [V].
- Écrire toutes les cibles MRT. Pas de prépasse de profondeur.
- Source : [WWDC20-10632](https://developer.apple.com/videos/play/wwdc2020/10632/) [V].

**9. TAAU sans traînées ni fourmillement** — 1-1,5 ms
- Reprendre `TAAUNode` avec 4 corrections :
```wgsl
lock = canLock * smoothstep(0.15,0.5,contrast) * (1.0-reactive)
     * (1.0-smoothstep(0.5,2.0,speedPx));       // défaut r188 : 0→0.2 [V]
w = max(w, min(reactive, 0.9));
```
- `reactive` dans `vel.z`, libre aujourd'hui [V] : eau, rides, feuilles qui tombent.
- `U.near` à **0,1** au lieu de 0,06 : le seuil de désocclusion vaut 0,83 m à 10 m avec 0,06, contre 0,50 m [V].
- Pré-exposer avant TAAU et corriger l'historique du rapport d'exposition. Monter le poids vers 1 pendant un éclair.
- Pièges : `taau(expression)` passe par `convertToTexture`, donc pleine résolution. Utiliser `rtt(node, null, null, {resolutionScale:.6})` [V]. Pas de MSAA.
- Source : [FSR 2](https://github.com/GPUOpen-Effects/FidelityFX-FSR2) [V], code r188.

**10. Brume en froxels** — 1,2-1,8 ms
- 160×90×64, `z = 0.3*400^(i/64)` (0,3-120 m), un compute, deux `Storage3DTexture` en ping-pong.
- Par froxel : `canopy()`, `volA/volB`, bruit 3D. Jitter bleu, historique 0,06 sur **visibilité et densité** seulement, pour garder l'éclair instantané.
- Phase : `0.65*HG(0.7) + 0.35*HG(-0.15)` = 4,8 à 20°, 1,5 à 40°, 0,5 à 90° (× isotrope) [V, calcul]. Pic étroit du soleil : par pixel ou dans le bloom.
- Stocker `L/α`, recalculer l'opacité par pixel :
```wgsl
// σ(y) = s0 + s1*exp(-(y-yb)/k) ; k = 0.6–2.5 m
let dy = max(abs(yp-yc),1e-3)*select(-1.0,1.0,yp>=yc);
let tau = d*(s0 + s1*k*(exp(-(yc-yb)/k)-exp(-(yp-yb)/k))/dy);
col = col*exp(-tau) + tricubic(fogLA, uvw).rgb*(1.0-exp(-tau));
```
- Extinction s0+s1 : brume 0,05 ; pluie 0,015 ; éclaircie 0,02 ; sec 0,006.
- Piège : bruit > ±40 % = fumée. Rais lisibles à moins de 40° du soleil, sur fond sombre : orienter le sentier.
- Source : [Tsushima 2021](https://www.advances.realtimerendering.com/s2021/jpatry_advances2021.pdf) (128×64×64, L/α, tricubique) [V].

## B. Matière et lumière

**11. Feuilles : transmission moins « lampe »** — ≈0 ms
- `shade.js` ajoute `pow(V·-L,5)*1.1`, sans dépendance à `-NoL` : même une feuille éclairée de face s'embrase face au soleil [V].
```js
const back = saturate(nl.negate());
c.addAssign(tcol.mul(s.trans).mul(back).mul(mix(1, pow(saturate(dot(V,Lg.negate())),4).mul(2.5), .25)).mul(1/Math.PI));
```
- T plus **saturée** que R. Rousse : R (.20,.09,.035), T (.12,.035,.006). Jaune : R (.35,.24,.04), T (.30,.19,.015) [P].
- Nervures : `T *= exp(-k*(épaisseur-1))`.

**12. Reflet du ciel occulté + rebond réel** — 0,1 ms
- L'occlusion macro par `va` existe. Ajouter l'horizon des normal maps : `spec *= smoothstep(-0.1, 0.25, dot(R, Ng))` [P].
- Remplacer les constantes `LEAFT`/`GROUND` par un rebond RVB cuit : `L = Ciel*V + CielMoyen*B_ciel + Soleil*B_soleil`. Direction du soleil fixe, donc toute la météo devient linéaire.
- Tsushima juge le rebond du ciel seul « far from sufficient » et ajoute celui du soleil [V].
- Piège : fuite sous le sol. Échantillonner à `P + 1 m * N`.

**13. Mouillage localisé** — 0,05 ms
```wgsl
let f = mix(1.0, 0.2, poro);
alb = pow(alb, vec3f(1.0+0.3*wet*poro)) * mix(1.0, mix(1.0,f,0.8), wet);
rough = 1.0 - mix(1.0, 1.0-rough, mix(1.0, f, 0.5*wet));
```
- Porosité : écorce 0,8 ; litière 0,6 ; mousse 0,6 ; pierre 0,3 ; feuille vivante 0,05.
- Masque : dessous de branche sec, coulures nettes sous les fourches du hêtre, qui descendent avec le temps ; crêtes sèches sur chêne.
- Piège : un mouillage uniforme se lit comme un shader.
- Source : [Lagarde 3b](https://seblagarde.wordpress.com/2013/04/14/water-drop-3b-physically-based-wet-surfaces/) [R].

**14. Anti-lucioles spéculaire** — ≈0 ms, obligatoire avec le mouillé
```wgsl
let v = 0.25*(dot(dpdx(N),dpdx(N)) + dot(dpdy(N),dpdy(N)));
rough = pow(saturate(pow(rough,4.0) + min(2.0*v, 0.18)), 0.25);
```

**15. AO fine + contact** — 1,2 ms
- `ao(depth, normal, camera)` : `resolutionScale = .3` (compté sur la sortie [V]), `radius.value = .6`, `thickness.value = .1`, `samples.value = 8`, `useTemporalFiltering = true`.
- Composer `rgb * mix(1, ao, color.a)`. Contact : 8 pas sur 0,25 m, appliqué au seul `1 - color.a`.
- Pièges : rayon > 1 m = double emploi avec le volume. `SSSNode` écrase son uniform `_frameId`, son bruit n'est donc pas animé comme prévu [V] : faire sa propre marche.

**16. Mousse : silhouette d'abord** — 0,3 ms
- Touffes de 5-20 mm sur le contour des souches et troncs à moins de 6 m, creux à 0,5× l'albédo. Le fuzz existant suffit ensuite ; le réduire à 0,4× mouillé.
- Piège : aucun BRDF ne sauve un contour lisse.

## C. Mouvement

**17. Rafales de la cime vers le sol** — 0,05 ms
- `gustAt` n'a pas de retard vertical [V]. Retarder le temps de `(1-h/H)*3 s` et multiplier par `exp(-2.8*(1-h/H))`.
- Front à ~5,4 m/s, espacement 80 m : la texture actuelle convient. Attaque 1-2 s, décroissance 4-7 s.
- Même champ pour arbres, brume, pluie, feuilles et son.

**18. Tronc à inertie** — <0,05 ms
- Compute par arbre, `vec4(état N, état N-1)` pour garder la vitesse exacte :
```wgsl
v += dt*(w*w*(kd*U*abs(U) - x) - 2.0*0.06*w*v);  x += dt*v;   // 2 sous-pas
```
- f de 0,15 à 0,9 Hz selon dbh/H². ζ 0,06 : 3-5 oscillations **après** la rafale, signature du réel. Cime : 2-5 cm au calme, 40-90 cm sous orage.
- Piège : même tronc pour tous les LOD et pour l'ombre.
- Source : Jackson 2019, UE Dynamic Wind [R].

**19. Feuilles intermittentes, frappées par la pluie** — 0,1 ms
- Frémissement actuel : 1,4-2,4 Hz, permanent [V]. Passer à 3-5 Hz avec `on = step(hash(id, floor(t/1.7+ph)), p)`, p de 0,06 (calme) à 0,8 (rafale), bords adoucis.
- Impact : `exp(-z*w*s)*sin(w*s)`, 5-8 Hz, 5-15°. Un coup par feuille toutes les 14 s à 5 mm/h, 2,3 s à 30 mm/h [V, calcul].
- Limiter à 12 m. L'amplitude à t-1 doit utiliser la même graine.

**20. Plantes qui rebondissent au passage** — 0,05 ms
- L'écartement actuel est instantané et applique le même décalage aux deux instants [V] : vitesse fausse. Trace torique 128² RGBA16F (6 cm), ressort ω 9, ζ 0,18, état N-1 conservé.
- Au contact : gouttelettes et froissement ∝ vitesse.

## D. Eau et météo

**21. Gouttes de canopée → anneau → son** — 0,2 ms. Meilleure causalité du projet
- ~4 000 points d'émission sous les houppiers. Chute `min(sqrt(2gh), 9)`.
- Buffer de 32 impacts **partagé** : anneau dans la flaque, feuille qui tressaille, son spatialisé.
- Débit ∝ `max(0, dgust/dt) * eauStockée`. Persiste 3-6 min **après** la pluie.

**22. Pluie fine après TAAU** — 0,6 ms
- 40 k quads dans une boîte de 8 m, sans compute. Longueur = `(vRain - vCam) * shutter` : 11 cm pour une goutte de 2 mm à 1/60 s. Opacité 4-6 %, largeur min 1 px avec alpha compensé.
- Rendue à la résolution de sortie, test manuel sur la profondeur basse résolution. Avant TAAU, un poids de 0,05 l'effacerait.
- Le « rideau » vient de la brume, pas des traits.

**23. Flaques** — 0,3 ms + reflet planaire
- Garder la passe planaire ; la sauter si aucune flaque n'est visible, à ½ résolution interne.
- Ajouter les gros anneaux du n°21, un bord sombre de 5-10 cm, des feuilles qui percent la surface. Exclure du verrou TAAU.

**24. Chef d'orchestre météo** — 0 ms
- Des retards par canal, jamais un `lerp` global :

| t | Signal |
|---|---|
| -20 s | vent tombe, oiseaux muets, -0,3 EV |
| 0 | impacts isolés en cime, **son avant image** |
| +10-25 s | la pluie traverse la canopée |
| +30 s | sol sombre, brume monte |
| +60-90 s | flaques, coulures, ruisseau plus fort |
| fin | pluie coupée en 8 s, égouttement 3-6 min |

- Éclaircie : **ombre de nuage 2D** qui avance à 5 m/s, pas un scalaire sur le soleil.
- Vapeur ∝ `canopy*wet` injectée dans les froxels, sur les surfaces éclairées.

**25. Orage** — ≈0 ms
- Pas d'éclair dessiné : le ciel s'allume entre les troncs. Ciel ×8-20, seconde carte de canopée, 2-4 pics, traîne 100-300 ms.
- Exposition **gelée** pendant le flash, récupération 0,5 s. Tonnerre à d/343 s.
- Piège : ≤ 3 flashs/s, respecter `prefers-reduced-motion`.

**26. Perles d'eau en contre-jour** — 0,3 ms
- 15-20 k imposteurs à moins de 6 m sur aiguilles, frondes, toiles : ciel lu **à l'envers** par `refract`, bord sombre, point brillant. La perle grossit 3-20 s, tombe (n°21), la feuille rebondit.

**27. Vie dans les rais** — 0,2 ms
- 3-5 k poussières visibles **seulement** via `canopy(p)*phase`. 40-80 moucherons en colonne de 0,6 m, à l'éclaircie.
- Feuilles : 1 toutes les 4-8 s au calme, 15-40/s pendant 3 s au passage du front.

## E. Capteur et optique

**28. Bruit capteur** — 0,15 ms, avant LUT, avec Y normalisé (gris = 0,18)
```wgsl
let k = iso/100.0;
let sigma = sqrt(2e-4*pow(k,0.6)*Y + 1e-6*pow(k,0.9));
c += sigma*(vec3f(nY) + 0.6*vec3f(nCr, -0.3*(nCr+nCb), nCb));
```
- Luma lissée σ 0,6 px, chroma σ 2,5 px, décalage aléatoire par image. Environ 2/255 à ISO 100, 4/255 à ISO 1600 sur le gris [V, calcul].
- `FilmNode` éclaircit l'image : à éviter [R].

**29. Traitement téléphone** — 0,25 ms, après LUT
- Sur la luma : `h = Y - blur(Y)` (rayon 1,2 px) ; `Y += clamp(h*mix(-0.5,0.7,smoothstep(th,3*th,abs(h))), -.06, .06)`, th de 0,012 (sombre) à 0,004 (clair).
- Écrase le micro-détail sombre, liseré discret sur le ciel. Remplace FSR1/RCAS : ne pas cumuler.

**30. Flou de mouvement + rolling shutter** — 0,8 ms
```wgsl
let v = velNDC*vec2f(0.5,-0.5);
let c = uv - v*(uv.y-0.5)*(0.006/dt);       // lecture 6 ms
let blur = v*(shutter/dt);                  // 8 taps sur ±0.5
```
- `velocity` r188 est en NDC, Y vers le haut ; `motionBlur()` l'ajoute tel quel aux UV [V]. Votre `vel` a la même convention.
- Vitesse max par tuiles de 20 px, pondération par profondeur, sinon les troncs proches bavent.

**31. Bloom sans seuil et voile humide** — 0,6 ms
- `mix(scène, bloom, 0.04)`, 0,10-0,15 face au soleil ou objectif humide. Poids des niveaux 0,707^k, moyenne de Karis au premier.
- Eau sur l'objectif : 1-3 taches de 400-1000 px (une goutte à 5 mm a un CoC de ~1000 px [V, calcul]), décalage UV ≤ 1,5 %, séchage 10-20 s.
- `BloomNode` a 5 niveaux [V] : insuffisant pour le voile large, ajouter un mip très bas.

**32. Mise au point qui cherche** — 0,4 ms
- `CoC(px à 1920) = 5.2*abs(1/d - 1/mise)` : fond à l'infini = 1 px si mise à 5 m [V, calcul].
- Flouter seulement le premier plan. Ressort sur 1/mise, ζ 0,6, retard 0,3 s.

## F. Son et robustesse

**33. Son lié à l'image** — 0 ms GPU
- Pas calés sur la phase du n°2, matière lue dans le masque. Vent évalué par `gust()` en 4 points : la rafale s'entend 4-8 s avant d'arriver.
- Tolérance : +45 ms d'avance, 125 ms de retard (ITU BT.1359, [R]). Compenser `outputLatency`.

**34. Zéro à-coup** — 0 ms
- `requiredLimits` recopiés de l'adaptateur (8 storage buffers et 16 textures par défaut) [R]. Météo par uniforms, jamais `needsUpdate`.
- Avant l'ouverture : 5 images réelles par état météo derrière le noir, `compileAsync` ne compilant pas les ombres [R]. `GPUTimer` pour mesurer.

**Budget estimé** : culling 0,5 ; ombre 2,5 ; scène 12 ; AO 1,2 ; brume 1,5 ; pluie et eau 1,8 ; TAAU 1,3 ; post 2,7 ; reflet 1 = **≈ 24,5 ms sur 33**. Si dépassement, couper dans l'ordre : reflet, 26, 32, AO, puis froxels à 128×72×64.

---

## Moments « waouh »

1. **Ouverture (38 s, au clic qui débloque le son)** : noir et gouttes → toile perlée, mise au point qui cherche → la caméra se relève, exposition en retard → marche → rafale entendue puis vue → chevreuil → éclaircie → contrôle rendu. Tout geste rend la main aussitôt. (2, 3, 17, 26, 32)
2. **La rafale traverse** : souffle lointain, cimes, branches, pluie de feuilles, puis 2 s plus tard averse de gouttes et anneaux. (17, 18, 21)
3. **Lever les yeux** : sous-bois noir, ciel cramé, puis il se redessine en ~0,3-0,5 s. Redescendre : image noire un instant. (3, 4)
4. **L'orage arrive** : silence, impacts en cime, rideau de brume, tout le sous-bois sautille. (19, 21, 24)
5. **L'éclair** : le bois s'allume de dos, image brûlée 1-2 trames, noir, tonnerre. (3, 25)
6. **L'éclaircie** : front de lumière à 5 m/s entre les troncs, rais qui respirent, vapeur, moucherons, égouttement qui continue. (5, 6, 10, 24, 27)
7. **Soleil dans l'objectif humide** : les noirs montent, le voile s'embrase puis sèche. (31)
8. **Chevreuil à 45 m** : tête levée 3-5 s, trois bonds, disparition en brume. Une fois, jamais moins de 35 m.

## À ne pas faire
- FOV 75-90°, fisheye, halation, aberration forte, vignette lourde, teal/orange, lens flare en chapelet.
- Gouttes nettes sur l'objectif, bokeh lointain, grain blanc uniforme, blocs de compression simulés.
- `GodraysNode` (60 pas, densité plafonnée [V]), `FilmNode`, `DepthOfFieldNode`, `MeshSSSNodeMaterial` pour les feuilles, SSGI, Lumen-like.
- Meshlets pour le feuillage venté, bindless (absent de macOS [R]), `alphaHash` partout, MSAA.
- Ombres nettes sous canopée ; normales sphériques en L0 ; verts trop clairs.
- `STBN` de NVIDIA (licence non commerciale [R]) : garder `T.blue` ou l'IGN.
- Lucioles, animal vu de près plus de 3 s, tous les effets à la fois.

## Ordre de travail
1. n°1-4, 8, 9, 14, puis valider **sans soleil ni effet**. Si cette image ne tient pas, rien d'autre ne la sauvera.
2. n°5-7, 10-13.
3. n°17-21, 24, 33.
4. n°15, 22-23, 28-31.
5. Le reste, puis l'ouverture.

**Tests** :
- vent fort, caméra fixe : bords stables ;
- marche vers un ciel ajouré : pas de traînée ;
- accéléré ×4 : aucune périodicité ;
- capture H.264 à 8 Mb/s à côté d'une vraie vidéo de forêt : comparer pixels à 255, noir, saturation.

**Limites**
- Safari non vérifié : une recherche a renvoyé un [signalement de scintillement WebGPU sous Safari 26.2](https://bugs.webkit.org/show_bug.cgi?id=301627) (résumé seul, attribution du lien probable). Tester tôt.
- `rgba16float` en lecture-écriture demande `texture-formats-tier2` : garder le ping-pong.


---

### lumiere
# Lumière et matière de la végétation : techniques triées par (gain perçu / coût)

**Provenance.** [LU] = document ou code ouvert. [RÉS] = vu seulement dans un résumé de moteur de recherche. [MÉM] = de mémoire. [EST] = mon estimation, à mesurer sur Mac. Les coûts EST visent un M1/M2 à environ 60 % de 1080p.

**Lacunes.** Je n'ai trouvé aucune présentation publique détaillant le shader de feuille de KCD2, Horizon FW, Alan Wake 2, Hellblade 2, Battlefield 6 ou de la démo Witcher 4. Les slides GDC 2026 « Ambient Diffuse Lighting in Ghost of Yōtei » existent, mais je ne les ai pas trouvées en public. Je n'invente donc rien sur ces jeux.

**Idée directrice.** En brume, pluie et orage, il n'y a pas de soleil : l'image vient presque entièrement de la visibilité du ciel, de la transmission et des reflets occultés. Les points 1 à 3 passent avant les ombres.

---

## 1. Trois volumes de transport cuits, recombinés par la météo (≈0,3 ms EST, gain maximal)

**Référence [LU] : Ghost of Tsushima.** Le jeu stocke la visibilité du ciel et une « bounced sky visibility », obtenue en éclairant le monde avec un ciel blanc uniforme. Au runtime, il multiplie par la couleur du ciel. Les feuilles jaunes au sol y donnent un rebond jaune. Le rebond du ciel seul est « far from sufficient » : ils ajoutent le rebond du soleil et parlent d'une différence « quite dramatic ».

**Mieux ici.** La scène est statique. Si la direction du soleil est fixe, on cuit aussi le rebond solaire :

`L_indirect = Ciel(t)·V + CielMoyen(t)·B_ciel + Soleil(t)·B_soleil`

C'est linéaire : brume, orage et éclaircie se rééclairent gratuitement.

- **Grille** : 160×160×32 (1 m, plus serrée en Y près du sol), soit 819 k voxels.
  - V en SH L1 mono (4 o).
  - B_ciel et B_soleil : RGB + direction dominante (2×4 o chacun).
  - Transmittance solaire (1 o). Total ≈ 17 Mo.
  - `repeat` en XZ, donc torique. Publication possible en atlas WebP sans perte.
- **Convention SH L1** : `V(ω) ≈ a + b·ω`, avec `a = 1/(4π)∫V` et `b = 3/(4π)∫V·ω`.

```wgsl
fn irr(a:f32,b:vec3f,n:vec3f)->f32{ return max(a + 0.6667*dot(b,n), 0.0); } // E/(π·L_ciel)
fn visR(a:f32,b:vec3f,r:vec3f)->f32{ return saturate(a + dot(b,r)); }        // spéculaire
```
Contrôle : ciel dégagé → a=0,5 et b=0,75·Y. On obtient 1 vers le haut, 0,5 de côté, 0 vers le bas.

- **Cuisson** : pondérer V par le ciel couvert CIE `(1+2·sinγ)/3` [MÉM].
- **Feuillage pendant la cuisson** : AC Shadows [LU] rend les triangles alpha-testés **opaques et réduits selon l'opacité moyenne**. Résultat proche de la référence, pour environ 60 % du coût. À reprendre pour le bake.
- **Pièges** : fuites à travers les troncs et le sol (décaler l'échantillon de 0,5 voxel selon N) ; bande visible au sol si la résolution en Y est trop faible.

## 2. Occlusion spéculaire directionnelle (≈0,1 ms EST, supprime le « plastique mouillé »)

C'est le défaut classique d'une forêt humide en temps réel : écorces et feuilles reflètent un ciel qu'elles ne voient pas. Trois facteurs à cumuler :

1. **Macro** : `spec_env *= visR(a,b,R)`. Ajouter B_ciel dans la part occultée, sinon on obtient du noir.
2. **Cône GTSO** [LU, Jimenez] : `cosαv = sqrt(1-AO)` autour de la bent normal ; `cosαs = 2^(-3.32193·r²)` ; S = angle solide de l'intersection / angle solide du cône spéculaire.
3. **Horizon occlusion** [LU, Tsushima] : pour une normal map inclinée par rapport à la normale géométrique, `tanθc = α·sqrt(ue/(1-ue))` avec ue=0,95 ; `θo = min(θr+θc-π/2, 2θp)` ; `occ = ue·smoothstep(0,2θc,θo)` ; multiplier par `1-occ`. Coût annoncé : environ 3 % de leur éclairage différé.

## 3. BSDF de feuille à deux faces, ambiant compris (≈0,2 ms EST)

L'erreur courante est de limiter la transmission au soleil. AC Shadows [LU] évalue l'irradiance **sur les deux normales**. MegaLights [LU] note que la transmission des surfaces fines « greatly improves foliage lighting ».

```wgsl
let s  = select(-1.0, 1.0, dot(Ng,V) > 0.0);
let N  = s * Nmap;                       // normale côté caméra
let NoL = dot(N,L);
let T  = Talb * exp(-k*(thick-1.0));     // thick : nervures 2–3, limbe 1
// direct
let lobe = 2.5/PI * pow(saturate(dot(V,-L)), 4.0);
let tr   = max(-NoL,0.0) * mix(1.0/PI, lobe, 0.25);
direct = sun * ( Ralb/PI * max(NoL,0.0) * shF + T * tr * shB );
// ambiant : LES DEUX FACES
amb = Ralb * E(N) * aoF + T * E(-N) * mix(aoF, 1.0, 0.5);   // E = irradiance/π du §1
```

- **Rappel UE Two-Sided Foliage** [MÉM] : `Wrap=0.5 ; WrapNoL=sat((-NoL+Wrap)/(1+Wrap)²) ; Scatter=D_GGX(0.36, sat(-V·L))`. Séduisant, mais il éclaircit trop les feuilles à l'ombre. Je préfère la version ci-dessus : une étude du hêtre décrit sa BTDF comme largement isotrope [RÉS], donc le lobe avant reste faible.
- **Ombre du dos (shB)** : inverser le biais de normale et décaler le point **vers la lumière** [LU, MegaLights]. Sinon la feuille s'ombre elle-même et la transmission disparaît.
- **Spéculaire** : mesures de Bousquet citées par Habel 2007 [LU] : indice effectif 1,2–1,7, rugosité σ 0,078–0,5.
  - F0 = 0,04. GGX roughness : dessus 0,40, dessous 0,65, mouillé 0,15–0,2 [EST].
- **Albédos linéaires de départ** [EST] :

| Feuille | R | T |
|---|---|---|
| Hêtre vert | (.04,.09,.025) | (.04,.13,.01) |
| Jaune | (.35,.24,.04) | (.30,.19,.015) |
| Rousse | (.20,.09,.035) | (.12,.035,.006) |
| Rousse, litière mouillée | ×0,5 | ≈0 si empilée |

  - Ordre de grandeur réel : hêtre d'été, moyenne visible R 4,6–5,7 % et T 6,4–9,1 % [RÉS]. Les feuilles vertes des jeux sont souvent 2 à 3 fois trop claires [MÉM].
  - **T doit être plus saturée que R** : c'est ce qui fait le « vitrail ».
- **Three** : `MeshSSSNodeMaterial` [LU] n'est que l'approximation Barré-Brisebois 2011 (lobe `V·-(L+N·distortion)`), sans transmission ambiante par la face arrière. À éviter pour les feuilles.

## 4. Taches de soleil physiques : canopée en carte cisaillée torique (≈0,4–0,7 ms EST)

**Constat.** Le soleil fait 0,53°, donc la pénombre mesure ≈ 0,0093 × distance. Mi-octobre à 47°N, il culmine vers 34° : un bouquet 15 m plus haut est à 27 m, soit **25 cm de flou**. Des taches nettes et noires signalent le jeu vidéo. Les vraies sont des ellipses floues, images du disque solaire, qui se superposent. Smith et al. 1989 [RÉS] : pour un rapport ouverture/distance < 0,01, la pénombre étale la zone éclairée d'un facteur proche de 6 ; au-delà de 0,05, son effet est négligeable.

**Technique proposée (synthèse personnelle).** Séparer les occulteurs :
- **Canopée (> 6 m)** : une seule carte 4096² (3,9 cm/texel) couvrant tout le tore, en projection **cisaillée** le long du soleil et non orthonormée. Elle est exactement périodique et ne demande ni cascade ni mise à jour.
- **Sous-bois et troncs bas** : 2 cascades dynamiques avec vent. Multiplier les deux visibilités.

```wgsl
// L pointe vers le soleil ; la carte stocke la hauteur du plus haut occulteur
let uv  = (p.xz - L.xz/L.y * p.y) / 160.0;      // sampler repeat
// 1) 8 taps -> hauteur moyenne hb des occulteurs > p.y+biais ; aucun -> 1
// 2) d = (hb - p.y)/L.y ;  r = d * 0.00465     // rayon de pénombre
// 3) 12–16 taps Vogel, bruit bleu tourné chaque frame : 
//    off = perp*k.x*r + azimut*k.y*r/L.y       // ellipse étirée
```

- **Vie** : décaler l'uv de `A·(hb/25)²·vent(xz,t)`, avec A ≈ 5–15 cm et 0,15–0,4 Hz. Les taches respirent sans redessiner d'ombre.
- **Piège documenté** [LU, forum UE 5.8, forêt Nanite + vent] : taches scintillantes sous les arbres ; couper les ombres réduit le flicker d'environ 70 %. Conseil reçu : adoucir le soleil (2–3°). Contournement : copie immobile projetant les ombres, sans surcoût, mais ombres figées. Le décalage ci-dessus évite ce dernier défaut.
- **Shadow cache pour cascades** : garder le statique, faire défiler la carte et ne dessiner que les bords découverts [LU, Insomniac 2012] ; CryEngine rend les cascades lointaines une fois, puis les garde [LU]. Epic aurait renoncé au cache solaire dans Fortnite à cause des arbres animés et du soleil mobile [RÉS, page en 403]. D'où l'intérêt du découpage canopée / sous-bois.
- **Couleur** : l'ombre de canopée n'est pas neutre. `soleil_eff = S + (1-S)·teinte·0.04`, teinte ≈ T des feuilles [EST]. Sous une hêtraie, la lumière est relativement enrichie vers 550 nm [RÉS] ; en octobre, tirer vers le jaune-roux.
  - Three r188 propose `shadowMap.transmitted` + `castShadowNode` (ombres colorées) [LU, code], au prix d'une cible couleur. La teinte analytique suffit.

## 5. AO à bitmask + multi-rebond teinté (≈1–1,5 ms EST, déjà dans three)

- **GTAO classique noircit le feuillage** : il suppose une épaisseur infinie. Le visibility bitmask (32 secteurs, épaisseur constante) laisse passer la lumière derrière les objets fins, pour **+0,01 à 0,02 ms** sur RTX 2080 en 1080p [LU, Therrien 2023]. Version avec GI diffus : 1,23 ms (8 éch., pleine résolution), 1,07 ms (16 éch., demi-résolution).
- **`SSGINode` de three r188 utilise déjà un bitfield** (`countOneBits`) et expose `thickness` et `backfaceLighting` [LU, code]. L'essayer avant `GTAONode`. Préréglage temporel bas documenté : `sliceCount 1, stepCount 12`.
- **Réglage** : rayon 0,5–1 m, épaisseur 0,03–0,1 m [EST]. Au-delà d'un mètre, le volume du §1 prend le relais ; sinon double assombrissement.
- **Multi-rebond coloré** [LU, Jimenez éq. 10] : mousse et feuilles rousses gardent leur couleur dans les creux au lieu de griser.

```wgsl
fn mbAO(A:f32, c:vec3f)->vec3f{
  let a= 2.0404*c-0.3324; let b= 4.7951*c-0.6417; let d= 2.7552*c+0.6903;
  return max(vec3f(A), ((a*A - b)*A + d)*A); }
```
(Le `max` est un garde-fou usuel [MÉM].)

- **Temporel** : pour la végétation mobile, AC Shadows [LU] retire la normale des poids, assouplit la reprojection et cherche sur **16 pixels au lieu de 4**. À copier dans le débruiteur et la TAAU.

## 6. Ombres de contact écran (≈0,3–0,6 ms EST)

C'est ce qui « pose » feuilles mortes, brindilles et mousse au sol.

- **Bend Studio** (Days Gone), code Apache 2.0 [LU] : 60 échantillons, groupes de 64, **4 lectures de profondeur par pixel**. Valeurs : `SurfaceThickness 0.005, BilinearThreshold 0.02, ShadowContrast 4, HARD_SHADOW_SAMPLES 4, FADE_OUT_SAMPLES 8, IgnoreEdgePixels false` (à `true`, les ombres du feuillage s'amincissent).
- **Portage WGSL** :
  - pas de sampler clamp-to-border : tester les bords à la main ;
  - écriture en `r32float` ou `rgba8unorm`, car `r8unorm` n'est pas un format storage du cœur WebGPU [MÉM] ;
  - remplacer `WaveActiveAnyTrue` par un masque issu de la shadow map ;
  - l'épaisseur est en profondeur **non linéaire** : à recaler avec notre projection.
- **Démarrage rapide** : `SSSNode` de three (défauts [LU] : `maxDistance 0.1, thickness 0.01, quality 0.5`). Essayer 0,3 m, ½ résolution, filtrage temporel.
- **Règle** : multiplier seulement le réflectif du soleil et atténuer de moitié sur la transmission, sinon les feuilles à contre-jour noircissent. Inactif en temps couvert.

## 7. Mouillage par porosité (≈0,05 ms, très fort sur l'écorce)

Lagarde [LU] : même eau, réponse différente selon la matière.

```wgsl
let f = mix(1.0, 0.2, porosity);
alb  *= mix(1.0, f, wet);
gloss = mix(1.0, gloss, mix(1.0, f, 0.5*wet));   // roughness = 1-gloss
```

- **Porosité** [EST] : écorce de chêne 0,8 ; hêtre 0,5 ; bois mort 0,9 ; mousse 0,7 ; litière 0,5 ; feuille vivante 0,05 ; pierre 0,3.
- **Saturation** : le mouillage assombrit davantage les albédos sombres et sature la couleur [LU]. Ajouter `alb = pow(alb, vec3f(1+0.25*wet*porosity))` [EST].
- **Localiser** :
  - coulures verticales sombres sur le hêtre (écoulement le long du tronc) ;
  - côté exposé à la pluie, dessous de branches sec ;
  - film brillant seulement dans les creux.
  
  Un mouillage uniforme se lit comme un shader.

## 8. Mousse : silhouette d'abord, fuzz ensuite (≈0,3 ms EST)

1. **Silhouette** : touffes ou cartes de 5–20 mm sur le bord des souches et troncs à moins de 6 m. Sans relief au contour, aucun BRDF ne sauve la mousse. Alternative : 8 coquilles, très localement ; l'overdraw avec `discard` coûte cher.
2. **Fuzz** : `BRDF_Sheen` de three = Charlie + Neubelt [LU]. Teinte ≈ 0,3–0,5×albédo, roughness 0,5. Conserver l'énergie : `diffuse *= 1 - E_sheen`. Appliquer aussi à l'ambiant : `amb += fuzz·pow(1-NoV,3)·E(N)·visR`.
3. **Creux** : `alb *= mix(0.5,1.0,hauteur)` puis `mbAO`.
4. **Rebord translucide** : wrap de 0,3 sur NoL, teinté jaune-vert.
5. Mouillée : fuzz ×0,4, micro-gouttes, jamais de film lisse uniforme.

## 9. Normales et stabilité spéculaire (quasi gratuit)

- **L0** : vraies normales, limbe courbé, inclinaison aléatoire ±15° par feuille. **Pas de normales sphériques** : elles tuent transmission et scintillement local.
- **L1/L2** : mélanger 30 % puis 60 % vers la normale de volume [EST] ; mesurer que la luminance moyenne coïncide entre LOD, à contre-jour surtout.
- **AA spéculaire** [MÉM, Tokuyoshi-Kaplanyan], indispensable avec feuilles mouillées et rendu à 60 % :

```wgsl
let v = 0.25*(dot(dpdx(N),dpdx(N)) + dot(dpdy(N),dpdy(N)));
alpha = sqrt(saturate(alpha*alpha + min(2.0*v, 0.18)));
```
Garder quelques éclats francs sur les gouttes ; c'est la nappe entière qui ne doit pas scintiller.

- **Vent** : laisser les feuilles pivoter assez pour montrer leur dessous plus mat. Cette alternance donne la vie d'un feuillage filmé.

## 10. TBDR et passes d'ombre

- Ordre : opaque, puis alpha-test, puis transparent. Le `discard` retarde l'écriture de profondeur et gêne le HSR [RÉS, doc PowerVR]. Apple dit l'avoir amélioré depuis l'A11 [RÉS].
- Cascade 2, canopée et L2 : **triangles opaques réduits selon l'opacité moyenne**, sans `discard`. C'est ma transposition d'AC Shadows, qui l'emploie pour le ray tracing.

---

## Ordre d'intégration

1. Volumes §1 + transmission ambiante §3 + occlusion spéculaire §2. Valider **par temps couvert, sans soleil** : si cette image tient, le reste suit.
2. Mouillage §7, SSGI bitmask §5.
3. Canopée cisaillée §4, puis contact §6 pour l'éclaircie.
4. Mousse §8.

Budget total EST : 3–4,5 ms sur 33 ms.

**À écarter** : Lumen, MegaLights ou SVOGI dynamiques (scène statique, donc cuisson supérieure et moins chère) ; ombres PCF nettes sous canopée ; lobe avant fort sur toutes les feuilles.

## Sources ouvertes
- Tsushima, SIGGRAPH 2021 : https://advances.realtimerendering.com/s2021/jpatry_advances2021.pdf
- AC Shadows, SIGGRAPH 2025 : https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- MegaLights, 2025 : https://advances.realtimerendering.com/s2025/content/MegaLights_Stochastic_Direct_Lighting_2025.pdf
- GTAO/GTSO : https://www.iryoku.com/downloads/Practical-Realtime-Strategies-for-Accurate-Indirect-Occlusion.pdf
- Visibility bitmask : https://arxiv.org/pdf/2301.11376
- Bend SSS (code) : https://www.bendstudio.com/blog/inside-bend-screen-space-shadows/
- Habel 2007 : https://www.cg.tuwien.ac.at/research/publications/2007/Habel_2007_RTT/Habel_2007_RTT-Preprint.pdf
- Lagarde, surfaces mouillées : https://seblagarde.wordpress.com/2013/04/14/water-drop-3b-physically-based-wet-surfaces/
- CSM Scrolling : https://advances.realtimerendering.com/s2012/insomniac/Acton-CSM_Scrolling(Siggraph2012).pdf
- CryEngine, ombres en cache : https://www.cryengine.com/docs/static/engines/cryengine-3/categories/1114113/pages/21267738
- Forum UE 5.8, ombres de forêt : https://forums.unrealengine.com/t/how-should-shadows-work-in-a-dense-forest-of-skinned-nanite-foliage-ue-5-8-vsm-dynamic-wind/2886636
- Three r188 local, sous `node_modules/three/` : `examples/jsm/tsl/display/{SSGINode,SSSNode}.js`, `src/nodes/lighting/ShadowNode.js`, `src/nodes/functions/BSDF/BRDF_Sheen.js`, `src/materials/nodes/MeshSSSNodeMaterial.js`

**Vues en résumé seulement**
- Hêtre, R/T d'été : https://ui.adsabs.harvard.edu/abs/2018AGUFM.B13I2255H
- Bousquet 2005 (BTDF du hêtre) : https://www.ipgp.fr/~jacquemoud/publications/bousquet2005b.pdf
- Smith 1989 (taches de soleil) : https://zendy.io/title/10.2307/1938093
- Lumière sous hêtraie, 1974 : https://natuurtijdschriften.nl/pub/540009/ABN1974023003005.pdf
- Fortnite VSM : https://www.unrealengine.com/en-US/tech-blog/virtual-shadow-maps-in-fortnite-battle-royale-chapter-4
- PowerVR, `discard` : https://docs.imgtec.com/starter-guides/powervr-architecture/html/topics/rules/do-not-use-discard.html
- Apple, TBDR : https://developer.apple.com/tutorials/data/documentation/metal/tailor-your-apps-for-apple-gpus-and-tile-based-deferred-rendering.md

### image
# L'IMAGE : faire passer le rendu pour une vidéo

**Conventions.** [LU] = page ou code consulté. [MÉM] = de mémoire. [PROP] = mon réglage de départ, à valider à l'œil. Les coûts sont des ordres de grandeur non mesurés (M1/M2, sortie 1080p).

**Limites**
- DRAMA (Unrecord) n'a pas publié sa recette, à ma connaissance de recherche.
- L'article de Ben Golus sur l'alpha-to-coverage a renvoyé un 403. J'ai tenté un miroir, l'action a été refusée et je n'ai pas insisté. Sa formule est donc donnée de mémoire.

## Décision préalable : un seul appareil
Mélanger halation (pellicule), fisheye (bodycam) et bokeh (hybride) trahit le faux. Je recommande un **smartphone récent, 24-26 mm éq.** :
- FOV horizontal 69°, **vertical 42,5°**. Pas 75-90°, qui fait « jeu ».
- Distorsion et aberration quasi nulles (corrigées par l'ISP), pas de halation.

Digital Trends attribue l'effet Unrecord au ciel lavé en blanc, au bloom, au grain, au fisheye et à la compression de Twitter, la version haute qualité trahissant le jeu [LU].

## Ordre des passes
Scène HDR 60 % → TAAU → DoF proche → (flou + rolling shutter) → (distorsion + eau sur l'objectif) → bloom par `mix` → vignettage → exposition × balance des blancs → **bruit capteur** → LUT 3D (tone map + look) → **netteté ISP** → 8 bits.

Le bruit passe avant l'écrêtage : le ciel cramé reste parfaitement propre, comme en vrai.

---

## P0 : gain énorme, coût faible

### 1. Sortie vidéo, pas native Retina (coût négatif)
- Sortie ≤ 1920×1080, agrandie par CSS. Rendu interne ~1152×648.
- **Cadence verrouillée à 30 i/s** (une rAF sur deux à 60 Hz). Une cadence qui oscille entre 35 et 50 fait « jeu ».
- Bruit et netteté se calculent en 1080p, donc s'agrandissent avec l'image.

### 2. Caméra virtuelle unique (~0,2 ms)
Un seul état (exposition, temps de pose, ISO) pilote **ensemble** luminosité, flou, longueur des traînées de pluie et bruit. Cette cohérence se sent sans se nommer.

Histogramme compute de 64 bins en log2 sur un mip 1/8, pondéré au centre et vers le bas. L'état vit dans un storage buffer lisible par les shaders, sans readback CPU.

```wgsl
// Lavg = moyenne log entre percentiles 10 et 90 ; EV, need : état lissé [PROP]
let e = log2(H0 / Lavg) - s.ev;               // <0 : image trop claire
let tau = select(0.7, 0.25, e < 0.0);         // corrige vite le surexposé
if (abs(e) > 0.15) { s.ev += e * (1.0 - exp(-dt / tau)); } // zone morte
let need = exp2(s.ev);                        // = pose * ISO
s.t   = clamp(need / 50.0, 1.0/1000.0, 1.0/60.0);
s.iso = clamp(need / s.t, 50.0, 3200.0);
s.t   = clamp(need / s.iso, s.t, 1.0/30.0);   // très sombre : pose longue
```

- Mesurer sur le sol et les troncs. **Le ciel entre les branches doit cramer.**
- Moment waouh : lever la caméra vers la trouée (sous-bois noir, puis le ciel se redessine en ~0,3 s), puis redescendre.
- Éclair : ne pas l'anticiper. L'image crame 1-2 images, puis l'AE a sous-exposé.
- **Balance des blancs** : gris moyen, gains von Kries, correction **partielle 60-70 %**, constante de 2-4 s. La verdeur du couvert et le bleu d'orage subsistent un peu.

### 3. Tone mapping : GT7 cuit en LUT 3D (~0,1 ms)
Code C++ MIT [LU] : https://blog.selfshadow.com/publications/s2025-shading-course/pdi/supplemental/gt7_tone_mapping.cpp

Principe : courbe par canal, plus un second résultat en ICtCp qui garde la chroma d'origine et la fait disparaître près du blanc. Mélange 40/60. Constantes SDR (pic 2,5) :
- `alpha .25, mid .538, linear .444, toe 1.28, blend .6, fade .98→1.16`
- Épaule pour x ≥ 1,11 : `2.96333 - 3.37335*exp(-0.539568*x)`, écrêtée à 2,5, puis /2,5.

J'ai évalué la courbe :

| Entrée x | sRGB 8 bits |
|---|---|
| 0,18 | 68 |
| 0,5 | 124 |
| 1 | 170 |
| 2 | 221 |
| 3,68 | 255 |

- **Piège** : placer le gris moyen à x ≈ 0,49, pas 0,18. L'écrêtage tombe alors à +2,9 EV au-dessus du gris, donc ciel blanc naturel en sous-bois.
- **Entrée en Rec.2020 linéaire** (matrices déjà dans `ToneMappingFunctions.js`).
- LUT 48³ `rgba16float`, entrée log2 de -10 à +6 EV. Balance des blancs avant, look dedans.

**Alternatives**
- **AgX** (présent dans r188) : entrée jusqu'à 2^4,026 ≈ 16,3, soit +6,5 EV au-dessus de 0,18 [LU]. Très doux, mais laiteux sans look. Le « punchy » courant vaut puissance 1,35 / saturation 1,4 (extrait de recherche). Ici : 1,25 / 1,0. Meilleur repli si les god rays écrêtent mal.
- **ACES 2** : absent de three r188, plus lourd à porter, sans avantage évident ici [MÉM].
- **Khronos Neutral** : pensé pour la fidélité produit, pas pour la photo [MÉM].

**Look** : verts tirés vers l'olive, saturation 0,85-0,95. Pas de teal/orange.

### 4. TAAU : corriger le nœud de three (~1 ms)
J'ai lu `TAAUNode.js`, `TAAUtils.js` et `VelocityNode.js` de r188. Quatre points critiques :

**a) Vent sans vecteurs de mouvement.** `VelocityNode` utilise `positionPrevious`, que ni notre vent ni nos instances maison ne remplissent. Il faut y écrire la **même fonction de vent au temps précédent**, avec la même matrice d'instance. AMD désigne ce défaut comme cause de fantômes et de flou sur le feuillage [LU]. À faire aussi pour l'eau et les fougères.

**b) Verrou trop permissif.** `thinFeature = smoothstep(0, 0.2, contraste relatif)` désactive le clipping d'historique dès ~20 % d'écart, donc sur presque tout le feuillage : traînées probables. À remplacer par [PROP] :
```wgsl
let speedPx = length(velUV * outSize);
lock = canLock * smoothstep(0.15, 0.5, contrast)
     * (1.0 - reactive) * (1.0 - smoothstep(0.5, 2.0, speedPx));
currentWeight = max(currentWeight, min(reactive, 0.9));
```
Dans le même esprit, TSR ne relâche le rejet que sur la géométrie fine à **couverture partielle** (poids max 0,037 par défaut) [LU].

**c) Masque réactif absent.** L'ajouter en MRT `r8unorm` : pluie, éclaboussures, feuilles qui tombent, rides des flaques, écume. FSR 2 conseille d'y écrire l'alpha, plafonné vers 0,9 [LU].

**d) Luminance absolue.** L'anti-scintillement pondère par 1/(1+L). Pré-exposer la scène vers 1 avant TAAU, et diviser l'historique par le rapport d'exposition.

**Mip bias.** FSR 2 donne `log2(rendu/affichage) - 1`, soit **-1,74** à 60 %, en conseillant d'ajuster les textures haute fréquence [LU]. Ici [PROP] : écorce et sol -1,2 ; couleur des feuilles -0,7 ; **alpha et normales 0**.

**Bord alpha.** Mips à couverture préservée, puis tramage sur ~1 px seulement :
```wgsl
let a = (tex.a - 0.5) / max(fwidth(tex.a), 1e-4) + 0.5;   // Golus [MÉM]
let n = fract(52.9829189 * fract(dot(p, vec2f(0.06711056, 0.00583715))));
if (a < fract(n + 0.618034 * f32(frame % 32u))) { discard; }
```
- Bruit IGN : slides CoD [LU].
- `alphaHash` pur : grain visible à 30 i/s. À réserver aux fondus de LOD.
- Alpha-to-coverage : exige MSAA, que TAAU interdit (documenté dans le nœud).
- `discard` pénalise le GPU TBDR : dessiner les opaques d'abord.

**Scintillement des feuilles mouillées.** Élargir la rugosité par la variance des normales [MÉM] : `r2 = min(1, r2 + min(0.32*(dot(dNdx,dNdx)+dot(dNdy,dNdy)), 0.18))`, avec r2 = alpha² GGX. Indispensable avec la pluie.

### 5. Bruit + netteté ISP (~0,4 ms, deux petites passes)
La variance du capteur est `a·x + b` (photons + lecture). Le dématriçage la rend ensuite corrélée spatialement et entre canaux (littérature, via extraits de recherche). Un bruit blanc par pixel fait donc faux. `FilmNode` de three est à éviter : il ne fait qu'éclaircir (moyenne non nulle).

Textures gaussiennes 256² précalculées : luma lissée σ 0,6 px, chroma σ 2,5 px, décalage aléatoire à chaque image. Constantes [PROP], x linéaire avec gris = 0,18 :
```wgsl
let k = iso / 100.0;
let sigma = sqrt(2e-4 * pow(k, 0.6) * Y + 1e-6 * pow(k, 0.9));
c += sigma * (vec3f(nY) + 0.6 * vec3f(nCr, -0.3*(nCr + nCb), nCb));
```
Cela donne ~2 niveaux sur 255 dans les gris à ISO 100, ~4 à ISO 1600, davantage dans les ombres.

CineD note des ombres « super propres », signe d'une forte réduction de bruit interne non désactivable [LU]. Donc peu de grain, et une **perte de micro-détail dans le sombre**. Netteté avec seuil, sur la luma, après tone map :
```wgsl
let h = Y - blur5(Y);                       // rayon ~1.2 px
let th = mix(0.012, 0.004, smoothstep(0.05, 0.4, Y));
Y += h * mix(-0.5, 0.7, smoothstep(th, 3.0*th, abs(h))); // écrase ou accentue
```
- Les faibles contrastes s'aplatissent (aquarelle), les branches sur ciel gagnent un liseré discret.
- Borner le dépassement à ±0,06.
- Remplace RCAS : ne pas cumuler.

---

## P1 : fort gain, coût moyen

### 6. Bloom et voile optique (~0,6 ms)
- **Pas de seuil**, composition par `mix`, jamais par addition. Froyok conseille ≤ 0,3 et 8 niveaux, réduction 13 taps, agrandissement 9 taps [LU].
- Moyenne de Karis **par blocs de 4**, uniquement au premier niveau, contre les lucioles (CoD) [LU].
- Poids physiques, ma dérivation : une PSF en r^-p donne une énergie par octave ∝ 2^(-(p-2)k). Avec p = 2,5 : **poids = 0,707^k**.
- Mélange [PROP] : 4 % optique propre, 10-15 % optique humide ou face au soleil.
- Le dernier niveau (1-2 %) est le voile : il relève les noirs dès que le ciel entre dans le cadre. Signature optique très convaincante en sous-bois.
- `BloomNode` : seuil 0, sortir sa texture, faire le `mix` soi-même.
- Convolution FFT : inutile ici, pas de sources ponctuelles nocturnes.

### 7. Flou de mouvement + rolling shutter, un seul gather (~0,8 ms)
**Piège r188** : `velocity` est en NDC avec Y vers le haut, or `motionBlur()` l'ajoute directement aux UV. Convertir :
```wgsl
let v = velNDC * vec2f(0.5, -0.5);             // déplacement UV sur dt
let c = uv - v * (uv.y - 0.5) * (Tr / dt);     // rolling shutter
let blur = v * (s.t / dt);                     // échantillons sur [-.5,.5]*blur
```
- **Ne pas imposer 180°** : un téléphone n'a pas d'obturateur réglé. Avec le modèle du §2 : 1/60 s au sombre (= 180° à 30 i/s), bien plus court en éclaircie. Traînée de pluie = vitesse × pose, soit 10-15 cm à 6-9 m/s et 1/60 s.
- **Tr** : 5,3 ms mesurés sur l'iPhone 15 Pro 24 mm, 9,3 ms en caméra frontale (CineD) [LU]. Rester à 5-9 ms : subtil. Le « jello » marqué fait effet.
- Tuiles 20×20 px, vitesse max, puis voisinage 3×3 (CoD/McGuire) [LU]. 8 échantillons + IGN, pondérés par profondeur, sinon les troncs proches bavent.
- Reprojeter l'historique TAA **avant** cette déformation.

### 8. Profondeur de champ calculée, donc presque rien (~0,4 ms)
Avec f = 6,86 mm, f/1,78, capteur de 9,8 mm [MÉM], en 1920 px :

**CoC (px) = 5,2 × |1/d − 1/mise_au_point|**, distances en mètres.

| Cas | CoC |
|---|---|
| MAP 5 m, infini | 1 px |
| MAP 2 m, infini | 2,6 px |
| MAP 5 m, brindille à 0,3 m | 16 px |

- Un fond flou à 20 m est faux pour un téléphone. Limiter la DoF aux **feuilles qui frôlent l'objectif** et aux plans macro.
- `DepthOfFieldNode` raisonne en distance de transition monde, pas en CoC physique : le remplacer par un gather demi-résolution, champ proche seul.
- **Autofocus** : piloter 1/s par un ressort légèrement sous-amorti (ζ 0,6, ~0,4 s), avec 0,3 s de retard et une « chasse » rare quand la brume ou une feuille passe. Respiration : FOV ±1 % maximum.

### 9. Eau sur l'objectif : pas de gouttes nettes (~0,2 ms)
La même formule donne un CoC de **~1000 px** pour une goutte à 5 mm d'un objectif de téléphone. Elle est donc invisible en tant que goutte : c'est un voile large qui déplace et adoucit. Les gouttes nettes à la « Heartfelt » trahissent le jeu.

- 1 à 3 masques gaussiens de 400-1000 px : décalage UV ≤ 1,5 %, lecture d'un mip du bloom à 15-35 %, contraste réduit.
- Apparition brusque sous la pluie, séchage en 10-20 s, ou essuyage : traînée directionnelle pendant 0,5 s.
- Face à l'éclaircie, ce voile s'embrase : **meilleur moment waouh optique**.
- Variante action-cam : bords flous d'environ 90 px pour une goutte à 10 mm.

---

## P2 : si le budget reste

### 10. Tone mapping local léger (~0,7 ms)
La fusion d'expositions (Wronski) fait « image de téléphone HDR » [LU] :
- 3 expositions synthétiques, pyramide laplacienne de luminosité au 1/4 de résolution, niveau grossier 5-6, remontée guidée.
- Estimation de l'auteur : < 1 ms sur consoles de génération précédente, non profilé.
- [PROP] Ombres +0,7 EV, hautes lumières 0 à -0,5 EV, pas plus.
- Pièges : halos des versions gaussiennes, scintillement des réductions bilinéaires, et surtout **perte du ciel cramé** si on pousse. À tester en A/B.

### 11. Géométrie optique (≈ 0, même resample que le §9)
- Distorsion résiduelle `k1 = -0.015`, FOV rendu +2 % pour éviter les bords vides.
- Vignettage 0,3-0,5 EV aux coins, avant tone map.
- Aberration latérale ≤ 0,4 px en 1080p, aux coins seulement. L'aberration forte est un cliché de jeu.

### 12. Compression
Les blocs 8×8 visibles ressemblent à un filtre. L'écrasement du §5 suffit. Optionnel : chroma en demi-résolution (4:2:0), quasi gratuit et authentique sur feuilles rousses contre ciel.

### 13. Halation : non pour un téléphone
Réservée à une variante pellicule : hautes lumières en linéaire, flou serré, ajout R:V:B ≈ 1 : 0,25 : 0,03 [PROP]. Physiquement, la lumière réfléchie au dos réexpose surtout la couche rouge, orange près du bord, rouge plus loin (Dehancer) [LU].

---

## Budget et vérification
Total P0+P1 ≈ **3,5-4 ms** estimés. Fusionner §7, §9 et §11 en peu de passes plein écran : chaque changement de cible coûte un load/store de tuiles sur Apple Silicon. Tout tient dans WebGPU de base (`rgba16float` filtrable, storage buffers, textures 3D), sans subgroups.

**Tests discriminants**
1. Marche 10 s vers un ciel ajouré : ni traînée ni fourmillement des feuilles.
2. Vent fort, caméra fixe : bords stables. Sinon revoir `positionPrevious`.
3. Panoramique rapide : flou proportionnel, troncs à peine inclinés.
4. Noirs relevés quand le ciel entre dans le cadre.
5. Capture encodée en H.264 ~8 Mb/s, à côté d'une vraie vidéo de forêt au téléphone : comparer les histogrammes (part de pixels à 255, niveau du noir, saturation moyenne).

**À bannir** : contour d'aberration partout, vignette lourde, grain blanc uniforme, bokeh lointain, gouttes nettes, teal/orange, lens flare en chapelet.

## Sources consultées
- GT7 : code ci-dessus et https://blog.selfshadow.com/publications/s2025-shading-course/ (slides parcourues par mots-clés)
- FSR 2 : https://github.com/GPUOpen-Effects/FidelityFX-FSR2 (README)
- AMD, feuillage : https://gpuopen.com/learn/fsr-2-1-unreal-engine-plugin-part1/ et https://gpuopen.com/learn/fsr-2-1-unreal-engine-plugin-part2/
- TSR : https://dev.epicgames.com/documentation/en-us/unreal-engine/thin-geometry-detection-with-temporal-super-resolution
- CoD, Jimenez 2014 : https://www.iryoku.com/next-generation-post-processing-in-call-of-duty-advanced-warfare/ (texte des slides, par mots-clés)
- Bloom : https://www.froyok.fr/blog/2021-12-ue4-custom-bloom/
- Fusion d'expositions : https://bartwronski.com/2022/02/28/exposure-fusion-local-tonemapping-for-real-time-rendering/
- iPhone 15 Pro : https://www.cined.com/iphone-15-pro-lab-test-rolling-shutter-dynamic-range-and-exposure-latitude/
- Halation : https://blog.dehancer.com/articles/halation/
- Unrecord : https://www.digitaltrends.com/computing/unrecord-took-internet-by-storm/
- Extraits de recherche seulement (pages non ouvertes) : bruit capteur https://arxiv.org/html/2410.02572v2 et article CVPR 2020 CycleISP ; AgX punchy https://gist.github.com/nxrighthere/eb208dae8b66dbe452af223f276e46cc (attribution probable)
- Code local : `node_modules/three/examples/jsm/tsl/display/` (`TAAUNode.js`, `MotionBlur.js`, `FilmNode.js` ; en-têtes seulement pour `BloomNode.js` et `DepthOfFieldNode.js`), `node_modules/three/examples/jsm/tsl/utils/TAAUtils.js`, `node_modules/three/src/nodes/accessors/VelocityNode.js`, `node_modules/three/src/nodes/display/ToneMappingFunctions.js`

### atmosphere
# Atmosphère, météo, eau : techniques triées par gain perçu / coût

Statut : **[lu]** source ouverte ; **[extrait]** vu seulement dans un résultat de recherche ; **[calc]** calculé ici ; **[mém]** de mémoire ; **[idée]** proposition maison, non testée. Les coûts en ms sur Apple Silicon sont des **estimations non mesurées**.

## Ordre conseillé
1. Mouillage par porosité + films d'eau
2. Transmittance solaire en espace lumière (god rays)
3. Phase HG+Draine + lobe multi-diffusé
4. Froxels L/α + tricubique
5. Pluie en deux populations (fine + gouttes de canopée)
6. Flaques et ripples
7. Gouttes suspendues + ruissellement sur troncs
8. Chef d'orchestre météo
9. Feuilles, poussières, insectes
10. Ruisseau
11. Éclairs
12. Vapeur, haleine
13. Caustiques

---

## 1. Surfaces mouillées (~0,2 ms) : gain maximal
Lagarde 3b [lu] : assombrissement piloté par la porosité, plancher 0,2. Le film d'eau aplatit la normale.
```wgsl
let f = mix(1., .2, porosity);
alb  *= mix(1., f, wet);
gloss = mix(1., gloss, mix(1., f, .5*wet));    // gloss = 1-rugosité
// film et flaque, h = hauteur du sol (Lagarde 2b)
let crack  = min(flood.x, 1.-h);
let puddle = saturate((flood.y - basin)/.4);
let w = max(crack, puddle);                     // wet = saturate(wet+w), AVANT le bloc ci-dessus
gloss = mix(gloss,1.,w);  F0 = mix(F0,.02,w);  N = mix(N, Nwater, w);
```
- **Saturation** : l'eau assombrit davantage les albédos faibles et sature la teinte [lu]. Prendre `alb = pow(alb, 1+0.35*wet*porosity)` par canal, puis un facteur moins fort [idée].
- **Porosités de départ** [idée] : écorce 0,8 ; litière 0,7 ; terre 0,9 ; mousse 0,5 ; pierre 0,3 ; feuille vivante 0,05.
- **Deux horloges** : `wet` monte en 20-40 s et redescend en minutes ; `flood` est plus lent. Lagarde garde les flaques plus longtemps que les fissures [lu].
- **Piège** : sous ciel couvert, un spéculaire sans occlusion fait « plastique ». Multiplier le reflet du ciel par la visibilité SH dans la direction réfléchie, pas par l'AO scalaire.
- **Anti-scintillement** : normales mouillées + TAAU produisent des lucioles. Élargir la rugosité par la variance des normales : `α² += min(2*var, .18)` [mém].

## 2. God rays sous canopée : carte de transmittance oblique cuite [idée, à prototyper d'abord]
Les CSM seules donnent des rais scintillants (feuilles sous-échantillonnées) et des ombres hors champ manquantes. Le soleil n'est visible que pendant l'éclaircie, donc **une seule direction** suffit. Une projection oblique sur y=0 reste périodique sur le tore :
```wgsl
let uv = (p.xz - L.xz/L.y*p.y)/160.;            // L vers le soleil, adressage repeat
let T4 = textureSampleLevel(canopyT, rep, uv + sway(p,t), 0.);
// canaux = transmittance à y = 0, 3, 8, 18 m, interpolés selon p.y
```
- **Taille** : 2048² sur 160 m = 7,8 cm/texel, rgba8 = 16 Mo. Un seul tap par froxel.
- **Pénombre** : cuire en échantillonnant le disque solaire (0,53°). Flou ≈ 0,0093 × distance, soit ~19 cm à 20 m [calc]. On obtient les taches rondes au sol, signature d'un vrai sous-bois.
- **Vie** : `sway` 5-15 cm, basse fréquence, cohérent avec le vent. Les rais respirent sans recalcul.
- **Surfaces** : même carte au-delà de la dernière cascade, et comme gobo doux au sol.
- **Contraste** : les rais demandent un fond sombre, une épaisseur optique ~0,3-1 et un regard à moins de ~40° du soleil. Placer l'éclaircie sur un sentier orienté vers lui.

**Pièges three.js** (branche dev, lue) : `GodraysNode` prend 60 pas, une densité heuristique et un plafond `maxDensity=.5`, sans phase ni extinction physiques. `VolumeNodeMaterial` accumule `stepLight*T` sans intégration analytique. Écrire son propre compute.

## 3. Phase : HG + Draine, plus un second lobe
Jendersie & d'Eon 2023 [lu], d en µm (5-50) :
```
gHG = exp(-0.0990567/(d-1.67154));  gD = exp(-2.20679/(d+3.91029)-0.428934)
α   = exp(3.62489-8.29288/(d+5.52825)); wD = exp(-0.599085/(d-0.641583)-0.665888)
φ(α,g) = (1-g²)/(4π(1+g²-2gc)^1.5) · (1+αc²)/(1+α(1+2g²)/3)
φ = (1-wD)·φ(0,gHG) + wD·φ(α,gD)
```
Pour d=12 µm : gHG 0,9905, gD 0,567, α 23,4, wD 0,487. J'ai vérifié que l'intégrale vaut 1. Valeurs relatives à l'isotrope [calc] :

| Angle | 5° | 10° | 30° | 60° | 90° | 180° |
|---|---|---|---|---|---|---|
| φ·4π | 21,5 | 8,0 | 2,3 | 0,26 | 0,02 | 0,15 |

**Conséquence** : en diffusion simple, un rai vu de côté est presque invisible, et le halo est énorme face au soleil. Il faut les deux lobes.
- **Octaves Wrenninge** [lu] : `Lᵢ = σs·bⁱ·φ(cⁱg)·exp(-aⁱτ)`, a=b=c=½ par défaut. Deux ou trois octaves suffisent. Ici τ combine la canopée cuite et la brume.
- **Ghost of Tsushima** compense les volumes denses par un lobe HG de g = -0,15 [lu].
- **Ambiante** : ciel SH L1 × visibilité cuite. C'est elle qui fait 90 % de l'image par temps couvert.
- **Halo** : borner gHG à ~0,93 dans les froxels. Rendre le pic étroit dans le bloom ou analytiquement par pixel, sinon scintillement.

## 4. Brume : froxels plutôt que raymarching demi-résolution (~1-1,5 ms)
Références :
- Wronski : 160×90×64, ~1,1 ms au total sur la console de l'époque [lu].
- Ghost of Tsushima : **128×64×64**, ~0,5 ms en async sur PS4 de base, tranches ×1,2, filtrage temporel séparé ombre+AO / lumières [lu].

**Recette** : 160×90×80, z de 0,3 à 150 m, un seul compute en 4×4×4.

**Deux astuces de Tsushima [lu] à reprendre absolument** :
1. Stocker `L/α` (radiance diffusée / opacité) et recalculer α par pixel avec une densité **analytiquement intégrable**. Cela supprime les bandes des nappes fines.
2. Lire en **tricubique B-spline**, 8 taps trilinéaires. Surcoût <50 µs sur PS4 Pro, ~0,3 ms sur PS4 de base. Leurs notes précisent que cela relie les rais à leurs ouvertures.

Intégration par tranche (Hillaire, éq. 23 [lu]) :
```wgsl
let Tr = exp(-sigT*dz);
L += T * (S - S*Tr)/max(sigT,1e-5);  T *= Tr;
```

**Temporel** : jitter z d'une tranche et xy d'un demi-froxel, reprojection en monde, α≈0,06, rejet hors volume. Filtrer visibilité et densité, pas la radiance finale : l'éclair reste alors instantané.

**Licence** : les textures STBN de NVIDIA sont sous licence **non commerciale** [lu], incompatible avec une politique CC0. Générer son bruit par void-and-cluster 64×64×32, ou utiliser l'IGN décalé `+5.588238*frame` [mém].

**Densités** : visibilité = 3,912/σ [mém] :
- brume dense : σ=0,05 (78 m)
- pluie : 0,015
- éclaircie : 0,02, nappe basse
- sec : 0,006

**Nappes** : RDR2 utilise une carte de brume à 3 canaux (altitude de base, étendue verticale, densité) selon météo et heure [lu, compte rendu dtf.ru, pas les diapos].
- Ici, carte torique 256² : creux et ruisseau, en suivant le terrain.
- Profil `d·exp(-(y-ybase)/k)`, k=0,6-2,5 m.
- Détail : 2 octaves de bruit 3D 64³ advecté à 0,2-0,5 m/s, contraste <±40 %. Au-delà, on lit « fumée ».
- Cette partie bruitée n'est pas intégrable : la garder dans L/α et prendre un α analytique moyen.

**WebGPU** : 4 textures de stockage max par étape et 256 invocations par groupe en limites core [lu]. Prendre rgba16float en écriture et deux textures en ping-pong ; `read-write` sur ce format exige `texture-formats-tier2` [mém].

**Transparents** : feuilles volantes, gouttes et vapeur lisent le même volume dans leur shader, sinon elles se détachent de la brume.

## 5. Pluie : deux populations (~0,5 ms)
En forêt, on voit surtout l'égouttement. Le D50 des gouttes sous hêtre est ~2,7 mm [extrait], et la distribution est bimodale : ~1 mm puis >3 mm [extrait].

**Chiffres utiles** [calc, Marshall-Palmer et vitesse terminale de mémoire] :
- À 10 mm/h : ~250 gouttes >1 mm par m³, soit ~54 000 dans un cube de 6 m.
- Vitesses : 1 mm → 4 m/s ; 2 mm → 6,5 ; 5 mm → 9,1.
- Traînée à 1/50 s pour 2 mm : 13 cm.
- Opacité physique ≈ D/(v·T) ≈ **1,5 %**. La pluie réelle est quasi invisible sauf sur fond sombre ou à contre-jour.
- Extinction par la pluie seule : ~0,001/m. Le « rideau » vient donc de la **brume couplée**, pas des traînées.

**A. Pluie fine** : 40 k quads instanciés sans compute.
```wgsl
let p = cam + (fract(seed + (vel*t - cam)/box) - .5)*box;   // box = 8 m
let axis = (vel - camVel)*shutter;                           // étirement
// largeur min 1 px, alpha *= largeurRéelle/largeurPx
```
- **Occlusion** : `y < rainHeight(uvOblique)` → triangle dégénéré. Même projection oblique, direction pluie, 1024², cuite.
- **Lointain** : 2-3 couches texturées avec test de profondeur, comme Lagarde (4 couches cylindriques) [lu].

**B. Gouttes de canopée** : ~4 000 points d'émission cuits (pointes de feuilles, branches).
- Grosses, plus lentes car encore en accélération (`v=√(2gh)` borné à 9 m/s), irrégulières.
- Elles persistent **plusieurs minutes après la pluie**. C'est le détail qui vend l'éclaircie.

**Éclairage** : la goutte réfracte un large champ, et sa luminosité dépend peu du fond (Garg & Nayar [lu]). Couleur ≈ SH du ciel local + lobe solaire arrière `pow(saturate(dot(V,-L)),8)`. ToyShop pousse volontairement la couleur vers le blanc, l'astuce « lait » d'Hollywood [lu] : multiplier l'opacité par 3-4, pas plus.

**Éclaboussures** : positions tirées de la carte de hauteur, comme Lagarde [lu], mais entièrement sur GPU.
- ~2 000 vivantes, durée 60-120 ms ; la couronne réelle ne dure que 10-20 ms [lu].
- Couronne uniquement sur film d'eau ; sinon 3-5 gouttelettes balistiques.
- Rétro-éclairées. Impacts qui font tressaillir feuilles et frondes proches : impulsion amortie, 8 Hz.

**Piège** : exclure ou marquer réactives les traînées dans le TAAU, sinon elles fantôment. Les composer après l'upscale si la profondeur le permet.

## 6. Flaques et ripples (~0,3 ms)
Texture Lagarde/Zanuttini [lu] : R = distance inversée au centre, GB = direction, A = phase.
```wgsl
let df = fract(A + time);  let tf = df - 1. + R;
let k = saturate(.2 + weight*.8 - df)*R*sin(clamp(tf*9.,0.,3.)*PI);
nxy = dir*k*.35;   // 4 couches ; temps ×(1,.85,.93,1.13) + (0,.2,.45,.7), ×1.6
```
Poids des couches : `saturate((rain-(0,.25,.5,.75))*4)`.

- **À ajouter** : quelques gros anneaux synchronisés avec les impacts B visibles, dans un storage buffer de 32 impacts. Cette causalité goutte → anneau → son est très convaincante.
- **Reflet** : SSR demi-résolution (16 pas + 4 de raffinement), repli sur 8-12 panoramas cuits le long du chemin avec correction de parallaxe. Le repli compte plus que le SSR : une flaque reflète surtout la canopée, hors écran.
- **Matière** : fond visible (F0=0,02), eau brun thé, absorption `exp(-depth*vec3(4,7,12))` [idée], feuilles posées qui percent, bord sombre et mouillé de 5-10 cm.

## 7. Gouttes suspendues et troncs (~0,3 ms)
**Troncs** : le hêtre, à écorce lisse, commence à ruisseler après 2,8 mm de pluie contre 5,4 mm pour le chêne rugueux [extrait]. Le ruissellement y atteint 3-25 % de la pluie selon les études [extrait].
- **Masque cuit** : bandes sombres sous les fourches et du côté au vent, bords nets, apparition **progressive de haut en bas** via un seuil `smoothstep(front, front-.1, y)`.
- **Hêtre** : larges coulées continues, film brillant. **Chêne** : crêtes sèches, fissures mouillées. **Sapin** : presque sec au pied.
- **Filets** : normale étirée défilant à 5-15 cm/s en stick-slip (`t + .3*sin(t*seed)`), quelques gouttes brillantes. Mousse gorgée et écume blanchâtre au pied.

**Gouttes perlées** :
- 15-30 k imposteurs sphériques sur pointes d'aiguilles, frondes et brindilles à moins de 6 m.
- Shader : environnement **inversé** (panorama flou lu par `refract`), point spéculaire du ciel en haut, bord sombre.
- Cycle : grossit 3-20 s, tremble, tombe en population B, la feuille rebondit.
- C'est le plan macro le plus « waouh » avec la profondeur de champ.

## 8. Transitions cinématiques
Un vecteur d'état unique, avec des **retards différents par canal** :

| Phase | Signal |
|---|---|
| -20 s | vent qui tombe, oiseaux muets, exposition -0,3 EV |
| 0 | gros impacts isolés sur les feuilles hautes (**son avant image**) |
| +10-25 s | la pluie fine traverse la canopée |
| +30 s | sol sombre, σ monte, chroma -15 % |
| +60-90 s | flaques, coulées, ruisseau plus fort |
| Fin | pluie coupée en 8 s, égouttement 2-4 min |
| Éclaircie | nuage ouvert en 12-20 s, front lumineux traversant le bois à ~5 m/s, rais, vapeur, oiseaux |

- **Front lumineux** : multiplier le soleil par une ombre de nuage 2D advectée, jamais par un scalaire global.
- **Rafales** : même champ pour arbres, brume, pluie, feuilles et son. Tsushima fait partager les mêmes entrées de vent à tout [lu].
- **Exposition** : ~1,5 s vers le clair, ~3 s vers le sombre, légère surexposition avant rattrapage, comme un téléphone.

## 9. Vie en suspension (~0,2 ms)
- **Feuilles** : 60-150 visibles, pas une averse. Chute 0,8-1,5 m/s, modes flutter/tumble par graine : `ẋ = A sin(ωt)`, tangage en quadrature. Lâchers corrélés aux rafales. Tsushima oriente chaque feuille au contact du sol et la fait dériver sur l'eau [lu].
- **Poussières et bruine** : 3-5 k points, visibles **seulement** via `sunT(p)*φ`. Invisibles hors des rais, étincelantes dedans.
- **Insectes** : 2-3 nuées de 30-60 moucherons dans un rai, mouvement brownien rappelé vers un centre, uniquement à l'éclaircie. Fils de vierge captant la lumière.
- **Lucioles : à exclure.** En France elles volent en juin-juillet [mém] ; en octobre et de jour, elles cassent le réalisme.

## 10. Ruisseau (~0,6 ms)
- **Flux cuit** hors ligne (2D peu profond) : vitesse, profondeur, turbulence.
- **Vlachos** [lu] : deux couches décalées d'une demi-phase, phase décalée par bruit contre la pulsation, force des normales ∝ vitesse, distorsion crédible sur ~1/3 d'UV seulement.
```wgsl
let ph = fract(t*.4 + noise + vec2(0.,.5));
n = mix(nA(uv-f*ph.x), nB(uv+off-f*ph.y), abs(2.*ph.x-1.));
```
- **Naughty Dog** [lu, transcription des diapos] : réfraction perturbée et colorée selon la profondeur, écume éclairée par-dessus, écume réutilisée comme « churn » modulant la profondeur d'eau (faux volume).
- **Réfraction** : copie de la couleur opaque ; rejeter l'échantillon si sa profondeur est devant l'eau.
- **Géométrie** : rides stationnaires derrière les pierres, **fixes en monde**, seul le détail coule. Ligne d'eau sombre sur les cailloux, écume rare et beige. Feuilles suivant le flux, bloquées aux pierres.

## 11. Orage (~0 ms hors flash)
- **Pas d'éclair visible** : en sous-bois, on voit le ciel s'allumer entre les troncs.
- **Lumière** : seconde carte oblique (§2) pour la direction de l'éclair, plus ciel SH ×8-20. Pas de CSM supplémentaire. Précédent direct : ToyShop cuisait **deux lightmaps d'éclair** pour varier les directions [lu].
- **Temps** : intervalle moyen entre arcs 58 ms, de 0,36 à 521 ms (n=179) [lu]. Enveloppe : 2-4 pics, décroissance ~40 ms, traîne 100-300 ms.
- **Caméra** : exposition **gelée** pendant le flash, hautes lumières brûlées, puis récupération ~0,5 s. Baisser l'opacité des gouttes : ToyShop utilise `1-½·éclair` [lu].
- **Tonnerre** : distance/340 s, grave filtré, 2-6 s après.
- **Sécurité** : ≤3 flashs/s (WCAG) [mém]. Fusionner les pics rapprochés en une seule enveloppe et respecter `prefers-reduced-motion`.

## 12. Vapeur, haleine
- **Vapeur** : à l'éclaircie, sur troncs et souches **éclairés** : source ∝ `sunT × wet`, injectée dans les froxels, plus 20-40 sprites doux éclairés par le volume. Montée 0,2-0,4 m/s.
- **Haleine** : très discrète, toutes les 4 s, <6 % d'opacité, phase froide uniquement. À couper au moindre doute.

## 13. Caustiques : faible priorité
Invisibles sous ciel couvert. À l'éclaircie seulement : texture cuite, `min()` de deux défilements, × `sunT`, dans 5-25 cm d'eau. Ne pas simuler.

---

## À prototyper en premier
1. Carte oblique + froxels L/α, sur une scène de troncs.
2. Mouillage + reflet occulté.
3. Gouttes B avec anneaux et sons synchronisés.

**Budget total estimé : 3,5-4,5 ms.** Sur GPU TBDR, limiter les plein-écran successifs : appliquer brume et gouttes dans la passe de composition existante. Le principal risque est la surcharge visuelle : chaque effet doit rester sous le seuil où on le remarque seul.

**Limites** : diapos RDR2 (Bauer 2019) et article caustiques d'Evan Wallace inaccessibles (403/406) ; TLOU2 (Kovalovs) non ouvert.

## Sources ouvertes
- Lagarde 2a : https://seblagarde.wordpress.com/2012/12/27/water-drop-2a-dynamic-rain-and-its-effects/
- Lagarde 2b : https://seblagarde.wordpress.com/2013/01/03/water-drop-2b-dynamic-rain-and-its-effects/
- Lagarde 3b : https://seblagarde.wordpress.com/2013/04/14/water-drop-3b-physically-based-wet-surfaces/
- Phase : https://research.nvidia.com/labs/rtr/approximate-mie/publications/approximate-mie.pdf
- Tsushima, rendu : https://www.advances.realtimerendering.com/s2021/jpatry_advances2021.pdf
- Tsushima, VFX : https://blog.playstation.com/2021/01/12/how-stunning-visual-effects-bring-ghost-of-tsushima-to-life/
- Wronski : https://bartwronski.files.wordpress.com/2014/08/bwronski_volumetric_fog_siggraph2014.pdf
- Hillaire 2016 : https://media.contentapi.ea.com/content/dam/eacom/frostbite/files/s2016_pbs_frostbite_sky_clouds.pdf
- Wrenninge : https://fpsunflower.github.io/ckulla/data/oz_volumes.pdf
- ToyShop : https://advances.realtimerendering.com/s2006/Chapter3-Artist-Directable_Real-Time_Rain_Rendering_in_City_Environments.pdf
- Garg & Nayar : https://www.cs.columbia.edu/CAVE/publications/pdfs/Garg_TR04.pdf
- Vlachos : https://www.advances.realtimerendering.com/s2010/Vlachos-Waterflow(SIGGRAPH%202010%20Advanced%20RealTime%20Rendering%20Course).pdf
- Naughty Dog : https://www.slideshare.net/slideshow/water-technologyofunchartedgdc2012/12977478
- RDR2 (compte rendu) : https://dtf.ru/id17412/62607-kak-v-red-dead-redemption-2-ustroeny-vizualnye-effekty
- Éclairs : https://par.nsf.gov/servlets/purl/10611647
- STBN : https://github.com/NVIDIAGameWorks/SpatiotemporalBlueNoiseSDK (License.txt)
- WebGPU : https://www.w3.org/TR/webgpu/
- three.js dev : `examples/jsm/tsl/display/GodraysNode.js`, `src/nodes/functions/VolumetricLightingModel.js`

**Extraits seulement** : gouttes sous hêtre et ruissellement (résultats EGU, HESS, Springer ; attribution exacte par chiffre non vérifiée).

### mouvement
# MOUVEMENT ET VIE : techniques triées par (gain perçu / coût)

**Fiabilité** :
- [L] = page ou PDF lu.
- [E] = extrait renvoyé par la recherche, document non ouvert.
- [C] = mon calcul.
- [M] = mémoire ou réglage proposé, à valider à l'œil.
- Les coûts GPU sont des estimations, aucun n'a été mesuré.
- Lacunes : deux recherches sur le vent sous canopée ont échoué. Le vent au sol, les fréquences d'ailes des passereaux et les distances de fuite du chevreuil ne sont donc pas sourcés.

## 0. Bloquant : vecteurs de vitesse du vent (three r188)
J'ai lu le code installé [L].
- `VelocityNode` calcule la vitesse entre `positionLocal` et `positionPrevious`.
- `positionPrevious` vaut par défaut `positionGeometry`. Seuls instancing, batch, skinning et morph le mettent à jour ; `positionNode` ne le fait jamais.
- Avec nos instances lues dans un storage buffer (drawIndirect), la vitesse serait donc absurde : ghosting TAAU et flou faux sur toute la végétation.

```js
mat.positionNode = Fn((_, builder) => {
  const p = windPos(time, treeState);                  // état courant
  if (builder.needsPreviousData())
    positionPrevious.assign(windPos(timePrev, treeStatePrev));
  return p;
})();
```
- Modèle à suivre : `Line2NodeMaterial.setupPosition`.
- `treeState` et la trace du joueur doivent garder l'état N-1.
- La liste compactée par le culling doit porter l'id stable de l'instance.
- Coût : ×2 sur le calcul de vent au vertex, dans les seules passes qui écrivent la vitesse. Les ombres n'en ont pas besoin.

## 1. Caméra portée (≈0 ms, gain maximal)
Creative Bloq attribue l'illusion d'Unrecord à une caméra qui bouge et oscille de façon crédible, à une lumière naturaliste sourde et à une optique déformante [L].

**Données de marche**
- Fréquence de pas : 1,86 ± 0,23 Hz. Accélération verticale RMS de la tête : pic à 0,3 g [L, LMU].
- D'où une amplitude d'environ 3 cm, soit 6 cm crête à crête au maximum si le signal était sinusoïdal [C]. La littérature donne 2 à 9 cm, et un tangage de 1,5 à 8,5° [L, NASA].
- Latéral à la fréquence de foulée (moitié des pas) : 4,9 ± 1,0 cm c-à-c au tronc. Lacet de tête 3,2 ± 1,2° c-à-c, **en opposition de phase** avec le latéral [L, NASA].
- Entre 0,8 et 1,8 m/s, on allonge surtout le pas ; la fréquence reste proche de 2 Hz [E, Hirasaki].

**Réglages**

| Composante | Valeur |
|---|---|
| Vitesse / pas | 1,1 m/s ; pas 0,62 m ; variabilité 4 % par pas |
| Vertical (f) | ±1,8 cm, plus harmonique 2f à 20 % ; point bas juste après l'appui |
| Latéral (f/2) | ±2 cm, vers le pied d'appui |
| Avant-arrière (f) | ±1 cm |
| Roulis (f/2) | ±0,35° |
| Tangage (f) | ±0,3° ; compense partiellement le vertical |
| Lacet (f/2) | ±0,4° (les mains stabilisent mieux que la tête) |
| Impact talon | ressort 11 Hz, ζ 0,25 ; 0,08° et 2 mm ; ×1,6 sur racine |
| Dérive lente | bruit 0,1–3 Hz, PSD ∝ f⁻² ; 0,35° RMS lacet/tangage, 0,15° roulis |
| Tremblement | 8–11 Hz, 0,015–0,03° RMS |
| Respiration à l'arrêt | 0,25 Hz ; 3 mm et 0,12° |

- Un brevet place le bougé visible entre 3 et 9 Hz, et les mouvements du corps à 3 Hz et moins [E].
- La stabilisation optique ne corrige que 1 à 2° environ [L, Google]. Il faut donc laisser un résidu, pas une image parfaitement lisse.

**Opérateur**
- Corps, regard et caméra sont trois ressorts en série.
- Regard → caméra : ω = 5 rad/s, ζ = 0,8 (léger dépassement).
- Démarrage 0,35 s, arrêt 0,5 s avec un demi-pas de rattrapage.
- Recadrages spontanés toutes les 5–14 s : 2–9° en *minimum jerk* `s=t³(10−15t+6t²)`, 0,5–1,1 s, puis micro-correction de 0,3–0,8° après 200 ms.
- Cibles : événements du §7, puis taches de lumière.
- Suspendre les recadrages dès que l'utilisateur dirige.

**Pièges**
- Piloter par la **distance parcourue**, jamais par le temps, sinon les pieds glissent.
- Amortir l'amplitude à l'arrêt au lieu de figer la phase.
- Deux sinus purs se repèrent en 5 s : la variabilité par pas est obligatoire.
- Prévoir `prefers-reduced-motion` (amplitudes ×0,2).

## 2. Champ de rafales unique, partagé par tout
Ghost of Tsushima [L] utilise une direction constante et une magnitude modulée par un bruit de Perlin animé. Un grand motif défile avec le vent, avec un détail par-dessus ; le même bruit grossier sert à l'herbe, aux arbres et aux buissons. Fumées et particules le lisent aussi. Leur règle artistique : tout doit bouger.

**Physique** (théorie de la couche de mélange)
- Espacement des tourbillons Λ = 8,1·Ls ; advection ≈ 1,8·U(h) [E, Raupach/Finnigan].
- La rafale apparaît d'abord en haut puis descend [L, Shaw 2013, d'après Gao 1989].
- Pour h = 25 m, Ls ≈ 0,4h [M] : Λ ≈ 80 m, soit exactement **2 fronts par tour du tore de 160 m** [C].
- Avec U(h) = 3 m/s : front à 5,4 m/s, une rafale toutes les ~15 s [C].

```wgsl
// gustTex : R = magnitude, périodique 160 m (512², mips) ; T3 = seconde couche
fn gust(xz: vec2f, y01: f32, t: f32) -> f32 {
  let lag = (1.0 - y01) * 3.0;            // s : cime d'abord, sol ensuite [M]
  let q = xz - windDir * Uadv * (t - lag);
  let a = tex(gustTex, q/160.0).r;
  let b = tex(gustTex, (q*3.0 + T3(t))/160.0).r;  // multiple entier => torique
  let env = smoothstep(0.35, 0.85, a*0.75 + b*0.25);
  return U_mean * exp(-2.8*(1.0-y01)) * (0.35 + 1.9*env);
}
```
- Échelle de temps : attaque 1–2 s, décroissance 4–7 s (asymétrie essentielle).
- Vent au niveau des yeux : 0,2–0,6 m/s par temps calme, 1–2,5 m/s sous orage [M].
- U(h) par météo : brume 0,8 ; pluie 3 ; orage 9–12 ; éclaircie 2 m/s [M]. Transitions ≥ 20 s.
- Piège : une direction oblique casse la périodicité si l'on tourne les UV. Garder les axes du monde et ne faire défiler que l'offset.

**Ne pas porter la simulation fluide de God of War** : volume 32×32×16 RGBA16F plus turbulence 64×32×64 [L, analyse de capture]. Elle sert surtout les actions du joueur. Des « vorticles » (sphères de vent additionnées par force brute, qui tient jusqu'à des centaines [L]) suffisent : 8 au maximum.

## 3. Arbres : ressort par arbre + hiérarchie analytique
UE5 Dynamic Wind [L] :
- Deux mouvements par os : *sway* (ressort poussé par la traînée) et *flutter* (rapide, toujours présent).
- Doubler la vitesse quadruple la poussée.
- Les plantes non perturbées partagent une petite série de simulations ; seules celles qu'on touche sont promues.
- GPU Gems 3 ch. 6 ajoute qu'une branche au vent est plaquée et oscille moins, et que le tronc transmet son inertie [L].

**Compute par arbre** (800 × 2 axes, <0,05 ms) :
```wgsl
let F = kDrag * U * abs(U);                  // quadratique
v += dt * (w*w*(F - x) - 2.0*z*w*v);  x += dt*v;   // dt ≤ 1/60, 2 sous-pas
```
- **Tronc** : f ∝ dbh/H². C'est fiable pour les conifères, moins pour les feuillus. Un sycomore simulé donne 0,26 Hz [L, Jackson].
  - Proposition : `f = 0.26*(dbh/H²)/6.7e-4 * rand(0.75,1.3)`, bornée à 0,15–0,9 Hz (étalonnage à moi).
- **Amortissement** : 8,6 % en été, 3,9 % en hiver [L, Jackson]. Octobre : ζ ≈ 0,06, donc 3–5 oscillations visibles après la rafale. C'est la signature du réel.
- **Amplitude à la cime** [M] : calme 2–5 cm ; pluie 10–20 ; orage 40–90. Axe transversal à 35 %.
- **Branches maîtresses** : 0,6–2,5 Hz, retard 0,1–0,3 s sur le tronc, facteur 0,4 côté au vent et 1 sous le vent.
- **Rameaux** : 2–4 Hz.
- **Feuilles** : dominante 3–5 Hz pour le tremble à 2–4 m/s ; torsion mesurée 6 ± 1 Hz sur une autre étude [E].
  - Rester ≤ 7 Hz : Nyquist est à 15 Hz pour 30 fps.
  - **Intermittence** : `on = step(hash(leafId, floor(t/1.7+ph)), p)`, p = 0,06 au calme et 0,8 en rafale. Une feuille seule qui tremble dans l'air immobile vaut mieux que 100 % de feuilles qui ondulent.
- Hors L0, l'approche Crysis suffit : ondes triangulaires lissées à 1,975 / 0,793 / 0,375 / 0,193, puis longueur renormalisée [L].

```wgsl
fn stw(x: f32)->f32 { let t=abs(fract(x+.5)*2.-1.); return t*t*(3.-2.*t); }
```

**Données** : Pivot Painter 2 stocke position de pivot (RGB) + index parent, jusqu'à 4 niveaux [E].
- Nos meshes n'ont que G et B. Recommandation au lot arbres : rendre B **constant par branche** (id/255) et exporter une table JSON `{pivot, axe, parent, L}` de 256 entrées.
- On obtient ainsi de vraies rotations. Sans cela, les branches s'étirent.

**LOD** : L0 complet ; L1 tronc + branche ; L2 tronc seul. Fondre le flutter avant la bascule. Le tronc doit être identique entre LOD.

## 4. La lumière bouge avec les cimes (≈0,05 ms, effet « waouh »)
Une visibilité solaire cuite est figée, alors que les vraies taches de soleil respirent. Décaler la lecture du volume de transmittance et du masque des god rays [ma proposition] :
```wgsl
let hit = p + sunDir * ((20.0 - p.y)/sunDir.y);   // passage dans la canopée
let q   = p + vec3f(swayTex(hit.xz).x, 0., swayTex(hit.xz).y) * sat((20.-p.y)/20.);
```
- `swayTex` : 64², tore de 160 m, écrite par le compute des arbres.
- Ajouter un scintillement d'amplitude ±15 % à 0,5–2 Hz, corrélé à `gust`.
- Mouvement attendu : 5–40 cm au sol.
- Piège : appliquer **le même** décalage à la brume et au sol, sinon les rayons se détachent de leurs taches.

## 5. Pluie : chaque feuille reçoit des coups
**Calcul** [C]
- 5 mm/h en gouttes de 4,5 mm (égouttement sous couvert) = 29 impacts/m²/s, soit un coup toutes les ~14 s pour une feuille de 25 cm².
- 30 mm/h : un coup toutes les ~2,3 s.
- Sur des milliers de feuilles, tout le sous-bois sautille. C'est ce qui manque à presque toutes les pluies de jeu.

```wgsl
let T = 1.0/rate;  let k = floor(t/T + ph);  let t0 = hash(leaf,k)*T;
let s = fract(t/T + ph)*T - t0;
let kick = select(0., exp(-z*w*s)*sin(w*s), s>0.); // f 5–8 Hz, ζ .10–.15
```
- La théorie modélise bien flexion et torsion par des oscillateurs amortis [E]. Fréquences et amplitude de 5–15° : [M].
- Limiter à < 12 m. Coût ≈ quelques instructions par vertex.

**Égouttement après rafale** (émergent) : une rafale en cime déclenche, ~2–2,5 s plus tard (chute de 15–20 m), une averse locale de gouttes, un crépitement et des anneaux dans les flaques. Débit = `max(0, dgust/dt) * eauStockée`, réservoir vidé en 3–6 min après la pluie. Aucun nouveau système graphique : il module le taux de la pluie.

## 6. Plantes repoussées, traces, feuilles
**Trace** : Ghost of Tsushima applique une onde amortie au déplacement. L'herbe perd puis regagne le déplacement, de moins en moins, au lieu de revenir linéairement [L].
- Texture torique centrée caméra, 128² RGBA16F, 6 cm/texel (7,7 m). xy = déplacement, zw = vitesse.
- Ressort par texel : ω = 9 rad/s, ζ = 0,18 pour les fougères ; ω = 14, ζ = 0,3 pour l'herbe.
- Capsule : rayon 0,35 m aux hanches, 0,15 m aux pieds. Coût ~0,05 ms.
- Au contact d'une plante mouillée : 5–20 gouttelettes et un froissement sonore à gain ∝ vitesse.
- Effacer les texels entrants quand la fenêtre défile.

**Empreintes** : seconde texture 256² (8 bits × 4, 3 cm).
- Litière −1 à −2,5 cm, bourrelet +0,4 cm ; retour de 40 % en τ = 25 s, le reste persiste.
- En boue : −3 cm, puis remplissage d'eau en 10–20 s (rugosité 0,6 → 0,08).

**Chute de feuilles**
- Vitesse terminale ~1,0 m/s sèche, ~1,4 m/s mouillée [C, 70 et 150 g/m², Cd 1,2]. Balancement 1–2 Hz sur 10–30 cm [M].
- Débit visible : 1 toutes les 4–8 s au calme ; 15–40/s pendant 3 s au passage du front, **avec retard de chute**.
- Compute, 2 000 particules, < 0,1 ms.
- Les faire se poser, y compris sur l'eau où elles suivent le courant (Sucker Punch le fait [L]).
- Par temps humide, un pas ne soulève que 1–3 feuilles à moins de 15 cm.

## 7. Faune : rare, brève, partiellement cachée
Un directeur d'événements unique : tirages exponentiels, un seul événement visuel à la fois, silence minimal de 20 s, et **priorité aux 25° autour de l'axe du regard, entre 12 et 40 m**.

| Événement | Fréquence | Détails |
|---|---|---|
| Moucherons d'automne dans un rayon | permanent en éclaircie | 40–80 points, colonne de 0,6 m, oscillation verticale 0,5–1 m/s ; **meilleur rapport gain/coût** |
| Fils et toiles à rosée | 8–12 fixes | gouttes en billboards contre-jour, espacement 1–3 mm ; ventre 1–3 cm à 1–2 Hz |
| Passereaux | 60–120 s | 2–5, trajectoire en festons ; ailes en éventail flou, car le battement approche Nyquist |
| Pigeon qui claque | 3–5 min | pigeon au décollage : 9,1 Hz, 2,6 m/s [E] ; son **avant** l'image, branche qui rebondit, 3 feuilles |
| Écureuil | 4–6 min | courses de 0,5–1,5 s à 2–4 m/s, pauses 0,5–4 s, passe derrière le tronc |
| Chevreuil | 1 fois, puis 8 min+ | 35–60 m dans la brume ; tête levée 3–5 s, 3–4 bonds, miroir blanc |

- Valeurs non marquées : [M].
- Animer par texture de vertex (WebP **sans perte**, 16 bits sur deux canaux), 24–40 poses.
- Comme chez Sucker Punch, une sphère de vent faible autour du joueur sert de détecteur de fuite [L].
- Piège : un animal vu plus de 3 s de près détruit l'illusion. Mieux vaut un son et une branche qui bouge.

## 8. Son et image
- Désynchronisation détectable à +45 ms (son en avance) ou −125 ms ; acceptable jusqu'à +90 / −185 ms [L, ITU-R BT.1359-1]. **Ne jamais jouer le son en avance** ; compenser avec `outputLatency`.
- Impact du pas : même phase que §1, tirage sans répétition parmi au moins 12 échantillons, matière lue dans le terrain.
- Vent : 3 couches (cime, feuillage moyen, sol) pilotées par `gust()` évalué à 4 positions autour de l'auditeur. On entend la rafale venir 4–8 s avant qu'elle n'arrive. Gain ∝ U^1,5 ; passe-bas de 900 Hz à 6 kHz selon l'intensité.
- Tonnerre : retard = d/343. Éclair en 2–4 décharges espacées de 40–80 ms [M]. À 700 m : 2,0 s. Chute brève du vent 5–10 s avant le premier.
- Silence partiel des oiseaux 10 s avant l'orage, reprise progressive 20–40 s après.

## 9. Ouverture (38 s, déclenchée par le clic qui débloque l'audio) [M]
1. **0–2,5 s** : noir. Gouttes, souffle, deux pas.
2. **2,5–7 s** : très près d'une toile à rosée ou d'une fougère, mise au point qui cherche (dépassement puis retour, 0,6 s).
3. **7–14 s** : la caméra se relève, exposition en retard de ~1 s, brume lumineuse.
4. **14–24 s** : marche. Vers 18 s, une rafale **entendue avant d'être vue** traverse l'image : cimes, branches, feuilles qui tombent, gouttes.
5. **24–31 s** : arrêt, le bruit des pas cesse. Chevreuil à 45 m, tête levée, fuite.
6. **31–38 s** : éclaircie, god rays mobiles, moucherons. Contrôle rendu en fondu sur 1,5 s, sans texte.

Plan-séquence sans coupe. Tout mouvement de l'utilisateur rend la main immédiatement.

## Ordre conseillé
§0 → §1 → §2 → §3 (tronc + feuilles intermittentes) → §4 → §8 (pas, rafales) → §5 → §6 → moucherons et toiles → §9 → autres animaux.

**Test** : filmer 20 s caméra fixe, puis regarder en accéléré ×4. Toute périodicité ou tout mouvement synchrone saute aux yeux.

## Sources
**Lues**
- [GPU Gems 3 ch. 16](https://developer.nvidia.com/gpugems/GPUGems3/gpugems3_ch16.html)
- [GPU Gems 3 ch. 6](https://developer.nvidia.com/gpugems/gpugems3/part-i-geometry/chapter-6-gpu-generated-procedural-wind-animations-trees)
- [Sucker Punch, effets visuels](https://blog.playstation.com/2021/01/12/how-stunning-visual-effects-bring-ghost-of-tsushima-to-life/)
- [Vorticles](https://gamedeveloper.com/design/using-vorticles-to-simulate-wind-in-i-ghost-of-tsushima-i-)
- [UE5 Dynamic Wind](https://dev.epicgames.com/documentation/unreal-engine/dynamic-wind-for-nanite-foliage-in-unreal-engine)
- [God of War, analyse de capture](https://mamoniem.com/?p=1646)
- [Jackson 2019](https://discovery.ucl.ac.uk/10078184/1/Jackson%20et%20al%20%282019%29%20An%20architectural%20understanding%20of%20natural%20sway%20frequencies%20in%20trees%20-%20accepted.pdf). Son résumé dit que les feuilles *réduisent* l'amortissement, alors que ses mesures donnent 8,6 % été contre 3,9 % hiver ; j'ai suivi les mesures.
- [Shaw 2013](https://www2.mmm.ucar.edu/people/patton/documents/shaw_et_al.CFS.2013.pdf)
- [LMU, mouvements de tête](https://epub.ub.uni-muenchen.de/79769/1/fnhum-13-00179.pdf)
- [NASA, tête et tronc](https://ntrs.nasa.gov/api/citations/20060023313/downloads/20060023313.pdf)
- [NASA, amplitudes](https://ntrs.nasa.gov/api/citations/20080026154/downloads/20080026154.pdf)
- [ITU-R BT.1359-1](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1359-1-199811-I!!PDF-E.pdf)
- [Google, stabilisation](https://research.google/blog/fused-video-stabilization-on-the-pixel-2-and-pixel-2-xl/)
- [Creative Bloq, Unrecord](https://www.creativebloq.com/news/unrecord-is-an-optical-illusion)
- Code local three 0.188 : `node_modules/three/src/nodes/accessors/VelocityNode.js`, `node_modules/three/src/materials/nodes/NodeMaterial.js`, `node_modules/three/src/materials/nodes/Line2NodeMaterial.js`

**Extraits seulement**
- [Hirasaki 1999](https://link.springer.com/doi/10.1007/s002210050781)
- [Finnigan 2000](https://ui.adsabs.harvard.edu/abs/2000AnRFM..32..519F/abstract)
- [Raupach 1996](https://agris.fao.org/search/zh/records/6798dcebd6a63682f045d041)
- [Pivot Painter 2](https://dev.epicgames.com/documentation/en-us/unreal-engine/pivot-painter-tool-2-0-in-unreal-engine)
- [Goutte sur feuille](https://www.pubmed.gov/31910403/)
- [Bougé 3–9 Hz, l'un des brevets renvoyés par la recherche ; attribution à confirmer](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8040382)
- Flutter des feuilles et décollage du pigeon : valeurs issues de résumés de recherche, article exact non vérifié.

Les conférences GDC de God of War (Feeley, Renard) et de l'herbe de Tsushima sont payantes : je n'ai pas eu accès à leurs constantes. Je n'ai rien trouvé d'exploitable sur le vent de Horizon.

### webgpu
# Faisabilité et performance : WebGPU / three r188 / Apple Silicon

Niveaux de preuve :
- **[T]** : testé ici, Chromium + WebGPU SwiftShader, r188 local. Valide la justesse, pas les temps.
- **[C]** : lu dans le code r188 local.
- **[W]** : lu sur le web, URL en fin de rapport.
- **[M]** : mémoire ou estimation.

**Repères M1**
- Forêt three.js r187 (~500 arbres, meshlets sauf herbe et feuilles) : 30-35 fps sur M1 de base en 1080p [W1].
- Notre cible est donc réaliste mais tendue sur M1. Il faut un rendu interne ≤ ~1 Mpx.
- Herbe en cartes alpha-test, Mac série M, ~1080p, 200 k instances : forward 5,4 ms contre 7,8 ms pour un visibility buffer. Rester en forward [W2].

## Priorités (gain visuel / coût)

### 1. Vélocité exacte avec instances en storage et vent (coût ~0)
Sans elle, TAAU rend le feuillage flou. `VelocityNode` ne connaît que les matrices de l'objet et `positionPrevious`. `positionNode` écrase seulement `positionLocal`. Il faut donc écrire `positionPrevious` soi-même, sinon la vitesse vaut « instance moins origine ».

[T] La vitesse lue par readback vaut 0,0135 NDC, pour 0,0135 calculé à la main. Identique en reversed depth.

```js
import { Fn, If, storage, instancedArray, instanceIndex, uniform, uint, atomicAdd,
  atomicStore, positionGeometry, positionPrevious, vec4 } from 'three/tsl';
const inst = instancedArray(dataF32,'vec4');      // xyz + rayon
const vis  = instancedArray(N,'uint');
const instRO = storage(inst.value,'vec4',N).toReadOnly();
const visRO  = storage(vis.value,'uint',N).toReadOnly();
const args = new THREE.IndirectStorageBufferAttribute(
  new Uint32Array([geo.index.count,0,0,0,0]),1);  // indexCount,instCount,firstIndex,baseVertex,firstInstance
geo.setIndirect(args);
const A = storage(args,'uint',5).toAtomic();
const reset = Fn(()=>{ atomicStore(A.element(uint(1)),uint(0)); })().compute(1);
const cull = Fn(()=>{ const p=inst.element(instanceIndex), c=PV.mul(vec4(p.xyz,1)).toVar(), r=p.w;
  If(c.x.abs().lessThan(c.w.add(r)).and(c.y.abs().lessThan(c.w.add(r))).and(c.w.greaterThan(r.negate())),()=>{
    const s=atomicAdd(A.element(uint(1)),uint(1)); vis.element(s).assign(instanceIndex); }); })().compute(N);
mat.positionNode = Fn((_,b)=>{
  const d=instRO.element(visRO.element(instanceIndex));
  if(b.needsPreviousData()) positionPrevious.assign(place(positionGeometry,d,tPrev)); // vrai seulement si MRT 'velocity'
  return place(positionGeometry,d,t);
},'vec3')();
mesh.frustumCulled=false;
renderer.compute([reset,cull]); pipeline.render();
```

Pièges :
- `tPrev`, la rafale et l'intensité du vent précédentes sont toutes des uniforms à double tampon.
- Le vent doit être une fonction pure de `t`, sans état.
- Au rebouclage torique, soustraire le même décalage aux deux positions.
- Le test de frustum ci-dessus est approché : diviser le rayon par la focale projetée.
- `positionNode` ne transforme pas les normales : fournir `normalNode = transformNormalToView(...)`.
- Une passe en lecture seule doit utiliser `.toReadOnly()`.

### 2. TAAU bien réglé (~1-1,5 ms [M])
```js
const sp = pass(scene,camera,{samples:0});
sp.setMRT(mrt({output,velocity}));
const v=sp.getTexture('velocity'); v.type=THREE.HalfFloatType; v.format=THREE.RGFormat; // sinon clone RGBA16F
sp.setResolutionScale(.6);
const lit = rtt(vec4(composite,1), null, null, {resolutionScale:.6});   // brume, AO, gouttes
const up = taau(lit, sp.getTextureNode('depth'), sp.getTextureNode('velocity'), camera);
```

- **Piège majeur [C][T].** `taau()` appelle `convertToTexture()`. Une expression passée directement est rendue en pleine résolution, donc l'upscale disparaît sans avertissement. L'option `resolutionScale:.6` de `rtt` corrige : cible mesurée à 120×72 pour 200×120.
- **Ordre.** Scène, AO/contact, brume, `rtt` à 0,6, TAAU, puis DoF, flou, bloom, tonemapping, grain.
- **Unités.** `velocity` est en NDC, Y vers le haut [C]. `motionBlur()` attend des UV : passer `vel.xy.mul(vec2(.5,-.5)).mul(shutter)`, avec shutter = 0,5 (180°).
- **Poids courant.** Défaut 0,025, soit ~40 images. Essayer 0,05-0,08 sous vent et pluie. Mettre un `uniform()` dans `node.currentFrameWeight` avant le premier rendu, puis monter vers 1 pendant un éclair, sinon le flash traîne.
- **Verrou « thin feature » [C].** Il contourne le variance clipping à profondeur constante. Eau, ombres mobiles et caustiques peuvent donc laisser des traînées.
- **Seuil de désocclusion.** 0,0005 en profondeur non linéaire, soit Δz ≈ 0,0005·z²/near. Avec near = 0,1 : 5 cm à 3 m, 50 cm à 10 m, 8 m à 40 m. Ne pas descendre near sous 0,1.
- **Mip bias.** log2(0,6) ≈ -0,74 sur l'albédo et les normales, -0,5 sur l'alpha.

### 3. Ombres : bruit temporel et cache
**Bruit figé [C].** `PCFShadowFilter` prend 5 taps de Vogel, tournés par un IGN **sans terme d'image**. Le motif reste fixe à l'écran, TAAU ne peut pas le moyenner. Le remplacer (non testé) :
```js
light.shadow.filterNode = Fn(({depthTexture,shadowCoord,shadow,depthLayer})=>{
  const phi=interleavedGradientNoise(screenCoordinate.xy.add(frameU.mod(64).mul(5.588238))).mul(6.2831853);
  const px=reference('radius','float',shadow).div(reference('mapSize','vec2',shadow));
  let s=float(0);
  for(let i=0;i<5;i++) s=s.add(texture(depthTexture,shadowCoord.xy.add(vogelDiskSample(i,5,phi).mul(px))).compare(shadowCoord.z));
  return s.mul(.2); });
```

**Cascades conseillées**
- 0-12 m : à chaque image, avec vent.
- 12-45 m : une image sur deux.
- Au-delà : carte statique, `shadow.autoUpdate=false`, puis `needsUpdate=true` quand le soleil bouge ou que la caméra a parcouru ~8 m. Ou la transmittance cuite.
- Utiliser des `ShadowNode` séparés, assemblés dans un `ShadowBaseNode` maison.

**Limites des nœuds fournis [C]**

| Nœud | Limite |
|---|---|
| `CSMShadowNode` | déplace ses lumières à chaque image et rend toutes les cascades ; mettre `fade=true` et `maxFar`≈60 (défaut 100000) |
| `SunLight` | 2 cascades fixes, atlas, `registerNode(SunLightNode)` requis, VSM exclu |
| `TileShadowNode` | grille uniforme : inadapté à la première personne |

**Proxys d'ombre par layer [C].** `light.shadow.camera.layers.set(2)`, puis un second `Mesh` en layer 2 avec LOD plus grossier et **sa propre géométrie indirecte**. La liste visible caméra supprimerait les ombres d'objets hors champ.

**Attachement couleur.** Ne pas activer `shadowMap.transmitted` : cela ajoute une cible couleur. Teinter via la transmission des feuilles.

### 4. Ordre de dessin pour le HSR Apple (gratuit)
Apple [W3] demande : opaque, puis « feedback » (discard ou frag_depth, donc le feuillage), puis translucide.

[C] three trie seulement par `renderOrder`, puis z. Opaque et alpha-test s'entrelacent donc. À imposer :
- `renderOrder` 0 : troncs, sol, pierres.
- 10 : feuillage proche. 20 : feuillage lointain. 100 : eau et gouttes.

Règles associées :
- Écrire **toutes** les cibles MRT, sinon il y a masquage d'écriture et perte de HSR [W3]. `MRTNode` remplit les sorties absentes par `vec4(0)` [C]. C'est bon pour le HSR, mais la vélocité y devient fausse.
- Pas de prépasse de profondeur pour la seule performance [W3].
- Pas d'écriture storage dans les fragments principaux : elle réduit l'efficacité du HSR.
- Limiter `discard` : découper les cartes au plus près de la feuille (6-8 sommets), et passer en géométrie opaque sous ~5 m pour fougères et feuilles au sol.
- `maskNode` est évalué avant `colorNode` [C] : y placer alpha et dither de LOD.

### 5. LOD sans pop
- r188 fournit `lodDither()` et `lodTransition` pour les objets `LOD` [C][W4]. En indirect, écrire le fondu dans le compute (bits hauts de l'index visible), puis `maskNode = interleavedGradientNoise(screenCoordinate.xy).lessThan(fade)`, complémentaire entre niveaux.
- Grassworks a supprimé le pop en gardant dans chaque LOD inférieur un **sous-ensemble des mêmes brins aux mêmes positions**, plus un dithering spatial [W5].
- False Earth utilise 3 anneaux (0-5, 5-20, >20 m) avec un seuil jitteré par instance [W6].

### 6. Volumes 3D cuits (très fort gain, ~0,2 ms [M])
[T] `Storage3DTexture` RGBA16F, écrite en compute puis échantillonnée en linéaire répété :
```js
const vol=new THREE.Storage3DTexture(8,8,8); vol.type=THREE.HalfFloatType;
vol.minFilter=vol.magFilter=THREE.LinearFilter; vol.wrapS=vol.wrapT=vol.wrapR=THREE.RepeatWrapping;
vol.generateMipmaps=false;
const bake=Fn(()=>{const i=instanceIndex, c=uvec3(i.mod(8),i.div(8).mod(8),i.div(64));
  textureStore(vol,c,vec4(value,1)).toWriteOnly();})().compute(512);
```
- Un volume 160×32×160 à 1 m en RGBA16F pèse 6,5 Mo.
- L'enroulement torique en XZ est gratuit. Mettre Y en `ClampToEdge`.
- Rayons de soleil : précuire la transmittance solaire pour 4-6 azimuts et interpoler. Elle sert aussi à la brume. Une tranche recalculée par image est faisable.

### 7. Brume plutôt que `GodraysNode`
`GodraysNode` [C] : 60 pas, une seule carte d'ombre, résultat = masque d'intensité, `density/100`, pas de fonction de phase. Il ne lit pas les cascades ; à ne pas utiliser.

Écrire un raymarch à 0,3 de l'écran (moitié du rendu interne) :
- 16-24 pas exponentiels, IGN temporel, Henyey-Greenstein.
- Volume cuit pour tous les pas, carte d'ombre proche sous 12 m.
- Upsample bilatéral **avant** TAAU. Estimation 1,5-2,5 ms sur M1 [M].

### 8. AO et ombres de contact
[C] `ao()` et `sss()` se dimensionnent sur le **drawing buffer**, pas sur la passe. Pour la moitié d'un rendu à 60 %, mettre `resolutionScale=.3`.

Montage officiel, testé en depth standard et inversé [T] :
```js
sp.contextNode = builtinAOContext(aoTex.sample(screenUV).r,
                 builtinShadowContext(sssTex.sample(screenUV).r, sun));
```
Il exige une prépasse normale + profondeur, donc toute la géométrie deux fois, ce qui est cher sur TBDR.

**Recommandation (non testée).** Ranger la fraction de lumière indirecte dans `output.a`, calculer GTAO et contact après la scène, puis composer `rgb*mix(1,ao,a)` dans le `rtt`. L'AO à grande échelle vient déjà du volume.

- GTAO : 8-12 samples, rayon 0,4-0,8 m, `useTemporalFiltering=true`. `distanceExponent` et `distanceFallOff` sont sans effet depuis r186.
- r188 applique un AO multi-rebond, plus faible sur surfaces claires : compenser avec `scale` [W4].
- SSS : `maxDistance` 0,15-0,3, `thickness` 0,03-0,05. Bug [C] : `_frameId` est écrasé par un nombre, donc le hash reste constant et seules 4 phases tournent.

### 9. Réflexions
- `ssr()` a changé en r188 : sortie prémultipliée pour `builtinIndirectSpecularContext()`, à alimenter par `reprojectedBeauty()` [C].
- Il ne vaut son coût que pour flaques et ruisseau : écrire un SSR de 12-16 pas dans leur seul matériau, avec repli sur sonde de ciel occultée par le volume.
- `ssgi()` : inutile ici, le ciel est cuit, coût et bruit élevés [M].

## `MeshletDrawingPipeline` (nouveau, expérimental)
Clusters de 64 triangles, LOD, frustum et occlusion Hi-Z :
`renderer.drawingPipeline = new MeshletDrawingPipeline({lodTransition:.3})`, import `three/addons/pipelines/MeshletDrawingPipeline.js`.

- **À essayer** pour troncs, rochers, souches, bois mort, dans un `BundleGroup` statique.
- **Pas pour le feuillage venté [C].** Un `positionNode` qui lit des attributs ou `vertexIndex` désactive le culling. Sont exclus : `vertexColors`, `alphaTestNode`, `castShadowNode`, `outputNode`, `transparent`, `alphaHash`.
- Nos couleurs de sommets doivent être lues par `attribute('color')`, avec `vertexColors=false`.
- Le retour terrain est identique : meshlets partout sauf herbe et feuilles [W1].
- Alternative de moindre risque : occlusion Hi-Z maison, 1 image de retard. L'effet est limité par la forêt ajourée [M].

## Indirect, limites, pipelines
- **Multi-draw [C].** `setIndirect(args,[0,20,40])` boucle sur `drawIndexedIndirect`. Un maillage peut donc couvrir plusieurs LOD ou espèces partageant un matériau. `firstInstance` ≠ 0 exige `indirect-first-instance`, activée automatiquement si disponible.
- **Bindless.** Aperçu sur Android, Linux et Windows, **pas macOS** [W7]. Utiliser des texture arrays (`DataArrayTexture` ou `CompressedArrayTexture`) par famille.
- **Limites [C].** three demande les limites **par défaut** même si le GPU offre plus. Passer `requiredLimits` copiés de l'adaptateur : `maxStorageBuffersPerShaderStage`, `maxSampledTexturesPerShaderStage`, `maxBufferSize`, `maxStorageBufferBindingSize`. Dawn a des paliers à 16 storage buffers et 48 textures [W8]. Garder un repli à 8 et 16.
- **Budget textures d'un matériau feuille.** Albédo, données, 2 cascades, volume SH (3), transmittance, ciel, bruit : ~10.
- **Compilation [C].** `await sp.compileAsync(renderer)` règle cible et MRT, mais **les ombres ne sont pas compilées**. Faire en plus 3-5 images réelles derrière un fondu noir, pour chaque état météo. Piloter la météo par uniforms, jamais par `needsUpdate`. Viser moins de ~25 matériaux.
- **Reversed depth.** `new WebGPURenderer({reversedDepthBuffer:true})` passe les profondeurs de passe en 32F. TAAU, GTAO et SSS le gèrent [T]. Gain faible à 160 m : l'activer d'emblée ou jamais.
- **LightingModel.** Dériver `PhysicalLightingModel`, surcharger `direct({lightDirection,lightColor,reflectedLight},builder)`, puis `setupLightingModel()` du matériau. `MeshSSSNodeMaterial` est un exemple. Il ajoute un lobe arrière que `lightColor` multiplie déjà par l'ombre : ajuster le biais des feuilles.
- **Mesure.** `trackTimestamp` est supprimé [C]. Utiliser `const g=new GPUTimer(renderer); g.begin(); …; const r=await g.end();`, lire `r?.delta`. Il inclut les temps morts [W4], et Chrome quantifie à 100 µs [W9]. Mesurer par suppression de passes, puis avec Xcode.

## Bonnes pratiques Apple
- Un seul render pass principal : chaque load/store consomme de la bande passante [W3]. RGBA16F + RG16F + depth32F = 16 o/px, soit ~15 Mo par image à 0,95 Mpx.
- Éviter vertex dépendant du fragment de la même image : cela casse le recouvrement vertex/fragment [W3]. Les effets écran nourrissant les sommets doivent utiliser l'image précédente.
- Tous les sommets d'une passe sont traités avant les fragments. Si le tiled vertex buffer déborde, le GPU fait un rendu partiel coûteux [W10]. Viser ≤ 3-4 M triangles caméra et ≤ 2 M ombres, peu de varyings, triangles ≥ ~4 px internes [M].
- MSAA : inutile avec TAAU.

## Budget cible M1, ~0,95 Mpx internes, 33 ms [M, à mesurer]

| Poste | ms |
|---|---|
| Culling | 0,5 |
| Ombres | 4 |
| Scène | 13 |
| AO + contact | 1,5 |
| Brume | 2 |
| Pluie, eau | 1,5 |
| TAAU | 1,5 |
| Post | 3 |
| **Total** | **27** |

Prévoir une résolution dynamique 0,5-0,67 par paliers rares : chaque changement réinitialise l'historique TAAU [C].

## Tests sans GPU
[T] En headless SwiftShader, présenter sur le canvas fait tomber le processus GPU. Avec `renderer.setRenderTarget(rt)` avant `pipeline.render()`, tout passe. Arguments : `--enable-unsafe-webgpu --use-webgpu-adapter=swiftshader`.

## Sources consultées
- W1 https://discourse.threejs.org/t/96126 (démo : https://grassworks.techredux.co/forest-demo, non ouverte)
- W2 https://app.cinevva.com/blog/2026-05-06-open-world-browser-part-21-visibility-buffer (un seul auteur)
- W3 https://developer.apple.com/videos/play/wwdc2020/10632/ (transcription)
- W4 https://github.com/mrdoob/three.js/wiki/Migration-Guide et https://app.cinevva.com/news/2026-12-23-threejs-r188-lod-transitions
- W5 https://discourse.threejs.org/t/94175
- W6 https://tympanus.net/codrops/?p=109307 (résumé automatique de la page)
- W7 https://developer.chrome.com/blog/new-in-webgpu-155-156
- W8 https://developer.chrome.com/blog/new-in-webgpu-146
- W9 https://developer.chrome.com/docs/web-platform/webgpu/developer-features (extrait de recherche)
- W10 https://rosenzweig.io/blog/asahi-gpu-part-5.html (extrait de recherche)

Non vérifié : comportement sous Safari, temps réels sur Apple Silicon.