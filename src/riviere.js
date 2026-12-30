// Ruisseau vivant : équations de Saint-Venant 2D résolues sur GPU (grille décalée, 5,2 cm, bords mouillé/sec), autour du promeneur.
// Largeur, profondeur et rochers dictent la vitesse ; turbulence et écume naissent des ressauts, voyagent avec le courant et s'éteignent.
import * as THREE from 'three/webgpu';
import { Fn, If, storage, instanceIndex, uniform, attribute, texture, textureLoad, textureStore, varyingProperty, vec2, vec3, vec4, float, int, uint, ivec2, uvec2, floor, fract, mix, max, min, abs, saturate, smoothstep, step, pow, dot, length, normalize, sin, cos, exp, sqrt, mrt, select, reflect, refract, round, mod, Discard, fwidth, renderGroup, cameraProjectionMatrix, cameraViewMatrix } from 'three/tsl';
import { U, T, L, World, hash42, terrainH, tableau } from './core.js';
import { lit, volB, skyRadiance, shIrr, cloudAt, wetten } from './shade.js';
import { canopy } from './canopy.js';
import { rainRipple, sampleRefl, SIZE } from './terrain.js';

const G = 9.81, PENTE = .012, MAN = .032, EPS = .001;
const u_ = (v, t) => uniform(v, t).setGroup(renderGroup);
let B = null;                                   // données de la bande
export const FENETRE = 1024;                    // rangées simulées (53 m)
export const Riv = { r0: u_(0, 'int'), dt: u_(.0083), pas: u_(new THREE.Vector4(0, 0, 0, 0)), pasOn: u_(0), crue: u_(0), ox: u_(0), rc: u_(0, 'int'), T1: null, T2: null, fond: null, off: null };

export async function loadRiviere(base) {
  const { n: N, c: C, off } = World.layout.bande, [F, E, V] = await Promise.all(['fond', 'etat', 'flux'].map(k => tableau(base + `world/riviere_${k}.png`)));
  const m = N * C, b = new Float32Array(m), sd = new Float32Array(m), S = new Float32Array(m * 4), K = new Float32Array(m * 2), bruit = new Float32Array(N), eta = new Float32Array(N).fill(0);
  for (let i = 0; i < m; i++) { b[i] = (F.d[i * 4] * 256 + F.d[i * 4 + 1]) / 65535 * 12 - 2; sd[i] = F.d[i * 4 + 2] / 255 * 1.02; S[i * 4] = (E.d[i * 4] * 256 + E.d[i * 4 + 1]) / 65535 * 1.5; K[i * 2 + 1] = E.d[i * 4 + 2] / 255; S[i * 4 + 1] = (V.d[i * 4] - 128) / 127 * 2.54; S[i * 4 + 2] = (V.d[i * 4 + 1] - 128) / 127 * 2.54; K[i * 2] = V.d[i * 4 + 2] / 255 * .4; }
  for (let r = 0; r < N; r++) { let s = 0, w = 0, e = 0; for (let c = 0; c < C; c++) { const o = r * C + c; if (S[o * 4] > .02) { w++; e += b[o] + S[o * 4]; s += K[o * 2 + 1] + Math.hypot(S[o * 4 + 1], S[o * 4 + 2]) ** 2 * .5; } } eta[r] = w ? e / w : 0; bruit[r] = s; }
  B = Riv.B = { N, C, off, b, sd, S, K, bruit, eta, dx: L / N };
  // niveau et tumulte lissés, pour le reflet et le son
  const lisse = (a, k) => { const o = new Float32Array(N); let s = 0; for (let i = -k; i <= k; i++) s += a[(i + N) % N]; for (let i = 0; i < N; i++) { o[i] = s / (2 * k + 1); s += a[(i + k + 1) % N] - a[(i - k + N) % N]; } return o; };
  B.bruit = lisse(bruit, 40); B.eta = lisse(eta, 20); const mx = B.bruit.reduce((x, y) => Math.max(x, y), 0); B.bruit = B.bruit.map(v => v / mx);
  const ft = new Float32Array(m * 4); for (let i = 0; i < m; i++) { ft[i * 4] = b[i]; ft[i * 4 + 1] = sd[i]; }
  const half = new Uint16Array(m * 4); for (let i = 0; i < m * 4; i++) half[i] = THREE.DataUtils.toHalfFloat(ft[i]);
  const f = Riv.fond = new THREE.DataTexture(half, C, N, THREE.RGBAFormat, THREE.HalfFloatType); f.magFilter = f.minFilter = THREE.LinearFilter; f.generateMipmaps = false; f.needsUpdate = true;
  const o = Riv.off = new THREE.DataTexture(new Float32Array(off), N, 1, THREE.RedFormat, THREE.FloatType); o.magFilter = o.minFilter = THREE.NearestFilter; o.needsUpdate = true;
  for (const k of ['T1', 'T2']) { const t = Riv[k] = new THREE.StorageTexture(C, N); t.type = THREE.HalfFloatType; t.format = THREE.RGBAFormat; t.magFilter = t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; t.name = 'riv' + k; }
}
export const niveauEau = z => { const N = B.N; return B.eta[((Math.floor(z / B.dx) % N) + N) % N]; };
export const tumulte = z => { const N = B.N; return B.bruit[((Math.floor(z / B.dx) % N) + N) % N]; };

