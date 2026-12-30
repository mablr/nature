"""Feuilles mortes : atlas prop_litiere (6 formes en colonnes x 4 teintes en lignes) + maillages feuille_*."""
from under_lib import *
S = 512
P = {k: [hexc(h) for h in v] for k, v in dict(  # palettes srgb : sombre, moyen, clair
    cuivre=('5a3421', '94552f', 'b97a48'), brun=('46301f', '775036', '9c7350'), sombre=('2a1f18', '4d3525', '70503a'), fauve=('6d4a30', 'a57c52', 'c7a277'),
    chene=('5b422a', '8f6b43', 'b08c5f'), chene2=('70502e', 'a47b4a', 'c4a06f'), chene3=('3a2c20', '5f4832', '806446'), chene4=('6a5138', '9a7e5a', 'b69c78'),
    er=('5e4022', '9a7034', 'bb954e'), er2=('5a3f22', '8a6433', 'ab8548'), er3=('3f2d1e', '65492d', '86673f'), er4=('6f5230', 'a98343', 'c6a35e')).items()}
def ramp(p, t): t = np.clip(t, 0, 1)[..., None]; return np.where(t < .5, p[0]+(p[1]-p[0])*t*2, p[1]+(p[2]-p[1])*(t*2-1))
def extents(a):
    h, w = a.shape; m = a > .4; l = np.full(h, np.nan); r = l.copy()
    for y in range(h):
        x = np.where(m[y])[0]
        if len(x): l[y], r[y] = x[0], x[-1]+1
    ok = ~np.isnan(l); i = np.arange(h); l = np.interp(i, i[ok], l[ok]); r = np.interp(i, i[ok], r[ok]); return ndi.gaussian_filter1d(l, 3), ndi.gaussian_filter1d(r, 3)
