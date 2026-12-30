import * as THREE from 'three/webgpu';
import { Fn, If, Discard, vec2, vec3, vec4, float, int, mix, max, min, abs, saturate, smoothstep, step, pow, dot, normalize, fwidth, dFdx, dFdy, texture, mrt, frontFacing, select, screenCoordinate, fract, floor, round, sin, cos, exp, length, sign, sqrt, clamp, exp2 } from 'three/tsl';
import { U, T, L, blue, hash12, hash42, World } from './core.js';
import { lit, bump, wetten, volB, shIrr } from './shade.js';
import { makeVertex } from './instances.js';

const setOut = (m, c, N, rough, vel) => { m.fragmentNode = mrt({ color: c, aux: vec4(N.mul(.5).add(.5), rough), vel: vec4(vel, 0, 0) }); return m; };
const arr = (t, q, l) => texture(t, q).depth(l);
const dither = (v, k) => { const f = v.vS.y, n = blue(k); Discard(select(f.greaterThanEqual(0), n.greaterThan(f), n.lessThan(f.add(1)))); };
const variation = v => { const s = v.vS.x; return mix(float(.80), float(1.16), fract(s.mul(7.7))).mul(mix(vec3(.96, 1.01, 1.0), vec3(1.05, 1.0, .92), fract(s.mul(4.3)))); };
// perles et ruissellement de pluie sur les surfaces verticales
const runoff = (P, N, u) => { const n = texture(T.noise, vec2(u.mul(2), P.y.mul(.099).add(U.time.mul(.0352)))).r; return smoothstep(.55, .72, n).mul(saturate(N.y.abs().oneMinus())); };

export function barkMaterial(inst, tram = false) {
  const m = new THREE.NodeMaterial(); m.name = 'ecorce'; const v = makeVertex(inst, { wind: 1 }); m.vertexNode = v.clip;
  const out = Fn(() => {
    if (tram) dither(v, 1);
    const V = normalize(U.camPos.sub(v.vP)).toVar(), N0 = normalize(v.vN).toVar(), l = v.O.layer;
    const c = arr(T.barkC, v.vUV, l).bias(-.7).toVar(), n = arr(T.barkN, v.vUV, l).toVar();
    // variation large échelle le long du tronc
    const mac = texture(T.noise, vec2(v.vUV.x.mul(.35), v.vP.y.mul(.045)).add(v.vS.x.mul(9))).toVar();
    const alb = c.rgb.mul(variation(v)).mul(mix(.72, 1.22, mac.r)).toVar();
    // mousse : masque sculpté par la hauteur d'écorce, texture propre
    const muv = v.vUV.mul(vec2(1.7)).add(v.vS.x.mul(3)); const mc = arr(T.groundC, muv, int(2)).rgb.toVar(), mn = arr(T.groundN, muv, int(2)).toVar();
    const mk = saturate(v.vC.a.mul(1.25).add(mac.g.sub(.5).mul(.75)).add(N0.y.mul(.3)).add(mn.a.sub(n.a).mul(.35)).sub(.36).mul(3.2)).mul(smoothstep(.05, .3, v.vC.a)).toVar();
    // film d'algues verdâtres
    const alg = saturate(v.vC.a.mul(1.4).add(mac.b.sub(.35))).mul(.5); alb.assign(mix(alb, alb.mul(vec3(.78, .92, .52)), alg));
    alb.assign(mix(alb, mc.mul(vec3(1.0, 1.12, .78)), mk));
    const nx = mix(n.xy.mul(2).sub(1).mul(1.35), mn.xy.mul(2).sub(1).mul(1.2), mk);
    const N = bump(N0, v.vP, v.vUV, nx).toVar();
    const run = runoff(v.vP, N0, v.vUV.x).mul(U.rain.mul(.8).add(U.drip.mul(.3)));
    const w = saturate(U.wet.mul(.75).add(run).mul(mix(1, .8, mk))).toVar();
    const W = wetten(alb, mix(n.b, float(.92), mk), w, mix(float(.75), float(.45), mk));
    const ao = v.vC.r.mul(mix(.45, 1, smoothstep(0, .5, n.a))).mul(smoothstep(-.12, .55, v.vS.z).mul(.45).add(.55));
    const col = lit({ alb: W.alb, N, Ng: N0, rough: W.rough, ao, P: v.vP, V, fuzz: mk.mul(1.6), up: 1, rot: blue(5).mul(6.283) });
    return vec4(col);
  })();
  return setOut(m, out, normalize(v.vN), float(.8), v.vel);
}

