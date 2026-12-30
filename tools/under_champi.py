"""Champignons : cepe, touffe d'hypholomes, amanite tue-mouches. Atlas prop_champi 1024x1024."""
from under_lib import *
from under_debris import lathe
def per(f, h, w, *a, **k):
    e = w//4; q = f(h, w+e, *a, **k); t = np.linspace(0, 1, e)[None]; o = q[:, :w].copy(); o[:, :e] = q[:, w:]*(1-t)+q[:, :e]*t; return o
def N(h, w, c, s, o=4): return per(noise, h, w, c, s, o)
def lines(h, w, n, seed, jit=.5):
    x = np.arange(w)/w*n; r = np.random.default_rng(seed); k = np.floor(x).astype(int); f = x-k; am = r.uniform(1-jit, 1, n)[k % n]; return np.repeat((np.abs(f-.5)*2*am)[None], h, 0).astype('f4')
def tex():
    A = Atlas(1024, 1024); V = lambda h: np.linspace(1, 0, h)[:, None]; G = lambda a, b, k: np.array(a)*(1-k[..., None])+np.array(b)*k[..., None]
    def P(n, c, hgt, r, t, x, y): A.put(n, Img(l2s(np.clip(c, 0, 1)), None, height2normal(hgt), np.clip(r, .08, 1), t), x, y)
    def crumbs(c, hh, seed, n=26, dark=(.05, .035, .025)):
        """debris de terre / humus colles"""
        h, w = hh.shape; k = smooth(.86, .92, N(h, w, 9, seed, 2))*smooth(.5, .62, N(h, w, 90, seed+1)); return c*(1-k[..., None]*.8)+np.array(dark)*k[..., None]*.8, hh+k*1.6
    w = 500; h = 250; v = V(h)   # v=0 bord -> 1 sommet
    a, b, f = N(h, w, 120, 1), N(h, w, 24, 2, 5), N(h, w, 5, 3, 2); c = G((.33, .205, .095), (.135, .068, .028), np.clip(smooth(0, .5, v)*.75+(a-.5)*.7+(b-.5)*.35, 0, 1)); c *= (.88+.24*f)[..., None]; c, hh = crumbs(c, b*2.2+a*5+f*.5, 4); P('cepe_c', c, hh, .42+.25*b, .15, 0, 0)
    for nm, cc, x in (('cepe_p', ((.5, .43, .2), (.33, .29, .1)), 0),):
        h2 = 120; r = np.random.default_rng(5); g = cv2.GaussianBlur((r.random((h2, w)) > .86).astype('f4'), (0, 0), .9)*3; P(nm, G(*cc, N(h2, w, 60, 6))*(1-.4*np.clip(g, 0, 1))[..., None], -g*1.5, .8, .2, x, 254)
    h3 = 250; v = V(h3); X = np.arange(w)[None]; m = np.zeros((h3, w), 'f4'); r = np.random.default_rng(9); warp = N(h3, w, 40, 7)*16  # reticule
    Y = np.arange(h3)[:, None]; w2 = N(h3, w, 22, 71)*20; d = np.minimum(np.abs(((X+Y*.5+warp+w2) % 12.5)-6.25), np.abs(((X-Y*.45+warp-w2+(w2*0)) % 12.5)-6.25)); m = np.exp(-(d/1.1)**2)*smooth(.45, 1., v)*N(h3, w, 30, 72)*1.3; a = N(h3, w, 70, 8); c = G((.55, .44, .3), (.36, .25, .15), np.clip(a*1.1-.1, 0, 1)); c = c*(1-m[..., None]*.0)+np.array([.62, .55, .42])*m[..., None]*.3*(.4+v)[..., None]; k = smooth(.28, .02, v+(a-.5)*.2); c = c*(1-k[..., None]*.75)+np.array([.09, .06, .04])*k[..., None]*.75; hh = m*2.+a*2+N(h3, w, 7, 77)*1.2; P('cepe_s', c, hh, .7, .15, 0, 378)
    v = V(h); a, b = N(h, w, 90, 20), N(h, w, 14, 21); fi = lines(h, w, 90, 3); c = G((.34, .235, .085), (.235, .105, .036), np.clip(smooth(.1, .6, v)*1.05+(a-.5)*.6, 0, 1)); e = smooth(.2, 0, v)*(.5+.8*b); c = c*(1-.55*e[..., None])+np.array([.18, .14, .05])*.55*e[..., None]; c *= (.9+.2*b)[..., None]*(1-.1*fi*(v < .3))[..., None]; c, hh = crumbs(c, a*3+b, 23); P('hy_c', c, hh, .42+.2*a, .3, 512, 0)
    g = lines(120, w, 84, 4); P('hy_g', G((.32, .29, .1), (.17, .17, .075), N(120, w, 60, 24))*(.35+.65*g)[..., None], g*4, .75, .3, 512, 254)
    v = V(h3); a = N(h3, w, 50, 25); fb = N(h3, w, 6, 26, 2); c = G((.42, .34, .11), (.2, .095, .03), np.clip(1.05-v*1.25+(a-.5)*.4, 0, 1))*(.85+.3*fb)[..., None]; P('hy_s', c, fb*1.5, .5, .25, 512, 378)
    v = V(h); a, b = N(h, w, 130, 30), N(h, w, 20, 31); c = G((.36, .115, .035), (.215, .034, .017), np.clip(smooth(0, .4, v)*.8+(a-.5)*.9, 0, 1))*(.88+.24*b)[..., None]; hh = a*3; r = np.random.default_rng(33); fx = N(h, w, 9, 34, 3); Y, X = np.mgrid[0:h, 0:w]
    for i in range(80):   # verrues blanches
        vv = r.uniform(.06, 1)**.75; y = (1-vv)*h; R = r.uniform(2.5, 7.5); st = 1/max(np.cos(vv*np.pi/2), .12); x = r.uniform(0, w); dx = (X-x+w/2) % w-w/2; q = np.hypot(dx/min(st, 6), Y-y)+(fx-.5)*6; k = np.clip((R-q)/1.4+.5, 0, 1); c = c*(1-k[..., None])+np.array([.66, .6, .47])*(.75+.35*fx)[..., None]*k[..., None]; hh = hh+k*3.2
    c, hh = crumbs(c, hh, 35); P('am_c', c, hh, .52+.15*b+.25*(lum(c) > .35), .12, 0, 632)
    g = lines(120, w, 110, 5); P('am_g', np.array([.66, .61, .5])*(.45+.55*g)[..., None], g*4, .75, .35, 0, 886)
    a, b = N(h3, w, 50, 40), N(h3, w, 8, 41, 3); v = V(h3); c = G((.7, .66, .56), (.5, .43, .31), np.clip(a*1.2-.3, 0, 1))*(.85+.25*b)[..., None]; hh = b*2+np.maximum(np.sin(v*70+a*7), 0)*smooth(.35, .2, v)*4; c = c*(1-.35*(np.maximum(-np.sin(v*70+a*7), 0)*smooth(.35, .2, v)))[..., None]; k = smooth(.12, .0, v+(a-.5)*.1); c = c*(1-.7*k[..., None])+np.array([.1, .07, .045])*.7*k[..., None]; P('am_s', c, hh, .72, .2, 512, 632)
    P('am_a', np.array([.68, .63, .5])*(.8+.3*N(120, w, 14, 43))[..., None]*(1-.15*lines(120, w, 60, 9))[..., None], lines(120, w, 60, 9)*2, .75, .4, 512, 886); A.save('prop_champi')
    b = A.c.copy(); cv2.imwrite(f'{ROOT}/shots/under/_champi_atlas.png', np.uint8(np.clip(b, 0, 1)*255)[..., ::-1]); return A
