"""Maillages fougere_a/b (Dryopteris) et fougere_c (Pteridium). Atlas : under_fern_tex.py"""
from under_fern_tex import *
A = Atlas(); A.cells = {k: tuple(v) for k, v in json.load(open(f'{RAW}/fern_cells.json')).items()}
AO = dict(rays=40, dist=.7, thru=.5, floor=.18, power=.9)
def penna(M, tile, o, d, up, L, W, env, segs, vfold, droop, twist, phase, wind, rng, wavy=0, cols=3):
    """carte de penne : o attache, d direction, up normale ; pliee en V, retombante ; stations 0..1"""
    d = unit(d); up = unit(up-d*(up@d)); sd = np.cross(up, d); P, UV, N, C, I = [], [], [], [], []; st = np.linspace(0, 1, segs+1)**.93; q = o.copy(); ang = 0; prev = 0; wa = rng.uniform(0, 6)
    for j, s in enumerate(st):
        if j: ang = droop*(s-.5/segs)*1.1; q = q+(d*np.cos(ang)-up*np.sin(ang))*(s-prev)*L; prev = s
        dd = d*np.cos(ang)-up*np.sin(ang); uu = up*np.cos(ang)+d*np.sin(ang); tw = twist*s+wavy*np.sin(s*7+wa); ss = sd*np.cos(tw)+uu*np.sin(tw); un = uu*np.cos(tw)-sd*np.sin(tw); e = min(float(env(s))+.05, 1.); v = vfold*(1-.35*s)
        cs = (-1, 0, 1) if j < segs or segs < 2 else (0,)
        for c in cs:
            P.append(q+(ss*c*np.cos(v)+un*abs(c)*np.sin(v))*e*W/2); UV.append(A.uv(tile, .004+.992*s, .5+.5*c*e)); N.append(un*np.cos(v)-ss*c*np.sin(v)*.8); C.append((1, min(wind+.25*s+.08*abs(c), 1), phase, .1+.5*s+.4*abs(c)))
    for j in range(segs):
        a, b = 3*j, 3*j+3
        if j == segs-1 and segs >= 2: I += [(a, a+1, b), (a+1, a+2, b)]
        else: I += [(a, a+1, b+1), (a, b+1, b), (a+1, a+2, b+2), (a+1, b+2, b+1)]
    P = np.array(P); I = np.array(I); N = unit(N); f = np.cross(P[I[0, 1]]-P[I[0, 0]], P[I[0, 2]]-P[I[0, 0]])
    if f@N[I[0, 0]] < 0: I = I[:, ::-1]
    M.add(P, I, UV, C, N)
def curve(L, th0, bend, pw, yaw, side, n=40, kink=None):
    """axe de fronde : elevation th0 (rad) qui diminue de 'bend' ; courbure laterale side"""
    s = np.linspace(0, 1, n); th = th0-bend*s**pw; ya = yaw+side*s**1.5
    if kink: th = th-kink[1]*smooth(kink[0]-.02, kink[0]+.02, s); ya = ya+kink[2]*smooth(kink[0]-.02, kink[0]+.02, s)
    d = np.stack([np.cos(th)*np.cos(ya), np.sin(th), np.cos(th)*np.sin(ya)], -1); return s, np.r_[[np.zeros(3)], np.cumsum((d[1:]+d[:-1])/2, 0)*L/(n-1)]
def at(s, P, q):
    p = np.array([np.interp(q, s, P[:, k]) for k in range(3)]); e = .015; a = np.array([np.interp(min(q+e, 1), s, P[:, k]) for k in range(3)]); b = np.array([np.interp(max(q-e, 0), s, P[:, k]) for k in range(3)]); return p, unit(a-b)
