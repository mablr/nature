// Uniforms partagés, chargement de textures, données du monde (relief torique 160 m).
import * as THREE from 'three/webgpu';
import { uniform, uniformArray, texture, texture3D, Fn, vec2, vec3, vec4, float, uint, fract, sin, dot, floor, mix, screenCoordinate, normalize, renderGroup } from 'three/tsl';

export const L = 160;
const u = (v, t) => uniform(v, t).setGroup(renderGroup);
const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

export const SUN_DIR = V3(0.80, 0.47, 0.34).normalize();

export const U = {
  time: u(0), dt: u(0.016), frame: u(0), res: u(new THREE.Vector2(1, 1)),
  viewProj: u(new THREE.Matrix4()), prevViewProj: u(new THREE.Matrix4()),       // sans jitter
  viewProjJ: u(new THREE.Matrix4()),                                             // avec jitter (caméra courante de la passe)
  invViewProjJ: u(new THREE.Matrix4()), view: u(new THREE.Matrix4()),
  camPos: u(V3()), prevCamPos: u(V3()), camFwd: u(V3(0, 0, -1)), near: u(0.1), far: u(600),
  // lumière
  sunDir: u(SUN_DIR.clone()), sunColor: u(V3()), skyColor: u(V3(1, 1, 1)), envMix: u(0), envGain: u(new THREE.Vector2(1, 1)),
  sh: uniformArray(Array.from({ length: 9 }, () => new THREE.Vector4()), 'vec4').setGroup(renderGroup),
  flash: u(0), flashDir: u(V3(0.3, 0.9, -0.2)),
  shadowNear: u(new THREE.Matrix4()), shadowFar: u(new THREE.Matrix4()), shadowOn: u(0), shadowTexel: u(new THREE.Vector2(0.02, 0.08)),
  // météo
  wet: u(0.6), rain: u(0), fog: u(0.02), fogLow: u(0.03), fogTint: u(V3(1, 1, 1)), puddle: u(0.7), drip: u(0), snow: u(0),
  wind: u(0.25), gustT: u(0), gustP: u(0), windDir: u(new THREE.Vector2(0.86, 0.5)), timePrev: u(0), windPrev: u(0.25),
  cloud: u(-1), dscale: u(1),
  player: u(new THREE.Vector4(0, 0, 0, 0)),
  reflVP: u(new THREE.Matrix4()), reflY: u(0), reflOn: u(0), hitT: u(0), hitP: u(0),
  lodScale: u(1), pxK: u(1), exposure: u(1),
};

// ---- lecture de pixels exacte (sans prémultiplication) ----
let _dev = null; export const setDevice = d => { _dev = d; };
export const get = async (u, t = 'blob', n = 4) => { const nom = u.split('/').pop(); for (let i = 0; ; i++) { let err, fin = false; try { const r = await fetch(u); if (r.ok) return await r[t](); err = new Error(nom + ' introuvable (' + r.status + ')'); fin = r.status < 500 && r.status !== 408 && r.status !== 429; } catch (e) { err = new Error('réseau interrompu (' + nom + ')'); } if (fin || i >= n - 1) throw err; await new Promise(f => setTimeout(f, 400 * 2 ** i)); } };
export async function loadBitmap(url, size) {
  const b = await get(url);
  const o = { premultiplyAlpha: 'none', colorSpaceConversion: 'none', imageOrientation: 'flipY' };
  if (size) { o.resizeWidth = size; o.resizeHeight = size; o.resizeQuality = 'high'; }
  return createImageBitmap(b, o);
}
export async function readPixels(bmp) {
  const w = bmp.width, h = bmp.height, bpr = Math.ceil(w * 4 / 256) * 256;
  const t = _dev.createTexture({ size: [w, h], format: 'rgba8unorm', usage: GPUTextureUsage.COPY_DST | GPUTextureUsage.COPY_SRC | GPUTextureUsage.RENDER_ATTACHMENT });
  _dev.queue.copyExternalImageToTexture({ source: bmp }, { texture: t, premultipliedAlpha: false }, [w, h]);
  const buf = _dev.createBuffer({ size: bpr * h, usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ });
  const e = _dev.createCommandEncoder(); e.copyTextureToBuffer({ texture: t }, { buffer: buf, bytesPerRow: bpr }, [w, h]); _dev.queue.submit([e.finish()]);
  await buf.mapAsync(GPUMapMode.READ);
  const src = new Uint8Array(buf.getMappedRange()); let out;
  if (bpr === w * 4) out = src.slice(); else { out = new Uint8Array(w * h * 4); for (let y = 0; y < h; y++) out.set(src.subarray(y * bpr, y * bpr + w * 4), y * w * 4); }
  buf.unmap(); buf.destroy(); t.destroy(); return out;
}
const setup = (t, srgb, wrap, aniso) => { t.wrapS = t.wrapT = wrap; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.needsUpdate = true; return t; };
export async function tex2D(url, { srgb = false, wrap = THREE.RepeatWrapping, aniso = 4, mips = true } = {}) {
  const b = await loadBitmap(url), px = await readPixels(b);
  const t = setup(new THREE.DataTexture(px, b.width, b.height, THREE.RGBAFormat), srgb, wrap, aniso);
  if (!mips) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; } b.close(); return t;
}
// Tableau de textures : toutes les couches ramenées à `size`
export async function texArray(urls, size, { srgb = false, wrap = THREE.RepeatWrapping, aniso = 8, onFile } = {}) {
  const data = new Uint8Array(size * size * 4 * urls.length).fill(128);
  await Promise.all(urls.map(async (url, i) => {
    const b = await loadBitmap(url, size); data.set(await readPixels(b), i * size * size * 4); b.close(); onFile && onFile();
  }));
  const t = setup(new THREE.DataArrayTexture(data, size, size, urls.length), srgb, wrap, aniso);
  t.onUpdate = () => { t.image.data = null; t.onUpdate = null; };
  return t;
}
export const tableau = async url => { const b = await createImageBitmap(await get(url), { colorSpaceConversion: 'none' }); const w = b.width, h = b.height, d = await readPixels(b); b.close(); return { w, h, d }; };

