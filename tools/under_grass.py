"""Graminees / laiche : lames photo redressees (Foliage001, grass_medium_02) + touffes fines composees. Atlas prop_herbe 1024x1024."""
from under_lib import *
W, H = 2048, 1024
def straight(im, w=44, h=1000):
    """lame ~verticale -> bande rectangulaire opaque (pointe en haut)"""
    a = im.a > .5; hh, ww = a.shape; l = np.full(hh, np.nan); r = l.copy()
    for y in range(hh):
        x = np.where(a[y])[0]
        if len(x) > 2:
            k = np.split(x, np.where(np.diff(x) > 3)[0]+1); k = max(k, key=len); l[y], r[y] = k[0], k[-1]
    ok = np.where(~np.isnan(l))[0]; y0, y1 = ok[0], ok[-1]; ys = np.linspace(y0+(y1-y0)*.02, y1-(y1-y0)*.02, h); i = np.arange(hh); l = ndi.gaussian_filter1d(np.interp(i, ok, l[ok]), 4); r = ndi.gaussian_filter1d(np.interp(i, ok, r[ok]), 4)
    L = np.interp(ys, i, l)[:, None]; R = np.interp(ys, i, r)[:, None]; u = np.linspace(.09, .91, w)[None]; mx = (L+u*(R-L)).astype('f4'); my = np.repeat(ys[:, None], w, 1).astype('f4')
    return im.map(lambda q: np.clip(cv2.remap(q, mx, my, cv2.INTER_LINEAR), 0, 1))
def ph(n):
    b = f'{RAW}/{n}/textures/{n}_'; arm = imread(b+'arm_2k.jpg'); c = imread(b+'diff_2k.jpg'); a = imread(f'{RAW}/{n}/alpha.png', True); a = cv2.resize(a, c.shape[1::-1]) if a.shape != c.shape[:2] else a; return Img(c, a, imread(b+'nor_gl_2k.jpg'), arm[..., 1])
def comps(im, minarea=3000, close=0):
    m = im.a > .4; lab, k = ndi.label(ndi.binary_closing(m, iterations=close) if close else m); o = []
    for i, s in enumerate(ndi.find_objects(lab)):
        if (lab[s] == i+1).sum() < minarea: continue
        q = im.crop(s[1].start, s[0].start, s[1].stop, s[0].stop); q.a = q.a*(lab[s] == i+1); o.append(((s[1].start+s[1].stop)/2, q.dil(.5, 2)))
    return [q for _, q in sorted(o, key=lambda z: z[0])]
def grade(im, hue, sat, val, tip=.0, base=.0, seed=0):
    """etalonnage automnal : teinte cible (lineaire), pointe et base jaunies/brunies"""
    c = s2l(im.c); L = lum(c)[..., None]; m = L.mean(); c = L+(c-L)*sat; c = c*(1-.68)+np.array(hue)*(L/m)*.68; c *= val*lum(np.array(hue))/lum(c).mean(); h, w = c.shape[:2]; v = np.linspace(1, 0, h)[:, None]+(noise(h, w, 50, seed)-.5)*.35
    k = (smooth(1-tip, 1.02, v) if tip else 0*v)[..., None]; c = c*(1-k)+np.array([.27, .175, .08])*(L/m)*k; k = (smooth(base, 0, v) if base else 0*v)[..., None]; c = c*(1-k)+np.array([.2, .15, .075])*(L/m)*k; return Img(l2s(c), np.ones((h, w)), im.n, np.clip(im.r*.5+.38, .5, .92), np.clip(.78-.35*k[..., 0]-.25*np.abs(np.linspace(-1, 1, w))[None]**8, .1, 1))