def dryo(name, seed, nf, H, spec):
    """couronne ; spec : liste par fronde (type, th0, bend) sinon tire au hasard"""
    r = np.random.default_rng(seed); L0, L1, L2 = Mesh(), Mesh(), Mesh(); ga = 2.39996
    for f in range(nf):
        kind = spec[f] if f < len(spec) else 'v'; ph = r.random(); kind = 'w' if kind == 'v' and f % 3 == 1 else kind; yaw = f*2*np.pi/nf*1+r.normal()*.22 if f < nf*.62 else f*ga+r.normal()*.2
        inner = f >= nf*.62; L = H*r.uniform(.9, 1.12)*(1 if not inner else .8); kink = None; th0 = np.radians(r.uniform(62, 72) if not inner else r.uniform(76, 85)); bend = np.radians(r.uniform(52, 80) if not inner else r.uniform(42, 64)); pw = r.uniform(1.25, 1.7); side = r.normal()*.28
        if kind == 'b': th0 = np.radians(r.uniform(38, 55)); bend = np.radians(r.uniform(70, 95)); pw = 1.0; kink = (r.uniform(.3, .5), .5, r.normal()*.5)
        if kind == 'c': kink = (r.uniform(.42, .6), np.radians(r.uniform(45, 75)), r.normal()*.6)
        if kind == 'y': th0 -= .25; bend += .15
        s, P = curve(L, th0, bend, pw, yaw, side, kink=kink); b0 = np.array([np.cos(yaw), 0, np.sin(yaw)])*r.uniform(.012, .035)+[0, -.025, 0]; P = P+b0
        lowy = .012+.02*r.random(); P[:, 1] = np.where(np.arange(len(P)) > 6, np.maximum(P[:, 1], lowy+.012*np.sin(np.arange(len(P)))), P[:, 1]); st = .2 if not inner else .24     # stipe
        tl = {'v': ('d1', 'd2', 'd3', 'd4'), 'w': ('d2', 'd1', 'd3', 'd4'), 'c': ('d2', 'dy', 'd3', 'd4'), 'y': ('dy', 'd2', 'd3', 'd4'), 'b': ('db', 'db', 'db3', 'db3')}[kind]; ap = 'db3' if kind == 'b' else 'dA'; F = {'v': 'F0', 'w': 'F1', 'c': 'F1', 'y': 'F1', 'b': 'F2'}[kind]; roll = r.normal()*.18
        hor = lambda t: unit(np.cross(np.cross(t, [0, 1, 0]) if abs(t[1]) < .97 else [np.sin(yaw), 0, -np.cos(yaw)], t))
        nr = 9; q = np.linspace(0, .97, nr+1); C = np.stack([np.ones(nr+1), q**1.6*.75, np.full(nr+1, ph), q*0], -1)
        L0.add(*tube(np.array([at(s, P, x)[0] for x in q]), np.interp(q, [0, .2, 1], [.0042, .0028, .0007]), 3, lambda u, v: A.uv('sd', v*.98+.01, u), C))
        BL = L*(1-st); half = BL*.182*r.uniform(.92, 1.08); lay = lay_dry(BL, half, 26, seed*31+f, tl, dict(y=.62, c=.2, w=.1).get(kind)); crisp = kind == 'b'
        for t, x, sd, ang, ln, wd in lay:
            if (crisp and r.random() < .12) or r.random() < .012: continue
            p, T = at(s, P, st+(1-st)*x); U = hor(T); S = np.cross(T, U); a = ang+r.normal()*(.075+.12*crisp); U2 = unit(U+S*roll+r.normal(0, .1+.2*crisp, 3)); ln = ln*(1 if r.random() > .06 else r.uniform(.45, .8)); d = T*np.cos(a)+S*sd*np.sin(a)+U2*(.1+r.normal()*(.1+.2*crisp)); w = .1+.65*(st+(1-st)*x)**1.5
            seg = 3 if ln > .05 else 2; penna(L0, t, p, d, U2, ln, wd*1.1, env_dry, seg, .26+r.normal()*.09, r.uniform(.25, .75)+.7*crisp, r.normal()*(.16+.4*crisp), (ph+.13*r.random()) % 1, w, r, .06+.2*crisp)
            penna2(L1, t, p, d, U2, ln, wd*1.45, .4+.7*crisp, ph, w)   # moyenne distance : une foliole par triangle, le jour passe entre les pennes
        p, T = at(s, P, st+(1-st)*.862); penna(L0, ap, p, T, hor(T), BL*.142, BL*.06, env_apex if ap == 'dA' else env_dry, 3, .2, .5, 0, ph, .85, r)
        # L1 / L2 : bande pliee
        for M, n in ((L1, 8), (L2, 2)):
            q = np.linspace(0, 1, n+1); V, UV, N, Cc = [], [], [], []
            for x in q:
                p, T = at(s, P, st+(1-st)*x); U = hor(T); S = np.cross(T, U); U = unit(U+S*roll); S = np.cross(T, U); e = np.interp(x, [0, .12, .4, .7, .9, 1], [.5, .78, 1.0, .74, .38, .08])
                for c in ((-1, 0, 1) if n > 2 else (-1, 0, 1)): V.append(p+S*c*e*BL*.176*np.cos(.18)+U*abs(c)*e*BL*.176*(.18-.38*e*(n > 2))); UV.append(A.uv(F, x*.995, .5+.5*c*min(e, 1))); N.append(unit(U-S*c*.15)); Cc.append((1, .1+.75*(st+(1-st)*x)**1.5, ph, abs(c)*.6))
            I = grid_idx(3, n+1); V = np.array(V); 
            if np.cross(V[I[0, 1]]-V[I[0, 0]], V[I[0, 2]]-V[I[0, 0]])@N[0] < 0: I = I[:, ::-1]
            if n == 2: M.add(V, I, UV, Cc, N)
            if n == 2: L2.add(*tube(np.array([at(s, P, x)[0] for x in (0, st+.02)]), [.0055, .0045], 2, lambda u, v: A.uv('sd', v*.2+.01, u), np.stack([np.ones(2), np.array([0, .06]), np.full(2, ph), np.zeros(2)], -1))[:5]) if f < 11 else None
            if n > 2: qq = np.array([0, .1, .2, .5, .9]); L1.add(*tube(np.array([at(s, P, x)[0] for x in qq]), [.004, .0035, .003, .002, .001], 3, lambda u, v: A.uv('sd', v*.98+.01, u), np.stack([np.ones(5), qq**1.6*.75, np.full(5, ph), qq*0], -1)))
    # souche : bases d'anciens stipes ecailleux
    for i in range(16):
        y = r.uniform(0, 6.28); e = r.uniform(.5, 1.2); d = np.array([np.cos(y)*np.cos(e), np.sin(e), np.sin(y)*np.cos(e)]); o = np.array([np.cos(y), 0, np.sin(y)])*r.uniform(0, .03)+[0, -.025, 0]; l = r.uniform(.035, .085)
        L0.add(*tube([o, o+d*l*.6, o+d*l+[0, .006, 0]], [.0065, .005, .0018], 4, lambda u, v: A.uv('sd', v*.05+.005, u), (1, 0, .5, 0)))
    save(name, (L0, L1, L2), 'fougere male (Dryopteris filix-mas)')
