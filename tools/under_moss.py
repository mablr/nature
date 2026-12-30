"""Coussinet de mousse : vue de dessus cuite (Cycles) d'un tapis dense de vrais brins (Poly Haven moss_01) + brins en cartes. Atlas prop_mousse 1024x1024."""
from under_lib import *
from under_grass import ph, comps
W = 1024
def sprigs():
    im = ph('moss_01'); im.a = np.clip(im.a, 0, 1); L = comps(im, 1500, 6); print(len(L), [q.wh for q in L]); return L
def bake_top(tiles, res=560, size=.17, n=3400):
    """tapis dome vu de dessus ; renvoie c,a,n,h"""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2; sc.cycles.samples = 24; sc.cycles.use_denoising = False; sc.cycles.transparent_max_bounces = 40; sc.cycles.max_bounces = 0; sc.render.resolution_x = sc.render.resolution_y = res; sc.render.film_transparent = True; sc.view_settings.view_transform = 'Raw'; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
    r = np.random.default_rng(3); V, F, UV, K = [], [], [], []; R = size*.425; tw = sum(t.wh[0]+4 for t in tiles); th = max(t.wh[1] for t in tiles); sheet = np.zeros((th, tw, 4), 'f4'); x = 0; box = []
    for t in tiles: w, h = t.wh; sheet[th-h:, x:x+w, :3] = s2l(t.c); sheet[th-h:, x:x+w, 3] = t.a; box.append((x/tw, w/tw, h/th, w, h)); x += w+4
    for i in range(n):
        a = i*2.39996; q = np.sqrt((i+.5)/n); rr = q*R*(1+.10*np.sin(3*a+1)+.06*np.sin(5*a)); y0 = .05*np.sqrt(max(1-q**2.4, 0)); k = r.integers(len(tiles)); bx = box[k]; H = r.uniform(.016, .026)*(1-.25*q); Wd = H*bx[3]/bx[4]; o = np.array([rr*np.cos(a), y0-.006, rr*np.sin(a)]); out = np.array([np.cos(a), 0, np.sin(a)])*q*r.uniform(.4, 1.3)+[r.normal()*.35, 1, r.normal()*.35]; u = unit(out); y = r.uniform(0, 6.28); s = unit(np.cross(u, [np.cos(y), .2, np.sin(y)])); d2 = np.cross(s, u)
        for ss in (s, d2):
            b = len(V); cu = np.cross(ss, u)*H*r.normal()*.3
            for v, off in ((0, 0), (.5, .25), (1, 1)): V += [o+u*H*v-ss*Wd/2+cu*off, o+u*H*v+ss*Wd/2+cu*off]; UV += [(bx[0], v*bx[2]), (bx[0]+bx[1], v*bx[2])]; K += [v, v]
            F += [(b, b+1, b+3, b+2), (b+2, b+3, b+5, b+4)]
    me = bpy.data.meshes.new('m'); me.from_pydata([(p[0], -p[2], p[1]) for p in V], [], F); lay = me.uv_layers.new(name='uv'); li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li); lay.data.foreach_set('uv', np.array(UV)[li].astype('f4').ravel()); at_ = me.attributes.new('k', 'FLOAT', 'POINT'); at_.data.foreach_set('value', np.array(K, 'f4')); ob = bpy.data.objects.new('m', me); sc.collection.objects.link(ob)
    im = bpy.data.images.new('s', tw, th, alpha=True, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'CHANNEL_PACKED'; im.pixels.foreach_set(sheet[::-1].ravel()); im.pack()
    m = bpy.data.materials.new('m'); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear(); t = N.new('ShaderNodeTexImage'); t.image = im; e = N.new('ShaderNodeEmission'); tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); g = N.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .5; L.new(t.outputs[1], g.inputs[0]); L.new(g.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); o = N.new('ShaderNodeOutputMaterial'); L.new(mx.outputs[0], o.inputs[0]); me.materials.append(m)
    c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = size; co = bpy.data.objects.new('c', c); co.location = (0, 0, 1); sc.collection.objects.link(co); sc.camera = co; geo = N.new('ShaderNodeNewGeometry'); at2 = N.new('ShaderNodeAttribute'); at2.attribute_name = 'k'; res_ = []
    pos = N.new('ShaderNodeCombineXYZ'); sx = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], sx.inputs[0]); L.new(sx.outputs[2], pos.inputs[0]); L.new(at2.outputs['Fac'], pos.inputs[1])
    for src in (t.outputs[0], pos.outputs[0], geo.outputs['Normal']):
        for l in list(e.inputs[0].links): L.remove(l)
        L.new(src, e.inputs[0]); p = f'{RAW}/_moss.exr'; sc.render.filepath = p; so = os.dup(1); dn = os.open(os.devnull, os.O_WRONLY); os.dup2(dn, 1); bpy.ops.render.render(write_still=True); os.dup2(so, 1)
        I = bpy.data.images.load(p, check_existing=False); I.colorspace_settings.name = 'Non-Color'; a = np.empty(res*res*4, 'f4'); I.pixels.foreach_get(a); res_.append(a.reshape(res, res, 4)[::-1].copy()); bpy.data.images.remove(I)
    os.remove(p); C, K, Nn = res_; a = np.maximum(C[..., 3], 1e-3); h = K[..., 0]/a; k = K[..., 1]/a; c = C[..., :3]/a[..., None]; n = Nn[..., :3]/a[..., None]; n = n*np.where(n[..., 2:] < 0, -1, 1); n = n*[.8, .8, 1]; n[..., 2] = np.maximum(n[..., 2], .35); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return c, C[..., 3], n, h, k
