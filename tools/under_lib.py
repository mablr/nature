"""Boite a outils commune du lot sous-bois : atlas, decoupe de feuilles photo, maillages, AO, export.
UV : origine en BAS a gauche de l'image (convention Blender / three.js flipY=true)."""
import bpy, numpy as np, cv2, os, json, sys
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshio
ROOT = meshio.ROOT; RAW = os.path.join(ROOT, 'raw/under')

# ---------- images ----------
def imread(p, gray=False):
    im = cv2.imread(p, cv2.IMREAD_UNCHANGED); assert im is not None, p
    s = 65535. if im.dtype == np.uint16 else 255.; im = im.astype('f4')/s
    if im.ndim == 3: im = im[..., :3][..., ::-1]
    if gray and im.ndim == 3: im = im[..., 0]
    if not gray and im.ndim == 2: im = np.repeat(im[..., None], 3, 2)
    return im.copy()
def s2l(c): c = np.clip(c, 0, 1); return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def l2s(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)
def hexc(h): return np.array([int(h[i:i+2], 16)/255 for i in (0, 2, 4)])
def blur(a, s): return cv2.GaussianBlur(np.asarray(a, 'f4'), (0, 0), s) if s > .2 else a
def mblur(a, m, s):
    """flou normalise par le masque"""
    m = np.asarray(m, 'f4'); w = blur(m, s)+1e-3
    return (blur(a*(m[..., None] if a.ndim == 3 else m), s)+1e-3*a)/(w[..., None] if a.ndim == 3 else w)
def dilate_rgb(c, a, thr=.5, it=1):
    """remplit hors du masque par la couleur la plus proche"""
    m = a > thr
    if not m.any(): return c
    me = ndi.binary_erosion(m, iterations=it) if it else m
    if not me.any(): me = m
    i = ndi.distance_transform_edt(~me, return_distances=False, return_indices=True)
    out = c[i[0], i[1]]; f = blur(out, 2.5)
    k = np.clip(ndi.distance_transform_edt(~m)/4, 0, 1)[..., None]
    return np.where(me[..., None], c, out*(1-k)+f*k)
def noise(h, w, cell, seed, octaves=4, gain=.5):
    """bruit de valeur lisse 0..1 environ, moyenne .5 ; cell en pixels"""
    r = np.random.default_rng(seed); o = np.zeros((h, w), 'f4'); amp = 1; tot = 0
    for k in range(octaves):
        c = max(cell/2**k, 1.5); g = r.random((int(h/c)+4, int(w/c)+4)).astype('f4')
        ox, oy = r.random(2)
        M = np.float32([[1/c, 0, 1+ox], [0, 1/c, 1+oy]])
        o += amp*cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP); tot += amp; amp *= gain
    o /= tot; return np.clip((o-.5)*1.5+.5, 0, 1)
def smooth(a, b, x): t = np.clip((x-a)/(b-a+1e-9), 0, 1); return t*t*(3-2*t)
def height2normal(h, px=1.):
    """h en pixels*px -> normale GL (0..1)"""
    gx = cv2.Sobel(h.astype('f4'), cv2.CV_32F, 1, 0, ksize=3)/8*px; gy = cv2.Sobel(h.astype('f4'), cv2.CV_32F, 0, 1, ksize=3)/8*px
    n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n*.5+.5
