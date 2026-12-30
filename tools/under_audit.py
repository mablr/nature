"""Audit numerique des fichiers publies : couverture projetee (dessus / cote), teinte moyenne visible, AO, coherence normales / faces par LOD."""
import json, sys, os, numpy as np
from under_render import decode, ROOT
from PIL import Image
def s2l(c): return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
X = json.load(open(ROOT+'/assets/props/props_sousbois.json')); names = [n for n in X if len(sys.argv) < 2 or any(n.startswith(a) for a in sys.argv[1:])]; J = decode(names); T = {}
def tex(t):
    if t not in T: T[t] = (np.asarray(Image.open(f'{ROOT}/assets/tex/{t}_c.webp').convert('RGBA'))/255., np.asarray(Image.open(f'{ROOT}/assets/tex/{t}_n.webp').convert('RGBA'))/255.)
    return T[t]
for n in names:
    c, nn = tex(X[n]['tex']); h, w = c.shape[:2]; ref = None; R = X[n]['radius']; H = X[n]['height']
    for l in range(3):
        j = J[f'{n}_L{l}']; P, N, U, C = (np.array(j[k]).reshape(-1, d) for k, d in (('pos', 3), ('nor', 3), ('uv', 2), ('col', 4))); I = np.array(j['idx']).reshape(-1, 3)
        f = np.cross(P[I[:, 1]]-P[I[:, 0]], P[I[:, 2]]-P[I[:, 0]]); A = np.linalg.norm(f, axis=1)/2; inv = ((f*N[I].mean(1)).sum(1) < 0).mean(); deg = (A < 1e-9).mean(); r = np.random.default_rng(0); K = 260000; t = r.choice(len(I), K, p=A/A.sum()); a, b = r.random((2, K)); k = a+b > 1; a[k], b[k] = 1-a[k], 1-b[k]; W = np.stack([1-a-b, a, b], 1)
        mix = lambda V: (V[I[t]]*W[..., None]).sum(1); p, u, q = mix(P), mix(U), mix(C); x = (u[:, 0]*w).astype(int).clip(0, w-1); y = ((1-u[:, 1])*h).astype(int).clip(0, h-1); s = c[y, x]; ok = s[:, 3] > .45; g = max(R, H)/110
        up = np.abs(mix(N)[:, 1]); res = []
        for ax, dep in (((0, 2), 1), ((0, 1), 2), ((2, 1), 0)):
            pp, ss, dd, ao = p[ok], s[ok], p[ok][:, dep], q[ok][:, 0]; G = np.floor(pp[:, ax]/g).astype(int); key = G[:, 0]*100003+G[:, 1]; o = np.lexsort((-dd, key)); key = key[o]; fi = np.r_[True, key[1:] != key[:-1]]; m = pp[o][fi][:, 1] > .003 if dep == 1 else pp[o][fi][:, 1] > .0; sel = o[fi][m]; res.append((m.sum()*g*g, (s2l(ss[sel, :3])*ao[sel, None]).mean(0)))
        rr = nn[y[ok], x[ok], 2].mean(); cur = [z[0] for z in res]; cm = np.mean([z[1] for z in res], 0); L = cm@[.2126, .7152, .0722]
        if l == 0: ref = cur, L
        print(f'{n if l == 0 else "":17s} L{l} {len(I):5d}t  couv dessus {cur[0]/ref[0][0]:.2f} cotes {cur[1]/ref[0][1]:.2f} {cur[2]/ref[0][2]:.2f} | lum x{L/ref[1]:.2f} rvb {cm[0]:.3f} {cm[1]:.3f} {cm[2]:.3f} rug {rr:.2f} | alpha util {ok.mean():.2f} AO {C[:,0].min():.2f}-{C[:,0].max():.2f} moy {q[:,0].mean():.2f} V {C[:,1].max():.2f} F {C[:,3].max():.2f} inv {inv:.2f} deg {deg:.2f} ymin {P[:,1].min():.3f} r {np.hypot(P[:,0],P[:,2]).max():.2f}')
