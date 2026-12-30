// Sol : clipmap géométrique géomorphé + mélange par hauteur de 5 matières + flaques ; rides de pluie, reflet plan.
import * as THREE from 'three/webgpu';
import { Fn, If, Loop, Discard, dFdx, dFdy, attribute, varyingProperty, uniformArray, vec2, vec3, vec4, float, int, mat2, floor, fract, mix, max, min, abs, saturate, smoothstep, step, pow, dot, length, normalize, sin, cos, exp, exp2, texture, mrt, select, reflect, cameraProjectionMatrix, cameraViewMatrix, clamp, refract } from 'three/tsl';
import { U, T, L, World, blue, hash42, hash12, terrainH, terrainN, maskTex, heightRaw, DRIP, dripEvent } from './core.js';
import { lit, bump, wetten, volB, skyRadiance, shIrr } from './shade.js';

export const LAYERS = ['litiere', 'humus', 'mousse', 'boue', 'gravier'];
const F0 = [.03, .02, .012, .04, .04];
const TINT = [[1, 1, 1], [1, 1, 1], [1.0, 1.12, .78], [.75, .60, .44], [.8, .78, .74]];
export const SIZE = [2.0, 2.0, 1.6, 2.2, 1.8]; const AMP = [0.045, 0.03, 0.045, 0.05, 0.07];
export const setLayerInfo = j => LAYERS.forEach((l, i) => { if (j[l]) { SIZE[i] = L / (6 * Math.round(L / (j[l].sizeM || SIZE[i]) / 6)); AMP[i] = Math.min(0.08, j[l].heightM || AMP[i]); F0[i] = .04 * (j[l].specular ?? 1) * (i === 3 ? .5 : .8); } });

// poids des matières à partir des masques (avant mélange par hauteur)
const weights = (m, nz, h) => {
  const path = smoothstep(.18, .62, m.r.add(nz.g.sub(.5).mul(.55)));
  const bed = smoothstep(.10, -.03, h);
  const moss = saturate(smoothstep(.46, .74, m.g.add(nz.r.sub(.5).mul(.7)))).mul(path.oneMinus()).mul(bed.oneMinus());
  const hum = saturate(smoothstep(.62, .84, nz.b.mul(.5).add(nz.g.mul(.6))).mul(.8).add(m.b.mul(.35))).mul(path.oneMinus()).mul(bed.oneMinus());
  const lit = saturate(float(1).sub(moss.mul(.85)).sub(hum.mul(.7))).mul(path.mul(.55).oneMinus()).mul(bed.oneMinus());
  return [lit, hum, moss, path.mul(bed.oneMinus()), bed];
};
const uvOf = (xz, i) => xz.div(SIZE[i]);
const rotUV = q => vec2(q.x.mul(2 / 3).sub(q.y.mul(.5)), q.x.mul(.5).add(q.y.mul(2 / 3))).add(vec2(.37, .71));   // rotation qui garde la période de 160 m