def nblend(a, b):
    """addition de deux normales 0..1"""
    A = a*2-1; B = b*2-1; n = np.stack([A[..., 0]+B[..., 0], A[..., 1]+B[..., 1], A[..., 2]*np.maximum(B[..., 2], .2)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True); return n*.5+.5
def nscale(n, k):
    v = n*2-1; v = np.stack([v[..., 0]*k, v[..., 1]*k, v[..., 2]], -1); v /= np.linalg.norm(v, axis=-1, keepdims=True); return v*.5+.5
def lum(c): return c[..., 0]*.2126+c[..., 1]*.7152+c[..., 2]*.0722

class Img:
    """tuile : c (srgb), a, n (normale 0..1), r (rugosite), t (canal A : transmission ou AO)"""
    def __init__(s, c, a=None, n=None, r=None, t=None):
        h, w = c.shape[:2]; s.c = c.astype('f4'); s.a = np.ones((h, w), 'f4') if a is None else a.astype('f4')
        s.n = np.dstack([np.full((h, w), .5), np.full((h, w), .5), np.ones((h, w))]).astype('f4') if n is None else n.astype('f4')
        s.r = np.full((h, w), .6, 'f4') if r is None else np.broadcast_to(np.asarray(r, 'f4'), (h, w)).copy()
        s.t = np.zeros((h, w), 'f4') if t is None else np.broadcast_to(np.asarray(t, 'f4'), (h, w)).copy()
    @property
    def wh(s): return s.c.shape[1], s.c.shape[0]
    def map(s, f): return Img(f(s.c), f(s.a), f(s.n), f(s.r), f(s.t))
    def rot90(s, k):
        """k quarts de tour antihoraires, normale comprise"""
        o = s.map(lambda x: np.rot90(x, k).copy()); v = o.n*2-1
        for _ in range(k % 4): v = np.stack([-v[..., 1], v[..., 0], v[..., 2]], -1)
        o.n = (v*.5+.5).astype('f4'); return o
    def rotate(s, deg):
        """rotation libre antihoraire autour du centre"""
        w, h = s.wh; M = cv2.getRotationMatrix2D((w/2, h/2), deg, 1)
        def f(x, b=0): return cv2.warpAffine(x, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE if b else cv2.BORDER_CONSTANT)
        o = Img(f(s.c, 1), np.clip(f(s.a), 0, 1), f(s.n, 1), f(s.r, 1), f(s.t, 1)); a = np.radians(deg); v = o.n*2-1
        o.n = np.stack([v[..., 0]*np.cos(a)-v[..., 1]*np.sin(a), v[..., 0]*np.sin(a)+v[..., 1]*np.cos(a), v[..., 2]], -1)*.5+.5; return o
    def flipx(s):
        o = s.map(lambda x: x[:, ::-1].copy()); o.n[..., 0] = 1-o.n[..., 0]; return o
    def crop(s, x0, y0, x1, y1): return s.map(lambda x: x[y0:y1, x0:x1].copy())
    def fit(s, w, h): 
        W, H = s.wh; q = cv2.INTER_AREA if w < W else cv2.INTER_CUBIC
        return s.map(lambda x: np.clip(cv2.resize(x, (w, h), interpolation=q), 0, 1))
    def dil(s, thr=.5, it=2):
        s.c = dilate_rgb(s.c, s.a, thr, it).astype('f4'); s.n = dilate_rgb(s.n, s.a, thr, it).astype('f4')
        rt = dilate_rgb(np.dstack([s.r, s.t]), s.a, thr, it).astype('f4'); s.r = rt[..., 0]; s.t = rt[..., 1]; return s
    def tight(s, pad=4, thr=.3):
        ys, xs = np.where(s.a > thr); W, H = s.wh
        return s.crop(max(xs.min()-pad, 0), max(ys.min()-pad, 0), min(xs.max()+pad+1, W), min(ys.max()+pad+1, H))

def leafset(name, rot=0, minarea=4000, pad=12):
    """liste de feuilles photo isolees (gauche->droite, haut->bas), Img, tige en bas apres rot quarts de tour"""
    b = f'{RAW}/{name}/{name}_2K-PNG_'
    c = imread(b+'Color.png'); a = imread(b+'Opacity.png', True); n = imread(b+'NormalGL.png'); r = imread(b+'Roughness.png', True)
    lab, k = ndi.label(a > .4); out = []
    for i, s in enumerate(ndi.find_objects(lab)):
        m = lab[s] == i+1
        if m.sum() < minarea: continue
        y0, y1, x0, x1 = max(s[0].start-pad, 0), s[0].stop+pad, max(s[1].start-pad, 0), s[1].stop+pad
        near = ndi.binary_dilation(lab[y0:y1, x0:x1] == i+1, iterations=2)
        im = Img(c[y0:y1, x0:x1], a[y0:y1, x0:x1]*near, n[y0:y1, x0:x1], r[y0:y1, x0:x1]).dil(.6, 3)
        out.append((round((y0+y1)/2/300), x0, im.rot90(rot)))
    out.sort(key=lambda q: (q[0], q[1])); return [q[2] for q in out]

class Atlas:
    def __init__(s, w=2048, h=2048):
        s.w, s.h = w, h; s.c = np.zeros((h, w, 3), 'f4'); s.a = np.zeros((h, w), 'f4'); s.n = np.zeros((h, w, 3), 'f4'); s.r = np.zeros((h, w), 'f4'); s.t = np.zeros((h, w), 'f4'); s.f = np.zeros((h, w), bool); s.cells = {}
    def put(s, name, im, x, y, w=None, h=None):
        w = w or im.wh[0]; h = h or im.wh[1]
        if (w, h) != im.wh: im = im.fit(w, h)
        assert x >= 0 and y >= 0 and x+w <= s.w and y+h <= s.h, (name, x, y, w, h)
        sl = (slice(y, y+h), slice(x, x+w)); s.c[sl] = im.c; s.a[sl] = im.a; s.n[sl] = im.n; s.r[sl] = im.r; s.t[sl] = im.t; s.f[sl] = True
        s.cells[name] = (x, y, w, h); return s.cells[name]
    def uv(s, name, u, v):
        """u,v 0..1 dans la cellule (v=0 en bas) -> uv atlas"""
        x, y, w, h = s.cells[name]; u = np.asarray(u, float); v = np.asarray(v, float)
        return np.stack([(x+u*w)/s.w, 1-(y+(1-v)*h)/s.h], -1)
    def save(s, base, qc=90, qn=92):
        i = ndi.distance_transform_edt(~s.f, return_distances=False, return_indices=True)
        for k in 'cnrt': v = getattr(s, k); setattr(s, k, v[i[0], i[1]])
        v = s.n*2-1; v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-4); n = v*.5+.5
        q = lambda x: np.clip(np.round(x*255), 0, 255).astype('uint8')
        meshio.tex(f'assets/tex/{base}_c.webp', np.dstack([q(s.c), q(s.a)]), qc)
        meshio.tex(f'assets/tex/{base}_n.webp', np.dstack([q(n[..., 0]), q(n[..., 1]), q(s.r), q(s.t)]), qn)
        for e in 'cn': p = f'{ROOT}/assets/tex/{base}_{e}.webp'; print(p, os.path.getsize(p)//1024, 'Ko')

# ---------- geometrie ----------
def unit(v): v = np.asarray(v, float); return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def rotm(axis, a):
    x, y, z = unit(axis); c, s = np.cos(a), np.sin(a); C = 1-c
    return np.array([[c+x*x*C, x*y*C-z*s, x*z*C+y*s], [y*x*C+z*s, c+y*y*C, y*z*C-x*s], [z*x*C-y*s, z*y*C+x*s, c+z*z*C]])
def roty(a): return rotm([0, 1, 0], a)
def normals(p, idx):
    f = np.cross(p[idx[:, 1]]-p[idx[:, 0]], p[idx[:, 2]]-p[idx[:, 0]]); n = np.zeros_like(p)
    for k in range(3): np.add.at(n, idx[:, k], f)
    return unit(n)
class Mesh:
    def __init__(s): s.p = []; s.n = []; s.u = []; s.c = []; s.i = []; s.k = 0
    def add(s, p, idx, uv, col, nor=None):
        """col (n,4) ou (4,) ; AO recalculee ensuite"""
        p = np.asarray(p, float).reshape(-1, 3); idx = np.asarray(idx, int).reshape(-1, 3); n = len(p)
        col = np.broadcast_to(np.asarray(col, float), (n, 4)).copy()
        s.n.append(normals(p, idx) if nor is None else np.asarray(nor, float)); s.p.append(p); s.u.append(np.asarray(uv, float).reshape(-1, 2)); s.c.append(col); s.i.append(idx+s.k); s.k += n; return s
    def merge(s, o, R=np.eye(3), t=(0, 0, 0), sc=1, phase=None):
        p, n, u, c, i = o.arr(); c = c.copy()
        if phase is not None: c[:, 2] = phase
        return s.add(p*sc@R.T+np.asarray(t), i, u, c, n@R.T)
    def arr(s): return tuple(np.concatenate(x) for x in (s.p, s.n, s.u, s.c, s.i))
    @property
    def tris(s): return sum(len(i) for i in s.i)
    def out(s, name, ao=None, meta=None, **k):
        p, n, u, c, i = s.arr()
        if ao: c[:, 0] = bake_ao(p, n, i, **ao)
        return dict(name=name, pos=p, nor=n, uv=u, col=c, idx=i, meta=meta)
def grid_idx(nu, nv, wrap=False, flip=False):
    """grille de nu x nv sommets, indice = j*nu+i"""
    I = []
    for j in range(nv-1):
        for i in range(nu if wrap else nu-1):
            a = j*nu+i; b = j*nu+(i+1) % nu; c = a+nu; d = b+nu
            I += [(a, b, d), (a, d, c)] if not flip else [(a, d, b), (a, c, d)]
    return np.array(I)
def frames(path, up=(0, 1, 0)):
    """tangentes + repere transporte (T,N,B) le long d'une courbe"""
    P = np.asarray(path, float); T = unit(np.gradient(P, axis=0)); N = np.zeros_like(P); n = np.asarray(up, float)
    if abs(T[0]@unit(n)) > .95: n = np.array([1., 0, 0])
    for i in range(len(P)): n = unit(n-T[i]*(n@T[i])); N[i] = n
    return T, N, np.cross(T, N)
def tube(path, rad, k, uvf, col, cap=False, up=(0, 1, 0)):
    """tube k cotes ; uvf(u 0..1, v 0..1)->uv ; renvoie p,idx,uv,col,nor"""
    P = np.asarray(path, float); m = len(P); rad = np.broadcast_to(np.asarray(rad, float), (m,)); T, N, B = frames(P, up)
    if k == 2:      # LOD lointain : deux rubans croises (jamais vus par la tranche, jamais confondus)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; v = L/max(L[-1], 1e-9); c = np.asarray(col(v) if callable(col) else col, float); o = [[], [], [], [], []]
        for q, (W_, M_) in enumerate(((N+B, N-B), (N-B, N+B))):
            w = unit(W_)*rad[:, None]; p = np.stack([P-w, P+w], 1).reshape(-1, 3); nr = np.repeat(unit(M_), 2, 0); nr = nr*np.where(nr[:, 1:2] < -1e-6, -1, 1); I = grid_idx(2, m); f = np.cross(p[I[0, 1]]-p[I[0, 0]], p[I[0, 2]]-p[I[0, 0]]); I = I if f@nr[0] > 0 else I[:, ::-1]
            for a_, b_ in zip(o, (p, I+q*2*m, uvf(np.tile([.1, .5], m), np.repeat(v, 2)), np.repeat(c, 2, 0) if c.ndim == 2 else np.broadcast_to(c, (2*m, 4)), nr)): a_.append(b_)
        return tuple(np.concatenate(a_) for a_ in o)
    a = np.linspace(0, 2*np.pi, k+1); ca, sa = np.cos(a), np.sin(a)
    d = N[:, None]*ca[None, :, None]+B[:, None]*sa[None, :, None]; p = (P[:, None]+d*rad[:, None, None]).reshape(-1, 3)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; v = L/max(L[-1], 1e-9)
    U, V = np.meshgrid(np.linspace(0, 1, k+1), v); uv = uvf(U.ravel(), V.ravel()); idx = grid_idx(k+1, m)
    f = np.cross(p[idx[0, 1]]-p[idx[0, 0]], p[idx[0, 2]]-p[idx[0, 0]])
    if f@d.reshape(-1, 3)[idx[0, 0]] < 0: idx = idx[:, ::-1]
    col = np.asarray(col(v) if callable(col) else col, float); col = np.repeat(col, k+1, 0) if col.ndim == 2 else np.broadcast_to(col, (len(p), 4))
    return p, idx, uv, col, d.reshape(-1, 3)
def bake_ao(p, n, idx, rays=48, dist=.6, thru=.35, floor=.12, eps=.002, ground=True, seed=1, power=1.):
    """visibilite du ciel (hemisphere haut, cos) ; chaque nappe traversee laisse passer 'thru'"""
    from mathutils.bvhtree import BVHTree; from mathutils import Vector
    T = BVHTree.FromPolygons([tuple(q) for q in p], [tuple(int(z) for z in t) for t in idx]); r = np.random.default_rng(seed)
    u1 = (np.arange(rays)+.5)/rays; ph = np.arange(rays)*2.399963; z = np.sqrt(1-u1*.97); s = np.sqrt(1-z*z)
    D = np.stack([s*np.cos(ph), z, s*np.sin(ph)], -1); w = .5+.5*z; ao = np.zeros(len(p))
    key = np.round(np.c_[p*2000, n*3]).astype(int); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); val = np.zeros(len(first))
    for j, i in enumerate(first):
        tot = 0
        for d, ww in zip(D, w):
            o = Vector(p[i]+d*eps); L = 0; tr = 1.; dv = Vector(d)
            for _ in range(4):
                h = T.ray_cast(o, dv, dist-L)
                if h[0] is None: break
                tr *= thru+(1-thru)*.6*(L+h[3])/dist; L += h[3]+eps; o = h[0]+dv*eps
                if tr < .03 or L > dist: break
            tot += tr*ww
        val[j] = tot/w.sum()
    return np.clip(floor+(1-floor)*val[inv]**power, 0, 1)