// feuillage : cartes de rameaux ou limbes ; atlas en tableau ; coverage préservé par la distance
export function foliageMaterial(inst, { c, n, wind = 2, push = 0, rough = .55, trans = 1, wetK = .8, cut = .45, cov = 1.4, tk = 1.55, aoFromN = false, dead = 0, depthOnly = false, up = 0 }) {
  const m = new THREE.NodeMaterial(); m.name = 'feuillage'; const TS = c.image?.width || 2048; m.side = THREE.DoubleSide; const v = makeVertex(inst, { wind, push, prev: !depthOnly }); m.vertexNode = v.clip;
  const out = Fn(() => {
    if (!depthOnly) dither(v, 2);
    const l = v.O.layer, loin = smoothstep(12, 40, length(v.vP.sub(U.camPos)).mul(U.pxK)).toVar(), t = (up ? arr(c, v.vUV, l).bias(mix(float(-.7), float(.15), loin)) : arr(c, v.vUV, l)).toVar();
    const dx = dFdx(v.vUV).mul(TS), dy = dFdy(v.vUV).mul(TS), mip = max(dot(dx, dx), dot(dy, dy)).log2().mul(.5).max(0);
    const a = t.a.mul(mip.mul(.22).add(1)).toVar();
    if (depthOnly) { Discard(a.lessThan(cut)); return vec4(1); }
    const fw = max(fwidth(t.a), .02); // de près : bord net ; au loin : couverture stochastique exacte (les fougères restent ajourées), lissée par le TAA
    // seuil haché ancré au feuillage (Wyman & McGuire 2017) : le grain suit la feuille au lieu de changer à chaque image ; un reste de bruit temporel affine la couverture
    const niv = floor(mip.add(.5)), ancre = hash12(floor(v.vUV.mul(TS).div(exp2(niv))).add(vec2(niv.mul(17.3), round(v.vC.b.mul(255)).add(round(v.vS.x.mul(255)).mul(3.1))))), grain = mix(blue(3), fract(ancre.add(blue(3).sub(.5).mul(.22))), smoothstep(.6, 1.6, mip)).toVar();
    const cutL = up ? mix(float(cut), float(.36), smoothstep(2, 5, mip)) : float(cut);
    Discard(mix(saturate(t.a.sub(cutL).div(fw).add(.5)), saturate(t.a.mul(cov).sub(.02)), smoothstep(1.0, 2.8, mip).mul(up ? .4 : .9)).lessThan(grain.mul(.98).add(.01)));
    const nt = arr(n, v.vUV, l).toVar();
    const V = normalize(U.camPos.sub(v.vP)).toVar(), N0 = normalize(v.vN).toVar();
    // au loin, chaque limbe garde sa teinte et son inclinaison : pas d'aplat par branche
    const kl = up ? smoothstep(3.2, 4.4, mip).mul(smoothstep(6.3, 5, mip)).mul(select(l.lessThan(int(2)), float(1), float(0))).toVar() : float(0);
    const hl = up ? hash42(floor(v.vUV.mul(22)).add(vec2(round(v.vC.b.mul(255)).mul(3.7), round(v.vS.x.mul(255)).mul(1.9)))).toVar() : vec4(.5);
    if (up) N0.assign(normalize(N0.add(hl.xyz.sub(.5).mul(kl).mul(.9))));
    const Nb = bump(N0, v.vP, v.vUV, nt.xy.mul(2).sub(1)).toVar();
    // le dos : normale retournée vers l'observateur (en gardant l'éclairage volumique du houppier)
    const N = normalize(select(dot(Nb, V).lessThan(0), Nb.sub(V.mul(dot(Nb, V).mul(1.6))), Nb)).toVar();
    const s = v.vS.x, ph = v.vC.b;
    const hue = saturate(fract(s.mul(5.7).add(ph.mul(3.1))).add(hl.w.sub(.5).mul(kl).mul(.8)));
    const alb = t.rgb.mul(v.O.tint.rgb).mul(mix(vec3(.80, .86, .82), vec3(1.18, 1.06, .92), hue)).mul(mix(.8, 1.2, fract(ph.mul(11.3).add(s)))).toVar();
    if (up) alb.mulAssign(select(l.lessThan(int(2)), mix(vec3(.72, 1.02, .80), vec3(1.18, .88, .75), smoothstep(.15, .85, fract(s.mul(9.1)))), vec3(1))); // chaque houppier a son avance ou son retard sur l'automne
    const w = U.wet.mul(wetK).toVar(), W = wetten(alb, mix(nt.b, float(rough), .4), w, float(dead ? .8 : .25));
    const ao = v.vC.r.mul(aoFromN ? nt.a.mul(.6).add(.4) : 1);
    const tr = aoFromN ? float(trans) : nt.a.mul(trans);
    const col = lit({ alb: W.alb, tcol: alb.mul(pow(alb.div(max(alb.r, max(alb.g, alb.b)).max(.01)), vec3(.7))).mul(tk), trans: tr, N, Ng: select(dot(N0, U.sunDir).lessThan(0), N0.negate(), N0), rough: up ? mix(W.rough, float(.92), smoothstep(2, 4.5, mip)) : W.rough, ao, P: v.vP, V, up, rot: blue(5).mul(6.283) });
    return vec4(col);
  })();
  if (depthOnly) { m.fragmentNode = out; m.colorWrite = false; return m; }
  return setOut(m, out, normalize(v.vN), float(.5), v.vel);
}

