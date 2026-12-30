// Carte de canopée cisaillée le long du soleil : pénombres exactes (disque solaire), taches et rais sur tout le monde, calculée une fois.
import * as THREE from 'three/webgpu';
import { Fn, Loop, storage, instanceIndex, uniform, uniformArray, attribute, varyingProperty, vec2, vec3, vec4, float, int, ivec2, mix, max, sqrt, sin, cos, cross, normalize, saturate, smoothstep, step, select, texture, textureLoad, mrt, uv, fract, floor } from 'three/tsl';
import { U, T, L, World, SUN_DIR, terrainH } from './core.js';

const DENS = [.62, .06];   // part des bouquets conservée : sous le couvert, dans les trouées
const TOP = [3, 5.5, 8, 11, 14.5, 18, 22, 28], REC = [0, 3, 8, 18], S = SUN_DIR, KX = S.x / S.y, KZ = S.z / S.y;
const cv = (v, t, key) => uniform(v, t).onObjectUpdate(({ object }, self) => object.userData[key] ?? self.value);
export let canopyTex = null;
export const Canopy = { on: false };

export function buildCanopy(renderer, inst, fixed, { size = 2048, lod = 1 } = {}) {
  const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(); let tris = 0; const geos = [];
  const make = (buf, n, leaf) => {
    const m = new THREE.NodeMaterial(); m.name = 'canopee'; m.side = THREE.DoubleSide; m.depthTest = m.depthWrite = false; m.forceSinglePass = true; m.blending = THREE.CustomBlending; m.blendEquation = m.blendEquationAlpha = THREE.MaxEquation; m.blendSrc = m.blendDst = m.blendSrcAlpha = m.blendDstAlpha = THREE.OneFactor; m.transparent = true;
    const O = { min: cv(new THREE.Vector3(), 'vec3', 'min'), ext: cv(new THREE.Vector3(), 'vec3', 'ext'), uvq: cv(new THREE.Vector4(), 'vec4', 'uvq'), layer: cv(0, 'int', 'layer') };
    const vH = varyingProperty('float', 'cH'), vQ = varyingProperty('vec2', 'cQ'), vK = varyingProperty('float', 'cK');
    m.vertexNode = Fn(() => {
      const a = buf.element(instanceIndex.mul(2)).toVar(), b = buf.element(instanceIndex.mul(2).add(1)).toVar();
      const pl = attribute('position', 'vec4').xyz.mul(O.ext).add(O.min).mul(a.w), c = cos(b.x), s = sin(b.x), up = vec3(b.y, sqrt(max(float(1).sub(b.y.mul(b.y)).sub(b.z.mul(b.z)), .05)), b.z).toVar();
      const r = vec3(pl.x.mul(c).add(pl.z.mul(s)), pl.y, pl.z.mul(c).sub(pl.x.mul(s))).toVar(), tx = normalize(vec3(up.y, up.x.negate(), 0)), tz = cross(tx, up);
      const P = a.xyz.add(tx.mul(r.x)).add(up.mul(r.y)).add(tz.mul(r.z)).toVar(); vH.assign(P.y.sub(b.w));
      // trouées cohérentes le long du soleil (mêmes colonnes à toutes les hauteurs) : ce sont elles qui sculptent les rais
      if (leaf) { const g = P.xz.sub(vec2(KX, KZ).mul(P.y)), z1 = texture(T.noise, g.div(40)).level(0), z2 = texture(T.noise, g.div(10)).level(1), open = smoothstep(.44, .60, z1.r.mul(.55).add(z2.r.mul(.45))), keep = mix(float(DENS[0]), float(DENS[1]), open); vK.assign(select(fract(attribute('color', 'vec4').b.mul(57.31).add(a.x.mul(.37)).add(a.z.mul(.71))).lessThan(keep), 1, 0)); } vQ.assign(attribute('uv', 'vec2').mul(O.uvq.zw).add(O.uvq.xy));
      return vec4(P.x.sub(P.y.mul(KX)).div(L).mul(2).sub(1), float(1).sub(P.z.sub(P.y.mul(KZ)).div(L).mul(2)), .5, 1);
    })();
    const out = k => Fn(() => { const cov = leaf ? saturate(texture(T.leafC, vQ).depth(O.layer).a.sub(.18).mul(1.7)).mul(step(.5, vK)) : float(1), h = vH, lo = [0, ...TOP], f = i => step(lo[i], h).mul(step(h, lo[i + 1])).mul(cov); return vec4(f(k * 3), f(k * 3 + 1), k < 2 ? f(k * 3 + 2) : float(0), 1); })();   // l'alpha des cibles 2+ est effacé à 1 : on ne s'en sert pas
    m.fragmentNode = mrt({ t0: out(0), t1: out(1), t2: out(2) }); return m;
  };
  inst.kinds.forEach((k, id) => {
    if (!k.tree || k.h < 3) return; const list = [];
    for (const f of fixed) if (f.k === id) for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {   // copies toriques utiles
      const x = f.x + i * L, z = f.z + j * L, R = k.r * f.s + 1, h = f.y + k.h * f.s, x0 = Math.min(x, x - h * KX) - R, x1 = Math.max(x, x - h * KX) + R, z0 = Math.min(z, z - h * KZ) - R, z1 = Math.max(z, z - h * KZ) + R;
      if (x1 > 0 && x0 < L && z1 > 0 && z0 < L) list.push(x, f.y, z, f.s, f.yaw, f.nx, f.nz, f.y);
    }
    const n = list.length / 8; if (!n) return; const buf = storage(new THREE.StorageBufferAttribute(new Float32Array(list), 4), 'vec4', n * 2).toReadOnly();
    k.parts.forEach((p, pi) => {
      const M = p.meshes[lod] || p.meshes[2] || p.meshes[0]; if (!M) return; const g = new THREE.InstancedBufferGeometry(); for (const [q, a] of Object.entries(M.geometry.attributes)) if (q === 'position' || q === 'uv' || (q === 'color' && pi === 1)) g.setAttribute(q, a); g.setIndex(M.geometry.index); g.instanceCount = n; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
      const o = new THREE.Mesh(g, make(buf, n, pi === 1)); o.frustumCulled = false; o.userData = { min: new THREE.Vector3(...M.min), ext: new THREE.Vector3(...M.ext), uvq: new THREE.Vector4(...M.uvMin, ...M.uvExt), layer: p.layer || 0 }; scene.add(o); geos.push(o); tris += n * M.geometry.index.count / 3;
    });
  });
  const o = { depthBuffer: false, format: THREE.RGBAFormat, type: THREE.UnsignedByteType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping };
  const sl = new THREE.RenderTarget(size, size, { ...o, count: 3 }); sl.textures.forEach((t, i) => { t.name = 't' + i; t.wrapS = t.wrapT = THREE.RepeatWrapping; });
  const c0 = new THREE.Color(0, 0, 0); renderer.setClearColor(c0, 0); renderer.setRenderTarget(sl); renderer.render(scene, cam);
  // transmittance vers le disque solaire à 4 hauteurs de récepteur
  const rt = new THREE.RenderTarget(size, size, { ...o, minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true }); rt.texture.wrapS = rt.texture.wrapT = THREE.RepeatWrapping; rt.texture.anisotropy = 4;
  const az = new THREE.Vector2(S.x, S.z).normalize(), N = 10, disc = uniformArray(Array.from({ length: N }, (_, i) => { const r = Math.sqrt((i + .5) / N), a = i * 2.399963, u = Math.cos(a) * r / S.y, v = Math.sin(a) * r; return new THREE.Vector2((u * az.x - v * az.y) / L, (u * az.y + v * az.x) / L); }), 'vec2');
  const SL = sl.textures.map(t => texture(t)), m = new THREE.NodeMaterial(); m.depthTest = m.depthWrite = false;
  m.fragmentNode = Fn(() => {
    const q = uv(), res = [];
    for (const h of REC) { const t = float(1).toVar();
      for (let j = 0; j < 8; j++) { const lo = j ? TOP[j - 1] : 0; if (lo < h - .1) continue; const r = .00465 * Math.max((lo + TOP[j]) / 2 - h, .3) / S.y, s = float(0).toVar();
        Loop({ start: int(0), end: int(N) }, ({ i }) => { s.addAssign(SL[Math.floor(j / 3)].sample(q.add(disc.element(i).mul(r))).level(0)['xyz'[j % 3]]); }); t.mulAssign(float(1).sub(s.div(N).mul(j ? .97 : 1))); }
      res.push(t); }
    return vec4(...res);
  })();
  const quad = new THREE.QuadMesh(m); renderer.setRenderTarget(rt); quad.render(renderer); renderer.setRenderTarget(null);
  geos.forEach(g => g.material.dispose()); sl.dispose(); m.dispose(); canopyTex = rt.texture; Canopy.on = true; Canopy.rt = rt; return { tris };
}
// balancement commun aux taches et aux rais
const Q = 2 * Math.PI / L, uvOf = p => { const s = sin(U.time.mul(1.45).add(p.x.mul(5 * Q)).add(p.z.mul(4 * Q))).mul(.6).add(sin(U.time.mul(3.4365).add(p.x.mul(13 * Q)).add(p.z.mul(23 * Q))).mul(.4)); return p.xz.sub(vec2(KX, KZ).mul(p.y)).add(U.windDir.mul(s.mul(U.wind.mul(.32).add(.02)))).div(L); };
const at = (p, lod) => texture(canopyTex, uvOf(p)).level(lod);
// up : 1 pour ce qui figure dans la carte (troncs, houppiers) -> ne considère que les tranches au-dessus
export const canopy = (p, up = 0, lod = 0, gy = null) => { const t = at(p, float(lod)).toVar(), h = p.y.sub(gy || terrainH(p.xz)).toVar();
  const a = mix(up ? t.y : mix(t.x, t.y, smoothstep(.8, 2.4, h)), t.z, up ? smoothstep(2, 3, h) : smoothstep(2.6, 7.5, h)); return mix(mix(a, t.w, up ? smoothstep(6.8, 8, h) : smoothstep(8, 17, h)), float(1), smoothstep(18, 27, h)); };
