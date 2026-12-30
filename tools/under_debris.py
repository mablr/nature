"""Debris : brindilles, faine, gland, cone d'epicea. Atlas prop_debris 1024x1024."""
from under_lib import *
def sp(c): return np.array(c, 'f4')
def photo(name, x, y, w, h, sc=1):
    b = f'{RAW}/{name}/{name}_2K-PNG_'; f = lambda q: cv2.resize(q[y:y+int(h*sc), x:x+int(w*sc)], (w, h), interpolation=cv2.INTER_AREA)
    c = s2l(f(imread(b+'Color.png'))); L = lum(c); return c, L/(blur(L, 24)+1e-3), f(imread(b+'NormalGL.png'))
def tex():
    A = Atlas(1024, 1024)
    # ecorce de brindille, axe vertical (v = longueur) : 0..512 grise lisse lichen, 512..1024 brun sombre
    for k, (nm, tint, sd) in enumerate((('Bark007', (.150, .112, .078), 3), ('Bark012', (.085, .055, .036), 4))):
        w, h = 250, 1024; c, d, n = photo(nm, 300, 0, w, h, 1.95); c = (lum(c)[..., None]*.5+c*.5); c = c*(np.array(tint)/c.reshape(-1, 3).mean(0))*.45+np.array(tint)*np.clip(d, .5, 1.6)[..., None]*.55; g = noise(h, w, 80, sd, 5); r = np.random.default_rng(sd); c = c*(.7+.6*g)[..., None]; hh = np.zeros((h, w), 'f4'); Y, X = np.mgrid[0:h, 0:w]
        for _ in range(260):    # lenticelles
            y, x, a, b = r.uniform(0, h), r.uniform(0, w), r.uniform(1.2, 3), r.uniform(3, 8); y0, y1, x0, x1 = int(max(y-6, 0)), int(y+7), int(max(x-12, 0)), int(x+13); e = np.exp(-((Y[y0:y1, x0:x1]-y)/a)**2-((X[y0:y1, x0:x1]-x)/b)**2); c[y0:y1, x0:x1] += e[..., None]*sp([.12, .1, .075])*(1 if k == 0 else .6); hh[y0:y1, x0:x1] += e*1.5
        li = smooth(.62, .7, noise(h, w, 60, sd+7, 5)); c = c*(1-li[..., None]*.75)+sp([.19, .21, .13] if k == 0 else [.1, .12, .05])*li[..., None]*.75*np.clip(d, .6, 1.4)[..., None]; hh += li*1.2
        A.put(f'bark{k}', Img(l2s(c), None, nblend(nscale(n, .6), height2normal(hh)), .72, .9), 3+k*256, 0)
    # bois casse
    w = 120; Y, X = np.mgrid[0:w, 0:w]; R = np.hypot(X-60, Y-60); g = noise(w, w, 9, 5); c = sp([.42, .3, .18])*(.6+.6*g)[..., None]*(1-.12*np.sin(R*1.1))[..., None]*(1-.7*smooth(48, 58, R))[..., None]; A.put('bois', Img(l2s(c), None, height2normal(g*4), .8, .9), 516, 0)
    # cupule de faine exterieure (aiguillons) / interieure
    def bristles(w, h, n, sd, tip=True):
        im = np.zeros((h, w, 3), 'f4')+sp([.075, .042, .022]); hh = noise(h, w, 10, sd)*3; r = np.random.default_rng(sd); a = np.ones((h, w), 'f4')
        for _ in range(n):
            x, y = r.uniform(0, w), r.uniform(0, h); L = r.uniform(14, 34); an = r.normal(np.pi/2, .6); t = np.linspace(0, 1, 16); cu = r.normal()*.7; xs = x+np.cos(an+cu*t)*L*t; ys = y-np.sin(an+cu*t)*L*t; col = sp([.2, .115, .055])*r.uniform(.5, 1.5)
            pts = np.stack([xs, ys], -1); cv2.polylines(im, [(pts*8).astype(int)], False, [float(q) for q in col], 2 if r.random() < .5 else 1, cv2.LINE_AA, 3); cv2.polylines(hh, [(pts*8).astype(int)], False, float(5+r.random()*4), 2, cv2.LINE_AA, 3)
        return im, hh
    im, hh = bristles(256, 250, 900, 8); A.put('cup', Img(l2s(im), None, nscale(height2normal(blur(hh, .7)), .8), .85, .85), 648, 0)
    g = noise(250, 120, 30, 12, 5); st = noise(250, 120, 5, 13, 2); A.put('cupin', Img(l2s(sp([.3, .19, .1])*(.7+.5*g+.15*st)[..., None]), None, height2normal(g*2+st), .6, .7), 904, 0)
    r = np.random.default_rng(4); a = np.zeros((90, 256), 'f4'); im = np.zeros((90, 256, 3), 'f4')+sp([.13, .075, .038])      # frange d'aiguillons (alpha)
    for _ in range(90): x = r.uniform(0, 256); L = r.uniform(25, 80); t = np.linspace(0, 1, 14); cu = r.normal()*.5; pts = np.stack([x+np.sin(cu*t+r.normal()*.25)*L*t, 90-L*t], -1); cv2.polylines(a, [(pts*8).astype(int)], False, 1., 2, cv2.LINE_AA, 3); cv2.polylines(im, [(pts*8).astype(int)], False, [float(q) for q in sp([.22, .13, .065])*r.uniform(.5, 1.4)], 3, cv2.LINE_AA, 3)
    A.put('frange', Img(l2s(im), np.clip(a, 0, 1), None, .8, .8), 648, 254)
    def nutt(w, h, base, hi, sd, stripes):
        g = noise(h, w, 60, sd, 5); s = cv2.resize(np.random.default_rng(sd).random((5, w//5)).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC); v = np.linspace(1, 0, h)[:, None]; f = noise(h, w, 8, sd+1, 3); k = np.clip(g*.6+s*stripes+.1*f, 0, 1)[..., None]
        c = sp(base)*(1-k)+sp(hi)*k; c = c*(1-.35*smooth(.8, 1, v)[..., None])+sp([.3, .22, .12])*smooth(.22, .06, v)[..., None]*.6; m = smooth(.72, .8, noise(h, w, 40, sd+4, 5)); c = c*(1-.55*m[..., None]); return Img(l2s(c), None, height2normal(s*1.2+m*1.), .28+.2*g+.3*m, .9)
    A.put('faine', nutt(120, 200, (.1, .045, .02), (.21, .105, .045), 21, .5), 516, 124); A.put('gland', nutt(250, 250, (.15, .085, .034), (.31, .2, .085), 22, .55), 516, 350)
    # cupule de gland : ecailles
    w, h = 250, 130; hh = np.zeros((h, w), 'f4'); f = np.zeros((h, w), 'f4'); Y, X = np.mgrid[0:h, 0:w]
    for j in range(12, -1, -1):
        for i in range(-1, 20): x, y = (i+.5*(j % 2))*w/18, h-(12.-j)*h/11.; e = np.clip(1.15-np.abs((X-x)/8.5)**1.6-np.clip((Y-y)/12, -1.2, 5)**2*.9, 0, 1); hh = np.where(e > .05, e*4+(12-j)*.2, hh); f = np.where(e > .05, e, f)
    g = noise(h, w, 14, 5); A.put('glcup', Img(l2s(sp([.21, .165, .115])*(.45+.6*f+.3*(g-.5))[..., None]), None, height2normal(hh), .85, .9), 770, 350)
    # ecaille d'epicea (alpha, pointe en haut)
    for k in range(2):
        w, h = 250, 250; Y, X = np.mgrid[0:h, 0:w]; v = 1-Y/h; u = (X-w/2)/(w/2); n1 = noise(h, w, 22, 31+k, 3); hw = np.interp(v, [0, .12, .45, .75, .9, .97, 1], [.42, .66, .9, .74, .42, .2, .1]); hw = hw*(1+.05*np.sin(v*40+k)*(v > .7))+(n1-.5)*.07*(v > .6)
        a = np.clip((hw-np.abs(u))*w/2+.5, 0, 1)*np.clip((.985-v-.05*(n1-.5))*h, 0, 1); s = cv2.resize(np.random.default_rng(k).random((8, 60)).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC); e = np.clip((hw-np.abs(u))/.3, 0, 1)*np.clip((1-v)/.25, 0, 1)
        c = (sp([.105, .048, .022])*(1-smooth(.3, .95, v))[..., None]+sp([.32, .175, .075])*smooth(.3, .95, v)[..., None])*(.7+.5*s)[..., None]; c = c*(1-e[..., None]*.25)+sp([.38, .25, .14])*(1-smooth(0, .35, e))[..., None]*.35*(.5+n1)[..., None]
        A.put(f'ec{k}', Img(l2s(c), a, height2normal(s*2+np.sqrt(e)*7), .5+.2*s, .85).dil(.5, 1), 516+k*254, 604)
    # cone lointain (developpe) : ecailles imbriquees en spirale
    w, h = 500, 164; hh = np.zeros((h, w), 'f4'); f = hh.copy(); Y, X = np.mgrid[0:h, 0:w]
    for j in range(16, -2, -1):
        for i in range(-1, 9): x, y = (i+.5*(j % 2))*w/8, h-(16-j)*h/15.; e = np.clip(1-np.abs((X-x)/34)**2-np.clip((Y-y)/13, -1.0, 5)**2, 0, 1); hh = np.where(e > .03, np.sqrt(e)*8, hh); f = np.where(e > .03, .35+.65*np.clip(1-(Y-y+13)/30, 0, 1), f)
    A.put('cone', Img(l2s(sp([.27, .16, .08])*(f*(.75+.5*noise(h, w, 9, 3)))[..., None]), None, height2normal(hh), .6, .85), 516, 858); A.save('prop_debris'); return A
AO = dict(rays=32, dist=.05, thru=0, floor=.2, eps=.0004)
def smoothpath(P, n):
    P = np.asarray(P, float); t = np.linspace(0, 1, len(P)); q = np.linspace(0, 1, n); return np.stack([np.interp(q, t, P[:, k]) for k in range(3)], -1)
def twig(name, L, r0, seed, nb, A, bark, twist=.35):
    r = np.random.default_rng(seed); Ms = [Mesh(), Mesh(), Mesh()]
    def branch(o, yaw, L, r0, depth, elev):
        n = max(int(L/.028), 3) if depth == 0 else max(int(L/.03), 2); n = min(n, 9); P = [np.array(o, float)]; y = yaw; seg = L/n; dirs = []
        for i in range(n): y += r.normal()*twist*.6+(.16 if i % 2 else -.16); e = elev*(1-.7*i/n)+r.normal()*.1; d = np.array([np.cos(y)*np.cos(e), np.sin(e), np.sin(y)*np.cos(e)]); dirs.append((y, d)); P.append(P[-1]+d*seg)
        P = np.array(P); R = np.interp(np.linspace(0, 1, n+1), [0, 1], [r0, max(r0*.38, .0006)])*(1+.1*r.random(n+1)); P[:, 1] = np.maximum(P[:, 1], R*.7) if depth == 0 else np.maximum(P[:, 1], R*.5)
        v0 = r.uniform(0, .4); u0 = r.uniform(0, .5); k = 5 if depth == 0 else 3
        uvf = lambda u, v: A.uv(bark, u*.5+u0*.98, np.clip(v0+v*min(L*2.2, .58), 0, 1))
        Ms[0].add(*tube(P, R, k, uvf, (1, 0, r.random(), 0)))
        for e, s in ((0, -1), (n, 1)) if depth == 0 else ():     # sections cassees
            T, N, B = frames(P); a = np.linspace(0, 2*np.pi, k+1)[:-1]; ring = P[e]+(N[e]*np.cos(a)[:, None]+B[e]*np.sin(a)[:, None])*R[e]; c = P[e]+T[e]*s*R[e]*.7; V = np.r_[ring, [c]]; I = np.array([(i, (i+1) % k, k) for i in range(k)]); I = I if np.cross(V[I[0, 1]]-V[I[0, 0]], V[I[0, 2]]-V[I[0, 0]])@(T[e]*s) > 0 else I[:, ::-1]
            Ms[0].add(V, I, A.uv('bois', np.r_[.5+.45*np.cos(a), .5], np.r_[.5+.45*np.sin(a), .5]), (1, 0, 0, 0))
        if depth < 2:
            q = smoothpath(P, 4 if depth == 0 else 2); rq = np.linspace(R[0], R[-1], len(q))*1.1; Ms[1].add(*tube(q, rq, 3, uvf, (1, 0, .5, 0)))
        if depth == 0: q = smoothpath(P, 3); w = np.array([-np.sin(yaw), 0, np.cos(yaw)]); V = np.r_[q-w*r0*1.05, q+w*r0*1.05]; V[:3, 1] += r0*.1; V[3:, 1] += r0*2.; I = np.array([[0, 1, 3], [1, 4, 3], [1, 2, 4], [2, 5, 4]]); I = I if np.cross(V[1]-V[0], V[3]-V[0])[1] > 0 else I[:, ::-1]; Ms[2].add(V, I, A.uv(bark, np.r_[np.full(3, .1), np.full(3, .5)], np.tile([0, .4, .8], 2)), (.9, 0, .5, 0))
        return P, R, dirs
    P, R, D = branch((0, r0*.6, 0), 0, L, r0, 0, .05)
    for i in range(nb):
        j = int(np.interp(i, [0, max(nb-1, 1)], [1, len(P)-2])); s = 1 if i % 2 else -1; l = L*r.uniform(.22, .5)*(1-.4*j/len(P)); p2, r2, d2 = branch(P[j], D[min(j, len(D)-1)][0]+s*r.uniform(.6, 1.05), l, R[j]*.55, 1, r.uniform(-.05, .4))
        if l > .06 and r.random() < .7: jj = len(p2)//2; branch(p2[jj], d2[min(jj, len(d2)-1)][0]-s*r.uniform(.5, .9), l*.4, r2[jj]*.6, 2, r.uniform(0, .3))
    al = np.concatenate(Ms[0].p); off = (al.max(0)+al.min(0))/2; off[1] = max(np.percentile(al[:, 1], 12), .001)
    for M in Ms: M.p = [p-off for p in M.p]
    out(name, Ms)
def out(name, Ms, extra=None, ao=AO):
    R = max(np.hypot(m.arr()[0][:, 0], m.arr()[0][:, 2]).max() for m in Ms); H = Ms[0].arr()[0][:, 1].max(); meta = dict(tex='prop_debris', radius=round(float(R), 4), height=round(float(H), 4), note='opaque sauf frange de faine et ecailles (alpha) ; n.a = AO', **(extra or {}))
    ms = [m.out(f'{name}_L{i}', ao, meta) for i, m in enumerate(Ms)]
    for m in ms: m['col'][:, 3] = np.clip(m['nor'][:, 1], 0, 1)*.4 if 'brind' in name else 0
    if 'faine' in name or 'gland' in name: [fitarea(m, ms[0], 'prop_debris', xz=(1, 1.4), y=(.8, 1.5)) for m in ms[1:]]
    lodfit(ms, 'prop_debris'); meshio.save(f'assets/props/{name}.json', ms); print(name, [m.tris for m in Ms], round(R, 3), round(H, 3))
def lathe(prof, k, uvf, squash=None):
    """prof (n,2) rayon,y -> p, idx, uv, nor"""
    prof = np.asarray(prof, float); n = len(prof); a = np.linspace(0, 2*np.pi, k+1); rr = prof[:, 0][:, None]*np.ones(k+1); 
    if squash is not None: rr = rr*squash(a)[None]
    p = np.stack([rr*np.cos(a), np.repeat(prof[:, 1][:, None], k+1, 1), rr*np.sin(a)], -1).reshape(-1, 3); I = grid_idx(k+1, n); I = I[:, ::-1]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]; U, V = np.meshgrid(np.linspace(0, 1, k+1), L/L[-1])
    ar = np.linalg.norm(np.cross(p[I[:, 1]]-p[I[:, 0]], p[I[:, 2]]-p[I[:, 0]]), axis=1); I = I[ar > 1e-12]; N = normals(p, I).reshape(n, k+1, 3); s = N[:, 0]+N[:, -1]; N[:, 0] = N[:, -1] = s; N = unit(N).reshape(-1, 3); 
    for j in (0, n-1):
        if prof[j, 0] < 1e-6: N[j*(k+1):(j+1)*(k+1)] = [0, -1 if prof[j, 1] < prof[:, 1].mean() else 1, 0]
    if (N*p*[1, 0, 1]).sum() < 0: I = I[:, ::-1]; N = -N
    return p, I, uvf(U.ravel(), V.ravel()), N
def faine(A):
    r = np.random.default_rng(3); Ms = [Mesh(), Mesh(), Mesh()]; S = .021
    for v in range(4):
        y = v*np.pi/2+r.normal()*.12; op = r.uniform(.75, 1.15); R = roty(-y)
        def val(u, s, off=0): th = op*(.25+.95*s**1.3); lat = u*np.sin(np.pi*np.clip(s*.86+.14, 0, 1))**.8*.0075; rad = .002+s*S*np.sin(th*.85); up = .003+s*S*np.cos(th*.72); b = (u*u)*.004*np.sin(np.pi*s); return np.stack([rad-b*np.cos(th)-off*.6, up+b*.6+off*.6, lat], -1)
        for M, nu, nv in ((Ms[0], 3, 5), (Ms[1], 3, 3)):
            U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv)); u, s = U.ravel(), V.ravel(); I = grid_idx(nu, nv)
            if M is Ms[1]: I = I[[0, 1, 2, 3, 4, 5, 6, 7]] if len(I) >= 8 else I
            for off, c in ((0, 'cup'), (.0009, 'cupin')) if M is Ms[0] else ((0, 'cup'),):
                P = val(u, s, off)@R.T; J = I; f = np.cross(P[J[0, 1]]-P[J[0, 0]], P[J[0, 2]]-P[J[0, 0]]); c0 = np.array([np.cos(y), -.4, np.sin(y)]); want = 1 if c == 'cup' else -1
                if (f@c0)*want < 0: J = J[:, ::-1]
                M.add(P, J, A.uv(c, .5+.48*u, .02+.96*s), (1, 0, .5, 0))
        for e in (-1, 1):       # frange d'aiguillons
            s = np.linspace(.15, 1, 3); a = val(np.full(3, e*.95), s); b = val(np.full(3, e*1.0), s)+np.stack([np.zeros(3)+.002, -.001+0*s, np.full(3, e*.0042)], -1); P = np.r_[a, b]@R.T; Ms[0].add(P, grid_idx(3, 2), A.uv('frange', np.r_[s, s], np.r_[np.zeros(3), np.ones(3)]), (1, 0, .5, 0))
    for k, (x, z, t) in enumerate(((.004, .001, .3), (-.003, -.002, -.35))):    # deux faines triangulaires
        p, I, uv, N = lathe([(0, 0), (.0042, .003), (.0046, .007), (.0022, .013), (0, .0155)], 6, lambda u, v: A.uv('faine', u, v), lambda a: 1+.22*np.cos(3*a)); R = rotm([z, 0, x+.3], t); Ms[0].add(p@R.T+[x, .003, z], I, uv, (1, 0, .5, 0), N@R.T)
        p, I, uv, N = lathe([(.0045, .004), (.0045, .008), (0, .0155)], 3, lambda u, v: A.uv('faine', u, v)); Ms[1].add(p@R.T+[x, .003, z], I, uv, (1, 0, .5, 0), N@R.T)
    p, I, uv, N = lathe([(.002, .001), (.013, .012), (.004, .015)], 5, lambda u, v: A.uv('cup', u, v)); Ms[2].add(p, I, uv, (.7, 0, .5, 0), N)
    P = np.array([[0, -.002, 0], [0, .002, 0], [0, .004, 0]]); Ms[0].add(*tube(P+[[-.012, 0, .003], [-.004, 0, 0], [0, 0, 0]], [.0012, .0015, .002], 3, lambda u, v: A.uv('bark1', u*.3, v*.05), (1, 0, .5, 0)))
    T = rotm([.3, 0, 1], .45)
    for M in Ms: M.p = [p@T.T for p in M.p]; M.n = [n@T.T for n in M.n]
    lo = Ms[0].arr()[0][:, 1].min()
    for M in Ms: M.p = [p-[0, lo+.0012, 0] for p in M.p]
    out('faine_a', Ms, ao=dict(AO, dist=.03, thru=.1))
