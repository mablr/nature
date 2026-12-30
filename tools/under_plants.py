"""Lierre rampant, ronce, ortie. Atlas prop_plantes 2048x1024 (feuilles photo LeafSet017, LeafSet005, nettle_plant recolorees)."""
from under_lib import *
from under_leaves import leaf3d, warp_into
from under_grass import ph
TW, TH = 2048, 1024
def split_tone(im, dark, light, seed, kphoto=.35, sat=.8, blot=None, gam=1.):
    """feuille : limbe sombre / nervures claires a partir de la luminance photo"""
    c = s2l(im.c); L = lum(c); m = im.a > .5; lo, hi = np.percentile(L[m], [12, 97]); t = np.clip((L-lo)/(hi-lo), 0, 1)**gam; h, w = L.shape; n = noise(h, w, 90, seed); n2 = noise(h, w, 9, seed+1, 3)
    q = np.array(dark)*(1-t[..., None])+np.array(light)*t[..., None]; g = L[..., None]; p = (g+(c-g)*sat); p = p*(lum(q)[m].mean()/max(lum(p)[m].mean(), 1e-3)); o = (q*(1-kphoto)+p*kphoto)*(.78+.44*n+.16*(n2-.5))[..., None]
    if blot is not None:
        e = ndi.distance_transform_edt(m)/w; k = np.clip(smooth(.45, .8, noise(h, w, 55, seed+4, 5)+np.exp(-e/.05)*.32), 0, 1)[..., None]*blot[1]; o = o*(1-k)+np.array(blot[0])*(.6+.8*t)[..., None]*k
    o = o*[1.05, 1., .74]      # la photo tire vers le bleu : vert d'octobre plus jaune
    return Img(l2s(o), im.a, nscale(im.n, 1.2), None, np.clip(.62-.4*t+.1*(n-.5), .1, 1)).dil(.6, 2), t