AOP = dict(rays=32, dist=.06, thru=.45, floor=.3, eps=.0005)
def grade(c, sat=.82, val=.9): L = lum(c)[..., None]; return np.clip((L+(c-L)*sat)*[1.02, .98, .86]*val, 0, 1)
if __name__ == '__main__':
    T = sprigs(); hyp = [t for t in T if t.wh[1]/t.wh[0] < 3]; pol = [t for t in T if t.wh[1]/t.wh[0] >= 3]; A = Atlas(W, W); S = .17; RES = 640
    cache = f'{RAW}/moss_top.npz'
    if not os.path.exists(cache): np.savez_compressed(cache, *bake_top(hyp+hyp+[p.crop(0, 0, p.wh[0], int(p.wh[1]*.45)) for p in pol], RES, S))
    c, a, n, h, k = [np.load(cache)[f'arr_{i}'] for i in range(5)]; d = smooth(0, .75, k); hl = h-mblur(h, a > .5, 25); br = noise(RES, RES, 150, 5, 3)
    cc = grade(c)*(.36+.52*d+np.clip(hl*18, -.25, .25))[..., None]; mm = smooth(.6, .8, br)[..., None]; cc = cc*(1-mm)+cc*np.array([1.12, .97, .85])*mm; A.put('top', Img(l2s(cc), np.clip(a*1.2, 0, 1), n*.5+.5, .75-.1*d, .15+.45*d).dil(.5, 1), 0, 0)
    x, y, rowh = 0, RES+4, 0; names = []
    for i, t in enumerate(hyp+pol):
        w0, h0 = t.wh; kk = min((190 if t in hyp else 372)/h0, 1.2); w1, h1 = int(w0*kk), int(h0*kk)
        t = t.fit(w1, h1); q = Img(l2s(grade(s2l(t.c))), t.a, t.n, .7, .55).dil(.5, 1); 
        if t.a.shape[0] > 300 or i >= len(hyp): X, Y = RES+8+(i-len(hyp))*150, 0
        else:
            if x+w1 > W: x = 0; y += 194
            X, Y = x, y; x += w1+4
        A.put(f's{i}', q, X, Y); names.append((f's{i}', w1/h1, i >= len(hyp)))
    print(A.cells); A.save('prop_mousse'); b = np.full((W, W, 3), .55, 'f4'); cv2.imwrite(f'{ROOT}/shots/under/_mousse_atlas.png', np.uint8(np.clip(b*(1-A.a[..., None])+A.c*A.a[..., None], 0, 1)*255)[..., ::-1])
    r = np.random.default_rng(8); R = S*.44; H = .042; Ms = [Mesh(), Mesh(), Mesh()]; hh = lambda x, z: H*np.sqrt(np.clip(1-(np.hypot(x, z)/R)**2.4, 0, 1))*(1+.16*np.sin(x*60+1)*np.cos(z*52))-.004
    qq = np.linspace(0, 1, 200); al = np.r_[0, np.cumsum(np.hypot(np.diff(qq*R), np.diff(H*np.sqrt(np.clip(1-qq**2.4, 0, 1)))))]; al /= al[-1]
    def dome_uv(V):
        q = np.hypot(V[:, 0], V[:, 2])/R; e = np.interp(q, qq, al)*R/np.maximum(q*R, 1e-6); return A.uv('top', .5+V[:, 0]*e/S*.97, .5-V[:, 2]*e/S*.97)
    for M, k, rings in ((Ms[0], 16, (.36, .66, .88, 1.0)), (Ms[1], 9, (.55, 1.0)), (Ms[2], 6, (.62, 1.0))):
        V = [[0, hh(0, 0), 0]]
        for q in rings:
            for i in range(k): t = 2*np.pi*(i+.5*(rings.index(q) % 2))/k; x, z = q*R*np.cos(t), q*R*np.sin(t); V.append([x, hh(x*.96, z*.96) if q < 1 else -.008, z])
        V = np.array(V); I = [(0, 1+(i+1) % k, 1+i) for i in range(k)]
        for j in range(len(rings)-1):
            for i in range(k): p, q = 1+j*k+i, 1+j*k+(i+1) % k; s, u = p+k, q+k; sh = j % 2; I += [(p, q, s), (q, u, s)]
        I = np.array(I); f = np.cross(V[I[:, 1]]-V[I[:, 0]], V[I[:, 2]]-V[I[:, 0]]); I[f[:, 1] < 0] = I[f[:, 1] < 0][:, ::-1]; M.add(V, I, dome_uv(V), np.c_[np.ones(len(V)), np.zeros(len(V)), np.full(len(V), .5), np.zeros(len(V))])
    for M, n, seg in ((Ms[0], 188, 2), (Ms[1], 40, 1), (Ms[2], 0, 1)):
        for i in range(n):
            a = i*2.39996; q = np.sqrt((i+.5)/n)**.75*1.0; x, z = q*R*np.cos(a)*r.uniform(.94, 1.04), q*R*np.sin(a)*r.uniform(.94, 1.04); nm, asp, tall = names[r.integers(len(hyp))] if r.random() < .84 else names[len(hyp)+r.integers(len(pol))]; Hs = (r.uniform(.022, .034) if not tall else r.uniform(.042, .06))*(1 if M is Ms[0] else 1.5); wd = Hs*asp; o = np.array([x, max(hh(x*.96, z*.96), 0)-Hs*(.42 if not tall else .5), z]); u = unit(np.array([np.cos(a)*q*r.uniform(.5, 1.5)+r.normal()*.25, 1, np.sin(a)*q*r.uniform(.5, 1.5)+r.normal()*.25])); y = r.uniform(0, 6.28); s = unit(np.cross(u, [np.cos(y), .3, np.sin(y)])); f = np.cross(s, u); f = f*np.sign(f[1]+1e-9); cu = -f*Hs*r.uniform(.1, .45); V, UV, C = [], [], []; v0 = .15
            for v in np.linspace(0, 1, seg+1):
                for e in (-1, 1): V.append(o+u*Hs*v+cu*v*v+s*e*wd/2); UV.append(A.uv(nm, .5+.5*e, v0+(1-v0)*v)); C.append((1, v*.12, r.random()*0+(i % 17)/17, v*.3))
            V = np.array(V); I = grid_idx(2, seg+1); nn = unit(np.array([x/R*.9, .8, z/R*.9])); I = I if np.cross(V[I[0, 1]]-V[I[0, 0]], V[I[0, 2]]-V[I[0, 0]])@f > 0 else I[:, ::-1]; M.add(V, I, UV, C, unit(np.tile(nn*.8+f*.5, (len(V), 1))))
    meta = dict(tex='prop_mousse', radius=round(R*1.15, 3), height=round(float(Ms[0].arr()[0][:, 1].max()), 3), note='bord alpha ; n.a = transmission'); ms = [m.out(f'mousse_a_L{i}', AOP, meta) for i, m in enumerate(Ms)]; fitarea(ms[2], ms[0], 'prop_mousse', xz=(1, 1.6)); meshio.save('assets/props/mousse_a.json', lodfit(ms, 'prop_mousse')); print([m.tris for m in Ms])
