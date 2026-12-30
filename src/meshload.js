import * as THREE from 'three/webgpu';
import { MeshoptDecoder as D } from 'three/addons/libs/meshopt_decoder.module.js';
import { get } from './core.js';
const b64 = s => Uint8Array.fromBase64 ? Uint8Array.fromBase64(s) : Uint8Array.from(atob(s), c => c.charCodeAt(0));
// normales nulles après simplification : recalculées depuis les faces voisines (sinon NaN dans l'éclairage)
const repair = (g, m) => {
  const n = g.attributes.normal.array, p = g.attributes.position.array, ix = g.index.array, bad = new Map(), e = m.ext;
  for (let i = 0; i < n.length; i += 4) if (n[i] * n[i] + n[i + 1] * n[i + 1] + n[i + 2] * n[i + 2] < 1600) bad.set(i / 4, [0, 0, 0]);
  if (!bad.size) return;
  const P = i => [p[i * 4] * e[0], p[i * 4 + 1] * e[1], p[i * 4 + 2] * e[2]];
  for (let t = 0; t < ix.length; t += 3) { const v = [ix[t], ix[t + 1], ix[t + 2]]; if (!v.some(i => bad.has(i))) continue; const [a, b, c] = v.map(P), u = b.map((x, k) => x - a[k]), w = c.map((x, k) => x - a[k]), f = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]; for (const i of v) { const q = bad.get(i); if (q) for (let k = 0; k < 3; k++) q[k] += f[k]; } }
  for (const [i, q] of bad) { const l = Math.hypot(...q) || 0; const r = l > 0 ? q.map(x => x / l) : [0, 1, 0]; for (let k = 0; k < 3; k++) n[i * 4 + k] = Math.round(r[k] * 127); }
};
// Renvoie { nom: {geometry, min, ext, uvMin, uvExt, tris, meta} } ; positions/uv restent quantifiées (déquantifiées dans le vertex shader)
export async function loadMeshes(url) {
  await D.ready;
  const J = await get(url, 'json'), out = {};
  for (const [name, m] of Object.entries(J.meshes)) {
    const dec = (s, n, st, mode) => { const o = new Uint8Array(n * st); D.decodeGltfBuffer(o, n, st, b64(s), mode); return o.buffer; };
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Uint16Array(dec(m.p, m.nv, 8, 'ATTRIBUTES')), 4, true));
    g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(dec(m.n, m.nv, 4, 'ATTRIBUTES')), 4, true));
    g.setAttribute('uv', new THREE.BufferAttribute(new Uint16Array(dec(m.u, m.nv, 4, 'ATTRIBUTES')), 2, true));
    g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(dec(m.c, m.nv, 4, 'ATTRIBUTES')), 4, true));
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(dec(m.i, m.ni, 4, 'TRIANGLES')), 1));
    repair(g, m);
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
    out[name] = { name, geometry: g, min: m.min, ext: m.ext, uvMin: m.uvMin, uvExt: m.uvExt, tris: m.ni / 3, meta: m.meta || {} };
  }
  return out;
}