def shroom(M, A, o, tilt, yaw, cap, cr, ch, sh, sr, kind, k, nc, ns, seed, full=True, gill=.35, bend=0):
    """cap : profil (r,y) normalise du dessus bord->sommet ; cr rayon chapeau, ch hauteur, sh longueur pied, sr profil rayon du pied (liste)"""
    r = np.random.default_rng(seed); f = [r.normal(0, .045), r.normal(0, .03), r.uniform(0, 6), r.uniform(0, 6)]; sq = lambda a: 1+f[0]*np.cos(2*a+f[2])+f[1]*np.cos(3*a+f[3]); R = roty(yaw)@rotm([0, 0, 1], tilt); ph_ = r.random()
    t = np.linspace(0, 1, ns); path = np.stack([bend*np.sin(t*np.pi*.5)**2*sh, t*sh, 0*t], -1); top = path[-1]; d = unit(path[-1]-path[-2]) if ns > 1 else np.array([0, 1., 0]); Rc = rotm([0, 0, 1], -np.arctan2(d[0], d[1])*.8)
    def add(p, I, uv, n, wv): M.add(p@R.T+o, I, uv, (1, wv, ph_, 0), n@R.T)
    q = np.linspace(0, 1, nc)**.9; cp = np.asarray(cap, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cp*[cr, ch], axis=0), axis=1))]; s /= s[-1]; prof = np.stack([np.interp(q, s, cp[:, 0])*cr, np.interp(q, s, cp[:, 1])*ch], -1); prof[-1, 0] = 0
    p, I, uv, n = lathe(prof, k, lambda u, v: A.uv(kind+'_c', u, .01+.98*v), sq); a = np.arctan2(p[:, 2], p[:, 0]); rr = np.hypot(p[:, 0], p[:, 2])/cr; p[:, 1] += rr**2*ch*.12*(np.sin(2*a+f[3])+.6*np.sin(5*a+f[2])); add(p@Rc.T+top, I, uv, n@Rc.T, .06)
    if full:
        sp_ = sr[-1]; pr = np.array([[sp_*.9, gill*ch*.55], [cr*.6, gill*ch*.25], [prof[0, 0]*.99, prof[0, 1]]]); p, I, uv, n = lathe(pr, k, lambda u, v: A.uv(kind+('_p' if kind == 'cepe' else '_g'), u, v), sq); a = np.arctan2(p[:, 2], p[:, 0]); rr = np.hypot(p[:, 0], p[:, 2])/cr; p[:, 1] += rr**2*ch*.12*(np.sin(2*a+f[3])+.6*np.sin(5*a+f[2]))
        if n[:, 1].mean() > 0: n = -n; I = I[:, ::-1]
        add(p@Rc.T+top, I, uv, n@Rc.T, .06)
    if k > 5: path = np.r_[path, [path[-1]+d*gill*ch*.4]]
    rad = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(sr)), sr); kk = max(int(k*.6), 3); p, I, uv, col, n = tube(path, rad, kk, lambda u, v: A.uv(kind+'_s', u, .01+.98*v), (1, 0, 0, 0)); add(p, I, uv, n, .02)
    return R, top, sq