// lecture continue de la bande : deux rangées décalées, interpolées à la main
const rangee = (tex, x, r) => { const o = textureLoad(Riv.off, ivec2(int(r), 0), int(0)).x; return tex.map(t => texture(t, vec2(x.div(B.dx).sub(o).div(B.C), r.add(.5).div(B.N))).level(0)); };
export const riv = (xz, tex = [Riv.T1, Riv.T2]) => { const x = xz.x.sub(floor(xz.x.div(L)).mul(L)).toVar(), z = xz.y.div(B.dx).sub(.5).toVar(), r = floor(z).toVar(), f = z.sub(r).toVar(), a = rangee(tex, x, r.mod(B.N)), b = rangee(tex, x, r.add(1).mod(B.N)); return a.map((v, i) => mix(v, b[i], f)); };
// hauteur de la surface libre (ou du sol au sec), pour les éclaboussures et les gouttes
export const surfaceH = xz => { const t = riv(xz, [Riv.T1])[0].x; return max(terrainH(xz), t); };

// dérivée amont limitée (Lax-Wendroff + limiteur de van Leer) : garde les tourbillons sans osciller
const van = Fn(([a, b]) => { const p = a.mul(b); return select(p.greaterThan(0), p.mul(2).div(select(p.greaterThan(0), a.add(b), float(1))), float(0)); });
const tvd = Fn(([m2, m1, a, p1, p2, w, cr]) => { const q = abs(cr).oneMinus().mul(.5).toVar(), d = van(a.sub(m1), p1.sub(a)).mul(q).toVar(); return select(w.greaterThan(0), a.add(d).sub(m1).sub(van(m1.sub(m2), a.sub(m1)).mul(q)), p1.sub(van(p1.sub(a), p2.sub(p1)).mul(q)).sub(a).add(d)); });