def gland(A):
    Ms = [Mesh(), Mesh(), Mesh()]; T = rotm([.2, 0, 1], 1.35)
    for M, k, prof, cup in ((Ms[0], 10, [(0, 0), (.0052, .001), (.0068, .006), (.007, .013), (.006, .0195), (.0035, .0232), (.0008, .0245), (0, .0262)], [(0, -.0052), (.005, -.0042), (.0083, .0005), (.0088, .0062), (.0076, .0075), (.0066, .0068)]), (Ms[1], 6, [(.0055, .002), (.0069, .012), (.0045, .022), (0, .026)], [(0, -.005), (.0085, .001), (.0078, .0075)]), (Ms[2], 4, [(.006, -.004), (.0078, .01), (0, .026)], None)):
        p, I, uv, N = lathe(prof, k, lambda u, v: A.uv('gland', u, v)); M.add(p@T.T, I, uv, (1, 0, .5, 0), N@T.T)
        if cup: p, I, uv, N = lathe(cup, k, lambda u, v: A.uv('glcup', u, .02+.95*v)); M.add(p@T.T, I, uv, (1, 0, .5, 0), N@T.T)
    st = np.array([[0, -.005, 0], [.001, -.011, .001], [.004, -.017, .001]])@T.T; Ms[0].add(*tube(st, [.0013, .001, .0012], 4, lambda u, v: A.uv('bark0', u*.3, v*.05), (1, 0, .5, 0)))
    lo = Ms[0].arr()[0][:, 1].min()
    for M in Ms: M.p = [p-[0, lo+.001, 0] for p in M.p]
    out('gland_a', Ms)