def warp_into(src, dst):
    """couleur basse frequence d'une feuille photo transportee dans le contour d'une autre"""
    c = mblur(src.c, src.a > .5, 5); l0, r0 = extents(src.a); l1, r1 = extents(dst.a); w, h = dst.wh; W, H = src.wh
    y, x = np.mgrid[0:h, 0:w].astype('f4'); sy = y/h*H; yi = np.clip(sy.astype(int), 0, H-1); u = (x-l1[:, None])/np.maximum(r1-l1, 6)[:, None]
    sx = l0[yi]+np.clip(u, .04, .96)*(r0-l0)[yi]; return cv2.remap(c.astype('f4'), sx.astype('f4'), sy.astype('f4'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def dead(im, pal, seed, photo=None, kp=.5, g=.8, spots=.4, holes=0, sat=1.):
    """recolore une feuille : detail de luminance photo x palette x teintes d'une vraie feuille morte"""
    h, w = im.a.shape; L = lum(s2l(im.c))+.01; lo = mblur(L, im.a > .5, 14); d = np.clip(L/lo, .45, 1.8)**g
    n1 = noise(h, w, 130, seed); n2 = noise(h, w, 34, seed+1, 5); n3 = noise(h, w, 7, seed+2, 3); e = ndi.distance_transform_edt(im.a > .5)/w
    t = .5+(n1-.5)*1.1+(n2-.5)*.45-.22*np.exp(-e/.05)*n2*1.6; c = s2l(ramp(pal, t))
    if photo is not None:
        q = s2l(photo); q = q*(lum(s2l(pal[1]))/max(lum(q)[im.a > .5].mean(), .01)); c = c*(1-kp)+q*kp
    c = c*d[..., None]*(1+(n3-.5)*.22)[..., None]
    k = smooth(.55, .86, noise(h, w, 30, seed+5, 5))*spots; c = c*(1-k[..., None]*np.array([.62, .7, .74]))     # taches de decomposition
    k = (noise(h, w, 5, seed+6, 2) > .9)*(n2 > .5)*spots; c = c*(1-.6*k[..., None])
    g0 = lum(c)[..., None]; c = (g0+(c-g0)*sat*.9)*[.97, 1.05, .78]      # brun-roux franc : le melange photo tirait vers le mauve
    a = im.a.copy()
    if holes:
        r = np.random.default_rng(seed+9); ys, xs = np.where((e > .06)); fx = noise(h, w, 9, seed+8, 3)
        for _ in range(holes):
            i = r.integers(len(ys)); R = r.uniform(3, 11); yy, xx = np.ogrid[0:h, 0:w]; q = np.hypot(yy-ys[i], (xx-xs[i])*r.uniform(.7, 1.3))+(fx-.5)*R*1.6
            a = a*smooth(R-1, R+1, q); c = c*(1-.55*np.exp(-np.maximum(q-R, 0)/4))[..., None]
    crumple = noise(h, w, 60, seed+11, 3)*9+noise(h, w, 16, seed+12, 2)*1.6; n = nblend(nscale(im.n, 1.25), height2normal(crumple))
    vein = np.clip(1-abs(np.clip(L/mblur(L, im.a > .5, 5), .5, 1.6)-1)*2.2, .25, 1); th = np.clip((.62*vein-.2*(1-n1)-.35*k), .04, 1)
    return Img(l2s(c), a, n, np.clip(.66+(n2-.5)*.25-.08*(d-1), .35, .95), th).dil(.6, 2)
def heal(im, hx, hy):
    """efface le trou rose de la photo (present sur les 4 teintes)"""
    h, w = im.a.shape; Y, X = np.mgrid[0:h, 0:w]; z = np.hypot(X-hx, Y-hy) < 15; k = cv2.dilate(z.astype('uint8'), np.ones((3, 3), 'uint8'))
    for q in 'cn': v = getattr(im, q); setattr(im, q, (cv2.inpaint(np.uint8(np.clip(v, 0, 1)*255), k, 6, cv2.INPAINT_TELEA)/255.*k[..., None]+v*(1-k[..., None])).astype('f4'))
    return im
def main_tex():
    H = leafset('LeafSet024'); D = leafset('LeafSet011'); K = leafset('LeafSet012', 3); M = leafset('LeafSet021', 0); B = leafset('LeafSet015')
    print(len(H), len(D), len(K), len(M), len(B), [k.wh for k in K], [m.wh for m in M], [m.wh for m in B])
    src = dict(feuille_hetre_a=H[4], feuille_hetre_b=H[5], feuille_hetre_c=B[1], feuille_chene_a=K[4], feuille_chene_b=K[6], feuille_erable_a=M[3])
    x = 0; A = Atlas(); info = {}
    for i, (nm, im) in enumerate(src.items()):
        im = im.tight(3); W = [346]*3+[268]*2+[474]; w, h = im.wh; k = min((W[i]-10)/w, (S-10)/h); nw, nh = int(w*k), int(h*k); im = im.fit(nw, nh).dil(.6, 2)
        if i == 0: im = heal(im, 119-(W[i]-nw)//2, 160-(S-nh)//2)
        ox, oy = (W[i]-nw)//2, (S-nh)//2
        for j in range(4):
            if 'hetre' in nm:
                pal = [P['cuivre'], P['brun'], P['sombre'], P['fauve']][j]; d = dead(im, pal, 100*i+j, warp_into(D[[0, 2, 4, 5][(j+i) % 4]], im), .45, [-2.6, 2.6, .9][i], [.25, .5, .8, .35][j], [0, 1, 4, 2][(j+i) % 4])
            elif 'chene' in nm: pal = [P['chene'], P['chene2'], P['chene3'], P['chene4']][j]; d = dead(im, pal, 100*i+j, im.c, .55, .9, [.2, .3, .7, .3][j], [0, 1, 3, 1][j])
            else: pal = [P['er'], P['er2'], P['er3'], P['er4']][j]; d = dead(im, pal, 100*i+j, im.c, .5, .9, [.3, .5, .8, .2][j], [0, 2, 3, 0][j], .85)
            cell = Img(np.zeros((S, W[i], 3)), np.zeros((S, W[i]))); 
            for q in 'canrt': getattr(cell, q)[oy:oy+nh, ox:ox+nw] = getattr(d, q)
            m = np.zeros((S, W[i]), bool); m[oy:oy+nh, ox:ox+nw] = True; idx = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True)
            for q in 'cnrt': v = getattr(cell, q); setattr(cell, q, v[idx[0], idx[1]])
            A.put(f'{nm}_{j}', cell, x, j*S)
        info[nm] = (A.a[0:S, x:x+W[i]].copy(), x, W[i]); x += W[i]
    A.save('prop_litiere'); return A, info
def leaf3d(x, s, L, th0, bend, bend2, phi0, kap, wav, fr, seed, twist=0):
    """x : ecart lateral (m), s : 0..1 le long de la nervure ; renvoie positions (Y haut)"""
    r = np.random.default_rng(seed); ph = r.uniform(0, 6.28, 8); q = np.linspace(0, 1, 65); th = th0+bend*(q-.5)+bend2*(q-.5)**2*2+.12*np.sin(q*9+ph[0]); dy = np.sin(th); dz = np.cos(th)
    cy = np.r_[0, np.cumsum((dy[1:]+dy[:-1])/2)]/64*L; cz = np.r_[0, np.cumsum((dz[1:]+dz[:-1])/2)]/64*L
    y0 = np.interp(s, q, cy); z0 = np.interp(s, q, cz); t = np.interp(s, q, th); sd = np.sign(x); d = np.abs(x)
    f0 = phi0*(1+.35*sd*np.cos(ph[1]))+wav*np.sin(s*fr*6.28+ph[2]+sd*1.1); k = kap*(1+.5*np.sin(s*5+ph[3]+sd*.8))
    lat = np.zeros_like(d); up = np.zeros_like(d); N = 12
    for i in range(N): a = f0+k*d*(i+.5)/N+twist*(s-.5)*sd; lat += np.cos(a)*d/N; up += np.sin(a)*d/N
    X = lat*sd; tw = 0
    return np.stack([X, y0+up*np.cos(t), -(z0-up*np.sin(t))], -1)
SHAPES = dict(   # L(m), th0, bend, bend2, phi0, kappa, ondulation, freq, twist
    feuille_hetre_a=(.082, -.05, -.55, .3, .28, 14, .22, 1.6, .2), feuille_hetre_b=(.088, .1, .9, -.4, -.18, -22, .3, 2.1, -.5), feuille_hetre_c=(.074, 0, -.9, .8, .42, 26, .2, 1.3, .5),
    feuille_chene_a=(.098, .05, .7, .3, .2, 16, .3, 1.9, .5), feuille_chene_b=(.09, 0, -.8, -.5, -.3, -14, .34, 1.5, -.7), feuille_erable_a=(.115, .02, -.35, .35, .22, 9, .3, 1.4, .5))
def leaf_mesh(name, a, x0, W, npts, inner, seed, lod):
    L, *par = SHAPES[name]; ys, xs = np.where(a > .4); yb, yt = ys.max(), ys.min(); pxm = L/(yb-yt); mid = np.array([[xs[ys > yb-(yb-yt)*.12].mean(), yb], [xs[ys < yt+8].mean(), yt]])
    if inner == 'quad': b = [xs.min()-1, ys.min()-1, xs.max()+2, ys.max()+2]; V = np.array([[b[0], b[3]], [b[2], b[3]], [b[2], b[1]], [b[0], b[1]]], float); F = np.array([[0, 1, 2], [0, 2, 3]])
    else:
        I = []; 
        for f, sides in inner:
            y = yb+(yt-yb)*f; row = np.where(a[int(y)] > .4)[0]; cx = mid[0, 0]+(mid[1, 0]-mid[0, 0])*f
            for q in sides: I.append([cx+(q*(row[-1]-cx) if q > 0 else -q*(row[0]-cx)), y])
        V, F = cut(a, npts, np.array(I))
    def pos(V):
        s = (yb-V[:, 1])/(yb-yt); cx = mid[0, 0]+(mid[1, 0]-mid[0, 0])*s; return leaf3d((V[:, 0]-cx)*pxm, s, L, *par[:7], seed, par[7])
    p = pos(V); dx = pos(V+[1., 0])-pos(V-[1., 0]); dy = pos(V-[0, 1.])-pos(V+[0, 1.]); n = unit(np.cross(dx, dy))
    p0 = pos(np.c_[np.tile(np.linspace(xs.min(), xs.max(), 9), 9), np.repeat(np.linspace(yt, yb, 9), 9)])   # meme reference pour tous les LOD
    c = p0.mean(0); p -= [c[0], np.percentile(p0[:, 1], 6)+.0015, c[2]]
    if inner == 'quad': p[[0, 2], 1] += .003; p[:, 1] += .002-p[:, 1].min(); n = normals(p, F)
    uv = np.c_[(x0+V[:, 0])/2048, 1-V[:, 1]/2048]; e = np.clip(np.abs(p[:, 0])/.03, 0, 1); col = np.c_[np.ones(len(p)), .15+.5*e, np.full(len(p), .5), .3+.7*e]
    lift = np.clip(p[:, 1]/.012, 0, 1); col[:, 0] = .55+.45*lift
    return dict(name=f'{name}_{lod}', pos=p, nor=n, uv=uv, col=col, idx=F)
if __name__ == '__main__':
    A, info = main_tex()
    for k, (nm, (a, x0, W)) in enumerate(info.items()):
        ob = 'hetre' not in nm; full = [(.14, (0.02,)), (.32, (.02, .55, -.55)), (.56, (.02, .55, -.55)), (.78, (.02,))]
        ms = [leaf_mesh(nm, a, x0, W, 19 if ob else 15, full, 7+k, 'L0'), leaf_mesh(nm, a, x0, W, 6, [(.45, (.02,))], 7+k, 'L1'), leaf_mesh(nm, a, x0, W, 4, 'quad', 7+k, 'L2')]
        fitarea(ms[1], ms[0], 'prop_litiere', xz=(.7, 1.25), y=(.5, 2.5)); fitarea(ms[2], ms[0], 'prop_litiere', xz=(.62, 1.25), y=(.5, 6)); lodfit(ms, 'prop_litiere')
        for m in ms: m['meta'] = dict(tex='prop_litiere', variantes=4, uvOffset=[0, -.25], note='variante j=0..3 : uv.y -= 0.25*j (cuivre/brun/sombre/fauve). v=0 en bas. n.a = transmission')
        meshio.save(f'assets/props/{nm}.json', ms)