// ---- monde ----
export const World = { h: null, N: 0, water: null, mask: null };
export async function loadWorld(base) {
  const [H, M, J, F] = await Promise.all([tableau(base + 'world/height.png'), tableau(base + 'world/mask.png'), get(base + 'world/layout.json', 'json'), tableau(base + 'tex/noise_fog.png').catch(() => null)]);
  const N = H.w, n2 = N * N, h = new Float32Array(n2), w = new Float32Array(n2);
  for (let i = 0; i < n2; i++) { h[i] = -6 + (H.d[i * 4] * 256 + H.d[i * 4 + 1]) * 24 / 65535; w[i] = H.d[i * 4 + 2] / 255 * 0.12; }
  Object.assign(World, { h, N, water: w, mask: M.d, layout: J });
  // RGBA16F : hauteur haute + basse (précision), dérivées ; second : eau, masques
  const a = new Uint16Array(n2 * 4), toH = THREE.DataUtils.toHalfFloat, s = N / L / 2;
  for (let z = 0; z < N; z++) for (let x = 0; x < N; x++) {
    const i = z * N + x, hi = Math.round(h[i] * 32) / 32;
    a[i * 4] = toH(hi); a[i * 4 + 1] = toH(h[i] - hi);
    a[i * 4 + 2] = toH((h[z * N + (x + 1) % N] - h[z * N + (x + N - 1) % N]) * s); a[i * 4 + 3] = toH((h[((z + 1) % N) * N + x] - h[((z + N - 1) % N) * N + x]) * s);
  }
  const ht = new THREE.DataTexture(a, N, N, THREE.RGBAFormat, THREE.HalfFloatType);
  ht.wrapS = ht.wrapT = THREE.RepeatWrapping; ht.minFilter = ht.magFilter = THREE.LinearFilter; ht.needsUpdate = true;
  const md = new Uint8Array(n2 * 4); for (let i = 0; i < n2; i++) { md[i * 4] = M.d[i * 4]; md[i * 4 + 1] = M.d[i * 4 + 1]; md[i * 4 + 2] = M.d[i * 4 + 2]; md[i * 4 + 3] = H.d[i * 4 + 2]; }
  { const s1 = new Float32Array(n2), K = [1, 4, 6, 4, 1], W = N - 1; /* rives adoucies : la carte passe de 0 à 60 en un texel */ for (let z = 0; z < N; z++) for (let x = 0; x < N; x++) { let a = 0; for (let k = 0; k < 5; k++) a += K[k] * md[(z * N + (x + k - 2 & W)) * 4 + 3]; s1[z * N + x] = a / 16; } for (let z = 0; z < N; z++) for (let x = 0; x < N; x++) { let a = 0; for (let k = 0; k < 5; k++) a += K[k] * s1[(z + k - 2 & W) * N + x]; md[(z * N + x) * 4 + 3] = Math.min(255, Math.round(a / 16 * 1.3)); } }
  const mt = new THREE.DataTexture(md, N, N, THREE.RGBAFormat); mt.wrapS = mt.wrapT = THREE.RepeatWrapping; mt.minFilter = mt.magFilter = THREE.LinearFilter; mt.needsUpdate = true;
  World.heightTex = ht; World.maskTex = mt;
  // volume de lumière cuit (80x20x80) : atlas PNG 80 x (80*20) x 2
  const V = await tableau(base + 'world/lightvol.png'), nx = 80, ny = 20, nz = 80, vol = k => {
    const d = new Uint8Array(nx * ny * nz * 4);
    for (let y = 0; y < ny; y++) for (let z = 0; z < nz; z++) for (let x = 0; x < nx; x++) { const o = ((y * nz + z) * V.w + x + k * nx) * 4, i = ((z * ny + y) * nx + x) * 4; d[i] = V.d[o]; d[i + 1] = V.d[o + 1]; d[i + 2] = V.d[o + 2]; d[i + 3] = 255; }
    const t = new THREE.Data3DTexture(d, nx, ny, nz); t.format = THREE.RGBAFormat; t.minFilter = t.magFilter = THREE.LinearFilter; t.wrapS = t.wrapR = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping; t.needsUpdate = true; return t; };
  World.volA = vol(0); World.volB = vol(1);
  // bruit de brume 64³ depuis l'atlas 8x8
  const fd = new Uint8Array(64 ** 3 * 4);
  if (F) for (let z = 0; z < 64; z++) for (let y = 0; y < 64; y++) for (let x = 0; x < 64; x++) { const o = (((z >> 3) * 64 + y) * F.w + (z & 7) * 64 + x) * 4, i = ((z * 64 + y) * 64 + x) * 4; for (let k = 0; k < 4; k++) fd[i + k] = F.d[o + k]; }
  const ft = new THREE.Data3DTexture(fd, 64, 64, 64); ft.format = THREE.RGBAFormat; ft.minFilter = ft.magFilter = THREE.LinearFilter; ft.wrapS = ft.wrapT = ft.wrapR = THREE.RepeatWrapping; ft.needsUpdate = true; World.fogTex = ft;
  World.foot = new Uint8Array(n2).fill(255); const pt = World.footTex = new THREE.DataTexture(World.foot, N, N, THREE.RedFormat); pt.wrapS = pt.wrapT = THREE.RepeatWrapping; pt.minFilter = pt.magFilter = THREE.LinearFilter; pt.needsUpdate = true; // ombre de contact au pied des troncs, remplie par assets.js
  return World;
}
const samp = (arr, x, z, st = 1, o = 0) => {
  const N = World.N, fx = ((x / L * N - 0.5) % N + N) % N, fz = ((z / L * N - 0.5) % N + N) % N, x0 = Math.floor(fx) % N, z0 = Math.floor(fz) % N, x1 = (x0 + 1) % N, z1 = (z0 + 1) % N, a = fx - Math.floor(fx), b = fz - Math.floor(fz);
  const g = (X, Z) => arr[(Z * N + X) * st + o]; return (g(x0, z0) * (1 - a) + g(x1, z0) * a) * (1 - b) + (g(x0, z1) * (1 - a) + g(x1, z1) * a) * b;
};
export const heightAt = (x, z) => samp(World.h, x, z);
export const maskAt = (x, z, c) => samp(World.mask, x, z, 4, c) / 255;
export const waterAt = (x, z) => samp(World.water, x, z);

