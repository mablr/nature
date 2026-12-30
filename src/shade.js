// Modèle d'éclairage maison : soleil + ombres 2 cascades, ciel SH occulté par le volume cuit, canopée translucide, spéculaire du ciel, mouillage.
import * as THREE from 'three/webgpu';
import { Fn, If, Loop, vec2, vec3, vec4, float, int, ivec2, mat3, texture, texture3D, dot, cross, normalize, reflect, mix, max, min, abs, clamp, saturate, smoothstep, step, pow, exp, exp2, sqrt, length, sin, cos, atan, acos, sign, select, dFdx, dFdy, fwidth, uv, textureLoad, equirectUV, positionWorld, varying, Discard, frontFacing, screenCoordinate, mrt, output } from 'three/tsl';
import { U, T, World, L, blue, ign } from './core.js';
import { canopy } from './canopy.js';

export const SHADOW_N = 2048;
export const makeShadowTarget = () => {
  const rt = new THREE.RenderTarget(SHADOW_N, SHADOW_N, { depthBuffer: true, count: 1, format: THREE.RedFormat, type: THREE.UnsignedByteType, generateMipmaps: false });
  rt.depthTexture = new THREE.DepthTexture(SHADOW_N, SHADOW_N, THREE.FloatType); rt.depthTexture.minFilter = rt.depthTexture.magFilter = THREE.NearestFilter; return rt;
};
export const shadowRT = [makeShadowTarget()];

const toSh = (m, p) => { const q = m.mul(vec4(p, 1)); return vec3(q.x.mul(.5).add(.5), q.y.mul(-.5).add(.5), q.z); };
export const volUVW = p => vec3(p.x.div(L), p.y.add(1).div(40).clamp(0.026, 0.974), p.z.div(L));
export const volB = p => texture3D(World.volB, volUVW(p)).level(0);
export const volA = p => texture3D(World.volA, volUVW(p)).level(0);

// Ombre du soleil : carte de canopée partout, cascade proche pour troncs, sous-bois et relief fin
export const sunShadow = (p, n, rot, up = 0) => Fn(() => {
  const res = canopy(p, up, clamp(length(p.sub(U.camPos)).div(55).log2(), 0, 3)).mul(cloudAt(p.xz)).toVar();
  If(U.shadowOn.greaterThan(0.5).and(res.greaterThan(.004)), () => {
    const a = toSh(U.shadowNear, p.add(n.mul(U.shadowTexel.x.mul(1.6)))).toVar(), inA = max(abs(a.x.sub(.5)), abs(a.y.sub(.5)));
    If(inA.lessThan(0.49), () => { const sn = smp0(a.sub(vec3(0, 0, 0.0005)), float(1.8), rot); res.mulAssign(mix(sn, 1, smoothstep(0.40, 0.49, inA))); });
  });
  return res;
})();
// pénombre physique : distance au bloqueur x diamètre apparent du soleil
export const cloudAt = xz => { const n = texture(T.noise, xz.sub(U.windDir.mul(U.time.mul(5))).div(160)).level(0).r; return smoothstep(U.cloud.sub(.10), U.cloud.add(.10), n); };
const mk = (which, wm) => Fn(([p, rmin, rot]) => {
  const s = float(0).toVar(), n = 7, bs = float(0).toVar(), bn = float(0).toVar(), wide = 0.16 / (wm / SHADOW_N) ;
  for (let i = 0; i < 5; i++) {
    const r = Math.sqrt((i + 0.5) / 5), a = i * 2.399963 + 1, c = ivec2(clamp(p.xy.mul(SHADOW_N).add(vec2(cos(rot.add(a)), sin(rot.add(a))).mul(wide * r)), 0, SHADOW_N - 1));
    const d = textureLoad(shadowRT[which].depthTexture, c, int(0)).x, b = step(d, p.z); bs.addAssign(d.mul(b)); bn.addAssign(b);
  }
  const rad = clamp(p.z.sub(bs.div(max(bn, 1))).mul(190 * .0047 / (wm / SHADOW_N)), rmin, wide * 1.3).toVar();
  for (let i = 0; i < n; i++) {
    const r = Math.sqrt((i + 0.5) / n), a = i * 2.399963;
    const o = vec2(cos(rot.add(a)), sin(rot.add(a))).mul(rad.mul(r));
    const c = ivec2(clamp(p.xy.mul(SHADOW_N).add(o), 0, SHADOW_N - 1));
    s.addAssign(step(p.z, textureLoad(shadowRT[which].depthTexture, c, int(0)).x));
  }
  return s.div(n);
});
const smp0 = mk(0, 30);

