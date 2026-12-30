// Instanciation pilotée par le GPU : tri par compute (frustum, distance, LOD fondu) -> drawIndexedIndirect.
import * as THREE from 'three/webgpu';
import { Fn, If, Loop, storage, instanceIndex, atomicAdd, atomicStore, atomicLoad, uniform, uniformArray, vec2, vec3, vec4, float, int, uint, ivec2, floor, fract, mod, round, length, min, max, dot, smoothstep, step, sin, cos, mix, select, normalize, varyingProperty, vertexStage, attribute, abs, sqrt, sign, saturate, cameraProjectionMatrix, cameraViewMatrix, renderGroup, pow, texture } from 'three/tsl';
import { U, L, hash42, hash12, terrainH, terrainN, maskTex, T } from './core.js';
import { windOffset } from './wind.js';

export const SLOT = { L0: 0, L1: 1, L2: 2, SN: 3, SF: 4, RF: 5, T0: 6, T1: 7, T2: 8 }; const NS = 9;   // T* : instances en fondu de LOD (matériau tramé)
const MAXK = 80, MAXVIS = 300000;

export class Instancer {
  constructor() {
    this.kinds = []; this.lists = []; this.total = 0; this.draws = []; this.scatter = [];
    this.scenes = { main: new THREE.Scene(), sn: new THREE.Scene(), sf: new THREE.Scene(), rf: new THREE.Scene() };
    for (const s of Object.values(this.scenes)) { s.matrixAutoUpdate = false; s.matrixWorldAutoUpdate = false; }
    this.visAttr = new THREE.StorageBufferAttribute(new Float32Array(MAXVIS * 8), 4);
    this.vis = storage(this.visAttr, 'vec4', MAXVIS * 2); this.visR = storage(this.visAttr, 'vec4', MAXVIS * 2).toReadOnly();
    const pl = () => uniformArray(Array.from({ length: 6 }, () => new THREE.Vector4()), 'vec4').setGroup(renderGroup);
    this.planes = pl(); this.planesR = pl();
  }
  /* k: {name, r, h, d:[d0,d1,dmax], caps:[..6], parts:[{meshes:[L0,L1,L2], mat, depthMat, reflMat, layer}], shadow:[near bool, far bool], tree} */
  addKind(k) {
    k.id = this.kinds.length; this.kinds.push(k); k.lists = [];
    for (let s = 0; s < NS; s++) { const cap = s > 5 ? (k.shrink ? 0 : Math.ceil((k.caps[s - 6] || 0) * .45)) : k.caps[s] || 0; k.lists.push({ base: this.total, cap }); this.total += cap; }
    return k.id;
  }
  build(fixed) {
    const K = this.kinds, A = new Float32Array(MAXK * 4), B = new Float32Array(MAXK * 4), LB = new Uint32Array(MAXK * NS * 2);
    K.forEach((k, i) => { A.set([k.r, k.h, k.d[0], k.d[1]], i * 4); B.set([k.d[2], k.shrink ? 1 : 0, 0, 0], i * 4); k.lists.forEach((l, s) => { LB[(i * NS + s) * 2] = l.base; LB[(i * NS + s) * 2 + 1] = l.cap; }); });
    const ro = (arr, n, t) => storage(new THREE.StorageBufferAttribute(arr, n), t, arr.length / n).toReadOnly();
    this.kA = ro(A, 4, 'vec4'); this.kB = ro(B, 4, 'vec4'); this.lb = ro(LB, 2, 'uvec2');
    if (this.total > MAXVIS) throw new Error('capacité ' + this.total);
    this.cntAttr = new THREE.StorageBufferAttribute(new Uint32Array(MAXK * NS), 1);
    this.cnt = storage(this.cntAttr, 'uint', MAXK * NS).toAtomic();
    // --- instances fixes
    const n = fixed.length, fa = new Float32Array(n * 4), fb = new Float32Array(n * 4);
    fixed.forEach((f, i) => { fa.set([f.x, f.y, f.z, f.s], i * 4); fb.set([f.yaw, f.nx, f.nz, f.k + Math.min(0.999, f.seed)], i * 4); });
    this.nTrees = fixed.filter(f => K[f.k].tree).length;       // les arbres sont en tête
    const FA = ro(fa, 4, 'vec4'), FB = ro(fb, 4, 'vec4');
    const mkFixed = (start, count, images) => Fn(() => {
      const i = instanceIndex.div(uint(images)).add(uint(start)), im = instanceIndex.mod(uint(images));
      const a = FA.element(i).toVar(), b = FB.element(i).toVar(), k = uint(floor(b.w)).toVar(), seed = fract(b.w);
      const off = round(U.camPos.xz.sub(a.xz).div(L)).toVar();
      if (images > 1) off.addAssign(vec2(float(im.mod(uint(3))).sub(1), float(im.div(uint(3))).sub(1)));
      const pos = vec3(a.x.add(off.x.mul(L)), a.y, a.z.add(off.y.mul(L))).toVar();
      this._emit(k, pos, a.w, b.x, b.yz, seed, images > 1 ? im.equal(uint(4)) : null);
    })().compute((count) * images);
    this.passes = [mkFixed(0, this.nTrees, 9)]; if (n > this.nTrees) this.passes.push(mkFixed(this.nTrees, n - this.nTrees, 1));
    // --- semis procéduraux
    for (const c of this.scatter) this.passes.push(this._scatterPass(c));
    this.reset = Fn(() => { atomicStore(this.cnt.element(instanceIndex), uint(0)); })().compute(K.length * NS);
    this._buildDraws();
  }
  _sphere(planes, c, r) { let ok = null; for (let i = 0; i < 6; i++) { const p = planes.element(int(i)); const t = dot(p.xyz, c).add(p.w).greaterThan(r.negate()); ok = ok ? ok.and(t) : t; } return ok; }
  _push(k, slot, A, yaw, n, seed, fade) {
    const li = k.mul(uint(NS)).add(uint(slot)).toVar(), l = this.lb.element(li).toVar();
    If(l.y.greaterThan(uint(0)), () => {
      const idx = atomicAdd(this.cnt.element(li), uint(1)).toVar();
      If(idx.lessThan(l.y), () => {
        const o = l.x.add(idx).mul(uint(2));
        this.vis.element(o).assign(A);
        this.vis.element(o.add(uint(1))).assign(vec4(yaw, n.x, n.y, floor(seed.mul(255)).mul(4).add(fade.add(1))));
      });
    });
  }
  _emit(k, pos, scale, yaw, n, seed, central) {
    const ka = this.kA.element(k).toVar(), kb = this.kB.element(k).toVar();
    const d = length(pos.sub(U.camPos)).div(U.lodScale).toVar();
    const hh = ka.y.mul(scale).toVar(), rr = max(ka.x.mul(scale), hh.mul(.5)).mul(1.06).add(0.03).toVar();
    const c = pos.add(vec3(0, hh.mul(.5), 0)).toVar();
    const sc = scale.mul(mix(float(1), smoothstep(kb.x, kb.x.mul(.78), d), kb.y)).toVar();
    const A = vec4(pos, sc).toVar();
    If(d.lessThan(kb.x), () => {
      If(this._sphere(this.planes, c, rr), () => {
        If(kb.y.greaterThan(.5), () => {            // petits objets : bascule franche (taille en fondu)
          this._push(k, select(d.lessThan(ka.z), uint(0), select(d.lessThan(ka.w), uint(1), uint(2))), A, yaw, n, seed, float(1));
        }).Else(() => {
          const t0 = smoothstep(ka.z.mul(.86), ka.z, d).toVar(), t1 = smoothstep(ka.w.mul(.88), ka.w, d).toVar();
          If(t0.lessThan(1), () => { this._push(k, select(t0.greaterThan(0), uint(6), uint(0)), A, yaw, n, seed, t0.oneMinus()); });
          If(t0.greaterThan(0).and(t1.lessThan(1)), () => { this._push(k, select(t0.lessThan(1).or(t1.greaterThan(0)), uint(7), uint(1)), A, yaw, n, seed, select(t1.greaterThan(0), t1.oneMinus(), t0.negate())); });
          If(t1.greaterThan(0), () => { this._push(k, select(t1.lessThan(1), uint(8), uint(2)), A, yaw, n, seed, t1.negate()); });
        });
      });
      const refl = () => If(this._sphere(this.planesR, c, rr), () => { this._push(k, 5, A, yaw, n, seed, float(1)); });
      refl();
    });
    If(U.shadowOn.greaterThan(.5), () => {
      const q = U.shadowNear.mul(vec4(c, 1)).xy, m = rr.mul(U.shadowTexel.x.reciprocal().mul(2 / 2048)).add(1);
      const near = max(abs(q.x), abs(q.y)).lessThan(m);
      If(near, () => { this._push(k, 3, A, yaw, n, seed, float(1)); });
    });
  }
  /* c: {cell, radius, salt, kinds:[ids], weights, density(ctx)->float node, scale:[a,b], align 0..1, tilt, sink} */
  addScatter(c) { this.scatter.push(c); }
  _scatterPass(c) {
    const G = Math.ceil(c.radius * 2 / c.cell / 2) * 2, W = Math.round(L / c.cell); if (Math.abs(W * c.cell - L) > 1e-6) throw new Error('cellule non diviseur de 160 : ' + c.cell);
    const tot = c.weights.reduce((a, b) => a + b, 0); let acc = 0; const cum = c.weights.map(w => (acc += w / tot));
    return Fn(() => {
      const i = instanceIndex, org = floor(U.camPos.xz.div(c.cell)).sub(G / 2);
      const cell = org.add(vec2(float(i.mod(uint(G))), float(i.div(uint(G))))).toVar();
      const wc = mod(cell, W).toVar();
      const r = hash42(wc.add(c.salt * 7.13)).toVar(), r2 = hash42(wc.mul(1.37).add(c.salt * 3.71 + 91)).toVar();
      const xz = cell.add(r.xy).mul(c.cell).toVar();
      const dc = length(xz.sub(U.camPos.xz)).toVar();
      If(dc.lessThan(c.radius).and(dot(xz.sub(U.camPos.xz), U.camFwd.xz).greaterThan(-(c.keepBehind ?? 2.5)).or(dc.lessThan(c.keepBehind ?? 2.5))), () => {
        const m = maskTex(xz).toVar(), h = terrainH(xz).toVar(), nn = terrainN(xz).toVar();
        const ctx = { m, h, xz, n: nn, noise: texture(T.noise, xz.div(40)).level(0), noise2: texture(T.noise, xz.div(10)).level(0), r, r2 };
        If(r.z.lessThan(c.density(ctx)), () => {
          const k = uint(c.kinds[0]).toVar();
          for (let j = 1; j < c.kinds.length; j++) If(r.w.greaterThan(cum[j - 1]), () => { k.assign(uint(c.kinds[j])); });
          const s = mix(c.scale[0], c.scale[1], c.scalePow ? pow(r2.x, c.scalePow) : r2.x);
          const ta = r2.z.mul(6.2832), tl = r2.w.mul(r2.w).mul(c.tilt || 0);
          const nxz = nn.xz.mul(c.align ?? 0.6).add(vec2(cos(ta), sin(ta)).mul(tl));
          this._emit(k, vec3(xz.x, h.sub((c.sink || 0)).add(c.lift ? r2.z.mul(c.lift) : 0), xz.y), s, r2.y.mul(6.2832), nxz, fract(r.x.mul(7.31).add(r2.w)), null);
        });
      });
    })().compute(G * G);
  }
  _buildDraws() {
    const add = (k, p, slot, mesh, mat, scene) => {
      if (!mesh || !mat || !k.lists[slot].cap) return;
      const g = new THREE.BufferGeometry(); for (const [n, a] of Object.entries(mesh.geometry.attributes)) g.setAttribute(n, a); g.setIndex(mesh.geometry.index); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
      const m = new THREE.Mesh(g, mat); m.frustumCulled = false; m.matrixAutoUpdate = false; m.matrixWorldAutoUpdate = false; m.name = `${mesh.name}@${slot}`;
      m.userData = { base: k.lists[slot].base, min: new THREE.Vector3(...mesh.min), ext: new THREE.Vector3(...mesh.ext), uvq: new THREE.Vector4(...mesh.uvMin, ...mesh.uvExt), layer: p.layer || 0, H: k.h, flex: k.flex ?? 1, vari: p.vari ? p.vari : mesh.meta?.uvOffset ? new THREE.Vector4(mesh.meta.variantes, ...mesh.meta.uvOffset, 0) : new THREE.Vector4(1, 0, 0, 0), tint: p.tint || new THREE.Vector4(1, 1, 1, 1) };
      m.renderOrder = p.order || 0; scene.add(m);
      this.draws.push({ list: k.id * NS + slot, cap: k.lists[slot].cap, ni: mesh.geometry.index.count, geo: g, mesh: m });
    };
    const S = this.scenes, near = a => a.find(Boolean);
    for (const k of this.kinds) for (const p of k.parts) {
      const M = p.meshes; add(k, p, 0, M[0], p.mat, S.main); add(k, p, 1, M[1] || M[0], p.mat, S.main); add(k, p, 2, M[2] || M[1] || M[0], p.mat, S.main);
      add(k, p, 3, M[k.snLod ?? 1] || near(M), p.depthMat, S.sn); add(k, p, 5, M[2] || near(M), p.reflMat, S.rf);
      for (let j = 0; j < 3; j++) add(k, p, 6 + j, M[j] || M[1] || M[0], p.matT || p.mat, S.main);
    }
    const n = this.draws.length, a = new Uint32Array(n * 5), dl = new Uint32Array(n * 2);
    this.draws.forEach((d, i) => { a[i * 5] = d.ni; dl[i * 2] = d.list; dl[i * 2 + 1] = d.cap; });
    this.argAttr = new THREE.IndirectStorageBufferAttribute(a, 1);
    this.draws.forEach((d, i) => d.geo.setIndirect(this.argAttr, i * 20));
    const args = storage(this.argAttr, 'uint', n * 5), D = storage(new THREE.StorageBufferAttribute(dl, 2), 'uvec2', n).toReadOnly();
    this.argsPass = Fn(() => { const d = D.element(instanceIndex).toVar(); args.element(instanceIndex.mul(uint(5)).add(uint(1))).assign(min(atomicLoad(this.cnt.element(d.x)), d.y)); })().compute(n);
  }
  update(renderer) { renderer.compute([this.reset, ...this.passes, this.argsPass]); }
  async stats(renderer) {
    const a = new Uint32Array(await renderer.getArrayBufferAsync(this.argAttr)); const r = {}; let tri = 0;
    this.draws.forEach((d, i) => { const c = a[i * 5 + 1]; if (c) { r[d.mesh.name] = c; tri += c * d.ni / 3; } }); return { tri, r };
  }
}

