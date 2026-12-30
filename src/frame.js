// Graphe de rendu : G-buffer éclairé -> SSILVB (occlusion + rebond) -> volumétrique -> composition -> transparents -> TAAU -> flou optique/bougé -> bloom -> « caméra »
import * as THREE from 'three/webgpu';
import { Fn, If, Loop, property, mrt, uniform, texture, texture3D, textureLoad, vec2, vec3, vec4, float, int, ivec2, mat3, uv, screenUV, screenCoordinate, mix, max, min, abs, saturate, clamp, smoothstep, step, pow, exp, log, log2, exp2, sqrt, sin, cos, acos, atan, dot, cross, length, normalize, floor, fract, round, select, sign, luminance, uint, countOneBits } from 'three/tsl';
import { U, T, World, L, blue, ign, terrainH, hash12, hash42 } from './core.js';
import { skyRadiance, volB, shIrr, dirToEquirect, cloudAt } from './shade.js';
import { canopy } from './canopy.js';

const RT = (o = {}) => { const r = new THREE.RenderTarget(4, 4, { depthBuffer: false, type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, ...o }); r.texture.name = o.name || 'x'; return r; };
class Pass { constructor(node, name) { this.m = new THREE.NodeMaterial(); this.m.fragmentNode = node; this.m.depthTest = this.m.depthWrite = false; this.m.name = name; this.q = new THREE.QuadMesh(this.m); this.q.name = name; } render(r, rt) { r.setRenderTarget(rt); this.q.render(r); } }
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };

export class Frame {
  constructor(renderer, camera) {
    this.r = renderer; this.cam = camera; this.scale = 0.67; this.idx = 0; this.reset = 3; this.reflK = .5;
    const g = this.g = new THREE.RenderTarget(4, 4, { count: 3, type: THREE.HalfFloatType, depthBuffer: true, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    g.textures[0].name = 'color'; g.textures[1].name = 'aux'; g.textures[2].name = 'vel';
    g.textures[1].type = THREE.UnsignedByteType; g.textures[2].format = THREE.RGFormat;
    g.depthTexture = new THREE.DepthTexture(4, 4, THREE.FloatType);
    g.textures[0].magFilter = g.textures[0].minFilter = THREE.LinearFilter;
    this.ao = RT(); this.gi = [RT(), RT()]; this.vol = RT(); this.volH = [RT(), RT()]; this.lit = RT();
    this.hist = [0, 1].map(() => { const t = RT({ count: 2 }); t.textures[0].name = 'color'; t.textures[1].name = 'meta'; return t; }); this.lens = RT(); this.blo = Array.from({ length: 7 }, () => RT()); this.up = Array.from({ length: 6 }, () => RT());
    this.exp = [RT({ type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), RT({ type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter })]; this.exp.forEach(e => e.setSize(1, 1));
    this.refl = RT({ depthBuffer: true, minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true }); this.refl.depthTexture = new THREE.DepthTexture(4, 4, THREE.FloatType);
    T.refl = this.refl.texture;
    this.u = { rres: uniform(new THREE.Vector2()), ores: uniform(new THREE.Vector2()), jit: uniform(new THREE.Vector2()), reset: uniform(1), focus: uniform(6), aperture: uniform(1), shutter: uniform(0.5), keyC: uniform(1), grain: uniform(1), fade: uniform(1), lensWet: uniform(0), dist: uniform(1), warm: uniform(0), noir: uniform(0), sat: uniform(1), vig: uniform(1), expMin: uniform(.05), expMax: uniform(30), adapt: uniform(.05), volReset: uniform(1), bars: uniform(0), sharp: uniform(.35), distort: uniform(1) };
    this._passes();
  }
  setSize(w, h) {
    const meme = this.ow === w && this.oh === h; this.ow = w; this.oh = h; const rw = Math.max(8, Math.round(w * this.scale)), rh = Math.max(8, Math.round(h * this.scale)); this.rw = rw; this.rh = rh;
    this.g.setSize(rw, rh); this.lit.setSize(rw, rh); const hw = Math.ceil(rw / 2), hh = Math.ceil(rh / 2);
    this.ao.setSize(hw, hh); this.gi.forEach(t => t.setSize(hw, hh)); this.vol.setSize(hw, hh); this.volH.forEach(t => t.setSize(hw, hh)); this.hist.forEach(t => t.setSize(w, h)); this.lens.setSize(w, h);
    let a = w, b = h; this.blo.forEach((t, i) => { a = Math.max(2, a >> 1); b = Math.max(2, b >> 1); t.setSize(a, b); if (i < 6) this.up[i].setSize(a, b); });
    this.refl.setSize(Math.max(64, Math.round(rw * this.reflK)), Math.max(64, Math.round(rh * this.reflK)));
    this.u.rres.value.set(rw, rh); this.u.ores.value.set(w, h); if (!meme) this.reset = 3; this.resetVol = 3;
  }
  _passes() {
    const g = this.g, D = g.depthTexture, u = this.u, tC = texture(g.textures[0]), tA = texture(g.textures[1]), tV = texture(g.textures[2]);
    const depthAt = p => textureLoad(D, ivec2(clamp(p, vec2(0), u.rres.sub(1))), int(0)).x;
    const worldOf = (q, z) => { const p = U.invViewProjJ.mul(vec4(q.x.mul(2).sub(1), q.y.oneMinus().mul(2).sub(1), z, 1)); return p.xyz.div(p.w); };
    const linZ = z => U.near.mul(U.far).div(U.far.sub(z.mul(U.far.sub(U.near))));
    // ---------- occlusion et lumière rebondie : SSILVB, masque de visibilité à 32 secteurs (Therrien, Levesque, Gilet 2023)
    // chaque échantillon a une épaisseur : la lumière passe derrière les tiges, et une tache de soleil éclaire ce qui l'entoure
    this.pAO = new Pass(Fn(() => {
      const q = uv(), z = depthAt(q.mul(u.rres)).toVar(), out = vec4(0, 0, 0, 1).toVar();
      If(z.lessThan(1), () => {
        const P = worldOf(q, z).toVar(), V = normalize(U.camPos.sub(P)).toVar(), N = normalize(tA.sample(q).xyz.mul(2).sub(1)).toVar(), d = length(P.sub(U.camPos)).toVar();
        const dx = vec3(U.view.element(0).x, U.view.element(1).x, U.view.element(2).x), dy = vec3(U.view.element(0).y, U.view.element(1).y, U.view.element(2).y);
        const rot = blue(1).toVar(), jit = blue(2).toVar(), ep = mix(.10, .9, smoothstep(2, 40, d)).toVar(), pix = clamp(mix(1.1, 4, smoothstep(2, 30, d)).mul(u.rres.y).mul(.75).div(d), 8, u.rres.y.mul(.20)).toVar(), gi = vec3(0).toVar(), vis = float(0).toVar(), S = 2, K = 5;
        for (let s = 0; s < S; s++) {
          const a = rot.add(s).mul(Math.PI / S), dir = vec2(cos(a), sin(a)).toVar(), w = dx.mul(dir.x).sub(dy.mul(dir.y)).toVar(), o = normalize(w.sub(V.mul(dot(w, V)))).toVar(), n = atan(dot(N, o), dot(N, V)).toVar(), occ = uint(0).toVar();
          for (const sg of [1, -1]) for (let k = 0; k < K; k++) {
            const t = float(k).add(jit).div(K), q2 = q.add(dir.mul(sg).mul(t.mul(t).mul(pix).add(1.2)).div(u.rres)).toVar(), dans = step(0, q2.x).mul(step(q2.x, 1)).mul(step(0, q2.y)).mul(step(q2.y, 1));
            const z2 = depthAt(q2.mul(u.rres)).toVar(), v = worldOf(q2, z2).sub(P).toVar(), l = v.div(length(v).max(1e-4)).toVar(), b = normalize(v.sub(V.mul(ep)));
            const af = acos(clamp(dot(l, V), -1, 1)).mul(sg).sub(n).div(Math.PI).add(.5), ab = acos(clamp(dot(b, V), -1, 1)).mul(sg).sub(n).div(Math.PI).add(.5), lo = saturate(min(af, ab)).mul(32).toVar(), hi = saturate(max(af, ab)).mul(32).toVar();
            const nb = uint(hi.sub(lo).add(.5)).min(uint(32)).toVar(), masque = select(nb.greaterThan(uint(0)).and(z2.lessThan(1)).and(dans.greaterThan(.5)), uint(0xFFFFFFFF).shiftRight(uint(32).sub(nb)).shiftLeft(uint(lo).min(uint(31))), uint(0)).toVar();
            const neuf = float(countOneBits(masque.bitAnd(occ.bitNot()))).div(32).toVar();
            If(neuf.greaterThan(0), () => { const n2 = normalize(tA.sample(q2).xyz.mul(2).sub(1)), L2 = tC.sample(q2).rgb.max(0).toVar(); L2.divAssign(luminance(L2).mul(U.exposure).mul(.12).add(1)); gi.addAssign(L2.mul(neuf).mul(saturate(dot(N, l))).mul(smoothstep(-.35, .25, dot(n2, l).negate()))); });
            occ.assign(occ.bitOr(masque));
          }
          vis.addAssign(float(1).sub(float(countOneBits(occ)).div(32)));
        }
        out.assign(vec4(gi.mul(1.57 / S), pow(saturate(vis.div(S).mul(1.12)), 1.25)));
      });
      return out;
    })(), 'SSILVB');
    // accumulation temporelle du rebond : reprojection par la vélocité, boîte de voisinage
    const tGn = texture(this.ao.texture), tGp = this.tGp = texture(this.gi[0].texture);
    this.pGI = new Pass(Fn(() => {
      const q = uv(), px = vec2(1).div(vec2(tGn.size(0))), m = tGn.sample(q).toVar(), s = m.toVar(), s2 = m.mul(m).toVar(), lz = linZ(depthAt(q.mul(u.rres))).toVar(), wn = float(1).toVar();
      for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1]]) { const o = q.add(px.mul(vec2(x, y))), w = exp(abs(linZ(depthAt(o.mul(u.rres))).sub(lz)).div(lz.mul(.05).add(.03)).negate()).toVar(), t = tGn.sample(o).toVar(); s.addAssign(t.mul(w)); s2.addAssign(t.mul(t).mul(w)); wn.addAssign(w); }
      const moy = s.div(wn).toVar(), sd = sqrt(max(s2.div(wn).sub(moy.mul(moy)), 0)).mul(1.4).add(moy.mul(.05)), v = textureLoad(g.textures[2], ivec2(q.mul(u.rres)), int(0)).xy, p = q.sub(v.mul(vec2(.5, -.5))).toVar();
      const ok = step(0, p.x).mul(step(p.x, 1)).mul(step(0, p.y)).mul(step(p.y, 1)).mul(u.reset.oneMinus());
      return mix(moy, clamp(tGp.sample(p), moy.sub(sd), moy.add(sd)), ok.mul(.90));
    })(), 'Rebond temporel');
    // ---------- brume volumétrique
    const dens = (p, gy) => {
      const w = U.windDir.mul(U.gustT.mul(.35)), h = max(p.y.sub(gy), 0);
      const a = texture3D(T.fog3, vec3(p.x.sub(w.x), p.y.mul(1.7), p.z.sub(w.y)).div(40)).level(0).r, b = texture3D(T.fog3, vec3(p.x.sub(w.x.mul(1.6)), p.y.mul(1.4).sub(U.time.mul(.06)), p.z.sub(w.y.mul(1.6))).div(13.333)).level(0).g;
      const n = a.mul(.65).add(b.mul(.35));
      return U.fog.mul(smoothstep(.22, .8, n).mul(1.3).add(.35)).mul(exp(max(p.y.sub(9), 0).mul(-.045))).add(U.fogLow.mul(exp(h.mul(-.62))).mul(smoothstep(.40, .78, n).mul(2.2)));
    };
    this.pVol = new Pass(Fn(() => {
      const q = uv(), z = depthAt(q.mul(u.rres)).toVar(), P = worldOf(q, z).toVar(), v = P.sub(U.camPos), len = min(length(v), 120).toVar(), dir = normalize(v).toVar();
      const mu = dot(dir, U.sunDir), hg = gg => { const g2 = gg * gg; return float((1 - g2) / (4 * Math.PI)).div(float(1 + g2).sub(mu.mul(2 * gg)).pow(1.5)); };
      const phS = hg(.72).mul(.65).add(hg(-.15).mul(.35)).toVar(), sky = shIrr(vec3(0, 1, 0)).mul(.35).add(shIrr(normalize(dir.add(vec3(0, .25, 0)))).mul(.75)).add(vec3(.75, .85, 1).mul(U.flash)).toVar();
      const S = vec3(0).toVar(), Tr = float(1).toVar(), N = 26, j = blue(7).toVar(), prev = float(0).toVar();
      Loop({ start: int(0), end: int(N) }, ({ i }) => {
        const f = float(i).add(j).div(N), t = f.mul(f).mul(.75).add(f.mul(.25)).mul(len).toVar(), dt = t.sub(prev).max(.001).toVar(); prev.assign(t);
        const p = U.camPos.add(dir.mul(t)).toVar(), gy = terrainH(p.xz), s = dens(p, gy).toVar();
        const vb = volB(p).toVar(), vis = vb.r.mul(vb.r), sb = vb.g.mul(vb.g).toVar();
        If(U.sunColor.g.greaterThan(.002), () => { sb.assign(canopy(p, 0, 0, gy)); s.addAssign(sb.mul(U.wet).mul(exp(p.y.sub(gy).max(0).mul(-1.1))).mul(smoothstep(.25, .95, texture3D(T.fog3, vec3(p.x, p.y.mul(.55).sub(U.time.mul(.16)), p.z).div(10)).level(0).r).mul(.7).add(.3)).mul(.03)); });
        sb.mulAssign(cloudAt(p.xz)); const E = sky.mul(vis.mul(.9).add(.07)).mul(U.fogTint).mul(1 / Math.PI * 2.4).mul(.62).add(U.sunColor.mul(sb).mul(phS)).toVar();
        const a = exp(s.mul(dt).negate()).toVar(); S.addAssign(E.mul(a.oneMinus()).mul(Tr)); Tr.mulAssign(a);
      });
      return vec4(S, Tr);
    })(), 'Brume');
    const tVol = texture(this.vol.texture), tVolP = this.tVolP = texture(this.volH[0].texture);
    this.pVolT = new Pass(Fn(() => {
      const q = uv(), z = depthAt(q.mul(u.rres)), P = worldOf(q, z), v = P.sub(U.camPos), l = min(length(v), 30), Q = U.camPos.add(normalize(v).mul(l));
      const c = U.prevViewProj.mul(vec4(Q, 1)), p = c.xy.div(c.w).mul(vec2(.5, -.5)).add(.5), px = vec2(1).div(vec2(tVol.size(0)));
      const m = tVol.sample(q).toVar(), a = m.toVar(), b = m.toVar(), s = m.toVar();
      const lz = linZ(z).toVar(), wn = float(1).toVar(); for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1]]) { const o = q.add(px.mul(vec2(x, y))), wz = exp(abs(linZ(depthAt(o.mul(u.rres))).sub(lz)).div(lz.mul(.06).add(.05)).negate()).toVar(), t = mix(m, tVol.sample(o), wz).toVar(); a.assign(min(a, t)); b.assign(max(b, t)); s.addAssign(t.mul(wz)); wn.addAssign(wz); }
      const ok = step(0, p.x).mul(step(p.x, 1)).mul(step(0, p.y)).mul(step(p.y, 1)).mul(u.volReset.oneMinus()), avg = s.div(wn), h = clamp(tVolP.sample(p), mix(avg, a, 1.25), mix(avg, b, 1.25));
      return mix(avg, h, ok.mul(.90));
    })(), 'Brume temporelle');
    const tVolO = this.tVolO = texture(this.volH[1].texture), tAO = this.tGI = texture(this.gi[1].texture);
    // ---------- composition
    this.pLit = new Pass(Fn(() => {
      const q = uv(), z = depthAt(q.mul(u.rres)).toVar(), lz = linZ(z).toVar(), c = tC.sample(q).toVar(), dir = normalize(worldOf(q, float(.9)).sub(U.camPos));
      const hr = vec2(tAO.size(0)), base = floor(q.mul(hr).sub(.5)), ao = float(0).toVar(), reb = vec3(0).toVar(), vo = vec4(0).toVar(), wt = float(0).toVar();
      for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1], [-1, 0], [2, 1], [0, 2], [1, -1]]) {
        const h = base.add(vec2(x, y)).add(.5).div(hr), zz = linZ(depthAt(h.mul(u.rres))), d = q.sub(h).mul(hr), w = exp(abs(zz.sub(lz)).div(lz.mul(.04).add(.02)).negate()).add(1e-4).mul(exp(dot(d, d).mul(-.6)));
        const gg = tAO.sample(h).toVar(); ao.addAssign(gg.a.mul(w)); reb.addAssign(gg.rgb.mul(w)); vo.addAssign(tVolO.sample(h).mul(w)); wt.addAssign(w);
      }
      ao.divAssign(wt); reb.divAssign(wt); vo.divAssign(wt); const Pw = worldOf(q, z).toVar(); ao.mulAssign(mix(texture(World.footTex, Pw.xz.div(L)).level(0).r, float(1), smoothstep(.15, .9, Pw.y.sub(terrainH(Pw.xz)))));
      const ax = tA.sample(q).toVar(), mat = step(.2, ax.w).toVar();
      // ombre de contact : marche dans la profondeur vers le soleil, pour ce que la carte d'ombre ne résout pas (feuilles au sol, brins, écorce)
      const oc = float(1).toVar();
      If(U.shadowOn.greaterThan(.5).and(c.a.lessThan(.97)).and(lz.lessThan(45)).and(z.lessThan(1)).and(mat.greaterThan(.5)), () => {
        const n = normalize(ax.xyz.mul(2).sub(1)), lon = mix(float(.10), float(.9), smoothstep(1, 30, lz)), dep = Pw.add(n.mul(lz.mul(.0012).add(.002))).toVar(), j = blue(11).toVar(), h = float(0).toVar();
        for (let i = 0; i < 8; i++) { const t = float(i).add(j).div(8), p = U.viewProjJ.mul(vec4(dep.add(U.sunDir.mul(t.mul(t.mul(.6).add(.4)).mul(lon))), 1)).toVar(), s = p.xy.div(p.w).mul(vec2(.5, -.5)).add(.5), e = p.w.sub(linZ(depthAt(s.mul(u.rres)))).toVar(); h.assign(max(h, step(lz.mul(.0012).add(.0015), e).mul(step(e, lon.mul(.45))).mul(t.mul(.5).oneMinus()))); }
        oc.assign(float(1).sub(h.mul(.80).mul(smoothstep(45, 25, lz))));
      });
      const col = c.rgb.mul(mix(float(1), ao, c.a.mul(.9).add(.1))).mul(mix(oc, float(1), c.a)).toVar();
      // lumière rebondie, teintée par la matière qui la reçoit
      col.addAssign(reb.mul(min(c.rgb.max(0).div(luminance(c.rgb).max(1e-4)), vec3(2.6))).mul(.15).mul(mat));
      If(z.greaterThanEqual(1), () => { // à l'horizon, la forêt continue : jamais de ciel nu entre les troncs lointains
        const az = atan(dir.z, dir.x), tl = texture(T.noise, vec2(az.mul(3 / Math.PI), .37)).level(0).r.mul(.10).add(texture(T.noise, vec2(az.mul(16 / Math.PI), .71)).level(0).g.mul(.07)), k = smoothstep(.10, .20, dir.y.add(.08).sub(tl).add(float(0)));
        const far = shIrr(vec3(0, 1, 0)).mul(vec3(.115, .110, .088)).add(U.sunColor.mul(.012)); col.assign(mix(far, skyRadiance(dir, float(0)), k)); });
      return vec4(col.mul(vo.a).add(vo.rgb).min(400), 1);
    })(), 'Composition');
    const tE = this.tE = texture(this.exp[0].texture);
    // ---------- TAAU
    const tL = texture(this.lit.texture), tH = this.tH = texture(this.hist[0].textures[0]), tMe = this.tMe = texture(this.hist[0].textures[1]), meta = property('vec4', 'metaTAA');
    const Y = c => vec3(dot(c, vec3(.25, .5, .25)), dot(c, vec3(.5, 0, -.5)), dot(c, vec3(-.25, .5, -.25))), iY = c => vec3(c.x.add(c.y).sub(c.z), c.x.add(c.z), c.x.sub(c.y).sub(c.z));
    this.pTAA = new Pass(mrt({ color: Fn(() => {
      const xp = tE.load(ivec2(0, 0)).x.clamp(.05, 30).toVar(), enc = c => c.div(max(c.x, max(c.y, c.z)).mul(xp).add(1)), dec = c => c.div(float(1).sub(max(c.x, max(c.y, c.z)).mul(xp)).max(1e-3));
      const q = uv(), pin = q.mul(u.rres), ct = floor(pin.sub(u.jit)).toVar();
      const sum = vec3(0).toVar(), ws = float(0).toVar(), m1 = vec3(0).toVar(), m2 = vec3(0).toVar(), best = float(2).toVar(), bp = ct.toVar(), cen = vec3(0).toVar(), k = u.ores.x.div(u.rres.x).toVar(), lmin = vec3(1e9).toVar(), lmax = vec3(-1e9).toVar(), wmax = float(0).toVar();
      for (let y = -1; y <= 1; y++) for (let x = -1; x <= 1; x++) {
        const t = ct.add(vec2(x, y)), c = Y(enc(max(textureLoad(this.lit.texture, ivec2(clamp(t, vec2(0), u.rres.sub(1))), int(0)).rgb, 0))).toVar(), d = pin.sub(t.add(.5).add(u.jit)).mul(k), d2 = dot(d, d), w = exp(d2.mul(-1.9)).toVar();
        sum.addAssign(c.mul(w)); ws.addAssign(w); m1.addAssign(c); m2.addAssign(c.mul(c)); if (!x && !y) cen.assign(c); lmin.assign(min(lmin, c)); lmax.assign(max(lmax, c)); wmax.assign(max(wmax, w));
        const z = depthAt(t); If(z.lessThan(best), () => { best.assign(z); bp.assign(t); });
      }
      const cur = select(ws.greaterThan(1e-4), sum.div(ws.max(1e-4)), cen).toVar(), mean = m1.div(9), sd = sqrt(max(m2.div(9).sub(mean.mul(mean)), 0));
      const vel = textureLoad(g.textures[2], ivec2(clamp(bp, vec2(0), u.rres.sub(1))), int(0)).xy.toVar();
      If(best.greaterThanEqual(1), () => { const P = vec4(worldOf(q, float(1)), 1), n = U.viewProj.mul(P), c = U.prevViewProj.mul(P); vel.assign(n.xy.div(n.w).sub(c.xy.div(c.w))); });
      const pq = q.sub(vel.mul(vec2(.5, -.5))).toVar(), speed = length(vel.mul(u.ores).mul(.5));
      // Catmull-Rom 5 prises
      const sp = pq.mul(u.ores), tc1 = floor(sp.sub(.5)).add(.5).toVar(), f = sp.sub(tc1).toVar(), w0 = f.mul(f.mul(f.mul(-.5).add(1)).sub(.5)), w1 = f.mul(f).mul(f.mul(1.5).sub(2.5)).add(1), w2 = f.mul(f.mul(f.mul(-1.5).add(2)).add(.5)), w3 = f.mul(f).mul(f.mul(.5).sub(.5)), w12 = w1.add(w2), o12 = w2.div(w12);
      const p0 = tc1.sub(1).div(u.ores), p3 = tc1.add(2).div(u.ores), p12 = tc1.add(o12).div(u.ores);
      const hh = vec4(0).toVar(); for (const [a, b, wa, wb] of [[p12.x, p0.y, w12.x, w0.y], [p0.x, p12.y, w0.x, w12.y], [p12.x, p12.y, w12.x, w12.y], [p3.x, p12.y, w3.x, w12.y], [p12.x, p3.y, w12.x, w3.y]]) hh.addAssign(vec4(tH.sample(vec2(a, b)).rgb, 1).mul(wa.mul(wb)));
      const hist = Y(enc(max(hh.rgb.div(hh.a), 0))).toVar();
      // mémoire du pixel : erreur signée et absolue, profondeur, confiance. Une erreur qui change sans cesse de signe est un scintillement : l'historique est alors la bonne réponse et la boîte s'ouvre ; une erreur de signe constant est un vrai changement
      const dansEcran = step(0, pq.x).mul(step(pq.x, 1)).mul(step(0, pq.y)).mul(step(pq.y, 1)).mul(u.reset.oneMinus()).toVar(), mp = tMe.sample(pq).mul(dansEcran).toVar(), zc = linZ(best).min(500).toVar(), eau = step(textureLoad(g.textures[1], ivec2(clamp(bp, vec2(0), u.rres.sub(1))), int(0)).w, .2).toVar();
      const masque = smoothstep(.75, .55, mp.z.div(zc)).mul(smoothstep(.3, 1.2, speed)).toVar(), er = cur.x.sub(hist.x).toVar(), ms = mix(mp.x, er, .12).toVar(), ma0 = mix(mp.y, abs(er), .12).toVar(), osc = saturate(float(1.15).sub(abs(ms).div(ma0.mul(.75).add(1e-4)))).mul(masque.mul(.7).oneMinus()).mul(eau.oneMinus()).mul(saturate(mp.w.div(6))).toVar();
      const ouv = vec3(1, .6, .6).mul(ma0.mul(osc).mul(3.2)).toVar(), nc = mp.w.add(1).min(32).toVar();
      const gm = mix(1.35, .95, smoothstep(0, 14, speed)), bmin = max(mean.sub(sd.mul(gm)), lmin).sub(ouv), bmax = min(mean.add(sd.mul(gm)), lmax).add(ouv);
      // rejet par écrêtage vers le centre
      const cc = bmin.add(bmax).mul(.5), e = bmax.sub(bmin).mul(.5).add(1e-4), dv = hist.sub(cc), mm = abs(dv.div(e)), ma = max(mm.x, max(mm.y, mm.z)), hc = cc.add(dv.div(max(ma, 1))).toVar();
      // un feuillage ajouré change sans cesse de profondeur : on ne repart de zéro que si la couleur contredit aussi l'historique
      const inside = dansEcran; nc.assign(mix(nc, float(3), masque.mul(smoothstep(1.2, 2.6, ma))));
      const al = max(max(mix(float(.042), float(.12), smoothstep(0, 24, speed)).mul(wmax.mul(.8).add(.2)).add(saturate(ma.sub(1).mul(.05)).min(.12)).mul(mix(float(1), float(.55), osc)), nc.reciprocal().mul(wmax.mul(.7).add(.3))), eau.mul(.24)); meta.assign(vec4(ms, ma0, zc, nc));
      const r = mix(cur, hc, inside.mul(al.oneMinus()));
      return vec4(max(dec(iY(r)), 0), 1);
    })(), meta }), 'TAAU');
    // ---------- optique : mise au point + bougé (échantillonnage commun)
    const tR = this.tR = texture(this.hist[1].texture);
    this.pLens = new Pass(Fn(() => {
      const q = uv(), z = linZ(depthAt(q.mul(u.rres))).toVar(), coc = zz => abs(float(1).div(zz.max(.05)).sub(float(1).div(u.focus))).mul(u.aperture).mul(u.ores.y.mul(.0046)).min(u.ores.y.mul(.013))   // téléphone 24 mm : fond net à 1 px, seul le très proche s'adoucit;
      const c0 = coc(z).toVar(), v = textureLoad(g.textures[2], ivec2(q.mul(u.rres)), int(0)).xy.mul(vec2(.5, -.5)).mul(u.ores).mul(u.shutter).toVar(), vl = length(v); v.mulAssign(min(vl, u.ores.y.mul(.03)).div(vl.max(1e-4)));
      const col = tR.sample(q).rgb.toVar(), wt = float(1).toVar(), N = 14, j = blue(9).toVar();
      If(c0.add(length(v)).greaterThan(1.1), () => {
        for (let i = 0; i < N; i++) {
          const a = j.add(i).mul(2.399963), r = j.add(i).div(N).sqrt(), t = fract(float(i * .618034).add(j)).sub(.5), o = vec2(cos(a), sin(a).mul(1.0)).mul(r).mul(c0).add(v.mul(t)), qq = q.add(o.div(u.ores)), zz = linZ(depthAt(qq.mul(u.rres)));
          const w = select(zz.greaterThan(z.sub(.2)), float(1), saturate(coc(zz).sub(r.mul(c0)).add(1).add(vl.mul(.5)))); const s = min(tR.sample(qq).rgb, 60); col.addAssign(s.mul(w)); wt.addAssign(w);
        }
      });
      return vec4(col.div(wt), 1);
    })(), 'Optique');
    // ---------- diffusion optique (pyramide)
    const src = this.srcDown = texture(this.lens.texture), px = uniform(new THREE.Vector2()); this.pxDown = px; const first = uniform(0); this.firstDown = first;
    this.pDown = new Pass(Fn(() => {
      const q = uv(), s = (x, y) => { const c = min(src.sample(q.add(px.mul(vec2(x, y)))).rgb, 200); return mix(c, c.div(luminance(c).mul(U.exposure).mul(.15).add(1)), first); };
      return vec4(s(0, 0).mul(.25).add(s(-1, -1).add(s(1, -1)).add(s(-1, 1)).add(s(1, 1)).mul(.125)).add(s(-2, 0).add(s(2, 0)).add(s(0, -2)).add(s(0, 2)).mul(.0625)), 1);
    })(), 'Bloom descente');
    const sA = this.upA = texture(this.blo[0].texture), sB = this.upB = texture(this.blo[1].texture), pu = this.pxUp = uniform(new THREE.Vector2()), sprd = this.sprd = uniform(.6);
    this.pUp = new Pass(Fn(() => { const q = uv(), t = (x, y) => sB.sample(q.add(pu.mul(vec2(x, y)))).rgb; const b = t(0, 0).mul(4).add(t(1, 0).add(t(-1, 0)).add(t(0, 1)).add(t(0, -1)).mul(2)).add(t(1, 1).add(t(-1, 1)).add(t(1, -1)).add(t(-1, -1))).div(16); return vec4(mix(sA.sample(q).rgb, b, sprd), 1); })(), 'Bloom montée');
    // ---------- exposition automatique (mesure pondérée centre-bas, comme un téléphone)
    const tM = texture(this.blo[4].texture);
    this.pExp = new Pass(Fn(() => {
      const s = float(0).toVar(), w = float(0).toVar(), cs = vec3(0).toVar();
      for (let y = 0; y < 8; y++) for (let x = 0; x < 10; x++) { const p = [(x + .5) / 10, (y + .5) / 8], ww = Math.exp(-(((p[0] - .5) / .42) ** 2) - ((p[1] - .58) / .36) ** 2); const t = tM.sample(vec2(p[0], p[1])).rgb.toVar(), l = luminance(t).max(1e-4); cs.addAssign(t.mul(ww)); s.addAssign(log2(l).mul(ww)); w.addAssign(ww); }
      const avg = exp2(s.div(w)), target = clamp(u.keyC.mul(.49).div(avg), u.expMin, u.expMax);
      return vec4(select(u.reset.greaterThan(.5), target, exp2(mix(log2(tE.sample(vec2(.5)).x.max(1e-4)), log2(target), select(target.lessThan(tE.sample(vec2(.5)).x), u.adapt.mul(2.4).min(1), u.adapt).mul(step(U.flash, .05))))), avg, mix(tE.sample(vec2(.5)).zw, log2(cs.xz.div(cs.y.max(1e-4)).max(1e-3)), select(u.reset.greaterThan(.5), float(1), u.adapt.mul(.3))));
    })(), 'Exposition');
    this.tEo = texture(this.exp[1].texture);
    // ---------- rendu « capteur »
    const tF = texture(this.lens.texture), tB = texture(this.up[0].texture), tLo = texture(this.up[4].texture);
    this.pFinal = new Pass(Fn(() => {
      const q0 = uv(), asp = u.ores.x.div(u.ores.y), c = q0.sub(.5).mul(vec2(asp, 1)).toVar(), r2 = dot(c, c).toVar();
      // distorsion en barillet + légère aberration latérale
      const dis = k => q0.sub(.5).mul(float(1).add(r2.mul(k)).div(float(1).add(asp.mul(asp).add(1).mul(.25).mul(k)))).add(.5);
      const kD = u.distort.mul(.055); const off = vec2(0).toVar();
      // gouttes sur l'objectif
      const dropMask = float(0).toVar();
      If(u.lensWet.greaterThan(.01), () => {
        // 3 taches très floues qui glissent et sèchent
        for (const [x, y, r, k] of [[.24, .70, .26, 1], [.78, .36, .20, .7], [.58, .88, .16, .5]]) {
          const d = q0.sub(vec2(x, float(y).sub(fract(U.time.mul(.004 * k)).mul(.06)))).mul(vec2(asp, 1)), m = smoothstep(r, r * .35, length(d.add(sin(d.yx.mul(17 + 9 * k)).mul(.012)))).mul(u.lensWet).mul(k);
          off.addAssign(d.mul(m).mul(-.055)); dropMask.assign(max(dropMask, m.mul(.55)));
        }
      });
      const pR = dis(kD.mul(1.018)).add(off), pG = dis(kD).add(off), pB = dis(kD.mul(.982)).add(off), e = vec2(1).div(u.ores);
      const wetBlur = dropMask.mul(3).add(1);
      const sm = p => tF.sample(clamp(p, .001, .999)).rgb;
      const cg = sm(pG).toVar(), col = vec3(sm(pR).r, cg.g, sm(pB).b).toVar();
      // accentuation numérique type téléphone
      const bl = sm(pG.add(vec2(e.x, 0).mul(wetBlur))).add(sm(pG.sub(vec2(e.x, 0).mul(wetBlur)))).add(sm(pG.add(vec2(0, e.y).mul(wetBlur)))).add(sm(pG.sub(vec2(0, e.y).mul(wetBlur)))).mul(.25);
      const ex = this.tEo.load(ivec2(0, 0)).x.toVar(); const ld = c => luminance(c).mul(ex).add(.02);
      const sh = clamp(ld(cg).div(ld(bl)), .75, 1.35).sub(1).mul(u.sharp).mul(dropMask.oneMinus()); col.mulAssign(sh.add(1));
      const bm = tB.sample(clamp(pG, .001, .999)).rgb; col.assign(mix(col, bm.mul(vec3(1.04, 1, .97)), float(.035).add(u.lensWet.mul(.03)).add(dropMask.mul(.12))));
      if (T.dirt) col.addAssign(bm.mul(texture(T.dirt, q0).rgb).mul(.05));
      const lo = luminance(tLo.sample(clamp(pG, .001, .999)).rgb).mul(ex).max(.02); col.mulAssign(pow(float(.42).div(lo), float(.13)).clamp(.72, 1.25));
      col.mulAssign(float(1).sub(r2.mul(.20).mul(u.vig)));
      const bb = exp2(this.tEo.load(ivec2(0, 0)).zw.clamp(-.9, .9).mul(-.30)); col.assign(col.mul(ex).mul(vec3(bb.x, 1, bb.y))); // balance des blancs automatique, partielle
      col.assign(cameraLook(col, u));
      // bruit de capteur : photonique + lecture, chroma basse fréquence
      const seed = floor(U.time.mul(24)).mod(97), n1 = hash42(floor(screenCoordinate.xy).add(seed.mul(vec2(13.7, 7.3)))).sub(.5), n2 = hash42(floor(screenCoordinate.xy.div(2.5)).add(seed.mul(vec2(5.1, 11.9)))).sub(.5), l = luminance(col);
      const amp = mix(.022, .007, smoothstep(0, .65, l)).mul(u.grain); col.addAssign(vec3(n1.x.add(n1.y)).mul(amp).add(n2.xyz.mul(amp).mul(.75)));
      col.mulAssign(u.fade); const bar = step(abs(q0.y.sub(.5)), float(.5).sub(u.bars)); col.mulAssign(bar);
      return vec4(col.add(n1.z.div(255)), 1);
    })(), 'Capteur');
  }
  beginCamera() { // jitter TAAU
    const c = this.cam; this.idx = (this.idx + 1) % 32; const jx = halton(this.idx + 1, 2) - .5, jy = halton(this.idx + 1, 3) - .5;
    c.updateMatrixWorld(); c.updateProjectionMatrix(); this.P0 = c.projectionMatrix.clone();
    U.view.value.copy(c.matrixWorldInverse); U.viewProj.value.multiplyMatrices(this.P0, c.matrixWorldInverse);
    if (!this.prevVP) this.prevVP = U.viewProj.value.clone(); U.prevViewProj.value.copy(this.prevVP); this.prevVP.copy(U.viewProj.value);
    this.u.jit.value.set(jx, jy);
    c.projectionMatrix.premultiply(new THREE.Matrix4().makeTranslation(-2 * jx / this.rw, 2 * jy / this.rh, 0)); c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
    U.viewProjJ.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); U.invViewProjJ.value.copy(U.viewProjJ.value).invert();
  }
  shiftWorld(dx, dz) { if (this.prevVP) this.prevVP.multiply(new THREE.Matrix4().makeTranslation(dx, 0, dz)); }
  renderMain(scene) { const r = this.r; r.setRenderTarget(this.g); r.setClearColor(0, 0); r.render(scene, this.cam); }
  post(transparent) {
    const r = this.r, u = this.u, k = this.idx & 1; u.reset.value = this.reset > 0 ? 1 : 0; u.volReset.value = this.reset > 0 || this.resetVol > 0 ? 1 : 0; if (this.resetVol > 0) this.resetVol--;
    this.pAO.render(r, this.ao); this.tGp.value = this.gi[k].texture; this.pGI.render(r, this.gi[1 - k]); this.tGI.value = this.gi[1 - k].texture; this.pVol.render(r, this.vol);
    this.tVolP.value = this.volH[k].texture; this.tVolO.value = this.volH[1 - k].texture; this.pVolT.render(r, this.volH[1 - k]);
    this.pLit.render(r, this.lit);
        this.tH.value = this.hist[k].textures[0]; this.tMe.value = this.hist[k].textures[1]; this.tE.value = this.exp[k].texture; this.pTAA.render(r, this.hist[1 - k]); this.tR.value = this.hist[1 - k].texture;
    this.pLens.render(r, this.lens);
    if (transparent && transparent.children.some(o => o.visible)) { const c = this.cam, ac = r.autoClear; c.projectionMatrix.copy(this.P0); c.projectionMatrixInverse.copy(this.P0).invert(); r.autoClear = false; r.setRenderTarget(this.lens); r.render(transparent, c); r.autoClear = ac; }
    let s = this.lens; this.firstDown.value = 1;
    for (const b of this.blo) { this.srcDown.value = s.texture; this.pxDown.value.set(1 / s.width, 1 / s.height); this.pDown.render(r, b); s = b; this.firstDown.value = 0; }
    for (let i = 5; i >= 0; i--) { const lo = i === 5 ? this.blo[6] : this.up[i + 1]; this.upA.value = this.blo[i].texture; this.upB.value = lo.texture; this.pxUp.value.set(1 / lo.width, 1 / lo.height); this.sprd.value = .62; this.pUp.render(r, this.up[i]); }
    this.pExp.render(r, this.exp[1 - k]); this.tEo.value = this.exp[1 - k].texture;
    this.pFinal.render(r, this.out || null);
    const c = this.cam; c.projectionMatrix.copy(this.P0); c.projectionMatrixInverse.copy(this.P0).invert(); if (this.reset > 0) this.reset--;
  }
}
// Courbe « caméra » : tone mapping à la GT7 (gris moyen 0,49 ; blanc +2,9 EV), 60 % par canal / 40 % teinte préservée
const curve = x => mix(mix(pow(max(x, 0).div(.538), vec3(1.28)).mul(.538), x, smoothstep(0, .538, x)), float(2.96333).sub(exp(x.mul(-.539568)).mul(3.37335)), step(1.11, x)).clamp(0, 2.5).div(2.5);
const cameraLook = (c, u) => {
  const wb = vec3(1).add(vec3(.045, .004, -.075).mul(u.warm)).add(vec3(-.012, .012, .008)); const x = c.mul(wb).max(0).toVar();
  const l0 = dot(x, vec3(.2126, .7152, .0722)); x.assign(max(l0.add(x.sub(l0).mul(u.sat.mul(.93))), 0));
  x.assign(max(x.sub(u.noir), 0).mul(float(.49).div(float(.49).sub(u.noir)))); x.assign(pow(x.div(.49).max(1e-5), mix(vec3(1.2), vec3(1.06), smoothstep(.2, 1.6, x))).mul(.49));            // contraste autour du gris moyen
  // verts tirés vers l'olive
  const g = saturate(x.g.sub(max(x.r, x.b)).div(max(x.g, 1e-4))); x.assign(vec3(x.r.add(x.g.mul(g).mul(.16)), x.g.mul(g.mul(-.08).add(1)), x.b));
  // primaires élargies : désaturation naturelle vers le blanc
  const D3 = (v, r) => vec3(...r.map(k => dot(v, vec3(...k)))), M = [[.6274, .3293, .0433], [.0691, .9195, .0114], [.0164, .0880, .8956]], I = [[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]];
  const w = D3(x, M).toVar(), mx = max(w.r, max(w.g, w.b)).max(1e-4), a = curve(w), b = w.div(mx).mul(curve(vec3(mx)).x), o = D3(mix(a, b, .38), I).max(0).toVar();
  o.assign(o.mul(.992).add(.0010));
  return saturate(mix(o.mul(12.92), pow(max(o, 1e-5), vec3(1 / 2.4)).mul(1.055).sub(.055), step(.0031308, o)));
};