export const shIrr = n => {   // renvoie E/pi
  const c = i => U.sh.element(int(i)).xyz;
  const x = n.x, y = n.y, z = n.z;
  return max(vec3(0), c(0).mul(0.282095)
    .add(c(1).mul(y.mul(0.488603 * 2 / 3))).add(c(2).mul(z.mul(0.488603 * 2 / 3))).add(c(3).mul(x.mul(0.488603 * 2 / 3)))
    .add(c(4).mul(x.mul(y).mul(1.092548 / 4))).add(c(5).mul(y.mul(z).mul(1.092548 / 4))).add(c(6).mul(z.mul(z).mul(3).sub(1).mul(0.315392 / 4)))
    .add(c(7).mul(x.mul(z).mul(1.092548 / 4))).add(c(8).mul(x.mul(x).sub(y.mul(y)).mul(0.546274 / 4))));
};
export const dirToEquirect = d => vec2(atan(d.z, d.x).mul(1 / (2 * Math.PI)).add(0.5), acos(clamp(d.y, -1, 1)).mul(1 / Math.PI));
export const skyRadiance = Fn(([d, lod]) => {     // ciel floutable (mips)
  const q = dirToEquirect(vec3(d.x, max(d.y, 0.02), d.z));
  const a = T.skyA.sample(q).level(lod).rgb.mul(U.envGain.x), b = T.skyB.sample(q).level(lod).rgb.mul(U.envGain.y);
  return mix(a, b, U.envMix);
});
const envBRDF = (f0, rough, nv) => { const r = vec4(-1, -0.0275, -0.572, 0.022).mul(rough).add(vec4(1, 0.0425, 1.04, -0.04)); const a = min(r.x.mul(r.x), exp2(nv.mul(-9.28))).mul(r.x).add(r.y); const ab = vec2(-1.04, 1.04).mul(a).add(r.zw); return f0.mul(ab.x).add(ab.y); };

// lumière filtrée par les feuilles (canopée d'octobre : vert-ocre)
const LEAFT = vec3(0.30, 0.27, 0.075);
const GROUND = vec3(0.085, 0.060, 0.038);