def cone(A):
    r = np.random.default_rng(12); Ms = [Mesh(), Mesh(), Mesh()]; L = .118; T = rotm([0, 0, 1], -1.53)@rotm([0, 1, 0], .6); rad = lambda s: np.interp(s, [0, .08, .3, .65, .9, 1], [.0075, .0115, .0135, .012, .0075, .002])
    bend = lambda P: P+np.stack([(P[:, 1]/L-.5)**2*.018, 0*P[:, 0], 0*P[:, 0]], -1)
    for M, n, k in ((Ms[0], 96, 1), (Ms[1], 0, 0)):
        s = np.linspace(0, 1, 7 if k else 6); wid = 1 if k else 1.45; p, I, uv, N = lathe(np.c_[rad(s)*wid, s*L], 7 if k else 6, lambda u, v: A.uv('cone', u, v)); M.add(bend(p), I, uv, (.45 if k else 1, 0, .5, 0), N)
        for i in range(n):
            q = ((i+.5)/n)**.96; a = i*2.399963; y = q*L*.97-.004; R0 = rad(q); ln = np.interp(q, [0, .12, .6, 1], [.012, .021, .02, .011])*r.uniform(.94, 1.05); wd = ln*.8; op = np.interp(q, [0, .3, .8, 1], [.75, .52, .42, .2])+r.normal()*.09; d0 = np.array([np.cos(a), 0, np.sin(a)]); sd = np.array([-np.sin(a), 0, np.cos(a)]); V, UV, C = [], [], []
            for j, v in enumerate((0, .55, 1.)):
                th = op*(1-.35*v); c = d0*(R0*.75+np.sin(op)*ln*v*.95)+np.array([0, y+np.cos(th)*ln*v, 0]); hw = [.34, .5, .2][j]*wd
                for u in (-1, 0, 1): V.append(c+sd*u*hw+d0*(-.0022 if u else .0006)*(1 if j < 2 else .5)); UV.append(A.uv(f'ec{i % 2}', .5+u*[.35, .48, .24][j], [.02, .55, .995][j])); C.append((1, 0, .5, 0))
            J = grid_idx(3, 3); V = np.array(V); J = J if np.cross(V[J[0, 1]]-V[J[0, 0]], V[J[0, 2]]-V[J[0, 0]])@d0 > 0 else J[:, ::-1]; M.add(bend(V), J, UV, C)
    p, I, uv, N = lathe([(.008, 0), (.0185, .05), (.0, .118)], 6, lambda u, v: A.uv('cone', u, v)); Ms[2].add(bend(p), I, uv, (1, 0, .5, 0), N)
    for M in Ms: M.p = [p@T.T for p in M.p]; M.n = [n@T.T for n in M.n]
    al = np.concatenate(Ms[0].p); c = (al.max(0)+al.min(0))/2
    for M in Ms: M.p = [p-[c[0], al[:, 1].min()+.003, c[2]] for p in M.p]
    out('pomme_pin_a', Ms, ao=dict(AO, dist=.03, thru=.12, floor=.12))
if __name__ == '__main__':
    A = tex(); twig('brindille_a', .15, .0021, 3, 3, A, 'bark1'); twig('brindille_b', .24, .0031, 8, 4, A, 'bark0'); twig('brindille_c', .34, .0044, 14, 4, A, 'bark0', .25); faine(A); gland(A); cone(A)
    b = np.full((1024, 1024, 3), .55, 'f4'); cv2.imwrite(f'{ROOT}/shots/under/_debris_atlas.png', np.uint8(np.clip(b*(1-A.a[..., None])+A.c*A.a[..., None], 0, 1)*255)[..., ::-1])