const RELIEF = [.034, .022, .030, .016, .040];   // mètres : litière, humus, mousse, chemin, lit de galets
export function buildTerrain(scene) {
  const M = 112, LV = 9, C0 = 0.045, pos = [], idx = [];
  const org = uniformArray(Array.from({ length: LV }, () => new THREE.Vector4()), 'vec4');
  for (let l = 0; l < LV; l++) {
    const b = pos.length / 3, h0 = l ? M / 4 + 2 : 1e9, h1 = l ? M * 3 / 4 - 2 : -1e9;
    for (let j = 0; j <= M; j++) for (let i = 0; i <= M; i++) pos.push(i - M / 2, l, j - M / 2);
    for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) { if (i >= h0 && i < h1 && j >= h0 && j < h1) continue; const a = b + j * (M + 1) + i, c = a + M + 1; idx.push(a, c, a + 1, a + 1, c, c + 1); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(idx), 1)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
  const m = new THREE.NodeMaterial(); m.name = 'sol';
  const vP = varyingProperty('vec3', 'tP'), vPrev = varyingProperty('vec3', 'tPrev'), vCur = varyingProperty('vec3', 'tCur');
  m.vertexNode = Fn(() => {
    const p = attribute('position', 'vec3'), o = org.element(int(p.y)).toVar(), cell = o.z;
    const g0 = p.xz.toVar(), w0 = o.xy.add(g0.mul(cell)).toVar();
    const e = max(abs(w0.x.sub(U.camPos.x)), abs(w0.y.sub(U.camPos.z))).div(cell.mul(M / 2));
    const k = smoothstep(.72, .92, e); g0.subAssign(fract(g0.mul(.5)).mul(2).mul(k));
    const xz = o.xy.add(g0.mul(cell)).toVar(); const h = terrainH(xz).toVar();
    const d = length(vec3(xz.x, h, xz.y).sub(U.camPos)); const f = smoothstep(16, 5, d).toVar();
    If(f.greaterThan(.001), () => {
      const m = maskTex(xz), nz = texture(T.noise, xz.div(20)).level(0), w = weights(m, nz, h), lod = cell.mul(2048 / 2).log2().sub(.5).max(0);
      const s = float(0).toVar(), t = float(0).toVar();
      for (let i = 0; i < 5; i++) { const hh = texture(T.groundN, uvOf(xz, i)).depth(int(i)).level(lod).a; s.addAssign(w[i].mul(hh.sub(.45).mul(AMP[i]))); t.addAssign(w[i]); }
      h.addAssign(s.div(max(t, .01)).mul(f));
    });
    const P = vec3(xz.x, h, xz.y).toVar(); vP.assign(P);
    vCur.assign(U.viewProj.mul(vec4(P, 1)).xyw); vPrev.assign(U.prevViewProj.mul(vec4(P, 1)).xyw);
    return cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(P, 1));
  })();
  const vel = vCur.xy.div(vCur.z).sub(vPrev.xy.div(vPrev.z));
  const out = Fn(() => {
    const P = vP, xz = P.xz, V = normalize(U.camPos.sub(P)).toVar(), dist = length(U.camPos.sub(P)).toVar();
    const N0 = terrainN(xz).toVar(), m = maskTex(xz).toVar(), H = terrainH(xz).toVar();
    const nz = texture(T.noise, xz.div(20)).toVar(), nb = texture(T.noise, xz.div(80).add(.31)).toVar();
    const w = weights(m, texture(T.noise, xz.div(20)).level(0), H).map(x => x.toVar());
    // mélange par hauteur
    const c = vec3(0).toVar(), n = vec4(0).toVar(), tot = float(0).toVar(), sp = float(0).toVar(), sel = smoothstep(.42, .58, nb.g.mul(.6).add(nz.g.mul(.4))).toVar();
    const gx = dFdx(xz).toVar(), gy = dFdy(xz).toVar(), rot = g => vec2(g.x.mul(2 / 3).sub(g.y.mul(.5)), g.x.mul(.5).add(g.y.mul(2 / 3)));
    // talus raides : la seconde projection devient verticale, sinon la matière s'étire
    const wall = step(N0.y, .72).toVar(), wK = smoothstep(.70, .62, N0.y).toVar(), pre = smoothstep(.80, .72, N0.y).toVar(), fX = step(abs(N0.z), abs(N0.x)).toVar(), gPx = dFdx(P).toVar(), gPy = dFdy(P).toVar(), wp = v => mix(v.xy, v.zy, fX);
    for (let i = 0; i < 5; i++) If(w[i].greaterThan(.01), () => {
      // relief par occlusion de parallaxe : la maille porte les formes de plus de 5 cm, la marche ajoute ce qui est plus fin
      const xq = xz.toVar(); If(dist.lessThan(7).and(w[i].greaterThan(.22)).and(wall.lessThan(.5)), () => {
        const am = float(RELIEF[i]).mul(smoothstep(7, 3.5, dist)).mul(smoothstep(.22, .5, w[i])).toVar(), pente = V.xz.div(V.y.max(.28)).toVar(), hf = p => { const q = uvOf(p, i); return texture(T.groundN, q).depth(int(i)).grad(gx.div(SIZE[i]), gy.div(SIZE[i])).a.sub(texture(T.groundN, q).depth(int(i)).level(6).a).clamp(-.5, .5); };
        const NP = 7, y = float(.5).toVar(), pY = float(.5).toVar(), pH = float(-.5).toVar(), fini = float(0).toVar(), res = float(0).toVar(), jr = blue(6).sub(.5).div(NP);
        for (let s = 0; s < NP; s++) { const yy = float(.5).sub(float(s + .5).div(NP)).add(jr).toVar(), hh = hf(xz.add(pente.mul(yy.mul(am)))).toVar(), touche = step(yy, hh).mul(fini.oneMinus()).toVar(), t = pY.sub(pH).div(pY.sub(pH).add(hh.sub(yy)).max(1e-4)); res.assign(mix(res, mix(pY, yy, saturate(t)), touche)); fini.assign(max(fini, touche)); pY.assign(yy); pH.assign(hh); }
        xq.addAssign(pente.mul(mix(float(-.5), res, fini).mul(am))); });
      const q = uvOf(xq, i), q2 = mix(rotUV(q), wp(P).div(SIZE[i]), wall), ax = gx.div(SIZE[i]), ay = gy.div(SIZE[i]), bx = mix(rot(ax), wp(gPx).div(SIZE[i]), wall), by = mix(rot(ay), wp(gPy).div(SIZE[i]), wall);
      // anti-répétition : deux projections fondues selon un bruit et la hauteur
      const n1 = texture(T.groundN, q).depth(int(i)).grad(ax, ay).toVar(), n2 = texture(T.groundN, q2).depth(int(i)).grad(bx, by).toVar();
      const b = mix(saturate(sel.sub(.5).mul(2.2).add(n2.a.sub(n1.a)).mul(2).add(.5)).mul(pre.oneMinus()), 1, wK).toVar();
      const r2 = n2.xy.sub(.5), nr = mix(vec2(r2.x.mul(.8).add(r2.y.mul(.6)), r2.y.mul(.8).sub(r2.x.mul(.6))), mix(vec2(r2.x, 0), vec2(0, r2.x), fX).sub(N0.xz.mul(r2.y)), wall).add(.5);
      const nn = mix(n1, vec4(nr, n2.zw), b).toVar(), cc = mix(texture(T.groundC, q).depth(int(i)).grad(ax.mul(U.dscale), ay.mul(U.dscale)).rgb, texture(T.groundC, q2).depth(int(i)).grad(bx.mul(U.dscale), by.mul(U.dscale)).rgb, b).mul(vec3(...TINT[i]));
      const wi = w[i].mul(exp2(nn.a.mul(5))).mul(w[i]).toVar();
      c.addAssign(cc.mul(wi)); n.addAssign(nn.mul(wi)); tot.addAssign(wi); sp.addAssign(wi.mul(F0[i]));
    });
    c.divAssign(max(tot, 1e-4)); n.divAssign(max(tot, 1e-4));
    c.mulAssign(mix(vec3(.74, .77, .80), vec3(1.20, 1.10, 1.0), nb.r).mul(mix(.82, 1.16, nz.r)));
    // --- eau
    const wetHere = saturate(U.wet.mul(.8).add(m.b.mul(.5)).add(w[3].mul(.28)));
    const wl = m.a.mul(.12).mul(U.puddle.mul(1.25)).add(n.a.sub(.5).negate().mul(.08)).sub(.012).add(U.rain.mul(w[3]).mul(.011)).toVar();   // lame d'eau locale ; la pluie remplit les creux du chemin
    const pud = smoothstep(-.002, .026, wl).mul(max(smoothstep(.03, .16, m.a), U.rain.mul(smoothstep(.45, .85, w[3])).mul(.92))).toVar();
    const satur = saturate(max(wetHere, smoothstep(-.03, .004, wl).mul(smoothstep(.01, .06, m.a))));
    const nrm = normalize(N0.mul(1).add(vec3(n.x.sub(.5), 0, n.y.sub(.5)).mul(2).mul(mix(1.25, .7, smoothstep(3, 30, dist))))).toVar();
    const film = U.rain.mul(smoothstep(.3, .8, w[3])).mul(satur).toVar(); nrm.assign(normalize(mix(nrm, N0, film.mul(.35))));
    c.mulAssign(mix(float(1), mix(float(.60), float(.42), U.rain.min(1)), satur.mul(satur).mul(saturate(w[3].mul(1.2))))); // boue gorgée d'eau
    const W = wetten(c, n.b, satur, mix(float(.85), float(.45), saturate(w[2].mul(1.2))));
    const alb = W.alb.toVar(), rough = W.rough.toVar(), f0 = vec3(sp.div(max(tot, 1e-4)).mul(mix(1, 1.2, satur))).toVar(); rough.mulAssign(film.mul(-.28).add(1));
    // fond vu à travers l'eau, eau brune
    alb.assign(mix(alb, alb.mul(exp(vec3(-14, -20, -34).mul(wl.max(0)))), pud));
    const refl = vec4(0).toVar();
    If(pud.greaterThan(.01), () => {
      const rp = rainRipple(xz, dist).mul(U.rain.mul(1.2).add(smoothstep(.02, .3, U.drip)).min(1));
      const wv = texture(T.noise, xz.mul(.55).add(U.windDir.mul(U.time.mul(.05)))).xy.sub(.5).mul(.02).mul(U.wind);
      const nw = normalize(vec3(rp.x.add(wv.x), 1, rp.y.add(wv.y)));
      nrm.assign(normalize(mix(nrm, nw, pud.mul(pud)))); rough.assign(mix(rough, float(.05), pud)); f0.assign(mix(f0, vec3(.022), pud));
    });
    // la boue détrempée reflète les troncs, pas le ciel nu
    const mir = max(pud, smoothstep(.3, .8, w[3]).mul(satur.mul(satur)).mul(smoothstep(2.5, 1, abs(P.y.sub(U.reflY)))).mul(.85)).toVar();
    If(mir.greaterThan(.01), () => { refl.assign(sampleRefl(P, nrm, rough.mul(5.5).min(4)).mul(vec4(1, 1, 1, mir))); });
    const ao = saturate(smoothstep(0, .55, n.a)).mul(.55).add(.45).toVar(); ao.assign(mix(ao, 1, pud));
    const col = lit({ alb, N: nrm, Ng: N0, rough, ao, P, V, f0, refl, sk: mix(ao.mul(ao).mul(mix(float(.08), float(.30), saturate(w[3]))), float(.5), pud), fuzz: w[2].mul(.9), rot: blue(5).mul(6.283) });
    return col;
  })();
  m.fragmentNode = mrt({ color: out, aux: vec4(terrainN(vP.xz).mul(.5).add(.5), .8), vel: vec4(vel, 0, 0) });
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.matrixAutoUpdate = false; mesh.renderOrder = 5; mesh.name = 'sol'; scene.add(mesh);
  return { mesh, tris: idx.length / 3, update(cam) { for (let l = 0; l < LV; l++) { const c = C0 * 2 ** l, s = c * 2; org.array[l].set(Math.floor(cam.x / s + .5) * s, Math.floor(cam.z / s + .5) * s, c, 0); } } };
}

