"""Export de maillages vers assets/*.json (quantifié + meshopt). Repère : mètres, Y vers le haut, main droite, faces CCW.
save('assets/trees/hetre_a.json', [dict(name='hetre_a_bark_L0', pos=(n,3), nor=(n,3), uv=(n,2), col=(n,4) 0..1, idx=(t,3), meta={...}) ...])
"""
import numpy as np, json, os, subprocess, tempfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def save(out, meshes):
    d=tempfile.mkdtemp(); L=[]
    for i,m in enumerate(meshes):
        n=len(m['pos']); e=dict(name=m['name'],meta=m.get('meta'))
        col=m.get('col'); col=np.ones((n,4)) if col is None else np.asarray(col)
        assert len(m['nor'])==n and len(m['uv'])==n and len(col)==n, m['name']
        assert np.isfinite(m['pos']).all() and np.isfinite(m['nor']).all() and np.isfinite(m['uv']).all(), m['name']
        for k,a,t in (('pos',m['pos'],'f4'),('nor',m['nor'],'f4'),('uv',m['uv'],'f4'),('col',col,'f4'),('idx',m['idx'],'u4')):
            e[k]=f'{i}.{k}'; np.ascontiguousarray(a,dtype=t).tofile(os.path.join(d,e[k]))
        L.append(e)
    p=os.path.join(d,'m.json'); json.dump(L,open(p,'w'))
    out=out if os.path.isabs(out) else os.path.join(ROOT,out); os.makedirs(os.path.dirname(out),exist_ok=True)
    subprocess.run(['node',os.path.join(ROOT,'tools/pack.mjs'),p,out],check=True)
def tex(path, rgba, q=90):
    """rgba uint8 (h,w,3|4) -> webp. Les RVB sous alpha=0 sont conservés (exact)."""
    from PIL import Image
    path=path if os.path.isabs(path) else os.path.join(ROOT,path)
    Image.fromarray(np.asarray(rgba,dtype='uint8')).save(path,'WEBP',quality=q,method=4,exact=True,alpha_quality=q)