/* s : {alb, N, Ng, rough, ao, trans(0..1), tcol, P, V, f0, fuzz} -> vec4(couleur, part ambiante) */
export const lit = s => {
  const N = s.N, V = s.V, P = s.P, dnx = dFdx(N), dny = dFdy(N), rough = pow(saturate(pow(clamp(s.rough, 0.045, 1), 4).add(min(dot(dnx, dnx).add(dot(dny, dny)).mul(.5), .18))), .25).toVar();
  const vb = volB(P).toVar(), va = volA(P).xyz.mul(2).sub(1).toVar();
  const vis = vb.r.mul(vb.r).toVar();
  const nv = max(dot(N, V), 0.02).toVar();
  const vd = n => saturate(dot(n, va).add(0.5)).mul(vis);
  const flash = vec3(0.75, 0.85, 1.0).mul(U.flash);
  // --- ambiant diffus
  const skyUp = shIrr(vec3(0, 1, 0)).toVar();
  const amb = n => shIrr(normalize(n.add(va))).add(flash.mul(0.7)).mul(vd(n))
    .add(LEAFT.mul(skyUp.add(flash.mul(.5))).mul(vis.oneMinus()).mul(0.42).mul(n.y.mul(.35).add(.65)))
    .add(GROUND.mul(skyUp).mul(vis.mul(.8).add(.25)).mul(n.y.oneMinus().mul(.5)))
    .add(GROUND.mul(U.sunColor).mul(vb.g.mul(vb.g)).mul(n.y.oneMinus().mul(.22)));
  const ao = s.ao;
  const aoC = mix(ao, float(1), s.alb.mul(ao.oneMinus()).mul(0.9));           // occlusion multi-rebonds teintée
  const A = amb(N).toVar();
  const diffA = A.mul(s.alb).mul(aoC).toVar();
  if (s.trans) diffA.addAssign(amb(N.negate()).mul(s.tcol || s.alb).mul(s.trans).mul(0.85).mul(ao));
  if (s.fuzz) diffA.addAssign(A.mul(s.alb).mul(pow(nv.oneMinus(), 3)).mul(s.fuzz).mul(ao));
  // --- spéculaire du ciel, occulté par la canopée
  const R = reflect(V.negate(), N).toVar();
  const f0 = s.f0 || vec3(0.04);
  const specOcc = saturate(pow(nv.add(ao), exp2(rough.mul(-16).sub(1))).sub(1).add(ao));
  const visR = saturate(dot(R, va).mul(1.15).add(0.42)).mul(vis).mul(step(-0.2, R.y).mul(.8).add(.2));
  const envC = skyRadiance(R, rough.mul(6.5).add(0.5)).add(flash).mul(visR).add(LEAFT.mul(skyUp).mul(0.10)).mul(smoothstep(-.1, .25, dot(R, s.Ng || N))).toVar();
  if (s.refl) envC.assign(mix(envC, s.refl.rgb, s.refl.a));
  const specA = envC.mul(envBRDF(f0, rough, nv)).mul(specOcc);
  // --- soleil
  const Lg = U.sunDir, nl = dot(N, Lg);
  const direct = vec3(0).toVar();
  If(U.sunColor.g.greaterThan(0.002), () => {
    const sh = sunShadow(P, s.Ng || N, s.rot, s.up || 0).toVar();
    If(sh.greaterThan(0.004), () => {
      const H = normalize(Lg.add(V)), nh = saturate(dot(N, H)), vh = saturate(dot(V, H)), a = rough.mul(rough), a2 = a.mul(a);
      const d = nh.mul(nh).mul(a2.sub(1)).add(1), D = a2.div(d.mul(d).mul(Math.PI)), k = a.mul(.5), nls = saturate(nl);
      const G = float(0.25).div(mix(nls, 1, k).mul(mix(nv, 1, k)));
      const F = f0.add(f0.oneMinus().mul(pow(vh.oneMinus(), 5)));
      const c = s.alb.mul(nls).mul(1 / Math.PI).add(F.mul(min(D.mul(G), 30).mul(nls)).mul(s.sk || (s.trans ? .16 : .5))).toVar();
      if (s.trans) { const back = saturate(nl.negate().mul(.92).add(.08)); c.addAssign((s.tcol || s.alb).mul(s.trans).mul(back).mul(mix(float(1), pow(saturate(dot(V, Lg.negate())), 4).mul(2.5), .3)).mul(1 / Math.PI)); }
      if (s.fuzz) c.addAssign(s.alb.mul(pow(nv.oneMinus(), 4).mul(s.fuzz).mul(.25)).mul(nls.mul(.5).add(.5)));
      direct.assign(c.mul(U.sunColor).mul(sh).mul(mix(ao, 1, .6)));
    });
  });
  const ambT = diffA.add(specA), tot = ambT.add(direct);
  const lum = vec3(.3, .6, .1);
  return vec4(tot, clamp(dot(ambT, lum).div(max(dot(tot, lum), 1e-5)), 0, 1));
};

// normale perturbée sans tangentes (dérivées écran)
export const bump = Fn(([N, P, tuv, nxy]) => {
  const dp1 = dFdx(P), dp2 = dFdy(P), d1 = dFdx(tuv), d2 = dFdy(tuv);
  const p1 = cross(dp2, N), p2 = cross(N, dp1);
  const Tt = p1.mul(d1.x).add(p2.mul(d2.x)), B = p1.mul(d1.y).add(p2.mul(d2.y));
  const im = max(dot(Tt, Tt), dot(B, B)).max(1e-20).inverseSqrt();
  const z = sqrt(max(float(1).sub(dot(nxy, nxy)), 0.05));
  return normalize(Tt.mul(im).mul(nxy.x).add(B.mul(im).mul(nxy.y)).add(N.mul(z)));
});
// eau sur les matières poreuses (Lagarde) : assombrit, lisse, film spéculaire
export const wetten = (alb, rough, wet, poro) => { const f = mix(float(1), float(.2), poro); return { alb: pow(max(alb, 1e-4), vec3(wet.mul(poro).mul(.10).add(1))).mul(mix(float(1), mix(float(1), f, .5), wet)), rough: float(1).sub(mix(float(1), float(1).sub(rough), mix(float(1), f, wet.mul(.5)))).mul(mix(float(1), float(.78), wet)) }; };
export const octaPack = n => n.mul(.5).add(.5);