# ---------- feuilles decoupees ----------
def contour(a, npts, grow=3, thr=.35):
    """contour simplifie (npts sommets env.) de la plus grande composante ; px image"""
    m = (a > thr).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), 'uint8')); m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*grow+1, 2*grow+1)))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); c = max(cs, key=cv2.contourArea)
    lo, hi = .2, max(a.shape)*.3
    for _ in range(40):
        e = (lo+hi)/2; q = cv2.approxPolyDP(c, e, True)
        if len(q) > npts: lo = e
        else: hi = e
    return cv2.approxPolyDP(c, hi, True)[:, 0].astype(float), hi
def cut(a, npts, inner=None, grow=None):
    """maillage 2D (px) : contour + points interieurs, Delaunay contrainte. inner (k,2) px"""
    from mathutils.geometry import delaunay_2d_cdt; from mathutils import Vector
    g = 2 if grow is None else grow; P, e = contour(a, npts, g)
    if grow is None:                      # dilate assez pour que la simplification ne rogne pas la feuille
        P, e = contour(a, npts, int(2+e*.55))
    P[:, 0] = np.clip(P[:, 0], 0, a.shape[1]-1); P[:, 1] = np.clip(P[:, 1], 0, a.shape[0]-1); pts = P
    if inner is not None and len(inner):
        ok = [q for q in np.asarray(inner, float) if cv2.pointPolygonTest(P.astype('f4').reshape(-1, 1, 2), (float(q[0]), float(q[1])), True) > max(a.shape)*.03]
        if ok: pts = np.r_[P, ok]
    n = len(P); r = delaunay_2d_cdt([Vector(q) for q in pts], [(i, (i+1) % n) for i in range(n)], [], 1, 1e-6)
    V = np.array([[v[0], v[1]] for v in r[0]]); F = np.array([list(f) for f in r[2]]); 
    c = np.cross(np.c_[V[F[:, 1]]-V[F[:, 0]], np.zeros(len(F))], np.c_[V[F[:, 2]]-V[F[:, 0]], np.zeros(len(F))])[:, 2]
    F = F[np.abs(c) > 1]; c = c[np.abs(c) > 1]; F[c > 0] = F[c > 0][:, ::-1]   # image y vers le bas -> CCW en (x, -y)
    return V, F