export class Riviere {
  constructor(renderer, scene) {
    this.r = renderer; const { N, C, b, S, K, off } = B, m = N * C, st = (a, n, t) => storage(new THREE.StorageBufferAttribute(a, n), t, a.length / n);
    const fond = st(new Float32Array(b), 1, 'float').toReadOnly(), dec = st(new Int32Array(off), 1, 'int').toReadOnly(), C0 = st(new Float32Array(S), 4, 'vec4').toReadOnly();
    const A = [st(new Float32Array(S), 4, 'vec4'), st(new Float32Array(S), 4, 'vec4')], M0 = new Float32Array(m * 2); for (let i = 0; i < m; i++) { M0[i * 2] = S[i * 4 + 1]; M0[i * 2 + 1] = S[i * 4 + 2]; }
    this.B = B; this.etat = A[0].value; const M = st(M0, 2, 'vec2'), Q = [st(new Float32Array(K), 2, 'vec2'), st(new Float32Array(K), 2, 'vec2')], dx = B.dx, dt = Riv.dt, ix = (r, c) => uint(r.mul(C).add(c));
    // cellule courante de la fenêtre et décalages de colonnes des rangées voisines
    const ici = (tout) => { const i = int(instanceIndex).toVar(), r = (tout ? i.div(C) : Riv.r0.add(i.div(C))).mod(N).toVar(), c = i.mod(C).toVar(), rn = r.add(1).mod(N).toVar(), rp = r.add(N - 1).mod(N).toVar(), o = dec.element(uint(r)).toVar(), cn = c.add(o).sub(dec.element(uint(rn))).clamp(0, C - 1).toVar(), cp = c.add(o).sub(dec.element(uint(rp))).clamp(0, C - 1).toVar(); return { i, r, c, rn, rp, cn, cp, o, k: ix(r, c).toVar(), ke: ix(r, c.add(1).min(C - 1)).toVar(), kw: ix(r, c.sub(1).max(0)).toVar(), kn: ix(rn, cn).toVar(), kp: ix(rp, cp).toVar() }; };
    // aux deux bouts de la fenêtre, retour doux vers l'écoulement établi : ni dérive de volume, ni écho
    const eponge = q => { const d = q.i.div(C), e = float(min(d, int(FENETRE - 1).sub(d))); return smoothstep(56, 0, e).mul(dt.mul(3)).min(1); };
    const vise = k => { const z = C0.element(k).toVar(); return vec4(z.x.add(select(z.x.greaterThan(.02), Riv.crue.mul(.05), float(0))), z.yz, 0); };
    const elan = (s) => Fn(() => {                // quantité de mouvement -> M
      const q = ici(), out = vec2(0).toVar();
      If(q.c.greaterThan(3).and(q.c.lessThan(C - 4)), () => {
        const s0 = s.element(q.k).toVar(), se = s.element(q.ke).toVar(), sw = s.element(q.kw).toVar(), sn = s.element(q.kn).toVar(), sp = s.element(q.kp).toVar(), b0 = fond.element(q.k).toVar(), be = fond.element(q.ke), bn = fond.element(q.kn), e0 = b0.add(s0.x).toVar();
        const see = s.element(q.ke.add(1)), sww = s.element(q.kw.sub(1)), spe = s.element(q.kp.add(1)), snw = s.element(q.kn.sub(1)), o2 = r => q.c.add(q.o).sub(dec.element(uint(r))).clamp(0, C - 1), r2 = q.r.add(2).mod(N).toVar(), rm = q.r.add(N - 2).mod(N).toVar(), snn = s.element(ix(r2, o2(r2))).toVar(), spp = s.element(ix(rm, o2(rm))).toVar();
        const u0 = s0.y.toVar(), v0 = s0.z.toVar(), vv = v0.add(se.z).add(sp.z).add(spe.z).mul(.25).toVar(), uu = u0.add(sw.y).add(sn.y).add(snw.y).mul(.25).toVar(), rt = dt.div(dx).toVar();
        // turbulence synthétique : modes de Fourier à divergence nulle, proportionnels à l'énergie turbulente locale
        const kt = Q[0].element(q.k).x.toVar(), hx = s0.x.toVar(), fo = vec2(0).toVar(), px = float(q.c.add(q.o)).mul(dx), pz = float(q.r).mul(dx);
        for (const [a, b, p] of [[5, 4, .9], [-7, 11, 2.1], [16, 9, 3.7], [-13, 21, 5.2]]) { const t = 2 * Math.PI / 5, l = Math.hypot(a, b); fo.addAssign(vec2(-b / l, a / l).mul(cos(px.mul(a * t).add(pz.mul(b * t)).sub(U.time.mul(.45 * b * t + 1.3)).add(p)))); }
        fo.mulAssign(min(kt, .1).mul(1.6).mul(step(.03, hx))); const nu = max(hx, .02).mul(sqrt(kt)).mul(.035).add(.0003).toVar();
        const face = (bf, e1, a, trans, adv, grav, f, lap) => { const hf = max(b0, bf).toVar(), d = max(e0, e1).sub(hf).toVar(), mv = length(vec2(a, trans)), x = a.sub(rt.mul(adv)).add(dt.mul(f)).add(dt.mul(G).mul(max(e0, hf).sub(max(e1, hf)).div(dx).add(grav))).add(dt.mul(nu).mul(lap).div(dx * dx)); return select(d.greaterThan(EPS), x.div(dt.mul(G * MAN * MAN).mul(mv).div(pow(max(d, .012), 4 / 3)).add(1)).clamp(-3, 3), float(0)); };
        out.x.assign(face(be, be.add(se.x), u0, vv, u0.mul(tvd(sww.y, sw.y, u0, se.y, see.y, u0, u0.mul(rt))).add(vv.mul(tvd(spp.y, sp.y, u0, sn.y, snn.y, vv, vv.mul(rt)))), float(0), fo.x, sw.y.add(se.y).add(sp.y).add(sn.y).sub(u0.mul(4))));
        out.y.assign(face(bn, bn.add(sn.x), v0, uu, uu.mul(tvd(sww.z, sw.z, v0, se.z, see.z, uu, uu.mul(rt))).add(v0.mul(tvd(spp.z, sp.z, v0, sn.z, snn.z, v0, v0.mul(rt)))), Riv.crue.mul(.4).add(1).mul(PENTE), fo.y, sw.z.add(se.z).add(sp.z).add(sn.z).sub(v0.mul(4))));
        // les bottes du promeneur
        If(Riv.pasOn.greaterThan(.5), () => { const p = vec2(float(q.c.add(q.o)).add(.5).mul(dx), float(q.r).add(.5).mul(dx)).toVar(), d = p.sub(Riv.pas.xy).toVar(); d.subAssign(round(d.div(L)).mul(L)); const w = smoothstep(.24, .10, length(d)); out.assign(mix(out, Riv.pas.zw, w.mul(.35))); });
        out.assign(mix(out, vise(q.k).yz, eponge(q)));
      });
      M.element(q.k).assign(out);
    })().compute(FENETRE * C);
    const volume = (s, d) => Fn(() => {           // conservation du volume -> d
      const q = ici(), s0 = s.element(q.k).toVar(), h = s0.x.toVar(), m0 = M.element(q.k).toVar();
      If(q.c.greaterThan(3).and(q.c.lessThan(C - 4)), () => {
        const b0 = fond.element(q.k).toVar(), e0 = b0.add(h).toVar(), f = float(0).toVar();
        for (const [k, w] of [[q.ke, m0.x], [q.kw, M.element(q.kw).x.negate()], [q.kn, m0.y], [q.kp, M.element(q.kp).y.negate()]]) { const b1 = fond.element(k).toVar(), h1 = s.element(k).x.toVar(), v = w.toVar(), p = v.greaterThan(0), don = select(p, h, h1).toVar(), lim = don.mul(.25); f.addAssign(v.mul(clampH(select(p, e0, b1.add(h1)).sub(max(b0, b1)), don)).mul(dt).div(dx).clamp(lim.negate(), lim)); }
        h.assign(max(h.sub(f), 0)); h.assign(mix(h, vise(q.k).x, eponge(q)));
      });
      d.element(q.k).assign(vec4(h, m0, 0));
    })().compute(FENETRE * C);
    const clampH = (a, h) => min(max(a, 0), h);
    this.sous = [elan(A[0]), volume(A[0], A[1]), elan(A[1]), volume(A[1], A[0])];
    // --- une fois par image : turbulence et écume transportées, puis cartes lues par le rendu
    const trait = (qs, qd, tout) => Fn(() => {
      const q = ici(tout), s0 = A[0].element(q.k).toVar(), h = s0.x.toVar(), sw = A[0].element(q.kw).toVar(), se = A[0].element(q.ke).toVar(), sn = A[0].element(q.kn).toVar(), sp = A[0].element(q.kp).toVar(), D = U.dt.min(.05);
      const uc = s0.y.add(sw.y).mul(.5).toVar(), vc = s0.z.add(sp.z).mul(.5).toVar(), k0 = qs.element(q.k).toVar(), x = k0.toVar(), b0 = fond.element(q.k).toVar(), e0 = b0.add(h).toVar();
      if (!tout) {
        // semi-lagrangien bilinéaire : l'écume garde ses filaments
        const d = vec2(uc, vc).mul(D).div(dx).clamp(-2.9, 2.9).toVar(), src = vec2(float(q.c.add(q.o)), float(q.r)).sub(d).toVar(), r0 = floor(src.y).toVar(), fr = src.sub(vec2(floor(src.x), r0)).toVar();
        const li = r => { const rr = int(r).add(N).mod(N).toVar(), cc = int(floor(src.x)).sub(dec.element(uint(rr))).clamp(0, C - 2).toVar(), k = ix(rr, cc).toVar(); return mix(qs.element(k), qs.element(k.add(1)), fr.x); };
        x.assign(mix(li(r0), li(r0.add(1)), fr.y));
        const ux = s0.y.sub(sw.y).div(dx), vz = s0.z.sub(sp.z).div(dx), uz = sn.y.sub(sp.y).div(2 * dx), vx = se.z.sub(sw.z).div(2 * dx), S2 = ux.mul(ux).add(vz.mul(vz)).mul(2).add(uz.add(vx).pow(2)), v = length(vec2(uc, vc)).toVar(), hh = max(h, .02).toVar(), k1 = x.x.toVar();
        k1.addAssign(D.mul(hh.mul(.09).mul(sqrt(min(k1, .4))).mul(S2).add(v.mul(v).mul(v).mul(.018).div(hh)))); k1.divAssign(D.mul(sqrt(k1)).div(hh).add(1)); k1.assign(min(k1, .4));
        const conv = max(ux.add(vz).negate().sub(1.2), 0), fr2 = v.div(sqrt(hh.mul(G))), f = x.y.toVar();
        f.addAssign(D.mul(min(max(conv.sub(1), 0).mul(.35), 2).mul(min(v.mul(2), 1)).mul(saturate(fr2.sub(.35).mul(2.5))).add(max(k1.sub(.03), 0).mul(7))).mul(f.oneMinus()).min(.5)); f.divAssign(D.mul(.42).add(1));
        x.assign(select(h.greaterThan(.004), vec2(k1, f), vec2(0)));
        const e = eponge(q); x.assign(mix(x, k0, e.mul(.5)));
      }
      qd.element(q.k).assign(x);
      // surface prolongée de deux cellules sous les berges et les rochers : rive nette, sans dents
      const mouille = k => A[0].element(k).x.greaterThan(.006), eta = e0.toVar(), n = vec2(0).toVar();
      If(h.greaterThan(.006), () => {
        const v = k => select(mouille(k), fond.element(k).add(A[0].element(k).x), e0); n.assign(vec2(v(q.kw).sub(v(q.ke)), v(q.kp).sub(v(q.kn))).div(2 * dx));
      }).Else(() => {
        const s = float(0).toVar(), w = float(0).toVar(); for (const [k, p] of [[q.ke, 1], [q.kw, 1], [q.kn, 1], [q.kp, 1], [q.ke.add(1), .3], [q.kw.sub(1), .3], [q.kn.add(1), .5], [q.kn.sub(1), .5], [q.kp.add(1), .5], [q.kp.sub(1), .5]]) { const o = select(A[0].element(k).x.greaterThan(.006), float(p), float(0)); s.addAssign(fond.element(k).add(A[0].element(k).x).mul(o)); w.addAssign(o); }
        eta.assign(select(w.greaterThan(0), min(s.div(max(w, 1e-3)), b0.add(.002)), b0.sub(.12)));
      });
      const c = uvec2(uint(q.c), uint(q.r)); textureStore(Riv.T1, c, vec4(eta, uc, vc, x.y)).toWriteOnly(); textureStore(Riv.T2, c, vec4(n, x.x, h)).toWriteOnly();
    })().compute(tout ? m : FENETRE * C);
    this.traits = [trait(Q[0], Q[1]), trait(Q[1], Q[0])]; this.tout = trait(Q[0], Q[1], true); this.pair = 0;
    this._feuilles(scene); this._surface(scene);
  }
  init() { this.r.compute(this.tout); }
  update(cam, dt, pluie) {
    const { N, off, dx } = B, r = Math.floor(cam.position.z / dx), x = cam.position.x, o = ((r % N) + N) % N, xs = (off[o] + B.C / 2) * dx, ox = Math.round((x - xs) / L); Riv.ox.value = ox;
    Riv.rc.value = Math.round(r / 8) * 8; Riv.crue.value += (pluie - Riv.crue.value) * (1 - Math.exp(-dt / 25)); this.actif = Math.abs(x - xs - ox * L) < 48;
    const c = cam.position, a = this.av || [c.x, c.z]; let vx = c.x - a[0], vz = c.z - a[1]; vx -= Math.round(vx / L) * L; vz -= Math.round(vz / L) * L; this.av = [c.x, c.z]; const v = Math.hypot(vx, vz) / dt, s = v > 4 ? 0 : 1 / dt;
    Riv.pas.value.set(c.x, c.z, vx * s, vz * s); Riv.pasOn.value = this.dansLeau ? 1 : 0;
    if (!this.actif) return; Riv.r0.value = ((r - FENETRE / 2) % N + N) % N; const n = Math.min(3, Math.max(1, Math.round(dt / .0167))); Riv.dt.value = Math.min(dt / (2 * n), .0095);
    const l = []; for (let i = 0; i < n; i++) l.push(...this.sous); l.push(this.traits[this.pair], this.fl); this.pair ^= 1; for (const p of l) this.r.compute(p);
  }
  // feuilles tombées dans l'eau : elles suivent le courant, tournent dans les remous, s'échouent sur les galets
  _feuilles(scene) {
    const { N, C, S, b, off, dx } = B, n = this.nf = 420, a = new Float32Array(n * 4), R = 640; let g = 7; const al = () => (g = (g * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < n; i++) a.set([0, -1e4 - i, al() * 6.28, al()], i * 4);
    const P = storage(new THREE.StorageBufferAttribute(a, 4), 'vec4', n); this.pf = P;
    const lire = xz => riv(xz);
    this.fl = Fn(() => {
      const p = P.element(instanceIndex).toVar(), sd = float(instanceIndex), h = hash42(vec2(sd.mul(.371).add(fract(U.time.mul(.13)).mul(31)), sd.mul(.173).add(fract(U.time.mul(.29)).mul(17)))).toVar(), dz = p.y.sub(U.camPos.z).toVar(), D = U.dt.min(.05);
      const [t1, t2] = lire(p.xy), v = t1.yz.toVar(), eau = t2.w.toVar(), perdu = abs(dz).greaterThan(R * dx).or(p.w.lessThan(.001));
      If(perdu, () => { // renaît quelque part sur l'eau de la fenêtre
        const z = U.camPos.z.add(h.x.mul(2).sub(1).mul(R * dx * .98)), r = floor(z.div(dx)).mod(N), o = textureLoad(Riv.off, ivec2(int(r), 0), int(0)).x, x = o.add(mix(float(C * .22), float(C * .78), h.y)).mul(dx).add(Riv.ox.mul(L)); const w = riv(vec2(x, z))[1].w; p.assign(vec4(x, z, h.z.mul(6.283), select(w.greaterThan(.03), float(1), float(0)))); // sur l'eau : visible, sinon nouvel essai
      }).Else(() => {
        const e = dx * 1.5, vx = lire(p.xy.add(vec2(e, 0)))[0].z.sub(lire(p.xy.sub(vec2(e, 0)))[0].z), uz = lire(p.xy.add(vec2(0, e)))[0].y.sub(lire(p.xy.sub(vec2(0, e)))[0].y), tour = vx.sub(uz).div(2 * e).mul(.5), libre = smoothstep(.006, .03, eau).toVar();
        const q = p.xy.add(v.mul(libre).mul(D)).toVar(), we = riv(q)[1].w; p.xy.assign(select(we.greaterThan(.005), q, p.xy)); p.z.addAssign(tour.mul(libre).mul(D).clamp(-.25, .25)); p.w.subAssign(D.mul(mix(float(.03), float(.006), libre)).mul(h.w.mul(2)));
      });
      P.element(instanceIndex).assign(p);
    })().compute(n);
    this.R = R;
  }
  _dessineFeuilles(scene, rects, layer) {
    const n = this.nf, K = 4, pos = [], idx = []; for (let j = 0; j <= K; j++) for (let i = 0; i <= K; i++) pos.push(i / K * 2 - 1, 0, j / K * 2 - 1); for (let j = 0; j < K; j++) for (let i = 0; i < K; i++) { const o = j * (K + 1) + i; idx.push(o, o + K + 1, o + 1, o + 1, o + K + 1, o + K + 2); }
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); g.setIndex(idx); g.instanceCount = n; const m = new THREE.NodeMaterial(); m.name = 'feuilles_flottantes'; m.side = THREE.DoubleSide; const RO = this.pf.toReadOnly ? storage(this.pf.value, 'vec4', n).toReadOnly() : this.pf;
    const vP = varyingProperty('vec3', 'fP'), vU = varyingProperty('vec2', 'fUV'), vS = varyingProperty('vec2', 'fS'), vPrev = varyingProperty('vec3', 'fPrev'), vCur = varyingProperty('vec3', 'fCur'), R4 = rects.map(r => vec4(...r));
    m.vertexNode = Fn(() => {
      const p = RO.element(instanceIndex).toVar(), q = attribute('position', 'vec3'), sd = fract(float(instanceIndex).mul(.61803)).toVar(), s = mix(.030, .052, fract(sd.mul(7.3))).mul(smoothstep(0, .06, p.w)).mul(smoothstep(1, .985, p.w)).toVar(), c = cos(p.z), sn = sin(p.z), l = vec2(q.x.mul(c).sub(q.z.mul(sn)), q.x.mul(sn).add(q.z.mul(c))).mul(s).toVar(), xz = p.xy.add(l).toVar();
      const [t1] = riv(xz), y = max(t1.x, terrainH(xz)).add(.004).add(q.x.mul(q.x).add(q.z.mul(q.z).mul(.5)).mul(s).mul(sd.sub(.25)).mul(.45)), P = vec3(xz.x, y, xz.y).toVar(), k = int(floor(fract(sd.mul(13.7)).mul(rects.length))), r = R4[0].toVar(); for (let i = 1; i < R4.length; i++) If(k.equal(int(i)), () => { r.assign(R4[i]); });
      vU.assign(r.xy.add(q.xz.mul(.5).add(.5).mul(r.zw))); vS.assign(vec2(sd, 0)); vP.assign(P); const D = t1.yz.mul(U.dt); vCur.assign(U.viewProj.mul(vec4(P, 1)).xyw); vPrev.assign(U.prevViewProj.mul(vec4(P.sub(vec3(D.x, 0, D.y)), 1)).xyw);
      return cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(P, 1));
    })();
    const N = vec3(0, 1, 0), out = Fn(() => { const t = texture(T.plantC, vU).depth(int(layer)).toVar(); Discard(t.a.lessThan(.45)); const V = normalize(U.camPos.sub(vP)), nt = texture(T.plantN, vU).depth(int(layer)), W = wetten(t.rgb.mul(mix(vec3(.75, .62, .5), vec3(1.25, 1.05, .8), vS.x)), float(.5), float(.9), float(.35)); return lit({ alb: W.alb, N: normalize(vec3(nt.x.sub(.5).mul(.5), 1, nt.y.sub(.5).mul(.5))), Ng: N, rough: float(.28), ao: float(1), P: vP, V, up: 1, rot: float(0) }); })();
    m.fragmentNode = mrt({ color: vec4(out), aux: vec4(.5, 1, .5, .5), vel: vec4(vCur.xy.div(vCur.z).sub(vPrev.xy.div(vPrev.z)), 0, 0) }); const me = new THREE.Mesh(g, m); me.frustumCulled = false; me.matrixAutoUpdate = false; me.renderOrder = 7; me.name = 'feuilles_flottantes'; scene.add(me);
  }
  _surface(scene) {
    const { N, C, dx } = B, vP = varyingProperty('vec3', 'wP'), vPrev = varyingProperty('vec3', 'wPrev'), vCur = varyingProperty('vec3', 'wCur');
    const grille = rangs => {        // rangs : bornes et pas en rangées autour de la caméra
      const pos = [], idx = []; for (const [a, b, s, pc] of rangs) { const nl = Math.round((b - a) / s), nc = Math.floor((C - 9) / pc), o = pos.length / 3; for (let j = 0; j <= nl; j++) for (let i = 0; i <= nc; i++) pos.push(4 + i * pc, 0, a + j * s); for (let j = 0; j < nl; j++) for (let i = 0; i < nc; i++) { const k = o + j * (nc + 1) + i, l = k + nc + 1; idx.push(k, l, k + 1, k + 1, l, l + 1); } }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(idx), 1)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9); return g;
    };
    // les rides voyagent avec le courant : la reprojection temporelle les suit au lieu de les étaler
    const avant = Fn(([P]) => { const t = riv(P.xz, [Riv.T1])[0], v = t.yz.toVar(), k = smoothstep(.28, .85, length(v)).mul(U.dt).mul(.75), c = U.prevViewProj.mul(vec4(P.sub(vec3(v.x.mul(k), 0, v.y.mul(k))), 1)); return c.xy.div(c.w); });
    const m = new THREE.NodeMaterial(); m.name = 'ruisseau'; m.side = THREE.DoubleSide;
    m.vertexNode = Fn(() => {
      const a = attribute('position', 'vec3'), r = Riv.rc.add(int(a.z)).toVar(), rr = r.mod(N).add(N).mod(N).toVar(), c = int(a.x), o = textureLoad(Riv.off, ivec2(rr, 0), int(0)).x, ox = Riv.ox;
      const P = vec3(o.add(a.x).add(.5).mul(dx).add(ox.mul(L)), textureLoad(Riv.T1, ivec2(c, rr), int(0)).x, float(r).add(.5).mul(dx)).toVar(); vP.assign(P); vCur.assign(U.viewProj.mul(vec4(P, 1)).xyw); vPrev.assign(U.prevViewProj.mul(vec4(P, 1)).xyw); return cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(P, 1));
    })();
    m.fragmentNode = mrt({ color: eauFrag(vP), aux: vec4(.5, 1, .5, .1), vel: vec4(vCur.xy.div(vCur.z).sub(avant(vP)), 0, 0) });
    for (const g of [grille([[-160, 160, 1, 1], [-642, -158, 2, 2], [158, 642, 2, 2], [-1536, -636, 6, 2], [636, 1536, 6, 2], [-2736, -1530, 18, 3], [1530, 2736, 18, 3]])]) { const me = new THREE.Mesh(g, m); me.frustumCulled = false; me.matrixAutoUpdate = false; me.renderOrder = 6; me.name = 'ruisseau'; scene.add(me); }
  }
}

