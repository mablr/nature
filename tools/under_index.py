"""assets/props/props_sousbois.json a partir des fichiers publies + verification des budgets."""
import json, os, subprocess, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = dict(feuille=(40, 8, 2), brindille=(200, 60, 12), faine=(250, 60, 20), gland=(250, 60, 20), pomme_pin=(900, 200, 40), fougere=(9000, 1500, 150), herbe=(500, 120, 24), lierre=(1200, 300, 40), ronce=(1800, 400, 60), ortie=(1200, 300, 80), mousse=(900, 150, 20), champignon=(1500, 300, 40))
N = ['feuille_hetre_a', 'feuille_hetre_b', 'feuille_hetre_c', 'feuille_chene_a', 'feuille_chene_b', 'feuille_erable_a', 'brindille_a', 'brindille_b', 'brindille_c', 'faine_a', 'gland_a', 'pomme_pin_a', 'fougere_a', 'fougere_b', 'fougere_c', 'herbe_a', 'herbe_b', 'lierre_a', 'ronce_a', 'ortie_a', 'mousse_a', 'champignon_a', 'champignon_b', 'champignon_c']
o = {}
for n in N:
    J = json.load(open(f'{ROOT}/assets/props/{n}.json'))['meshes']; M = [J[f'{n}_L{i}'] for i in range(3)]; t = [m['ni']//3 for m in M]; a = np.array(M[0]['min']); b = a+np.array(M[0]['ext']); b_ = next(v for k, v in B.items() if n.startswith(k)); mt = M[0]['meta']
    rad = max(abs(a[0]), abs(a[2]), abs(b[0]), abs(b[2])); e = dict(file=f'{n}.json', tex=mt['tex'], radius=round(mt.get('radius', rad), 4), height=round(float(b[1]), 4), lod=dict(L0=f'{n}_L0', L1=f'{n}_L1', L2=f'{n}_L2'), tris=t)
    if 'variantes' in mt: e.update(variantes=4, uvOffset=[0, -.25])
    o[n] = e; print(n, t, 'r', e['radius'], 'h', e['height'], 'y0', round(float(a[1]), 4), 'DEPASSE' if any(x > y for x, y in zip(t, b_)) else '')
json.dump(o, open(f'{ROOT}/assets/props/props_sousbois.json', 'w'), indent=1)