// ---- fonctions TSL communes ----
export const T = {};  // textures (remplies par assets.js)
export const heightRaw = xz => texture(World.heightTex, xz.div(L)).level(0);
export const terrainH = xz => { const t = heightRaw(xz); return t.x.add(t.y); };
export const terrainN = xz => { const t = heightRaw(xz); return normalize(vec3(t.z.negate(), 1, t.w.negate())); };
export const maskTex = xz => texture(World.maskTex, xz.div(L)).level(0);
export const hash12 = Fn(([p]) => { const p3 = fract(vec3(p.x, p.y, p.x).mul(0.1031)).toVar(); p3.addAssign(dot(p3, p3.yzx.add(33.33))); return fract(p3.x.add(p3.y).mul(p3.z)); });
export const hash42 = Fn(([p]) => { const p4 = fract(vec4(p.x, p.y, p.x, p.y).mul(vec4(.1031, .1030, .0973, .1099))).toVar(); p4.addAssign(dot(p4, p4.wzxy.add(33.33))); return fract(p4.xxyz.add(p4.yzzw).mul(p4.zywx)); });
// bruit de Jimenez animé (convergence TAA)
export const ign = Fn(([p, k]) => { const f = U.frame.mod(64).add(k); const q = p.add(f.mul(5.588238)); return fract(float(52.9829189).mul(fract(dot(q, vec2(0.06711056, 0.00583715))))); });
export const blue = (k = 0) => T.blue ? fract(texture(T.blue, screenCoordinate.xy.div(128)).level(0).r.add(U.frame.mod(64).add(k * 17).mul(0.61803399))) : ign(screenCoordinate.xy, float(k));

// Gouttes de canopée : même hasard pour la goutte qui tombe et pour l'anneau qu'elle fait en touchant l'eau. Cellules de 1 m (monde torique).
export const DRIP = 1;
export const dripEvent = (cell, back) => { const c = cell.mod(L / DRIP), h = hash42(c.mul(1.31).add(7.7)).toVar(), per = mix(1.5, 4.6, h.x).toVar(), ph = U.time.div(per).add(h.y.mul(9)).toVar(), k = floor(ph).sub(back), r = hash42(c.add(vec2(k.mul(.713), k.mul(1.117)))).toVar();
  return { xz: cell.add(r.xy.mul(.5).add(.25)).mul(DRIP), age: fract(ph).mul(per), left: float(1).sub(fract(ph)).mul(per), on: r.w.lessThan(U.drip.mul(.62)), big: r.z }; };