CEP = [(.86, -.04), (.97, .02), (1, .16), (.95, .42), (.78, .7), (.5, .9), (.22, .985), (0, 1)]; HYP = [(1, 0), (.97, .22), (.78, .58), (.45, .87), (.2, .97), (0, 1)]; AMA = [(.985, -.02), (1, .06), (.93, .3), (.75, .6), (.48, .85), (.2, .97), (0, 1)]
AO = dict(rays=40, dist=.12, thru=0, floor=.2, eps=.0008)
def out(name, Ms, esp):
    R = max(np.hypot(m.arr()[0][:, 0], m.arr()[0][:, 2]).max() for m in Ms); Hh = Ms[0].arr()[0][:, 1].max(); meta = dict(tex='prop_champi', espece=esp, radius=round(float(R), 3), height=round(float(Hh), 3), note='opaque ; n.a = transmission'); ms = [m.out(f'{name}_L{i}', AO, meta) for i, m in enumerate(Ms)]; [fitarea(m, ms[0], 'prop_champi', xz=(1, 1.3), stretchy=False) for m in ms[2:]]; lodfit(ms, 'prop_champi'); meshio.save(f'assets/props/{name}.json', ms); print(name, [m.tris for m in Ms], round(R, 3), round(Hh, 3))
if __name__ == '__main__':
    A = tex(); Ms = [Mesh(), Mesh(), Mesh()]
    for M, k, nc, ns, fl, k2 in ((Ms[0], 26, 10, 8, True, 18), (Ms[1], 10, 5, 4, True, 8), (Ms[2], 5, 3, 2, False, 4)):
        shroom(M, A, np.array([0, -.022, 0]), .07, .5, CEP, .05, .036, .088, [.021, .0255, .024, .019, .0155, .014], 'cepe', k, nc, ns, 1, fl, .45, .06)
        if k2: shroom(M, A, np.array([.062, -.02, .022]), -.16, .4, CEP, .024, .023, .046, [.014, .0165, .0145, .011, .0098], 'cepe', k2, max(nc-3, 4) if k2 > 4 else 2, max(ns-3, 3) if k2 > 4 else 2, 2, fl, .4, .05)
    out('champignon_a', Ms, 'cepe de Bordeaux (Boletus edulis)')
    Ms = [Mesh(), Mesh(), Mesh()]; r = np.random.default_rng(12)
    for i in range(10):
        a = i*2.39996; q = np.sqrt(i/10); cr = r.uniform(.0105, .0185)*(1.1-.25*q); sh = r.uniform(.045, .078)*(1-.35*q); o = np.array([np.cos(a)*q*.012, -.022, np.sin(a)*q*.012])
        for M, k, nc, ns, fl in ((Ms[0], 10, 5, 3, True), (Ms[1], 5, 3, 2, i < 1), (Ms[2], 3, 2, 1, False)):
            if M is Ms[2]:
                if i > 5: continue
                sa = r.bit_generator.state; p, I, uv, n = lathe([(cr, 0), (0, cr*.75)], 5, lambda u, v: A.uv('hy_c', u, .05+.6*v)); c = np.array([np.cos(a), 0, np.sin(a)])*q*.034+[0, sh-.022, 0]; M.add(p+c, I, uv, (1, .05, .5, 0), n); r.bit_generator.state = sa; continue
            shroom(M, A, o, -.1-.42*q, -a, HYP, cr, cr*.62, sh, [.0021, .002, .0022, .0024], 'hy', k, nc, ns, 50+i, fl, .5, .16*q)
    for a in (0, np.pi/2): c, s = np.cos(a)*.017, np.sin(a)*.017; Ms[2].add([[-c, -.02, -s], [c, -.02, s], [c, .05, s], [-c, .05, -s]], [[0, 1, 2], [0, 2, 3]], A.uv('hy_s', [0, .3, .3, 0], [0, 0, .7, .7]), (.45, .02, .5, 0))
    out('champignon_b', Ms, 'hypholome en touffe (Hypholoma fasciculare)')
    Ms = [Mesh(), Mesh(), Mesh()]
    for M, k, nc, ns, fl in ((Ms[0], 28, 10, 8, True), (Ms[1], 12, 6, 4, True), (Ms[2], 5, 3, 2, False)):
        R, top, sq = shroom(M, A, np.array([0, -.025, 0]), .09, 2., AMA, .046, .026, .108, [.0135, .0145, .0105, .0085, .0078, .0072], 'am', k, nc, ns, 7, fl, .3, .05)
        if fl:
            p, I, uv, n = lathe([(.0076, .004), (.013, -.002), (.0165, -.012)], k*2//3, lambda u, v: A.uv('am_a', u, 1-v), lambda a: 1+.09*np.sin(5*a)+.06*np.sin(9*a+1)); p[:, 1] += np.hypot(p[:, 0], p[:, 2])*.18*np.sin(3*np.arctan2(p[:, 2], p[:, 0])); M.add((p+top*[.82, .8, 1])@R.T+[0, -.025, 0], I if n[:, 1].mean() > 0 else I[:, ::-1], uv, (1, .03, .5, .3), (n if n[:, 1].mean() > 0 else -n)@R.T)
        if k >= 5: shroom(M, A, np.array([-.055, -.02, .035]), -.12, 1., [(.8, -.1), (.98, .1), (1, .4), (.8, .75), (.4, .96), (0, 1)], .017, .024, .042, [.0115, .012, .009, .008], 'am', *((14, 6, 4) if k == 28 else (6, 3, 2) if k == 12 else (4, 2, 2)), 9, k > 5, .2, .03)
    out('champignon_c', Ms, 'amanite tue-mouches (Amanita muscaria)')