// ---- ronds de pluie analytiques ----
export const rainRipple = Fn(([xz, dist]) => {
  const o = vec2(0).toVar(); const fade = smoothstep(26, 8, dist);
  for (let k = 0; k < 3; k++) {
    const sc = [7.5, 5.2, 9.1][k], q = xz.mul(sc).add(k * 13.7).toVar(), id = floor(q).mod(L * sc), f = fract(q).sub(.5);
    const t0 = U.time.mul([1.15, .95, 1.35][k]).add(hash12(id.add(k * 5.3)).mul(7)).toVar(), cyc = floor(t0), t = fract(t0).toVar();
    const h = hash42(id.add(cyc.mul(17.13)).add(k * 3.1)).toVar();
    If(h.z.lessThan(U.rain.mul(.95)), () => {
      const d = f.sub(h.xy.sub(.5).mul(.45)), r = length(d).max(1e-3), R = t.mul(.42);
      const x = r.sub(R).mul(46); const wv = sin(x).mul(exp(x.mul(x).mul(-.10))).mul(t.oneMinus().pow(1.6)).mul(smoothstep(.5, .3, r));
      o.addAssign(d.div(r).mul(wv).mul(.55));
    });
  }
  // grosses gouttes de canopée
  If(U.drip.greaterThan(.02).and(dist.lessThan(22)), () => {
    const e = dripEvent(floor(xz.div(DRIP)), 1), age = e.age.toVar();
    If(e.on.and(age.lessThan(2.2)), () => { const d = xz.sub(e.xz).toVar(), r = length(d).max(1e-3).toVar(), R = age.mul(.23), x = r.sub(R).mul(62).toVar(); o.addAssign(d.div(r).mul(sin(x).mul(exp(x.mul(x).mul(-.035))).mul(exp(age.mul(-1.7))).mul(smoothstep(.5, .36, r))).mul(1.1).div(fade.max(.2))); });
  });
  return o.mul(fade);
});
// reflet plan : texture de la caméra miroir
export const sampleRefl = (P, N, flou = 0) => {
  const q = U.reflVP.mul(vec4(P.x, U.reflY, P.z, 1)).toVar(), uvw = q.xy.div(q.w).mul(vec2(.5, -.5)).add(.5);
  const o = N.xz.mul(vec2(.55, .55));
  // projette la perturbation dans l'écran
  const r = vec2(dot(o, vec2(U.view.element(0).x, U.view.element(2).x)), dot(o, vec2(U.camFwd.x, U.camFwd.z)).negate());
  return vec4(texture(T.refl, clamp(uvw.add(r.mul(vec2(.35, .9))), .003, .997)).level(float(flou)).rgb, U.reflOn);
};