// objets pleins : souches, troncs, rochers, champignons, mousse
export function solidMaterial(inst, { c, n, moss = 1, alpha = false, wind = 0, push = 0, fuzz = 0, poro = .7, tram = false }) {
  const m = new THREE.NodeMaterial(); m.name = 'solide'; if (alpha) m.side = THREE.DoubleSide; const v = makeVertex(inst, { wind, push }); m.vertexNode = v.clip;
  const out = Fn(() => {
    if (tram) dither(v, 4);
    const l = v.O.layer, t = arr(c, v.vUV, l).bias(alpha ? 0 : -.7).toVar(), nt = arr(n, v.vUV, l).toVar();
    if (alpha) Discard(t.a.sub(.45).div(max(fwidth(t.a), .02)).add(.5).lessThan(blue(3)));
    const V = normalize(U.camPos.sub(v.vP)).toVar(), N0 = normalize(v.vN).toVar(); if (alpha) N0.assign(select(dot(N0, V).lessThan(0), N0.negate(), N0));
    const N = bump(N0, v.vP, v.vUV, nt.xy.mul(2).sub(1)).toVar();
    const alb = t.rgb.mul(v.O.tint.rgb).mul(variation(v)).toVar(), mk = float(0).toVar();
    if (moss) {
      const muv = mix(vec2(v.vP.x.add(v.vP.z), v.vP.y), v.vP.xz, step(.6, N0.y)).mul(.9), g = arr(T.groundC, muv, int(2)).rgb, nz = texture(T.noise, v.vP.xz.mul(.6).add(v.vP.y.mul(.3)));
      mk.assign(saturate(v.vC.a.mul(1.1).add(N0.y.sub(.55).mul(.9)).add(nz.r.sub(.5).mul(1.1)).sub(.25).mul(3))); alb.assign(mix(alb, g.mul(vec3(1.0, 1.12, .78)), mk.mul(moss)));
    }
    const w = saturate(U.wet.mul(.85)), W = wetten(alb, mix(nt.b, float(.93), mk), w, mix(float(poro), float(.45), mk));
    const contact = smoothstep(-.02, .16, v.vS.z).mul(.5).add(.5);
    return vec4(lit({ alb: W.alb, N, Ng: N0, rough: W.rough, ao: v.vC.r.mul(nt.a).mul(contact), P: v.vP, V, fuzz: mk.mul(1.5).add(fuzz), rot: blue(5).mul(6.283) }));
  })();
  return setOut(m, out, normalize(v.vN), float(.8), v.vel);
}
export function depthMaterial(inst, opts = {}) {
  const m = new THREE.NodeMaterial(); m.name = 'ombre'; const v = makeVertex(inst, { wind: 1, prev: false }); m.vertexNode = v.clip; m.fragmentNode = vec4(1); m.side = THREE.DoubleSide; m.colorWrite = false; return m;
}
// passe de reflet (flaques / ruisseau) : silhouettes éclairées simplement, brume analytique
export function reflMaterial(inst, { c = null, leaf = false }) {
  const m = new THREE.NodeMaterial(); m.name = 'reflet'; m.side = THREE.DoubleSide; const v = makeVertex(inst, { wind: 1, prev: false }); m.vertexNode = v.clip;
  m.fragmentNode = Fn(() => {
    const t = arr(c, v.vUV, v.O.layer).toVar(); if (leaf) Discard(t.a.lessThan(.4));
    const vb = volB(v.vP), vis = vb.r.mul(vb.r), N = normalize(v.vN);
    const tl = dot(t.rgb, vec3(.3, .6, .1)), col = mix(vec3(tl), t.rgb, .8).mul(shIrr(vec3(0, 1, 0)).mul(vis.mul(.7).add(.06)).mul(N.y.mul(.3).add(.7)).add(U.sunColor.mul(vb.g.mul(vb.g)).mul(leaf ? .16 : .08)));
    const d = length(v.vP.sub(U.camPos)); const f = exp(d.mul(U.fog).negate());
    return vec4(mix(shIrr(vec3(0, 1, 0)).mul(volB(vec3(U.camPos.x, 4, U.camPos.z)).r.pow(2).mul(.9).add(.07)).mul(.55), col, f), 1);
  })();
  return m;
}