# ---------- coherence des LOD ----------
_T = {}
def visible(m, tex, K=120000, g=None):
    """projection de la surface opaque : aire vue de dessus, aires de cote (2), luminance moyenne visible AO comprise"""
    from PIL import Image
    if tex not in _T: _T[tex] = np.asarray(Image.open(f'{ROOT}/assets/tex/{tex}_c.webp').convert('RGBA'))/255.
    c = _T[tex]; h, w = c.shape[:2]; P, U, C, I = (np.asarray(m[k]) for k in ('pos', 'uv', 'col', 'idx')); A = np.linalg.norm(np.cross(P[I[:, 1]]-P[I[:, 0]], P[I[:, 2]]-P[I[:, 0]]), axis=1)/2; r = np.random.default_rng(0)
    g = g or max(np.abs(P).max()/110, 1e-5); t = r.choice(len(I), K, p=A/A.sum()); a, b = r.random((2, K)); k = a+b > 1; a[k], b[k] = 1-a[k], 1-b[k]; W = np.stack([1-a-b, a, b], 1)[..., None]; mix = lambda V: (V[I[t]]*W).sum(1); p, u, ao = mix(P), mix(U), mix(C)[:, 0]
    s = c[((1-u[:, 1])*h).astype(int).clip(0, h-1), (u[:, 0]*w).astype(int).clip(0, w-1)]; ok = s[:, 3] > .45; p, s, ao = p[ok], s[ok], ao[ok]; L = lum(s2l(s[:, :3]))*ao; out = []; Ls = []
    for ax, d in (((0, 2), 1), ((0, 1), 2), ((2, 1), 0)):
        G = np.floor(p[:, ax]/g).astype(int); key = G[:, 0]*100003+G[:, 1]; o = np.lexsort((-p[:, d], key)); q = key[o]; f = np.r_[True, q[1:] != q[:-1]]; sel = o[f]; sel = sel[p[sel, 1] > (.0 if d != 1 else .001)] if len(sel) else sel; out.append(len(sel)*g*g); Ls.append(L[sel].mean() if len(sel) else 0)
    return out[0], out[1], out[2], float(np.mean(Ls))