// ---- étage de sommets commun ----
const ou = (v, t, key) => uniform(v, t).onObjectUpdate(({ object }, self) => object.userData[key] ?? self.value);
export const makeVertex = (inst, { wind = 1, push = 0, prev = true } = {}) => {
  const O = { base: ou(0, 'uint', 'base'), min: ou(new THREE.Vector3(), 'vec3', 'min'), ext: ou(new THREE.Vector3(), 'vec3', 'ext'), uvq: ou(new THREE.Vector4(), 'vec4', 'uvq'), layer: ou(0, 'int', 'layer'), H: ou(1, 'float', 'H'), flex: ou(1, 'float', 'flex'), vari: ou(new THREE.Vector4(1, 0, 0, 0), 'vec4', 'vari'), tint: ou(new THREE.Vector4(1, 1, 1, 1), 'vec4', 'tint') };
  const id = O.base.add(instanceIndex).mul(uint(2));
  const A = inst.visR.element(id), B = inst.visR.element(id.add(uint(1)));
  const col = attribute('color', 'vec4');
  const seed = floor(B.w.div(4)).div(255), fade = B.w.sub(floor(B.w.div(4)).mul(4)).sub(1);
  const calc = Fn(() => {
    const a = A.toVar(), b = B.toVar();
    const pl = attribute('position', 'vec4').xyz.mul(O.ext).add(O.min).mul(a.w).toVar(), nl = attribute('normal', 'vec4').xyz;
    const c = cos(b.x), s = sin(b.x);
    const rot = v => vec3(v.x.mul(c).add(v.z.mul(s)), v.y, v.z.mul(c).sub(v.x.mul(s)));
    const up = vec3(b.y, sqrt(max(float(1).sub(b.y.mul(b.y)).sub(b.z.mul(b.z)), 0.05)), b.z).toVar();
    const tx = normalize(vec3(up.y, up.x.negate(), 0)), tz = tx.cross(up);
    const M = v => { const r = rot(v).toVar(); return tx.mul(r.x).add(up.mul(r.y)).add(tz.mul(r.z)); };
    const N = normalize(M(nl)).toVar();
    const P0 = a.xyz.add(M(pl)).toVar(), P1 = P0.toVar();
    if (wind) {
      const H = O.H.mul(a.w), w = (t, gt, wi, ht) => windOffset(P0, a.xyz, H, col.g, col.b.add(seed), col.a.mul(wind > 1 ? 1 : 0), N, t, gt, wi, O.flex, ht);
      const w0 = w(U.time, U.gustT, U.wind, U.hitT).toVar();
      if (prev) P1.assign(P0.add(w(U.timePrev, U.gustP, U.windPrev, U.hitP))); P0.addAssign(w0);
    }
    if (push) {   // les plantes s'écartent sur le passage du marcheur
      const dv = P0.xz.sub(U.player.xz), dd = length(dv).max(1e-3), q = smoothstep(0.75, 0.1, dd).mul(smoothstep(0.0, 0.5, P0.y.sub(a.y))).mul(push);
      const o = vec3(dv.x.div(dd).mul(q).mul(.34), q.mul(-.16), dv.y.div(dd).mul(q).mul(.34)); P0.addAssign(o); P1.addAssign(o);
    }
    vN.assign(N); vPrev.assign(U.prevViewProj.mul(vec4(P1, 1)).xyw); vCur.assign(U.viewProj.mul(vec4(P0, 1)).xyw); vP.assign(P0);
    vUV.assign(attribute('uv', 'vec2').mul(O.uvq.zw).add(O.uvq.xy).add(O.vari.yz.mul(floor(fract(seed.mul(37.7)).mul(O.vari.x))))); vC.assign(col); vS.assign(vec4(seed, fade, P0.y.sub(a.y), pl.y.div(O.H.mul(a.w)))); vO.assign(a.xyz);
    return cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(P0, 1));
  });
  const vN = varyingProperty('vec3', 'vN'), vP = varyingProperty('vec3', 'vP'), vPrev = varyingProperty('vec3', 'vPrev'), vCur = varyingProperty('vec3', 'vCur'), vUV = varyingProperty('vec2', 'vUV2'), vC = varyingProperty('vec4', 'vC'), vS = varyingProperty('vec4', 'vS'), vO = varyingProperty('vec3', 'vO');
  return { clip: calc(), vN, vP, vPrev, vCur, vUV, vC, vS, vO, O, vel: vCur.xy.div(vCur.z).sub(vPrev.xy.div(vPrev.z)) };
};