def tex():
    A = Atlas(TW, TH); T = {}
    def put(k, im, x, y, W, H, rough):
        im.r[:] = rough+.12*(noise(*im.a.shape, 40, 3)-.5); w, h = im.wh; s = min((W-10)/w, (H-10)/h); w, h = int(w*s), int(h*s); im = im.fit(w, h); a = np.zeros((H, W), 'f4'); X, Y = (W-w)//2, (H-h)//2; C = Img(np.zeros((H, W, 3)), a); m = np.zeros((H, W), bool); m[Y:Y+h, X:X+w] = True
        for q in 'canrt': getattr(C, q)[Y:Y+h, X:X+w] = getattr(im, q)
        i = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True)
        for q in 'cnrt': setattr(C, q, getattr(C, q)[i[0], i[1]])
        A.put(k, C, x, y); T[k] = C.a
    I = leafset('LeafSet017'); sel = I[:6]; print('lierre', len(I), [q.wh for q in I])
    for i, q in enumerate(sel): im, t = split_tone(q.tight(3), [(.026, .046, .013), (.036, .058, .015), (.024, .039, .013), (.044, .066, .017), (.031, .052, .014), (.042, .05, .02)][i], (.125, .165, .085), i, .3, .8, ((.1, .05, .03), .35) if i in (2, 5) else None, 1.25); put(f'iv{i}', im, i*341, 0, 341, 340, .36)
    B = leafset('LeafSet005'); print('ronce', len(B), [q.wh for q in B]); B = sorted(B, key=lambda q: q.a.sum()/(q.wh[0]*q.wh[1]))[-2:]
    for i in range(4):
        q = B[i % 2].tight(3); q = q.fit(int(q.wh[0]*1.16), q.wh[1]); q = q.flipx() if i > 1 else q; im, t = split_tone(q, [(.047, .078, .014), (.062, .094, .017), (.055, .066, .018), (.13, .1, .03)][i], [(.12, .16, .06), (.14, .18, .07), (.17, .12, .06), (.26, .19, .08)][i], 20+i, .4, .75, [((.13, .07, .026), .3), ((.16, .11, .04), .35), ((.12, .055, .026), .5), ((.14, .07, .035), .9)][i], .9); put(f'ro{i}', im, i*318, 344, 318, 486, .6)
    N = ph('nettle_plant')
    def pick(x0, y0, x1, y1, rot):
        q = N.crop(*[int(v*2048) for v in (x0, y0, x1, y1)]); lab, k = ndi.label(ndi.binary_opening(q.a > .5, iterations=2)); s = ndi.sum_labels(np.ones_like(lab), lab, range(1, k+1)); m = ndi.binary_dilation(lab == 1+np.argmax(s), iterations=3); q.a = q.a*m; return q.dil(.6, 3).rot90(rot).tight(4)
    for i, q in enumerate((pick(.372, .62, .59, .9, 0), pick(.5, .375, .662, .578, 2))): wd = (q.a > .5).sum(1); yy = np.where(wd > wd.max()*.3)[0].max()+int(q.wh[1]*.05); q = q.crop(0, 0, q.wh[0], min(yy, q.wh[1])); xs = np.where((q.a > .5).any(0))[0]; q = q.tight(3); im, t = split_tone(q, [(.052, .083, .016), (.062, .092, .02)][i], (.145, .175, .05), 40+i, .38, .85, ((.17, .12, .04), .4), 1.); put(f'or{i}', im, 1276+i*384, 344, 384, 486, .55)
    for i, (c0, c1, pu) in enumerate((((.12, .085, .05), (.075, .05, .032), None), ((.11, .1, .042), (.115, .05, .032), 1), ((.12, .14, .05), (.13, .08, .06), None))):
        w, h = 1000, 60; g = cv2.resize(np.random.default_rng(i).random((9, 40)).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC); n = noise(h, w, 120, i, 5); c = np.array(c0)*(1-n[..., None])+np.array(c1)*n[..., None]; c = c*(.75+.5*g)[..., None]; A.put(f'st{i}', Img(l2s(c), None, height2normal(g*2), .5+.2*(i == 0), .1), 4+(i % 2)*1010, 836+(i//2)*66)
    A.save('prop_plantes'); b = np.full((TH, TW, 3), .55, 'f4'); cv2.imwrite(f'{ROOT}/shots/under/_plantes_atlas.png', np.uint8(np.clip(b*(1-A.a[..., None])+A.c*A.a[..., None], 0, 1)*255)[..., ::-1]); return A, T
_c = {}
def leaf(M, A, T, k, o, d, up, L, npts, inner, par, seed, ph_, wind, wscale=1):
    """feuille photo decoupee et courbee, attachee en o"""
    a = T[k]; key = (k, npts, bool(inner)); ys, xs = np.where(a > .4); yb, yt = ys.max(), ys.min(); cx = xs[ys > yb-6].mean()
    if npts > 2 and key not in _c:
        J = []
        for f, sides in (inner or []):
            y = yb+(yt-yb)*f; row = np.where(a[int(y)] > .4)[0]
            for q in sides: J.append([cx+(q*(row[-1]-cx) if q > 0 else -q*(row[0]-cx)), y])
        _c[key] = cut(a, npts, np.array(J) if J else None)
    if npts == 2: V = np.array([[xs.min(), yb], [xs.max(), yb], [xs.max(), yt], [xs.min(), yt]], float); F = np.array([[0, 1, 2], [0, 2, 3]])
    else: V, F = _c[key]
    px = L/(yb-yt); pos = lambda V: leaf3d((V[:, 0]-cx)*px*wscale, (yb-V[:, 1])/(yb-yt), L, *par[:7], seed, par[7]); p = pos(V); n = unit(np.cross(pos(V+[1., 0])-pos(V-[1., 0]), pos(V-[0, 1.])-pos(V+[0, 1.])))
    d = unit(d); up = unit(up-d*(up@d)); s = np.cross(d, up); R = np.stack([s, up, -d], 1); x, y, w, h = A.cells[k]; s01 = (yb-V[:, 1])/(yb-yt); uv = np.c_[(x+V[:, 0])/A.w, 1-(y+V[:, 1])/A.h]
    M.add(p@R.T+o, F, uv, np.c_[np.ones(len(p)), np.full(len(p), wind)+.1*s01, np.full(len(p), ph_), .15+.8*np.clip(s01, 0, 1)], n@R.T)
def strap(M, A, k, a, b, w, ph_, wind=.1):
    d = unit(b-a); s = unit(np.cross(d, [0, 1, 0]) if abs(d[1]) < .95 else [1, 0, 0])*w/2; V = np.array([a-s, a+s, b]); n = unit(np.cross(d, s)); n = n if n[1] > 0 else -n; I = np.array([[0, 1, 2]]); I = I if np.cross(V[1]-V[0], V[2]-V[0])@n > 0 else I[:, ::-1]; M.add(V, I, A.uv(k, [0, .1, .05], [.2, .8, .5]), (1, wind, ph_, 0), np.tile(n, (3, 1)))
def out(name, Ms, ao, esp):
    R = max(np.hypot(m.arr()[0][:, 0], m.arr()[0][:, 2]).max() for m in Ms); Hh = Ms[0].arr()[0][:, 1].max(); meta = dict(tex='prop_plantes', espece=esp, radius=round(float(R), 3), height=round(float(Hh), 3), note='n.a = transmission'); meshio.save(f'assets/props/{name}.json', lodfit([m.out(f'{name}_L{i}', ao, meta) for i, m in enumerate(Ms)], 'prop_plantes')); print(name, [m.tris for m in Ms], round(R, 2), round(Hh, 2))
def lierre(A, T):
    r = np.random.default_rng(17); Ms = [Mesh(), Mesh(), Mesh()]; k = 0; inn = [(.3, (.02,)), (.62, (.02,))]
    for b in range(5):
        y = b*2*np.pi/5+r.normal()*.3; n = 9; P = [np.array([r.normal()*.05-.04*np.cos(y), .004, r.normal()*.05-.04*np.sin(y)])]; L = r.uniform(.26, .36); yy = []
        for i in range(n): y += r.normal()*.28; yy.append(y); P.append(P[-1]+np.array([np.cos(y), 0, np.sin(y)])*L/n)
        P = np.array(P); P[:, 1] = .004+.008*r.random(n+1); P[0, 1] = -.02; Ms[0].add(*tube(P, np.linspace(.0021, .0009, n+1), 3, lambda u, v: A.uv('st0', v*.96+.02, u), (1, .02, b/5, 0))); q = P[::3]; Ms[1].add(*tube(q, np.linspace(.0028, .0014, len(q)), 3, lambda u, v: A.uv('st0', v*.96+.02, u), (1, .02, b/5, 0)))
        for i in range(1, n+1):
            for e in ((1,) if i % 2 else (-1,)) if r.random() < .75 and i < n else (1, -1) if i < n else (0,):
                a = yy[min(i, n-1)]+e*r.uniform(.6, 1.5); up = unit(np.array([r.normal()*.33, 1, r.normal()*.33])); d = np.array([np.cos(a), r.uniform(-.3, .05), np.sin(a)]); pe = P[i]+np.array([np.cos(a), 0, np.sin(a)])*r.uniform(.012, .035)+[0, r.uniform(.012, .042), 0]; sz = r.uniform(.036, .064)*(1-.45*(i/n)**2); t = f'iv{r.integers(6)}'; f = (b*.2+r.random()*.15) % 1; par = (r.uniform(-.25, .1), -r.uniform(.1, .6), 0, r.uniform(-.15, .22), r.uniform(-10, 6), .12, 1.3, 0); sd = int(r.integers(1e6)); strap(Ms[0], A, 'st0', P[i], pe, .0022, f); leaf(Ms[0], A, T, t, pe, d, up, sz, 11, inn, par, sd, f, .12)
                if k % 5 != 4: leaf(Ms[1], A, T, t, pe, d, up, sz*1.17, 6, None, par, sd, f, .12)
                if k % 3 == 0: leaf(Ms[2], A, T, t, pe, d, up, sz*1.82, 2, None, par, sd, f, .12)
                k += 1
    out('lierre_a', Ms, dict(rays=32, dist=.12, thru=.3, floor=.22, eps=.001), 'lierre (Hedera helix)')
def ronce(A, T):
    r = np.random.default_rng(29); Ms = [Mesh(), Mesh(), Mesh()]; inn = [(.2, (.02,)), (.5, (.02, .55, -.55)), (.78, (.02,))]; uvs = lambda u, v: A.uv('st1', v*.96+.02, u)
    def cane(o, yaw, L, el, bend, n, r0, nl, ph_, w0):
        q = np.linspace(0, 1, 60); th = el-bend*q**1.15; y = yaw+.35*np.sin(q*4+ph_*6); d = np.stack([np.cos(th)*np.cos(y), np.sin(th), np.cos(th)*np.sin(y)], -1); P = np.r_[[np.zeros(3)], np.cumsum((d[1:]+d[:-1])/2, 0)/59]*L+o; P[5:, 1] = np.maximum(P[5:, 1], .012); g = lambda x: np.stack([np.interp(x, q, P[:, k]) for k in range(3)], -1)
        col = lambda v: np.stack([np.ones_like(v), w0+.5*np.asarray(v)**1.5, np.full_like(v, ph_), 0*v], -1); s = np.linspace(0, 1, n+1); Ms[0].add(*tube(g(s), np.linspace(r0, r0*.35, n+1), 5, uvs, col)); s = np.linspace(0, 1, 7); Ms[1].add(*tube(g(s), np.linspace(r0, r0*.35, 7)*1.2, 3, uvs, col)); 
        if nl > 8: s = np.linspace(0, 1, 4); Ms[2].add(*tube(g(s), np.linspace(r0, r0*.35, 4)*1.3, 2, uvs, col))
        for i in range(int(L*46)):     # aiguillons
            x = r.uniform(.03, .97); p = g(x); t = unit(g(min(x+.02, 1))-g(max(x-.02, 0))); a = r.uniform(0, 6.28); m = unit(np.cross(t, [.3, .5, .8])); m = m*np.cos(a)+np.cross(t, m)*np.sin(a); R = r0*(1-.65*x); h = r.uniform(.0035, .006); V = np.array([p+m*R*.8-t*.0022, p+m*R*.8+t*.0022, p+m*(R+h)-t*.0022]); Ms[0].add(V, [[0, 1, 2]], A.uv('st1', [.8, .83, .81], [.5, .5, .9]), (1, w0+.5*x**1.5, ph_, 0), np.tile(m, (3, 1)))
        for i in range(nl):
            x = .1+.9*(i+.5*r.random())/nl; p = g(x); t = unit(g(min(x+.02, 1))-g(max(x-.02, 0))); sd = 1 if i % 2 else -1; sidev = unit(np.cross(t, [0, 1, 0])); pd = unit(sidev*sd*.9+np.array([0, r.uniform(.25, .8), 0])+t*r.uniform(.2, .6)); lp = r.uniform(.03, .055)*(1-.4*x); e = p+pd*lp; f = (ph_+.1*i) % 1; w = w0+.5*x**1.5; strap(Ms[0], A, 'st1', p, e, .0024, f, w); red = r.random(); sz = r.uniform(.062, .085)*(1-.45*x**2); flat = unit(np.array([pd[0], pd[1]*.1-.15, pd[2]])); up = unit(np.array([r.normal()*.22, 1, r.normal()*.22])); s2 = np.cross(flat, up)
            for j, (an, sc, ol) in enumerate(((0, 1.08, .014), (1.25, .88, .003), (-1.25, .88, .003))):
                d = unit(flat*np.cos(an)+s2*np.sin(an)+np.array([0, r.normal()*.08-.1, 0])); tl = 'ro2' if red < .22 else 'ro3' if red < .32 else ('ro0' if r.random() < .55 else 'ro1'); par = (r.uniform(-.1, .15), -r.uniform(.3, .9), 0, r.uniform(.1, .32), r.uniform(-8, 4), .1, 2, 0); sdv = int(r.integers(1e6)); o2 = e+d*ol; leaf(Ms[0], A, T, tl, o2, d, up, sz*sc, 11, inn, par, sdv, f, w+.05); leaf(Ms[1], A, T, tl, o2, d, up, sz*sc*1.05, 5, None, par, sdv, f, w+.05)
                if j == 0: leaf(Ms[2], A, T, tl, o2, d, up, sz*sc*1.5, 2, None, par, sdv, f, w+.05, 1.1)
    cane(np.array([-.5, -.03, 0.]), .1, 1.25, 1.15, 2.2, 18, .0038, 13, .2, .05); cane(np.array([-.49, -.03, .02]), 1.9, .5, 1.2, 1.7, 9, .0028, 6, .6, .05); cane(np.array([-.51, -.03, -.01]), -1.1, .42, 1.25, 1.6, 8, .0025, 4, .8, .05)
    for M in Ms: M.p = [p+[.12, 0, 0] for p in M.p]
    out('ronce_a', Ms, dict(rays=32, dist=.3, thru=.45, floor=.25), 'ronce (Rubus fruticosus)')
def ortie(A, T):
    r = np.random.default_rng(6); Ms = [Mesh(), Mesh(), Mesh()]; inn = [(.25, (.02,)), (.6, (.02,))]; uvs = lambda u, v: A.uv('st2', v*.96+.02, u)
    for b, (x, z, H) in enumerate(((0, 0, .6), (.07, .05, .47), (-.06, .06, .38))):
        yaw = r.uniform(0, 6.28); le = r.uniform(.04, .16); s = np.linspace(0, 1, 9); g = lambda q: np.stack([x+np.cos(yaw)*le*np.asarray(q)**2*H, -.025+np.asarray(q)*(H+.025), z+np.sin(yaw)*le*np.asarray(q)**2*H], -1); col = lambda v: np.stack([np.ones_like(v), .6*np.asarray(v)**1.6, np.full_like(v, b/3+.1), 0*v], -1); Ms[0].add(*tube(g(s), np.linspace(.0025, .0009, 9), 4, uvs, col)); Ms[1].add(*tube(g(s[::4]), np.linspace(.0032, .0014, 3), 3, uvs, col)); Ms[2].add(*tube(g(s[::8]), [.004, .002], 2, uvs, col)); n = int(H/.05)
        for i in range(n):
            q = .2+.79*(i/(n-1))**.85; c = g(q); sz = np.interp(q, [0, .35, .7, 1], [.06, .088, .07, .03]); a0 = yaw+(i % 2)*np.pi/2+r.normal()*.15
            for e in (0, np.pi):
                if r.random() < .06 and q < .5: continue
                a = a0+e+r.normal()*.12; h = np.array([np.cos(a), 0, np.sin(a)]); pe = c+h*sz*.24+[0, sz*.12, 0]; f = (b/3+.1*r.random()) % 1; w = .6*q**1.6; strap(Ms[0], A, 'st2', c, pe, .0018, f, w); d = h+[0, -r.uniform(.05, .5)*(1-.7*q), 0]; par = (0, -r.uniform(.4, 1.), 0, r.uniform(.1, .35), r.uniform(-9, 2), .14, 2.2, 0); sdv = int(r.integers(1e6)); up = np.array([-h[0]*.1, 1, -h[2]*.1]); t = f'or{r.integers(2)}'; leaf(Ms[0], A, T, t, pe, d, up, sz*r.uniform(1., 1.2), 13, inn, par, sdv, f, w+.05, .7); leaf(Ms[1], A, T, t, pe, d, up, sz*1.17, 5, None, par, sdv, f, w+.05, .72)
                if i % 2 == 0: leaf(Ms[2], A, T, t, pe, d, up, sz*1.55, 2, None, par, sdv, f, w+.05, .76)
    out('ortie_a', Ms, dict(rays=32, dist=.25, thru=.45, floor=.25), 'ortie (Urtica dioica)')
if __name__ == '__main__': A, T = tex(); lierre(A, T); ronce(A, T); ortie(A, T)