def tex():
    A = Atlas(W, H); F = leafset('Foliage001', 0, 3000); G = comps(ph('grass_medium_02')); print(len(F), len(G), [g.wh for g in G])
    F = [f for f in F if f.wh[0] < 130]; G = [g for g in G if g.wh[1] > 500 and g.wh[0] < 260]; print(len(F), len(G)); B = []
    gr = [((.092, .11, .019), 1), ((.115, .13, .025), 1), ((.14, .14, .03), .95), ((.078, .096, .02), 1), ((.155, .14, .042), .95)]
    for i in range(5): B.append(grade(straight(F[i % len(F)]), *[gr[i][0], .7, gr[i][1]], tip=[.12, .3, .45, .1, .55][i], base=.12, seed=i))
    for i in range(3): B.append(grade(straight(G[i % len(G)]), [(.125, .13, .038), (.27, .19, .1), (.2, .125, .06)][i], .6, 1, tip=[.25, 0, .3][i], base=.2, seed=20+i))
    for i, b in enumerate(B): A.put(f'b{i}', b, 3+i*50, 12)
    # touffes composees (alpha) : 2 fines, 1 laiche
    x0 = 408
    for t, (n, wd, spread, cols, w, bs) in enumerate(((24, 5.5, .44, (0, 1, 2, 5, 5, 6), 260, .15), (22, 5, .5, (0, 2, 4, 5, 6, 7), 260, .17), (13, 11, .44, (3, 0, 1, 4), 260, .15), (64, 7, .47, (0, 1, 2, 2, 5, 5, 6, 4), 410, .2), (40, 13, .46, (3, 0, 1, 4, 2, 6), 410, .18))):
        h = 1000; S = 2; r = np.random.default_rng(50+t); C = {k: np.zeros((h*S, w*S)+((3,) if k in 'cn' else ()), 'f4') for k in 'cnrt'}; C['n'][:] = (.5, .5, 1); al = np.zeros((h*S, w*S), 'f4'); X = np.arange(w*S)[None]
        for i in range(n):
            b = B[r.choice(cols)]; top = r.uniform(.3, .99)*h*S if i else .99*h*S; xb = w*S*np.clip(.5+r.normal()*bs, .08, .92); lean = np.clip((i/(n-1)-.5)*2*spread*.95+r.normal()*.14, .03-xb/(w*S), .97-xb/(w*S))*w*S; pw = r.uniform(1.5, 3.2); y = np.arange(h*S)[:, None]; v = (h*S-y)/top; vv = np.clip(v, 0, 1); cx = xb+lean*vv**pw+4*np.sin(vv*6+i); hw = wd*S/2*r.uniform(.75, 1.15)*(1-vv**2.6)**.8*np.interp(vv, [0, .15], [.7, 1]); u = (X-cx)/np.maximum(hw, .5); e = np.clip((hw-np.abs(X-cx))/S+.55, 0, 1)*(v < 1)
            yy = np.clip(((1-vv)*999), 0, 999).astype(int)*np.ones_like(X); xx = np.clip((u*.5+.5)*43, 0, 43).astype(int); shade = r.uniform(.72, 1.15); E = e[..., None]
            C['c'] = C['c']*(1-E)+np.clip(b.c[yy, xx]*shade, 0, 1)*E; C['n'] = C['n']*(1-E)+b.n[yy, xx]*E; C['r'] = C['r']*(1-e)+b.r[yy, xx]*e; C['t'] = C['t']*(1-e)+b.t[yy, xx]*e; al = 1-(1-al)*(1-e)
        f = lambda q: cv2.resize(q.astype('f4'), (w, h), interpolation=cv2.INTER_AREA); a = f(al); d = np.maximum(a, 1e-3); im = Img(np.clip(f(C['c'])/d[..., None], 0, 1), np.clip(a*1.15, 0, 1), np.clip((f(C['n'])-(1-a)[..., None]*np.array([.5, .5, 1]))/d[..., None], 0, 1), np.clip(f(C['r'])/d, 0, 1), np.clip(f(C['t'])/d, 0, 1)); im.dil(.6, 0); A.put(f't{t}', im, x0, 12); x0 += w+6
    A.save('prop_herbe'); b = np.full((H, W, 3), .55, 'f4'); cv2.imwrite(f'{ROOT}/shots/under/_herbe_atlas.png', np.uint8(np.clip(b*(1-A.a[..., None])+A.c*A.a[..., None], 0, 1)*255)[..., ::-1]); return A
