"""Atlas fougeres : peinture procedurale haute definition des pennes (pinnules crenelees, nervures) puis composition des frondes entieres."""
from under_lib import *
SS = 2
def photo_grain():
    """grain haute frequence d'une vraie feuille (LeafSet024), multiplicatif, repete par miroir"""
    im = leafset('LeafSet024')[4]; L = lum(s2l(im.c)); d = L/(blur(L, 9)+1e-3); h, w = d.shape; d = d[h//4:3*h//4, w//4:w//2-6]; d = np.clip(d, .7, 1.35); d = np.block([[d, d[:, ::-1]], [d[::-1], d[::-1, ::-1]]]); return np.tile(d, (12, 14)).astype('f4')
GR = photo_grain()
class Can:
    def __init__(s, w, h): s.w, s.h = w*SS, h*SS; z = lambda *k: np.zeros((s.h, s.w)+k, 'f4'); s.c, s.a, s.n, s.r, s.t = z(3), z(), z(3)+np.float32([0, 0, 1]), z()+.5, z()
    def blade(s, x, y, ang, L, W, col, tipcol=None, teeth=7, tooth=.12, nv=7, shape=3.2, base=.9, bend=0, tilt=(0, 0), roll=.5, th=.8, rough=.5, vein=.16, seed=0, edge=0, bulge=.5, hole=False):
        """limbe : base (x,y), direction ang (rad, y vers le haut), longueur L, demi-largeur W (px finaux)"""
        x, y, L, W = x*SS, y*SS, L*SS, W*SS; R = L+W+4; x0, x1, y0, y1 = int(max(x-R, 0)), int(min(x+R, s.w)), int(max(y-R, 0)), int(min(y+R, s.h))
        ca, sa = np.cos(ang), np.sin(ang); px = np.array([x, x+L*ca, x+L*ca]); py = np.array([y, y-L*sa, y]); m = W*1.3+3+abs(bend)*L
        x0, x1, y0, y1 = max(int(min(x, x+L*ca)-m), 0), min(int(max(x, x+L*ca)+m), s.w), max(int(min(y, y-L*sa)-m), 0), min(int(max(y, y-L*sa)+m), s.h)
        if x1-x0 < 2 or y1-y0 < 2: return
        Y, X = np.mgrid[y0:y1, x0:x1].astype('f4'); dx, dy = X-x, y-Y; u = (dx*ca+dy*sa)/L; v = (-dx*sa+dy*ca); v = v-bend*L*u*u*np.sign(1); U = np.clip(u, 0, 1)
        r = np.random.default_rng(seed); hw = W*np.clip(1-U**shape, 0, 1)**.62*(base+(1-base)*np.minimum(U*4, 1))
        if teeth: q = (U*teeth+.15) % 1; hw = hw*(1-tooth+tooth*(1.25*np.minimum(q*2.2, 1)-np.clip((q-.72)*3.2, 0, .8)))
        d = np.minimum(hw-np.abs(v), np.minimum(u*L+1.5, (1-u)*L+.5)); al = np.clip(d/SS*1.1+.5, 0, 1)
        if hole and r.random() < .5:
            hx, hy, hr = r.uniform(.3, .95), r.uniform(-1, 1)*W, r.uniform(.25, .7)*W; al = al*np.clip((np.hypot((u-hx)*L, v-hy)-hr*(1+.35*np.sin(np.arctan2(v-hy, (u-hx)*L)*2+hx*20)+.22*np.sin(np.arctan2(v-hy, (u-hx)*L)*3+hy)))/SS+.5, 0, 1)
        if al.max() <= 0: return
        t = np.clip(np.abs(v)/np.maximum(hw, 1), 0, 1); mid = np.exp(-(v/(.055*W+.9*SS*.6))**2)
        lv = (U-t*.13)*nv; lw = np.abs(((lv+.5) % 1)-.5)*L/nv; lat = np.exp(-(lw/(.035*W+.55*SS*.6))**2)*np.clip(1.05-t, 0, 1)*(U < .97)
        h = -(t**2.2)*W*roll-(mid*1.3+lat)*W*.05*vein/.16+bulge*W*.07*np.cos(np.clip(lw/(L/nv/2), 0, 1)*np.pi)*-1*(1-t)
        gx = cv2.Sobel(h.astype('f4'), cv2.CV_32F, 1, 0, ksize=3)/8; gy = cv2.Sobel(h.astype('f4'), cv2.CV_32F, 0, 1, ksize=3)/8
        lim = lambda q: np.clip(q, -1.3, 1.3); n = np.stack([lim(-gx)+tilt[0], lim(gy)+tilt[1], np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        g = GR[y0 % 800:y0 % 800+(y1-y0), x0 % 800:x0 % 800+(x1-x0)]; c = np.asarray(col, 'f4')*np.ones(u.shape+(3,), 'f4')
        if tipcol is not None: k = smooth(.35, 1.05, U+.25*t+(g-1)*.6)[..., None]; c = c*(1-k)+np.asarray(tipcol, 'f4')*k
        c = c*(1+vein*(1.2*mid+.8*lat))[..., None]*g[..., None]**1.1*(1-.12*(1-t)*(1-mid)*0)[..., None]
        if edge: k = (smooth(1-edge, 1, t+(g-1)*.8)+smooth(1-edge*.7, 1, U)).clip(0, 1)[..., None]; c = c*(1-k)+np.float32([.16, .085, .04])*k
        A = al[..., None]; sl = (slice(y0, y1), slice(x0, x1)); s.c[sl] = s.c[sl]*(1-A)+c*A; s.n[sl] = s.n[sl]*(1-A)+n*A; s.r[sl] = s.r[sl]*(1-al)+(rough+.1*(g-1)+.06*mid)*al; s.t[sl] = s.t[sl]*(1-al)+np.clip(th*(1-.45*mid-.3*lat), 0, 1)*al; s.a[sl] = 1-(1-s.a[sl])*(1-al)
    def stem(s, pts, w0, w1, col, rough=.45, hair=None, seed=0):
        P = np.asarray(pts, float)*SS; seg = np.linalg.norm(np.diff(P, axis=0), axis=1); T = np.r_[0, np.cumsum(seg)]; N = int(T[-1]*1.2)+2; q = np.linspace(0, T[-1], N); xs, ys = np.interp(q, T, P[:, 0]), np.interp(q, T, P[:, 1]); wr = np.interp(q, [0, T[-1]], [w0*SS/2, w1*SS/2])
        m = int(w0*SS)+4; x0, x1, y0, y1 = int(max(xs.min()-m, 0)), int(min(xs.max()+m, s.w)), int(max(ys.min()-m, 0)), int(min(ys.max()+m, s.h)); mask = np.ones((y1-y0, x1-x0), 'uint8'); xi = np.clip((xs-x0).astype(int), 0, x1-x0-1); yi = np.clip((ys-y0).astype(int), 0, y1-y0-1); mask[yi, xi] = 0
        W = np.zeros(mask.shape, 'f4'); W[yi, xi] = wr; d, ix = ndi.distance_transform_edt(mask, return_indices=True); W = W[ix[0], ix[1]]; Y, X = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]; e = np.stack([(X-ix[1]), -(Y-ix[0])], -1)/np.maximum(W, .7)[..., None]
        al = np.clip((W-d)/SS*1.2+.5, 0, 1); k = np.clip(d/np.maximum(W, .7), 0, 1); n = np.dstack([e*.9*np.where(k > .35, 1, -.6)[..., None], np.sqrt(np.clip(1-k*k*.8, .1, 1))]); n /= np.linalg.norm(n, axis=-1, keepdims=True); g = GR[:al.shape[0], :al.shape[1]] if al.shape[0] <= GR.shape[0] and al.shape[1] <= GR.shape[1] else np.ones_like(al)
        c = np.asarray(col, 'f4')*(1-.25*(1-k)[..., None])*g[..., None]; A = al[..., None]; sl = (slice(y0, y1), slice(x0, x1)); s.c[sl] = s.c[sl]*(1-A)+c*A; s.n[sl] = s.n[sl]*(1-A)+n*A; s.r[sl] = s.r[sl]*(1-al)+rough*al; s.t[sl] = s.t[sl]*(1-al)+.12*al; s.a[sl] = 1-(1-s.a[sl])*(1-al)
    def img(s):
        v = s.n/np.maximum(np.linalg.norm(s.n, axis=-1, keepdims=True), 1e-4); A = s.a[..., None]; c = np.where(A > .02, s.c/np.maximum(A, .02), 0); w, h = s.w//SS, s.h//SS
        f = lambda x: cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA); al = f(s.a); al3 = np.maximum(al, 1e-3)[..., None]
        return Img(l2s(f(c*A)/al3), al, np.clip(f((v*.5+.5)*A)/al3, 0, 1), np.clip(f(s.r*s.a)/al3[..., 0], 0, 1), np.clip(f(s.t*s.a)/al3[..., 0], 0, 1)).dil(.5, 1)
# enveloppes de demi-largeur (fraction de la demi-hauteur de tuile) : partagees avec la geometrie
def env_dry(s): return .96*np.interp(s, [0, .05, .22, .45, .68, .86, .95, 1], [.86, .98, 1, .87, .6, .3, .13, .03])
def env_brk(s): return .96*np.interp(s, [0, .1, .3, .6, .85, .95, 1], [.8, .97, 1, .78, .36, .15, .04])
def env_apex(s): return .96*np.interp(s, [0, .15, .45, .75, .93, 1], [1, .92, .7, .38, .13, .04])
PAL = dict(clair=[(.094, .122, .025), (.158, .170, .042), .14], vert=[(.066, .098, .021), (.122, .150, .036), .13], jaune=[(.13, .135, .032), (.24, .19, .05), .12], brun=[(.135, .072, .032), (.2, .115, .055), .3], ocre=[(.21, .135, .043), (.29, .185, .07), .2], vertj=[(.095, .115, .028), (.19, .17, .045), .18], mix=[(.12, .115, .03), (.2, .11, .045), .3])
def pinna(w, h, n, pal, seed, env=env_dry, teeth=7, kind='dry', crisp=0, miss=0, hole=True):
    """penne bipennee : costa horizontale, attache a gauche"""
    C = Can(w, h); r = np.random.default_rng(seed); c0, c1, var = PAL[pal]; c0, c1 = np.array(c0), np.array(c1); cy = h/2; H = h/2; end = w*.985; sp = (end-6)/(n+1.4)
    wob = lambda x: cy+np.sin(x/w*5+seed)*H*.03
    order = []; kn = np.random.default_rng(seed+77).random(9); slow = lambda q: float(np.interp(q*7, np.arange(9), kn))
    for i in range(n+1):
        s = i/(n+1.); x = 6+sp*(i+.45)*(1+.0*s)
        for sd in (1, -1): order.append((x+(.18*sp if sd < 0 else 0), sd, i))
    order.sort(key=lambda q: -q[0])
    for x, sd, i in order:
        if r.random() < miss: continue
        s = x/w; L = env(s)*H*r.uniform(.93, 1.0)*(1-crisp*r.uniform(0, .45)); f = np.clip(slow(s+(.13 if sd < 0 else 0))+r.normal()*.16, 0, 1) if kind == 'dry' and pal != 'brun' else r.random(); col = (c0*(1-f)+c1*f*.6+c0*f*.4)*r.normal(1, var*(.35 if kind == 'dry' else .55)); tip = col*(1-.35)+c1*.35
        if pal in ('jaune', 'mix') and r.random() < .3: tip = np.array([.17, .09, .04])
        if pal == 'mix': k = np.clip(s*1.4-.2+r.normal()*.25, 0, 1); col = col*(1-k)+np.array(PAL['brun'][0])*k*r.uniform(.8, 1.2)
        a = np.radians(76-14*s+r.normal()*(3+14*crisp)); ang = a if sd > 0 else -a; ln = L/np.sin(abs(a)) if L > 4 else L; tl = r.normal(0, .09+.2*crisp, 2)+np.array([-.03, sd*.10])
        if kind == 'dry': C.blade(x, wob(x), ang, ln*.99, sp*.50*(1-.35*crisp*r.random()), col, tip, teeth if ln > 30 else 3, .2, teeth if ln > 24 else 4, 2.7, .84, sd*r.normal(-.10, .035+.12*crisp), tl, .3+.6*crisp, .85 if pal != 'brun' else .45, .5 if pal != 'brun' else .75, .17, seed*977+i*2+(sd > 0), .1 if pal in ('jaune', 'brun', 'mix') else (.12 if r.random() < .12 else 0), hole=hole and r.random() < .05)
        else:
            m = max(int(ln/(sp*.33)), 2) if ln > sp*.9 else 0
            if m < 3: C.blade(x, wob(x), ang, ln, sp*.32, col, tip, 0, 0, 4, 3, 1, 0, tl, .5, .7, .55, .1, seed+i); continue
            ca, sa = np.cos(ang), np.sin(ang); bd = r.normal(0, .05+.12*crisp)*ln; pt = lambda q: (x+ca*ln*q-sa*bd*q*q, wob(x)-sa*ln*q-ca*bd*q*q)
            for j in range(m-1, -1, -1):
                q = (j+.35)/m; bx, by = pt(q); lw = sp*.5*np.interp(q, [0, .2, .7, 1], [.8, 1, .75, .25])*r.uniform(.9, 1.03)*(1-crisp*.3*r.random())
                for e in (1, -1): C.blade(bx, by, ang+e*np.radians(72-18*q)+r.normal()*.12*crisp, lw*1.02, max(ln/m*.45, 1.3), col*r.normal(1, .06), tip, 0, 0, 3, 3.6, 1, 0, tl+r.normal(0, .07+.12*crisp, 2), .7, .75 if pal != 'brun' else .4, .55 if pal != 'brun' else .78, .1, seed+i*50+j, .12 if pal in ('brun', 'mix', 'ocre') and r.random() < .5 else 0)
            C.blade(*pt(1-.5/m), ang, ln*.6/m+3, sp*.1, col, tip, 0, 0, 2, 3, 1, 0, tl, .5, .7, .55, .1, seed+i)
            C.stem([pt(0), pt(.5), pt(.97)], max(sp*.055, 1.4), .7, c1*.9)
    xs = np.linspace(0, w*.985, 24); rc = dict(vert=(.16, .16, .06), clair=(.2, .18, .065), vertj=(.22, .19, .07), jaune=(.25, .19, .08), brun=(.12, .065, .035), ocre=(.2, .12, .05), mix=(.18, .12, .05))[pal]; C.stem(np.c_[xs, wob(xs)], max(h*.022, 2.2), 1., rc); return C.img()
def strip(w, h, seed, kind):
    """bande de rachis opaque, axe horizontal (gauche = base)"""
    n1 = noise(h, w, 90, seed); g = cv2.resize(np.random.default_rng(seed).random((h, w//14)).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC); y = np.linspace(-1, 1, h)[:, None]; x = np.linspace(0, 1, w)[None]
    if kind == 'dry': base = np.array([.17, .15, .06]); c = base*(.8+.4*g)[..., None]*(1-.35*smooth(.5, 0, np.abs(y))[..., None]*.6); k = smooth(.45, 0, x+0*y); c = c*(1-.45*k[..., None])+np.array([.1, .055, .03])*.45*k[..., None]
    else: base = np.array([.25, .17, .07]); c = base*(.75+.5*g)[..., None]; k = smooth(.22, 0, x+0*y+.2*(n1-.5)); c = c*(1-k[..., None])+np.array([.075, .046, .028])*k[..., None]; c = c*(1-.3*smooth(.5, .75, n1))[..., None]
    hgt = (g-.5)*1.5; a = np.ones((h, w), 'f4')
    if kind == 'dry':    # ecailles rousses (paleae), denses a la base
        C = Can(w, h); C.c[:] = cv2.resize(c.astype('f4'), (w*SS, h*SS)); C.a[:] = 1; r = np.random.default_rng(seed)
        for _ in range(620): u = r.random()**2.2; C.blade(u*w, r.uniform(0, h), r.normal(0, .5), r.uniform(12, 40)*(1.1-u), r.uniform(1.2, 3), np.array([.2, .105, .045])*r.uniform(.5, 1.3), None, 0, 0, 1, 1.4, 1, r.normal(0, .3), r.normal(0, .3, 2), .3, .4, .6, .1, 0)
        return C.img()
    return Img(l2s(c), a, height2normal(hgt), .5+.2*(g-.5), .08)
def frond(tiles, kind, w, h, lay, seed, stem):
    """compose la fronde a plat (axe horizontal, pointe a droite) a partir des tuiles de pennes"""
    S2 = 2; W, H = w*S2, h*S2; acc = {k: np.zeros((H, W)+((3,) if k in 'cn' else ()), 'f4') for k in 'cnrt'}; acc['n'][:] = .5; A = np.zeros((H, W), 'f4')
    def draw(im, x, y, ang, L, Wd, flip):
        nonlocal A
        tw, th = im.wh; k = L*W/tw; k2 = Wd*W/th; ca, sa = np.cos(ang), np.sin(ang); f = -1 if flip else 1
        M = np.float32([[ca*k, sa*k2*f, x*W-sa*k2*f*th/2], [-sa*k, ca*k2*f, H/2-ca*k2*f*th/2]]); d = lambda q, **kw: cv2.warpAffine(q, M, (W, H), flags=cv2.INTER_AREA if 0 else cv2.INTER_LINEAR, **kw)
        s = max(1/max(k, 1e-3), 1/max(k2, 1e-3))/2.5; al = np.clip(d(blur(im.a, s) if s > .5 else im.a), 0, 1); v = im.n*2-1; vy = v[..., 1]*f; v = np.stack([v[..., 0]*ca-vy*sa, v[..., 0]*sa+vy*ca, v[..., 2]], -1)
        for q, src in (('c', im.c), ('n', v*.5+.5), ('r', im.r), ('t', im.t)):
            z = d((blur(src, s) if s > .5 else src).astype('f4'), borderMode=cv2.BORDER_REPLICATE); e = al[..., None] if z.ndim == 3 else al; acc[q] = acc[q]*(1-e)+z*e
        A = 1-(1-A)*(1-al)
    for t, x, sd, ang, L, Wd in lay: draw(tiles[t], x, 0, ang*sd, L, Wd, sd < 0)
    C = Can(w, h); C.stem([(0, h/2), (w*.6, h/2), (w*.97, h/2)], h*.026, 1, stem); s = C.img()
    for q in 'cnrt': e = s.a[..., None] if acc[q].ndim == 3 else s.a; acc[q] = cv2.resize(acc[q], (w, h), interpolation=cv2.INTER_AREA)*(1-e)+getattr(s, q)*e
    return Img(acc['c'], 1-(1-cv2.resize(A, (w, h), interpolation=cv2.INTER_AREA))*(1-s.a), acc['n'], acc['r'], acc['t']).dil(.45, 1)
# geometrie de fronde partagee : (tuile, x le long du limbe 0..1, cote, angle, longueur m, largeur m)
def lay_dry(L, half, n, seed, tiles, front=None, pd1=.93):
    """front : limite du jaunissement, qui part de la base du limbe (0..1)"""
    r = np.random.default_rng(seed); u = np.linspace(0, 1, n)**.86; x = .035+.84*u; out = []
    for i, q in enumerate(x):
        ln = half*np.interp(q, [0, .12, .4, .65, .88, 1], [.52, .78, 1, .78, .33, .12]); dx = (x[min(i+1, n-1)]-x[max(i-1, 0)])/2*L
        for sd in (1, -1): out.append([(tiles[0 if r.random() < pd1 else 1] if front is None else ('dy' if q < front+r.normal()*.05 else 'd2' if r.random() < pd1 else 'd1')) if q < .55 else tiles[2] if q < .75 else tiles[3], q+sd*.0035, sd, np.radians(np.interp(q, [0, .5, 1], [98, 80, 58])+r.normal()*2.5), ln*r.uniform(.94, 1.04), max(min(dx*1.22, ln*.42), ln*.2)])
    return out
if __name__ == '__main__':
    A = Atlas(); T = {}
    def tile(k, w, h, x, y, *a, **kw): T[k] = pinna(w-8, h-8, *a, **kw); im = Img(np.zeros((h, w, 3)), np.zeros((h, w)));  [getattr(im, q).__setitem__((slice(4, h-4), slice(4, w-4)), getattr(T[k], q)) for q in 'canrt']; m = np.zeros((h, w), bool); m[4:-4, 4:-4] = True; i = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); [setattr(im, q, getattr(im, q)[i[0], i[1]]) for q in 'cnrt']; A.put(k, im, x, y)
    tile('d1', 1024, 212, 0, 0, 25, 'vert', 1); tile('d2', 1024, 212, 1024, 0, 24, 'clair', 2, miss=.03); tile('dy', 1024, 212, 0, 212, 25, 'jaune', 3); tile('db', 1024, 212, 1024, 212, 24, 'brun', 4, crisp=.75, miss=.07)
    tile('d3', 680, 212, 0, 424, 17, 'vert', 5, teeth=5); tile('d4', 440, 212, 680, 424, 11, 'vert', 6, teeth=4); tile('dA', 440, 212, 1120, 424, 14, 'vert', 7, env=env_apex, teeth=3); tile('db3', 488, 212, 1560, 424, 12, 'brun', 8, crisp=.7, teeth=4, miss=.05)
    tile('p1', 1024, 340, 0, 636, 25, 'vertj', 11, env=env_brk, kind='brk'); tile('p2', 1024, 340, 1024, 636, 24, 'ocre', 12, env=env_brk, kind='brk', crisp=.15); tile('p3', 1024, 340, 0, 976, 24, 'brun', 13, env=env_brk, kind='brk', crisp=.55, miss=.05); tile('p4', 1024, 340, 1024, 976, 25, 'mix', 14, env=env_brk, kind='brk', crisp=.2)
    tile('q1', 660, 340, 0, 1316, 15, 'vertj', 15, env=env_brk, kind='brk'); tile('q3', 660, 340, 660, 1316, 15, 'brun', 16, env=env_brk, kind='brk', crisp=.5); tile('pA', 364, 340, 1320, 1316, 11, 'vertj', 17, env=env_apex, kind='brk'); tile('pB', 364, 340, 1684, 1316, 11, 'brun', 18, env=env_apex, kind='brk', crisp=.4)
    BL, HF = .72, .135
    for k, (tl, ap, st, sd) in enumerate([(('d1', 'd2', 'd3', 'd4'), 'dA', (.17, .15, .06), 1), (('d2', 'dy', 'd3', 'd4'), 'dA', (.2, .16, .07), 2), (('db', 'db', 'db3', 'db3'), 'db3', (.12, .065, .035), 3)]):
        w, h = 660, 248; ly = [(t, x, s, a, L/BL, W/BL*.9) for t, x, s, a, L, W in lay_dry(BL, HF, 27, sd, tl, .3 if k == 1 else None)][::-1]; ly = [(ap, .855, 1, 0, .145, .058)]+ly; f = frond(T, 'dry', w, h, ly, sd, st); f.r = np.clip(f.r+.12, 0, 1); A.put(f'F{k}', f, k*664, 1656)
    A.put('sd', strip(2048, 68, 1, 'dry'), 0, 1908); A.put('sb', strip(2048, 68, 2, 'brk'), 0, 1980)
    A.save('prop_fougere', 90, 92); json.dump(A.cells, open(f'{RAW}/fern_cells.json', 'w'))
    b = np.full((2048, 2048, 3), .55, 'f4'); cv2.imwrite(f'{ROOT}/shots/under/_fern_atlas.png', (np.clip(b*(1-A.a[..., None])+A.c*A.a[..., None], 0, 1)*255)[..., ::-1])
