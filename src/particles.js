// Pluie, éclaboussures, gouttes d'égouttement, feuilles qui tombent, poussières et insectes : tout est procédural dans le vertex shader.
import * as THREE from 'three/webgpu';
import { Fn, If, Discard, instanceIndex, attribute, varyingProperty, vec2, vec3, vec4, float, int, uint, ivec2, floor, fract, mix, max, min, abs, saturate, smoothstep, step, dot, length, normalize, cross, sin, cos, exp, texture, textureLoad, mod, cameraProjectionMatrix, cameraViewMatrix, screenCoordinate, select, sqrt, dFdy, clamp } from 'three/tsl';
import { U, T, hash42, hash12, terrainH, L, DRIP, dripEvent } from './core.js';
import { volB, shIrr, cloudAt } from './shade.js';
import { canopy } from './canopy.js';
import { surfaceH } from './riviere.js';
const quad = () => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9); return g; };
export function buildParticles(frame) {
  const scene = new THREE.Scene(); scene.matrixWorldAutoUpdate = false; const D = frame.g.depthTexture, all = {};
  const linZ = z => U.near.mul(U.far).div(U.far.sub(z.mul(U.far.sub(U.near))));
  const mk = (name, n, vs, fs, add) => { const m = new THREE.NodeMaterial(); m.name = name; m.transparent = true; m.depthTest = m.depthWrite = false; m.side = THREE.DoubleSide; m.forceSinglePass = true; m.blending = add ? THREE.AdditiveBlending : THREE.NormalBlending; m.vertexNode = vs; m.fragmentNode = fs; const o = new THREE.InstancedMesh(quad(), m, 1); const g = o.geometry; const me = new THREE.Mesh(Object.assign(new THREE.InstancedBufferGeometry(), {}), m); me.geometry.setAttribute('position', g.attributes.position); me.geometry.setIndex(g.index); me.geometry.instanceCount = n; me.geometry.boundingSphere = g.boundingSphere; me.frustumCulled = false; me.name = name; scene.add(me); all[name] = me; return me; };
  const clip = p => cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(p, 1));
  const q = attribute('position', 'vec3'), id = float(instanceIndex);
  const soft = (vw, k) => { const z = linZ(textureLoad(D, ivec2(screenCoordinate.xy.mul(U.dscale)), int(0)).x); return saturate(z.sub(vw).mul(k)); };
  const box = (h, R) => { const o = U.camPos.xz.add(U.camFwd.xz.mul(R * .55)); return o.add(mod(h.mul(R * 2).sub(o), R * 2).sub(R)); };
  // --- traînées de pluie
  { const vA = varyingProperty('vec4', 'rA'), vL = varyingProperty('vec3', 'rL');
    mk('pluie', 16000, Fn(() => {
      const h = hash42(vec2(id.mul(.137), id.mul(.071).add(3))).toVar(), R = mix(2.5, 17, h.w.mul(h.w)).toVar(), sp = mix(7.2, 9.4, h.y).toVar(), H = float(12);
      const o = U.camPos.xz.add(U.camFwd.xz.mul(R.mul(.55))), base = o.add(mod(h.xz.mul(R.mul(2)).sub(o), R.mul(2)).sub(R)).toVar();
      const ph = fract(h.y.mul(7.3).add(U.time.mul(sp).div(H))), y = U.camPos.y.add(H.mul(float(.55).sub(ph))).toVar();
      const w = U.windDir.mul(U.wind.mul(2.6).add(.2)).add(vec2(fract(h.x.mul(7.7)), fract(h.w.mul(9.1))).sub(.5).mul(.6)).toVar(), xz = base.add(w.mul(ph.mul(H).div(sp))).toVar(), d = vec3(w.x, sp.negate(), w.y).normalize().toVar();
      const P = vec3(xz.x, y, xz.y).toVar(), v = P.sub(U.camPos), dist = length(v).toVar(), side = normalize(cross(d, v)), len = sp.mul(.0085).mul(mix(.8, 1.3, h.x)), wpx = dist.mul(.0009).max(.0007).add(saturate(float(1).sub(dist.mul(.25))).mul(.0022));
      const p = P.add(side.mul(q.x.mul(wpx))).add(d.mul(q.y.mul(len))).toVar(), c = clip(p).toVar();
      const vb = volB(P), vis = vb.r.mul(vb.r); vL.assign(shIrr(vec3(0, 1, 0)).mul(vis.mul(1.25).add(.12)).add(U.flash.mul(.7)).add(U.sunColor.mul(vb.g.mul(vb.g)).mul(.10)));
      const on = step(h.z, U.rain).mul(smoothstep(.45, 1.1, dist)).mul(step(terrainH(xz).add(.05), y)); vA.assign(vec4(q.x, q.y, dist, on.mul(min(float(.0009).div(wpx), 1)).mul(mix(.35, .85, h.x))));
      return mix(vec4(0, 0, -5, 1), c, step(.001, on));
    })(), Fn(() => { const a = float(1).sub(vA.x.mul(vA.x)).mul(smoothstep(1, .3, abs(vA.y))).mul(vA.w).mul(soft(vA.z, 4)).mul(.21); return vec4(vL, a); })()); }
  // --- éclaboussures au sol
  { const vA = varyingProperty('vec4', 'sA'), vL = varyingProperty('vec3', 'sL'), vD = varyingProperty('float', 'sD');
    mk('impacts', 2600, Fn(() => {
      const t = U.time.mul(3.6).add(fract(id.mul(.61803)).mul(9)), k = floor(t), f = fract(t).toVar(), h = hash42(vec2(id.mul(.173).add(k.mul(.37)), k.mul(.219).add(1.7))).toVar();
      const xz = box(h.xy, 8.5).toVar(), P = vec3(xz.x, surfaceH(xz).add(.012), xz.y).toVar(), v = P.sub(U.camPos), dist = length(v).toVar(), s = mix(.012, .034, h.z).mul(f.mul(.8).add(.35));
      const right = normalize(cross(vec3(0, 1, 0), v)), p = P.add(right.mul(q.x.mul(s))).add(vec3(0, q.y.add(1).mul(s).mul(1.1), 0));
      const vb = volB(P), vis = vb.r.mul(vb.r); vL.assign(shIrr(vec3(0, 1, 0)).mul(vis.mul(1.1).add(.06)).add(U.flash.mul(.6)));
      const on = step(h.w, U.rain.mul(U.rain.mul(.4).add(.6)).add(U.drip.mul(.05))); vA.assign(vec4(q.x, q.y, f, h.x)); const cp = clip(p).toVar(); vD.assign(cp.w); return mix(vec4(0, 0, -5, 1), cp, on);
    })(), Fn(() => {
      // gerbe de gouttelettes balistiques
      const p = vA.xy, f = vA.z, a = float(0).toVar(); for (let k = 1; k < 6; k++) { const e = fract(vA.w.mul(k * 7.31)), g = fract(vA.w.mul(k * 13.7)), c = vec2(e.sub(.5).mul(1.7).mul(f), f.mul(f.oneMinus()).mul(4).mul(g.mul(.95).add(.35)).sub(.95)); a.addAssign(smoothstep(.24, 0, length(p.sub(c).mul(vec2(1, .55))))); } return vec4(vL, a.min(1).mul(f.mul(f).oneMinus()).mul(.09).mul(soft(vD.sub(.10), 8)));
    })()); }
  // --- grosses gouttes qui tombent des feuilles (synchronisées avec les anneaux des flaques)
  { const vA = varyingProperty('vec4', 'gA'), vL = varyingProperty('vec3', 'gL'), G = 18;
    mk('gouttes', G * G, Fn(() => {
      const org = floor(U.camPos.xz.add(U.camFwd.xz.mul(6)).div(DRIP)).sub(G / 2), cell = org.add(vec2(float(instanceIndex.mod(uint(G))), float(instanceIndex.div(uint(G))))).toVar(), e = dripEvent(cell, 0);
      const xz = e.xz.toVar(), y = surfaceH(xz).add(e.left.mul(8.2)).toVar(), P = vec3(xz.x, y, xz.y).toVar(), v = P.sub(U.camPos), dist = length(v).toVar(), len = float(8.2 * .0075), w = dist.mul(.0008).max(.0013).toVar(), side = normalize(cross(vec3(0, 1, 0), v));
      const vb = volB(P); vL.assign(shIrr(vec3(0, 1, 0)).mul(vb.r.mul(vb.r).mul(1.3).add(.08)).add(U.sunColor.mul(canopy(P)).mul(.16)));
      const on = select(e.on.and(e.left.lessThan(1.15)).and(dist.greaterThan(.7)), float(1), float(0)); vA.assign(vec4(q.x, q.y, dist, min(float(.0013).div(w), 1))); return mix(vec4(0, 0, -5, 1), clip(P.add(side.mul(q.x.mul(w))).add(vec3(0, q.y.mul(len), 0))), on);
    })(), Fn(() => vec4(vL, float(1).sub(vA.x.mul(vA.x)).mul(smoothstep(1, .2, abs(vA.y))).mul(vA.w).mul(soft(vA.z, 6)).mul(.24)))()); }
  // --- feuilles mortes en chute (atlas de litière)
  { const vA = varyingProperty('vec4', 'fA'), vL = varyingProperty('vec3', 'fL'), vU = varyingProperty('vec2', 'fU');
    all.setLeaf = (tex, layer, rects) => { mk('feuilles', 90, Fn(() => {
      const h = hash42(vec2(id.mul(.417), id.mul(.233).add(9))).toVar(), fall = mix(.75, 1.25, h.x), H = float(13), t = U.time.mul(fall).div(H).add(h.y).toVar(), k = floor(t), f = fract(t).toVar(), h2 = hash42(vec2(id.add(k.mul(3.1)), k.mul(1.7))).toVar();
      const xz = box(h2.xy, 13).toVar(), tt = U.time.mul(mix(1.6, 3, h.z)).add(h.w.mul(40)).toVar(), sw = vec2(sin(tt), cos(tt.mul(.83))).mul(.34); xz.addAssign(sw.add(U.windDir.mul(f.mul(H).mul(U.wind).mul(1.1))));
      const y = terrainH(xz).add(f.oneMinus().mul(H)).add(sin(tt.mul(2)).mul(.09)), P = vec3(xz.x, y, xz.y).toVar(), dist = length(P.sub(U.camPos));
      const a = tt.mul(1.3), b = sin(tt).mul(1.1), X = vec3(cos(a), sin(b).mul(.6), sin(a)).normalize(), Yv = normalize(cross(X, vec3(sin(b), 1, cos(a.mul(.7)).mul(.5)))), s = mix(.028, .045, h.w);
      const vb = volB(P), n = abs(normalize(cross(X, Yv)).y); vL.assign(shIrr(vec3(0, 1, 0)).mul(vb.r.mul(vb.r).add(.06)).mul(n.mul(.4).add(.6)).add(U.sunColor.mul(vb.g.mul(vb.g)).mul(.28)));
      const on = step(h2.w, U.wind.mul(.9).add(.12)).mul(smoothstep(.5, 1, dist)); vA.assign(vec4(dist, 0, 0, on)); const r = vec4(...rects[0]); vU.assign(r.xy.add(q.xy.mul(.5).add(.5).mul(r.zw)));
      return mix(vec4(0, 0, -5, 1), clip(P.add(X.mul(q.x.mul(s))).add(Yv.mul(q.y.mul(s)))), step(.01, on));
    })(), Fn(() => { const r = vec4(...rects[0]), g = dFdy(vU).mul(frame.u.ores.y.mul(.0055).div(vA.x).min(4)).toVar(), s = vec4(0).toVar(); for (let i = -2; i <= 2; i++) { const t = texture(tex, clamp(vU.add(g.mul(i)), r.xy, r.xy.add(r.zw))).depth(int(layer)).toVar(), a = smoothstep(.3, .6, t.a); s.addAssign(vec4(t.rgb.mul(a), a).div(5)); } const c = s.rgb.div(s.a.max(1e-3)).mul(vL).mul(mix(float(.8), float(.45), U.wet)); return vec4(mix(shIrr(vec3(0, 1, 0)).mul(.22), c, exp(vA.x.mul(U.fog).mul(-1.4))), s.a.mul(soft(vA.x, 20))); })()); }; }
  // --- poussières, pollen, moucherons dans les rais de lumière
  { const vA = varyingProperty('vec4', 'mA'), vL = varyingProperty('vec3', 'mL');
    mk('poussieres', 1400, Fn(() => {
      const h = hash42(vec2(id.mul(.291), id.mul(.177).add(5))).toVar(), ins = step(.90, h.w).toVar(), tt = U.time.mul(mix(.10, .8, ins)).add(h.w.mul(60));
      const dr = vec3(sin(tt.mul(1.1)).add(sin(tt.mul(2.7)).mul(.4)), sin(tt.mul(.9).add(1)).mul(.6), cos(tt.mul(1.3)).add(cos(tt.mul(3.1)).mul(.4))).mul(mix(.25, .45, ins));
      const o = U.camPos.xz.add(U.camFwd.xz.mul(4)), xz = o.add(mod(h.xy.mul(14).sub(o).sub(U.windDir.mul(U.gustT.mul(.06)).negate()), 14).sub(7)).add(dr.xz), P = vec3(xz.x, terrainH(xz).add(h.z.mul(3.4)).add(.15).add(dr.y), xz.y).toVar();
      const v = P.sub(U.camPos), dist = length(v).toVar(), s = max(mix(.0011, .0028, ins), dist.mul(.0007)), rt = normalize(cross(vec3(0, 1, 0), v)), up = normalize(cross(v, rt));
      const sh = canopy(P).mul(cloudAt(P.xz)).mul(U.shadowOn).toVar(), mu = saturate(dot(normalize(v), U.sunDir)); vL.assign(U.sunColor.mul(sh).mul(mu.pow(3).mul(.35).add(.015)));
      const on = step(.002, sh).mul(U.rain.oneMinus()).mul(smoothstep(.3, .8, dist)); vA.assign(vec4(q.xy, dist, on.mul(mix(.25, .8, ins)).mul(min(float(.0014).div(s), 1)))); return mix(vec4(0, 0, -5, 1), clip(P.add(rt.mul(q.x.mul(s))).add(up.mul(q.y.mul(s)))), on.greaterThan(0).select(float(1), float(0)));
    })(), Fn(() => vec4(vL, smoothstep(1, .2, length(vA.xy)).mul(vA.w).mul(soft(vA.z, 8))))(), true); }
  all.scene = scene; all.update = () => { all.pluie.visible = U.rain.value > .01; all.impacts.visible = U.rain.value > .01 || U.drip.value > .2; all.gouttes.visible = U.drip.value > .05; all.poussieres.visible = U.shadowOn.value > .5; };
  return all;
}
