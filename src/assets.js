// Chargement des assets publiés et définition des espèces (LOD, densités, matières).
import * as THREE from 'three/webgpu';
import { texture, float, smoothstep, saturate, vec2, uniformTexture } from 'three/tsl';
import { get, T, World, tex2D, texArray, U, L } from './core.js';
import { loadMeshes } from './meshload.js';
import { LAYERS, setLayerInfo } from './terrain.js';
import { barkMaterial, foliageMaterial, solidMaterial, depthMaterial, reflMaterial } from './materials.js';

const J = async u => { return get(u, 'json'); };
// harmoniques sphériques (radiance) d'un équirectangulaire
const shOf = (f, W, H) => { const c = Array.from({ length: 9 }, () => [0, 0, 0]); for (let y = 0; y < H; y += 2) { const t = (y + .5) / H * Math.PI, st = Math.sin(t), Y = Math.cos(t), w = 2 * Math.PI / W * Math.PI / H * st * 4; for (let x = 0; x < W; x += 2) { const p = ((x + .5) / W - .5) * 2 * Math.PI, X = Math.cos(p) * st, Z = Math.sin(p) * st, b = [.282095, .488603 * Y, .488603 * Z, .488603 * X, 1.092548 * X * Y, 1.092548 * Y * Z, .315392 * (3 * Z * Z - 1), 1.092548 * X * Z, .546274 * (X * X - Y * Y)], o = (y * W + x) * 3; for (let i = 0; i < 9; i++) for (let k = 0; k < 3; k++) c[i][k] += f[o + k] * b[i] * w; } } return c; };
export async function loadSkies(base) {
  const info = await J(base + 'sky/sky.json'), out = {};
  await Promise.all(['overcast', 'mist', 'storm', 'sunny'].map(async n => {
    const b = await createImageBitmap(await get(base + `sky/${n}_512.png`), { colorSpaceConversion: 'none' }), { readPixels } = await import('./core.js'), px = await readPixels(b), W = 512, H = 256, a = new Uint16Array(W * H * 4), th = THREE.DataUtils.toHalfFloat, f = new Float32Array(W * H * 3), sd = info[n].sunDir, rot = sd ? Math.round((Math.atan2(sd[2], sd[0]) - Math.atan2(U.sunDir.value.z, U.sunDir.value.x)) / (2 * Math.PI) * W + W) % W : 0;   // aligne le halo du ciel sur le soleil du jeu
    for (let i = 0; i < W * H; i++) { const x = i % W, j = i - x + (x + rot) % W, e = 2 ** (px[(j + W * H) * 4] - 128) / 255; for (let k = 0; k < 3; k++) a[i * 4 + k] = th(f[i * 3 + k] = Math.min(900, px[j * 4 + k] * e)); a[i * 4 + 3] = th(1); }
    const t = new THREE.DataTexture(a, W, H, THREE.RGBAFormat, THREE.HalfFloatType); t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.needsUpdate = true;
    out[n] = { tex: t, sh: rot ? shOf(f, W, H) : info[n].shRadiance };
  }));
  T.skyA = uniformTexture(out.mist.tex); T.skyB = uniformTexture(out.mist.tex); return out;
}
export async function loadTextures(base, q, tick) {
  const S = q.texHi, S2 = q.texLo, t = n => base + 'tex/' + n;
  setLayerInfo(await J(t('ground.json')));
  T.noise = await tex2D(t('noise2d.webp'), { aniso: 1 }); try { T.blue = await tex2D(t('bluenoise_128.png'), { mips: false, aniso: 1 }); T.blue.magFilter = T.blue.minFilter = THREE.NearestFilter; } catch (_) { T.blue = null; }
  T.fog3 = World.fogTex; try { T.dirt = await tex2D(t('lens_dirt.webp'), { mips: false }); } catch (_) { }
  const A = (names, suf, size, o) => texArray(names.map(n => t(`${n}_${suf}.webp`)), size, { srgb: suf === 'c', onFile: tick, ...o });
  T.lists = { bark: ['bark_hetre', 'bark_chene', 'bark_sapin', 'bark_chandelle'], leaf: ['leaf_hetre', 'leaf_chene', 'leaf_sapin'], ground: LAYERS.map(l => 'ground_' + l), plantHi: ['prop_litiere', 'prop_fougere', 'prop_herbe', 'prop_plantes'], small: ['prop_debris', 'prop_mousse', 'prop_champi', 'prop_tronc_couche_a', 'prop_tronc_couche_b', 'prop_souche_a', 'prop_souche_b', 'prop_branche_a', 'prop_branche_b', 'prop_branche_c', 'prop_rocher_a', 'prop_rocher_b', 'prop_rocher_c', 'prop_rocher_d'] };
  const clamp = { wrap: THREE.ClampToEdgeWrapping };
  // séquentiel : limite le pic mémoire
  [T.groundC, T.groundN] = [await A(T.lists.ground, 'c', S), await A(T.lists.ground, 'n', S)];
  [T.barkC, T.barkN] = [await A(T.lists.bark, 'c', S), await A(T.lists.bark, 'n', S)];
  [T.leafC, T.leafN] = [await A(T.lists.leaf, 'c', S, clamp), await A(T.lists.leaf, 'n', S / 2, clamp)];
  [T.plantC, T.plantN] = [await A(T.lists.plantHi, 'c', S, clamp), await A(T.lists.plantHi, 'n', S / 2, clamp)];
  [T.smallC, T.smallN] = [await A(T.lists.small, 'c', S2, clamp), await A(T.lists.small, 'n', S2, clamp)];
}
export async function buildKinds(base, inst, q) {
  const TR = { ...await J(base + 'trees/trees.json'), ...await J(base + 'trees/trees_conif.json') }, PR = { ...await J(base + 'props/props_bois.json'), ...await J(base + 'props/props_sousbois.json') };
  delete TR._doc; delete PR._doc;
  const file = f => f.startsWith('assets/') ? base + f.slice(7) : base + (f.includes('/') ? f : 'props/' + f), M = {};
  await Promise.all([...Object.values(TR), ...Object.values(PR)].filter(o => o && o.file).map(async o => { Object.assign(M, await loadMeshes(file(o.file))); }));
  const idx = (l, n) => Math.max(0, T.lists[l].indexOf(n));
  const mats = {
    bark: barkMaterial(inst), barkT: barkMaterial(inst, true), solidT: solidMaterial(inst, { c: T.smallC, n: T.smallN, tram: true }), leaf: foliageMaterial(inst, { c: T.leafC, n: T.leafN, trans: .95, up: 1 }), depth: depthMaterial(inst),
    leafD: foliageMaterial(inst, { c: T.leafC, n: T.leafN, depthOnly: true, wind: 1, cut: .4 }), plantD: foliageMaterial(inst, { c: T.plantC, n: T.plantN, depthOnly: true, wind: 1 }),
    plant: foliageMaterial(inst, { c: T.plantC, n: T.plantN, push: 1, trans: .7, cov: 1.35, tk: 1.2 }), litter: foliageMaterial(inst, { c: T.plantC, n: T.plantN, wind: 0, trans: .22, dead: 1, rough: .6 }),
    solid: solidMaterial(inst, { c: T.smallC, n: T.smallN }), small: solidMaterial(inst, { c: T.smallC, n: T.smallN, moss: 0, alpha: true, poro: .5 }), moss: solidMaterial(inst, { c: T.smallC, n: T.smallN, moss: 0, alpha: true, fuzz: 1.3, poro: .4 }),
    barkR: reflMaterial(inst, { c: T.barkC }), leafR: reflMaterial(inst, { c: T.leafC, leaf: true }),
  };
  const K = {}, D = q.lod;
  const set3 = (n) => [M[n + '_L0'], M[n + '_L1'], M[n + '_L2']];
  for (const [n, o] of Object.entries(TR)) {
    const big = o.height > 10, shrub = o.height < 2.4, sp = o.species || (n.startsWith('hetre') ? 'hetre' : n.startsWith('chene') ? 'chene' : 'sapin'), tn = s => (s || '').replace(/_(c|n)(\.webp)?$/, '').split('/').pop();
    const parts = [{ meshes: set3(n + '_bark'), mat: mats.bark, matT: mats.barkT, depthMat: mats.depth, reflMat: mats.barkR, layer: idx('bark', tn(o.barkTex) || 'bark_' + sp), order: 1 }];
    if (M[n + '_leaf_L0']) parts.push({ meshes: set3(n + '_leaf'), mat: mats.leaf, depthMat: big ? null : mats.leafD, reflMat: mats.leafR, layer: idx('leaf', tn(o.leafTex) || 'leaf_' + sp), order: 20 });
    K[n] = inst.addKind({ name: n, tree: true, r: o.crownRadius || 1, h: o.height, d: big ? [15 * D, 42 * D, 150] : shrub ? [7 * D, 20 * D, 60 * D] : [11 * D, 30 * D, 95], caps: shrub ? [260, 900, 2200, 300, 0, 0] : big ? [60, 160, 900, 90, 0, 420] : [60, 220, 900, 90, 0, 260], parts, snLod: 1 });
  }
  const prop = (n, { mat, depth, list, d, caps, tint, r, flex, order = 2, shrink }) => { const o = PR[n]; if (!o || !M[n + '_L0']) return null; const key = (o.tex || 'prop_' + n).replace(/^.*\//, '').replace(/_(c|n)\.webp$/, ''); return K[n] = inst.addKind({ name: n, r: r ?? o.radius ?? .3, h: o.height || .1, d, caps, flex, shrink, parts: [{ meshes: set3(n), mat, matT: mat === mats.solid ? mats.solidT : mat, depthMat: depth, layer: idx(list, key), vari: o.uvOffset && new THREE.Vector4(o.variantes || 1, ...o.uvOffset, 0), tint: tint && new THREE.Vector4(...tint, 1), order }] }); };
  for (const n of Object.keys(PR)) {
    if (/^(tronc|souche|rocher)/.test(n)) prop(n, { mat: mats.solid, depth: mats.depth, list: 'small', d: [6 * D, 18 * D, 78], caps: [40, 80, 180, 60, 0, 0] });
    else if (/^branche/.test(n)) prop(n, { mat: mats.solid, depth: mats.depth, list: 'small', d: [6 * D, 16 * D, 48], caps: [40, 100, 260, 40, 0, 0] });
    else if (/^feuille/.test(n)) prop(n, { mat: mats.litter, list: 'plantHi', d: [2.6 * D, 6 * D, 15 * D], caps: [2200, 7000, 16000, 0, 0, 0], shrink: true });
    else if (/^fougere/.test(n)) prop(n, { mat: mats.plant, depth: mats.plantD, list: 'plantHi', d: [5.5 * D, 16 * D, 58 * D], caps: [90, 420, 2600, 220, 0, 0], order: 20, flex: .8, shrink: true });
    else if (/^herbe/.test(n)) prop(n, { mat: mats.plant, list: 'plantHi', d: [3.5 * D, 10 * D, 26 * D], caps: [700, 2600, 9000, 0, 0, 0], order: 20, flex: 1.2, shrink: true });
    else if (/^(lierre|ronce|ortie)/.test(n)) prop(n, { mat: mats.plant, list: 'plantHi', d: [4 * D, 12 * D, 34 * D], caps: [160, 700, 2600, 0, 0, 0], order: 20, flex: .7, shrink: true });
    else if (/^mousse/.test(n)) prop(n, { mat: mats.moss, list: 'small', tint: [1.0, 1.25, .85], d: [2.6 * D, 7 * D, 18 * D], caps: [300, 1100, 3500, 0, 0, 0], shrink: true });
    else if (/^champi/.test(n)) prop(n, { mat: mats.small, list: 'small', d: [3 * D, 8 * D, 16 * D], caps: [60, 120, 200, 0, 0, 0], shrink: true });
    else prop(n, { mat: mats.small, list: 'small', d: [2.2 * D, 5 * D, 11 * D], caps: [500, 1500, 3500, 0, 0, 0], shrink: true });
  }
  // --- semis
  const ids = re => Object.keys(K).filter(n => re.test(n)).map(n => K[n]);
  const S = (re, w, o) => { const k = ids(re); if (k.length) inst.addScatter({ kinds: k, weights: w || k.map(() => 1), ...o }); };
  const off = m => smoothstep(.55, .12, m.r), dry = h => smoothstep(.02, .10, h);
  const d = q.density;
  S(/^feuille/, [3, 3, 3, 1.6, 1.6, .15], { cell: .1, radius: 6.2 * D, salt: 1, scale: [.75, 1.25], align: .9, tilt: .75, lift: .012, density: c => c.m.r.mul(-.45).add(.95).mul(smoothstep(.95, .45, c.m.g.mul(.7))).mul(smoothstep(.36, .62, c.noise2.r.mul(.6).add(c.noise.g.mul(.4))).mul(1.15).add(.10)).mul(dry(c.h)).mul(.93 * d) });
  S(/^feuille/, [3, 3, 3, 1.6, 1.6, .15], { cell: .16, radius: 15 * D, salt: 2, scale: [.8, 1.2], align: .9, tilt: .6, lift: .01, keepBehind: 1, density: c => c.m.r.mul(-.45).add(1).mul(smoothstep(.36, .62, c.noise2.r.mul(.6).add(c.noise.g.mul(.4))).mul(1.15).add(.10)).mul(dry(c.h)).mul(.85 * d) });
  S(/^(brindille|faine|gland)/, null, { cell: .32, radius: 11 * D, salt: 3, scale: [.7, 1.3], align: .9, tilt: .35, density: c => c.m.r.mul(-.5).add(.9).mul(dry(c.h)).mul(.5 * d) });
  S(/^branche_[bc]/, null, { cell: 1.6, radius: 30 * D, salt: 12, scale: [.55, 1.3], align: .9, tilt: .12, sink: .015, density: c => off(c.m).mul(smoothstep(.40, .62, c.noise2.b)).mul(.6 * d).mul(dry(c.h)) });
  const fz = c => smoothstep(.50, .66, c.noise.r.mul(.7).add(c.noise.b.mul(.3)));
  S(/^fougere_[ab]/, null, { cell: 1.25, radius: 58 * D, salt: 4, scale: [.6, 1.25], align: .35, tilt: .16, sink: .03, density: c => off(c.m).mul(fz(c).mul(.75).add(c.m.b.mul(.35)).add(.05)).mul(dry(c.h)).mul(d) });
  S(/^fougere_c/, null, { cell: 1, radius: 58 * D, salt: 5, scale: [.65, 1.2], align: .3, tilt: .14, sink: .03, density: c => off(c.m).mul(smoothstep(.60, .74, c.noise.g.mul(.6).add(c.noise2.r.mul(.4)))).mul(.6 * d).mul(dry(c.h)) });
  S(/^herbe/, null, { cell: .25, radius: 26 * D, salt: 6, scale: [.28, 1.05], scalePow: 1.7, align: .15, tilt: .25, sink: .015, density: c => smoothstep(.75, .2, c.m.r).mul(smoothstep(.56, .68, c.noise2.g.mul(.55).add(c.noise.b.mul(.45))).mul(.85).add(smoothstep(.05, .35, c.m.r).mul(smoothstep(.75, .4, c.m.r)).mul(smoothstep(.45, .62, c.noise2.r)).mul(.6)).add(c.m.b.mul(.3)).add(.004)).mul(dry(c.h)).mul(smoothstep(.62, .85, c.n.y)).mul(d) });
  S(/^lierre/, null, { cell: .5, radius: 34 * D, salt: 7, scale: [.6, 1.3], align: .95, tilt: .1, density: c => off(c.m).mul(smoothstep(.62, .74, c.noise.g.mul(.5).add(c.noise2.b.mul(.5)))).mul(.8 * d).mul(dry(c.h)) });
  S(/^(ronce|ortie)/, null, { cell: 1.6, radius: 34 * D, salt: 8, scale: [.7, 1.3], align: .3, tilt: .1, density: c => off(c.m).mul(smoothstep(.60, .74, c.noise.b)).mul(.55 * d).mul(dry(c.h)) });
  S(/^mousse/, null, { cell: .25, radius: 18 * D, salt: 9, scale: [.6, 1.5], align: 1, tilt: .1, sink: .032, density: c => smoothstep(.48, .80, c.m.g.add(c.noise2.r.sub(.5).mul(.6))).mul(off(c.m)).mul(.75 * d).mul(dry(c.h)) });
  S(/^champi/, null, { cell: 1, radius: 16 * D, salt: 10, scale: [.7, 1.2], align: .5, tilt: .12, density: c => off(c.m).mul(smoothstep(.55, .75, c.noise2.g)).mul(.10 * d).mul(dry(c.h)) });
  S(/^hetre_d/, null, { cell: 2, radius: 60 * D, salt: 11, scale: [.55, 1.25], align: .2, tilt: .15, sink: .03, density: c => off(c.m).mul(smoothstep(.42, .66, c.noise.b.mul(.5).add(c.noise.r.mul(.5)))).mul(.35 * d).mul(dry(c.h)) });
  // --- instances fixes
  const Y = World.layout, fixed = []; const cols = [];
  for (const t of Y.inst) {
    const n = Y.types[t[0]].replace('souche_b', 'souche_a'), k = K[n]; const o = TR[n] || PR[n]; if (o) { const r = TR[n] ? (o.trunkRadius || .1) : (o.colliderRadius || 0) * (/^branche/.test(n) ? 0 : .8); if (r * t[5] > .05) { if (/^tronc_couche/.test(n)) { const hl = (o.radius || 2.5) * t[5] * .85; for (let i = -3; i <= 3; i++) cols.push({ x: t[1] + Math.cos(t[4]) * hl * i / 3, z: t[3] - Math.sin(t[4]) * hl * i / 3, r: .24 * t[5] }); } else cols.push({ x: t[1], z: t[3], r: r * t[5] }); } }
    if (k === undefined) continue; fixed.push({ k, x: t[1], y: t[2], z: t[3], yaw: t[4], s: t[5], nx: Math.cos(t[7]) * t[6], nz: Math.sin(t[7]) * t[6], seed: (Math.sin(t[1] * 12.9898 + t[3] * 78.233) * 43758.5453 % 1 + 1) % 1 });
  }
  for (const c of cols) { const R = c.r * 2 + .5, n = World.N, k = n / L, q = Math.ceil((R + c.r) * k), X0 = Math.floor(c.x * k), Z0 = Math.floor(c.z * k); for (let j = -q; j <= q; j++) for (let i = -q; i <= q; i++) { const d = Math.max(0, Math.hypot((X0 + i + .5) / k - c.x, (Z0 + j + .5) / k - c.z) - c.r); if (d >= R) continue; const o = ((Z0 + j) % n + n) % n * n + ((X0 + i) % n + n) % n; World.foot[o] = Math.min(World.foot[o], 255 * (1 - .5 * (1 - d / R) ** 2)); } } World.footTex.needsUpdate = true;
  fixed.sort((a, b) => (inst.kinds[b.k].tree ? 1 : 0) - (inst.kinds[a.k].tree ? 1 : 0));
  if (window.App) App.canopy = (await import('./canopy.js')).buildCanopy(App.renderer, inst, fixed, { size: q.canopy || 2048, lod: q.canLod ?? 1 });
  inst.build(fixed); return { K, M, TR, PR, colliders: cols, mats };
}