def blade(M, A, tile, o, yaw, L, wd, el, bend, pw, segs, vf, ph, r, card=False, twist=0, umax=1):
    s = np.linspace(0, 1, segs+1); q = np.linspace(0, 1, 25); th = el-bend*q**pw; y = yaw+r.normal()*.35*q; d = np.stack([np.cos(th)*np.cos(y), np.sin(th), np.cos(th)*np.sin(y)], -1); P = np.r_[[np.zeros(3)], np.cumsum((d[1:]+d[:-1])/2, 0)/24]*L; P = P+o; P[3:, 1] = np.maximum(P[3:, 1], .006); p = np.stack([np.interp(s, q, P[:, k]) for k in range(3)], -1); T = unit(np.stack([np.interp(s, q, d[:, k]) for k in range(3)], -1))
    S = unit(np.stack([-np.sin(yaw)*np.ones(segs+1), 0*s, np.cos(yaw)*np.ones(segs+1)], -1)); N = np.cross(S, T); N = N*np.sign(N[:, 1:2]+1e-9) if not card else N; S = np.cross(T, N); a = twist*s; S, N = S*np.cos(a)[:, None]+N*np.sin(a)[:, None], N*np.cos(a)[:, None]-S*np.sin(a)[:, None]
    e = np.ones(segs+1) if card else np.interp(s, [0, .12, .5, .8, 1], [.6, .95, 1, .62, .03]); cols = (-1, 0, 1) if vf else (-1, 1); V, UV, NN, C = [], [], [], []
    for j in range(segs+1):
        for c in cols: V.append(p[j]+(S[j]*c*np.cos(vf)+N[j]*abs(c)*np.sin(vf))*e[j]*wd/2); UV.append(A.uv(tile, .5+.5*c*(1 if card else .96), .004+.99*s[j]*umax)); NN.append(unit(N[j]-S[j]*c*.35)); C.append((1, s[j]**1.5*.95, ph, s[j]*.6))
    m = len(cols); I = grid_idx(m, segs+1); V = np.array(V); NN = np.array(NN)
    if np.cross(V[I[0, 1]]-V[I[0, 0]], V[I[0, 2]]-V[I[0, 0]])@NN[0] < 0: I = I[:, ::-1]
    if not card and m == 2: I = I[:-1]      # pointe
    M.add(V, I, UV, C, unit(NN*.75+np.array([0, .45, 0])))
def tuft(name, seed, A, H, spec):
    r = np.random.default_rng(seed); Ms = [Mesh(), Mesh(), Mesh()]
    for lod, items in enumerate(spec):
        for (tiles, n, wd, segs, vf, card, lens, el, bd, rad) in items:
            for i in range(n):
                y = i*2.39996+r.normal()*.3; f = r.random(); o = np.array([np.cos(y), 0, np.sin(y)])*rad*np.sqrt((i+.5)/n)+[0, -.02, 0]; L = H*r.uniform(*lens); blade(Ms[lod], A, tiles[r.integers(len(tiles))], o, y+r.normal()*.5, L, wd*r.uniform(.8, 1.2), np.radians(r.uniform(*el)), np.radians(r.uniform(*bd)), r.uniform(1.2, 2.), segs, vf, r.random(), r, card, r.normal()*(.5 if not card else .3))
    R = max(np.hypot(m.arr()[0][:, 0], m.arr()[0][:, 2]).max() for m in Ms); Hh = Ms[0].arr()[0][:, 1].max(); meta = dict(tex='prop_herbe', radius=round(float(R), 3), height=round(float(Hh), 3), note='n.a = transmission'); ao = dict(rays=32, dist=.3, thru=.55, floor=.25)
    meshio.save(f'assets/props/{name}.json', lodfit([m.out(f'{name}_L{i}', ao, meta) for i, m in enumerate(Ms)], 'prop_herbe')); print(name, [m.tris for m in Ms], round(R, 2), round(Hh, 2))
if __name__ == '__main__':
    A = tex(); g = ['b0', 'b1', 'b2', 'b0', 'b5', 'b1']; d = ['b4', 'b6', 'b7']
    # (tuiles, n, largeur, segments, pli, carte, longueurs, elevation, courbure, rayon du pied)
    tuft('herbe_a', 4, A, .42, [
        [(('t0', 't1'), 17, .085, 4, 0, True, (.4, .95), (48, 84), (55, 125), .055), (g, 30, .0029, 5, 0, False, (.55, 1.25), (35, 85), (70, 165), .06), (d, 10, .0027, 5, 0, False, (.45, 1.1), (15, 60), (40, 110), .06)],
        [(('t3', 't0', 't1'), 11, .11, 3, 0, True, (.5, .95), (48, 84), (55, 125), .055), (g, 10, .006, 3, 0, False, (.7, 1.2), (35, 80), (75, 160), .06)],
        [(('t3',), 6, .2, 2, 0, True, (.8, 1.08), (50, 84), (55, 115), .05)]])
    tuft('herbe_b', 11, A, .5, [
        [(['b0', 'b1', 'b3', 'b3', 'b2'], 22, .0068, 4, .42, False, (.55, 1.15), (32, 82), (80, 165), .055), (d, 10, .005, 5, 0, False, (.4, 1.), (10, 55), (30, 90), .06), (('t2',), 6, .1, 4, 0, True, (.45, .8), (48, 82), (60, 125), .045)],
        [(['b0', 'b1', 'b3', 'b3', 'b2'], 12, .0115, 4, 0, False, (.6, 1.1), (34, 82), (80, 155), .055), (('t4', 't2'), 5, .13, 3, 0, True, (.5, .85), (48, 82), (60, 125), .04)],
        [(('t4',), 6, .18, 2, 0, True, (.72, 1.), (45, 82), (60, 120), .045)]])