def save(name, Ms, esp):
    R = max(np.hypot(m.arr()[0][:, 0], m.arr()[0][:, 2]).max() for m in Ms); H = Ms[0].arr()[0][:, 1].max(); meta = dict(tex='prop_fougere', espece=esp, radius=round(float(R), 3), height=round(float(H), 3), note='n.a = transmission ; col.a = flottement'); ao = [AO, dict(AO, rays=24), dict(AO, rays=24, thru=.6)]
    meshio.save(f'assets/props/{name}.json', lodfit([m.out(f'{name}_L{i}', ao[i], meta) for i, m in enumerate(Ms)], 'prop_fougere')); print(name, [m.tris for m in Ms], round(R, 2), round(H, 2))
def brack(name, seed, stems):
    r = np.random.default_rng(seed); L0, L1, L2 = Mesh(), Mesh(), Mesh()
    for f, (x0, z0, yaw, H, kind) in enumerate(stems):
        ph = r.random(); Ls = H*.56; LB = H*.78; s, P = curve(Ls+LB, np.radians(r.uniform(74, 86)), np.radians(r.uniform(78, 100)), 2.0, yaw, r.normal()*.25, n=60); P[:, [0, 2]] += (np.sin(np.linspace(0, 1, 60)*np.pi*r.uniform(1.2, 2.2)+r.uniform(0, 3))*r.uniform(.01, .022))[:, None]*[-np.sin(yaw), np.cos(yaw)]; P = P-P[0]*[1, 0, 1]+[x0, -.03, z0]; st = Ls/(Ls+LB); full = {'v': ('p1', 'p4', 'q1', 'pA'), 'm': ('p4', 'p2', 'q1', 'pB'), 'o': ('p2', 'p4', 'q3', 'pB'), 'b': ('p3', 'p3', 'q3', 'pB')}[kind]; crisp = {'v': 0, 'm': .25, 'o': .35, 'b': .9}[kind]
        hor = lambda t: unit(np.cross(np.cross(t, [0, 1, 0]) if abs(t[1]) < .985 else [np.sin(yaw), 0, -np.cos(yaw)], t))
        def rach(M, n, k): q = np.linspace(0, .97, n+1); M.add(*tube(np.array([at(s, P, x)[0] for x in q]), np.interp(q, [0, .4, 1], [.0048, .0036, .0008]), k, lambda u, v: A.uv('sb', v*.98+.01, u), np.stack([np.ones(n+1), q**1.7*.7, np.full(n+1, ph), q*0], -1)))
        rach(L0, 14, 5); rach(L1, 6, 3); rach(L2, 2, 2); np_ = 13
        for i in range(np_):
            x = .005+.9*(i/(np_-1))**.8; ln = LB*np.interp(x, [0, .15, .45, .75, 1], [.52, .5, .36, .19, .08])*r.uniform(.9, 1.06); a0 = np.interp(x, [0, .5, 1], [84, 70, 52])
            for sd in (1, -1):
                if r.random() < .03+.08*crisp: continue
                p, T = at(s, P, min(st+(1-st)*x+sd*.004, 1)); U = hor(T); S = np.cross(T, U); a = np.radians(a0+r.normal()*5); U2 = unit(U*.8+np.array([0, .45, 0])+r.normal(0, .07+.16*crisp, 3)); d = T*np.cos(a)+S*sd*np.sin(a)+U2*(.06+r.normal()*.08); t = full[0 if r.random() < .65 else 1] if x < .55 else full[2]; w = .15+.6*(st+(1-st)*x)**1.7; wd = ln*(.36 if t[0] == 'p' else .5); pp = (ph+.2*r.random()) % 1; dr = r.uniform(.3, .75)+.8*crisp; tw = r.normal()*(.12+.4*crisp); vf = .12+r.normal()*.07; sg = 7 if x < .4 else 5 if x < .7 else 3
                penna(L0, t, p, d, U2, ln, wd, env_brk, sg, vf, dr, tw, pp, w, r, .07+.16*crisp); penna(L1, t, p, d, U2, ln, wd, env_brk, 3, vf, dr, tw, pp, w, r, .05)
                if ln > LB*.2: penna2(L2, t, p, d, U2, ln, wd, dr, pp, w)
        p, T = at(s, P, st+(1-st)*.9); penna(L0, full[3], p, T, hor(T), LB*.13, LB*.12, env_apex, 3, .1, .5, 0, ph, .85, r); penna(L1, full[3], p, T, hor(T), LB*.13, LB*.12, env_apex, 2, .1, .5, 0, ph, .85, r)
    save(name, (L0, L1, L2), 'fougere aigle (Pteridium aquilinum), octobre')