def lodfit(ms, tex):
    """faces orientees comme les normales ; AO des L1/L2 ajustee pour garder la luminance visible du L0"""
    for m in ms:
        P, N, I = m['pos'], m['nor'], np.asarray(m['idx']).copy(); f = np.cross(P[I[:, 1]]-P[I[:, 0]], P[I[:, 2]]-P[I[:, 0]]); k = (f*N[I].mean(1)).sum(1) < 0; I[k] = I[k][:, ::-1]; m['idx'] = I
    g = max(np.abs(m['pos']).max() for m in ms)/110; r = visible(ms[0], tex, g=g); msg = []
    for m in ms[1:]:
        for _ in range(4):
            v = visible(m, tex, g=g); k = r[3]/v[3]
            if abs(k-1) < .01: break
            m['col'][:, 0] = np.clip(m['col'][:, 0]*k, .05, 1)
        msg.append('couv %.2f %.2f %.2f lum %.2f' % (v[0]/r[0], v[1]/r[1], v[2]/r[2], v[3]/r[3]))
    print('   LOD ', ' | '.join(msg)); return ms
def fitarea(m, ref, tex, it=6, xz=(.7, 1.5), y=(.6, 4.), stretchy=True):
    """ajuste l'etendue horizontale puis le relief d'un LOD pour retrouver les aires projetees de ref"""
    P = np.asarray(m['pos'], float).copy(); P0 = P.copy(); g = np.abs(ref['pos']).max()/110; r = visible(ref, tex, g=g); kx = ky = 1.; q0 = np.asarray(ref['pos']); lo = np.percentile(q0[:, 1], 5); c = (P0.max(0)+P0.min(0))/2
    for _ in range(it):
        m['pos'] = np.stack([c[0]+(P0[:, 0]-c[0])*kx, lo+(P0[:, 1]-P0[:, 1].min())*ky, c[2]+(P0[:, 2]-c[2])*kx], -1); v = visible(m, tex, g=g); kx = float(np.clip(kx*np.sqrt(r[0]/max(v[0], 1e-9)), *xz)); 
        if stretchy: ky = float(np.clip(ky*((r[1]+r[2])/max(v[1]+v[2], 1e-9))**.7, *y))
    N = np.asarray(m['nor'])/[kx, ky, kx]; m['nor'] = unit(N); print('   ajuste', m['name'], 'xz %.2f y %.2f' % (kx, ky)); return m
