// Vent hiérarchique : rafales qui traversent la forêt, balancement du tronc, branches, frémissement des feuilles
import { Fn, vec2, vec3, vec4, float, sin, cos, texture, dot, mix, smoothstep, pow, max, saturate, length, normalize, fract, floor, step, exp, min } from 'three/tsl';
import { U, T, L } from './core.js';
// intensité locale 0..~1.6 au temps t (phase de gust intégrée côté CPU : gustT)
export const gustAt = (xz, gt, w) => {
  const a = texture(T.noise, xz.sub(U.windDir.mul(gt)).div(80)).level(0).r, b = texture(T.noise, xz.sub(U.windDir.mul(gt.mul(1.35))).div(26.666).add(.37)).level(0).r;
  return w.mul(smoothstep(0.25, 0.85, a.mul(.68).add(b.mul(.32))).mul(1.35).add(0.18));
};
/* P monde avant vent, O pied, h hauteur au-dessus du pied, H hauteur totale, g poids branche, ph phase, fl flottement, N normale, flex souplesse */
export const windOffset = Fn(([P, O, H, g, ph, fl, N, t, gt, w, flex, ht]) => {
  const Om = O.xz.mod(L), Ot = vec3(Om.x, O.y, Om.y).toVar();   // phases tirées de la position dans la tuile : rien ne saute au bouclage
  const h = max(P.y.sub(O.y), 0), k = h.div(H), under = saturate(float(1).sub(P.y.sub(O.y).add(0).div(24))), s = gustAt(O.xz, gt, w).toVar();
  const wd = vec3(U.windDir.x, 0, U.windDir.y), sd = vec3(U.windDir.y.negate(), 0, U.windDir.x);
  const seed = dot(Om, vec2(1.71, 2.37));
  const f0 = float(6.0).div(H.add(3)).add(0.18).mul(6.2832);                          // fréquence propre ~ 1/H
  const sway = sin(t.mul(f0).add(seed)).mul(.55).add(sin(t.mul(f0.mul(1.63)).add(seed.mul(1.7))).mul(.25)).add(.55);
  const o = wd.mul(sway).add(sd.mul(cos(t.mul(f0.mul(.83)).add(seed)).mul(.35))).mul(k.mul(k)).mul(s).mul(H.mul(0.021)).mul(flex).toVar();
  // la rafale descend de la cime vers le sol : retard et atténuation
  const lag = under.mul(mix(float(6), float(2), saturate(w))), s2 = gustAt(P.xz, gt.sub(lag), w).mul(mix(float(1), float(.34), under)).toVar();
  const bp = t.mul(fract(seed.mul(.31)).mul(1.1).add(2.0)).add(ph.mul(12.6)).add(seed);   // même fréquence pour tout l'arbre : une feuille ne quitte jamais sa branche
  o.addAssign(vec3(sin(bp).mul(.6), sin(bp.mul(1.27).add(1.3)), cos(bp.mul(.91)).mul(.6)).mul(g.mul(g)).mul(s2).mul(H.mul(.006).add(.05)).mul(flex));
  const q = t.mul(ph.mul(9).add(19)).add(ph.mul(91)).add(dot(P.sub(O).add(Ot), vec3(3.1, 2.3, 2.9)));
  // au-delà de ~20 m le frémissement passe sous le pixel : il ne ferait que scintiller, on l'éteint
  const pres = smoothstep(34, 12, length(P.sub(U.camPos)).mul(U.pxK)).toVar();
  // frémissement intermittent : seule une fraction des feuilles bouge à la fois ; la pluie les frappe
  const e = t.div(1.7).add(ph.mul(17)).add(dot(floor(Ot.mul(9)), vec3(.37, .73, .19))), rn = fract(sin(floor(e).mul(12.9898).add(ph.mul(78.2))).mul(43758.5)), pr = saturate(s2.mul(.85).add(.05)), en = smoothstep(0, .2, fract(e)).mul(smoothstep(1, .7, fract(e))).mul(step(rn, pr));
  const hitT = fract(ht.add(ph.mul(13)).add(dot(floor(Ot.mul(11)), vec3(.71, .13, .53)))), z = hitT.div(U.rain.mul(.32).add(U.drip.mul(.05)).add(.004)), hit = exp(z.mul(-5)).mul(sin(z.mul(38))).mul(min(U.rain.add(U.drip), 1)).toVar();
  o.addAssign(vec3(0, hit.mul(fl).mul(-.018).mul(pres), 0));
  o.addAssign(N.mul(sin(q)).add(vec3(cos(q.mul(1.31)), sin(q.mul(.77)), sin(q.mul(1.11))).mul(.5)).mul(fl).mul(en).mul(s2.mul(.8).add(.2)).mul(0.02).mul(pres));
  return o;
});