def penna2(M, t, o, d, up, L, W, dr, ph, w):
    d = unit(d-up*.35*dr); up = unit(up-d*(up@d)); S = np.cross(up, d); P = [o-S*W*.42, o+S*W*.42, o+d*L]; e = .5
    M.add([o-S*W*.55, o+S*W*.55, o+d*L*1.02], [[0, 1, 2]] if np.cross(S*W, d*L)@up > 0 else [[0, 2, 1]], [A.uv(t, 0, 0), A.uv(t, 0, 1), A.uv(t, .99, .5)], [(1, w, ph, .3), (1, w, ph, .3), (1, min(w+.25, 1), ph, .8)], [up]*3)
if __name__ == '__main__':
    w = sys.argv[1:] or 'abc'
    if 'a' in w: dryo('fougere_a', 5, 13, 1.0, ['v', 'v', 'y', 'v', 'b', 'v', 'v', 'c'])
    if 'b' in w: dryo('fougere_b', 23, 10, .84, ['v', 'b', 'v', 'v', 'c', 'y', 'v'])
    if 'c' in w: brack('fougere_c', 9, [(.03, -.02, .3, 1.02, 'v'), (.12, .17, 2.3, .86, 'm'), (-.2, .11, 4.0, .8, 'o'), (.1, -.22, 5.3, .58, 'b'), (-.17, -.15, 2.9, .72, 'm')])