// --- apparence de l'eau
const eauFrag = vP => Fn(() => {
  const P = vP, xz = P.xz, V = normalize(U.camPos.sub(P)).toVar(), dist = length(U.camPos.sub(P)).toVar(), px = dist.mul(.0016).toVar();
  const [t1, t2, fd] = riv(xz, [Riv.T1, Riv.T2, Riv.fond]).map(t => t.toVar()), flot = t1.yz.toVar(), vit = length(flot).toVar(), ecume = t1.w.toVar(), turb = sqrt(max(t2.z, 0)).toVar();
  const lit0 = q => { const f = riv(q, [Riv.fond])[0].x; return max(terrainH(q), f.sub(.012)); }, prof = P.y.sub(max(terrainH(xz), fd.x.sub(.012))).max(0).toVar(), crue = Riv.crue;
  // rides fines emportées par le courant local (carte de flux à deux phases, cycles décorrélés)
  const TAU = .62, j = texture(T.noise, xz.div(20)).level(0).b.mul(1.7), ph = U.time.div(TAU).add(j).toVar(), p0 = fract(ph).toVar(), p1 = fract(ph.add(.5)).toVar(), c0 = floor(ph).mul(vec2(.37, .71)), c1 = floor(ph.add(.5)).mul(vec2(.59, .23)).add(.5), w0 = float(1).sub(abs(p0.mul(2).sub(1))).toVar(), w1 = w0.oneMinus().toVar(), nw = sqrt(w0.mul(w0).add(w1.mul(w1))).reciprocal().toVar();
  const q0 = xz.sub(flot.mul(p0.sub(.5).mul(TAU))).toVar(), q1 = xz.sub(flot.mul(p1.sub(.5).mul(TAU))).toVar(), e = 3 / 1024;
  const pente = (q, s, r) => { const v = q.mul(s).add(r), g = o => texture(T.noise, v.add(o)).g; const a = g(vec2(0)); return vec2(g(vec2(e, 0)).sub(a), g(vec2(0, e)).sub(a)); };
  const gd = vec2(0).toVar(), agite = saturate(turb.mul(2.6).add(smoothstep(.25, 1.1, vit).mul(.45))).toVar();
  for (const [s, k, lam] of [[.45, 1.0, 1], [1.35, 1.25, .3], [3.6, 1.15, .1], [8.3, .8, .045]]) { const a = smoothstep(lam * .5, lam * .08, px).mul(k); gd.addAssign(pente(q0, s, c0).mul(w0).add(pente(q1, s, c1).mul(w1)).mul(nw).mul(a)); }
  gd.mulAssign(mix(float(.18), float(3.4), agite.mul(agite).mul(.5).add(agite.mul(.5))));
  // ondes stationnaires : rides capillaires serrées en amont des rochers
  const sd = fd.y.toVar(), es = .06, gs = vec2(riv(xz.add(vec2(es, 0)), [Riv.fond])[0].y.sub(riv(xz.sub(vec2(es, 0)), [Riv.fond])[0].y), riv(xz.add(vec2(0, es)), [Riv.fond])[0].y.sub(riv(xz.sub(vec2(0, es)), [Riv.fond])[0].y)).div(2 * es).toVar();
  const face = saturate(dot(flot, gs).negate().div(max(vit, .05))), lam = clampN(vit.mul(vit).reciprocal().mul(.0022), .018, .045); gd.addAssign(gs.mul(cos(sd.div(lam).mul(6.283))).mul(exp(sd.mul(-13))).mul(face).mul(smoothstep(.16, .35, vit)).mul(smoothstep(.02, .006, px)).mul(.28));
  gd.addAssign(rainRipple(xz, dist).mul(U.rain.add(U.drip.mul(.5)).min(1)).mul(.8));
  const pen = t2.xy.negate(), N = normalize(vec3(pen.x.negate().sub(gd.x), 1, pen.y.negate().sub(gd.y))).toVar(), nv = max(dot(N, V), .02).toVar();
  // réfraction : marche vers le vrai fond, rochers compris
  const Rd = refract(V.negate(), N, 1 / 1.33).toVar(), ry = Rd.y.negate().max(.2), t = prof.max(.006).toVar(); for (let i = 0; i < 3; i++) t.assign(P.y.sub(lit0(xz.add(Rd.xz.mul(t.div(ry))))).max(.004));
  const path = t.div(ry), bxz = xz.add(Rd.xz.mul(path)).toVar(), roche = smoothstep(.015, .06, riv(bxz, [Riv.fond])[0].x.sub(terrainH(bxz))).toVar();
  const bc = texture(T.groundC, bxz.div(SIZE[4])).depth(int(4)).rgb.mul(1.15).toVar(), bl = texture(T.groundC, bxz.div(SIZE[0])).depth(int(0)).rgb, lm = texture(T.noise, bxz.div(3.2)).b;
  bc.assign(mix(bc, bl.mul(.6), smoothstep(.52, .66, lm).mul(.8).mul(smoothstep(.7, .25, vit)))); bc.assign(mix(bc, bc.mul(vec3(.62, .66, .5)), roche));   // feuilles noyées là où l'eau ralentit, pierre verdie
  const vb = volB(P), vis = vb.r.mul(vb.r), sky = shIrr(vec3(0, 1, 0)).add(U.flash.mul(.5)), so = canopy(P).mul(cloudAt(xz)).mul(U.shadowOn).toVar();
  // caustiques : la même surface concentre le soleil sur le fond
  const ride = (q, s, r) => { const n = texture(T.noise, q.mul(s).add(r)).g; return abs(n.mul(2).sub(1)).oneMinus(); }, ca = min(ride(bxz.sub(flot.mul(p0.sub(.5).mul(TAU * .7))), 1.1, c0).mul(w0).add(ride(bxz.sub(flot.mul(p1.sub(.5).mul(TAU * .7))), 1.1, c1).mul(w1)), ride(bxz.add(vec2(U.time.mul(.05), 0)), .83, vec2(.3, .6))).toVar(), foy = mix(float(1), pow(ca, 7).mul(5.5).add(.45), smoothstep(.02, .16, t).mul(smoothstep(.9, .3, t)).mul(smoothstep(.03, .008, px)));
  const E = sky.mul(vis.add(.10)).add(U.sunColor.mul(vb.g.mul(vb.g)).mul(.05)).toVar(), Es = U.sunColor.mul(so).mul(.23).mul(foy);
  const ab = exp(vec3(-.75, -1.25, -2.6).mul(mix(float(1), float(3.2), crue)).mul(path.add(t))).toVar();
  const under = vec3(0).toVar(); under.assign(bc.mul(.46).mul(E.add(Es)).mul(ab).add(vec3(.013, .011, .006).mul(mix(float(1), float(3.5), crue)).mul(E.add(Es.mul(.5))).mul(ab.g.oneMinus())));
  under.assign(mix(under, vec3(.20, .24, .21).mul(E.add(Es.mul(.6))), smoothstep(.25, .9, ecume).mul(.16)));
  const F = float(.02).add(pow(nv.oneMinus(), 5).mul(.98)), rs = sampleRefl(P, N).toVar(), rf = mix(skyRadiance(reflect(V.negate(), N), float(1)).mul(vis), rs.rgb, rs.a).toVar();
  // éclat du soleil : lobe élargi par les rides plus petites que le pixel
  const Hh = normalize(U.sunDir.add(V)), al2 = agite.mul(.03).add(.0025).add(smoothstep(.002, .03, px).mul(.02)).toVar(), nh = saturate(dot(N, Hh)), dg = al2.div(nh.mul(nh).mul(al2.sub(1)).add(1).pow(2).mul(Math.PI)), sp = dg.mul(.25).mul(float(.02).add(pow(saturate(dot(V, Hh)).oneMinus(), 5).mul(.98))).mul(U.sunDir.y).div(max(nv, .15));
  const col = mix(under, rf, F).add(U.sunColor.mul(so).mul(sp).min(60)).toVar();
  // écume : bulles déchirées par le courant, seulement là où la simulation en produit
  const Tb = .34, pb = U.time.div(Tb).add(j.mul(1.3)).toVar(), b0 = fract(pb).toVar(), b1 = fract(pb.add(.5)).toVar(), wb = float(1).sub(abs(b0.mul(2).sub(1))).toVar(), rb = i => floor(pb.add(i)).mul(vec2(.137, .291)).add(i), bulle = (q, r) => { const n = texture(T.noise, q.mul(.8).add(r.mul(.02))); return texture(T.noise, q.mul(5.2).add(r)).g.mul(.55).add(texture(T.noise, q.mul(1.9).add(r)).b.mul(.25)).add(n.g.mul(.20)); };
  const mo = bulle(xz.sub(flot.mul(b0.sub(.5).mul(Tb))), rb(0)).mul(wb).add(bulle(xz.sub(flot.mul(b1.sub(.5).mul(Tb))), rb(.5)).mul(wb.oneMinus())).toVar(), ek = smoothstep(.10, .75, ecume).toVar(), seuil = mix(float(.64), float(.42), ek).toVar();
  const fo = smoothstep(seuil, seuil.add(.13), mo).mul(ek.sqrt()).mul(smoothstep(.004, .02, prof)).mul(.9).toVar();
  col.assign(mix(col, sky.mul(vis.add(.08)).mul(.50).add(U.sunColor.mul(so).mul(.115)), fo.min(.86)));
  return vec4(col, .5);
})();
const clampN = (x, a, b) => x.clamp(a, b);
