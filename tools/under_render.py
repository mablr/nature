"""Rendus de controle Cycles des fichiers PUBLIES.  python3 tools/under_render.py <preset> [args]"""
import warnings; warnings.filterwarnings('ignore')
import bpy, numpy as np, json, subprocess, os, sys, math, glob, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = ROOT+'/raw/under'; SHOT = ROOT+'/shots/under'; os.makedirs(SHOT, exist_ok=True)
def decode(names):
    o = f'{RAW}/dec_{os.getpid()}.json'; subprocess.run(['node', ROOT+'/tools/under_dec.mjs', o]+[f'{ROOT}/assets/props/{n}.json' for n in names], check=True, cwd=ROOT)
    J = json.load(open(o)); os.remove(o); return J
def B(p): return (p[0], -p[2], p[1])
class Scene:
    def __init__(s, res=(960, 540), spp=32, hdr='muddy_autumn_forest', strength=1., rot=0, wet=.75):
        bpy.ops.wm.read_factory_settings(use_empty=True); s.sc = sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = spp; sc.cycles.use_denoising = True
        sc.render.threads_mode = 'FIXED'; sc.render.threads = 2; sc.render.resolution_x, sc.render.resolution_y = res; sc.cycles.transparent_max_bounces = 16; sc.cycles.max_bounces = 4; sc.cycles.adaptive_threshold = .04; sc.cycles.use_adaptive_sampling = True
        sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree
        e = nt.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(f'{RAW}/{hdr}.hdr'); m = nt.nodes.new('ShaderNodeMapping'); m.inputs['Rotation'].default_value[2] = rot; tc = nt.nodes.new('ShaderNodeTexCoord')
        bg = nt.nodes['Background']; nt.links.new(tc.outputs['Generated'], m.inputs[0]); nt.links.new(m.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength; s.mats = {}; s.me = {}; s.J = {}; s.wet = wet
    def img(s, p, data=False):
        i = bpy.data.images.load(p, check_existing=True); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; i.alpha_mode = 'CHANNEL_PACKED'; return i
    def mat(s, tex, foliage=True, dv=0):
        k = (tex, foliage, dv)
        if k in s.mats: return s.mats[k]
        m = bpy.data.materials.new(str(k)); s.mats[k] = m; m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear(); T = f'{ROOT}/assets/tex/{tex}'
        uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'uv'; mp = N.new('ShaderNodeMapping'); mp.inputs['Location'].default_value[1] = dv; L.new(uv.outputs[0], mp.inputs[0])
        c = N.new('ShaderNodeTexImage'); c.image = s.img(T+'_c.webp'); n = N.new('ShaderNodeTexImage'); n.image = s.img(T+'_n.webp', True); L.new(mp.outputs[0], c.inputs[0]); L.new(mp.outputs[0], n.inputs[0])
        sp = N.new('ShaderNodeSeparateColor'); L.new(n.outputs[0], sp.inputs[0])
        def M(op, a, b=None, c_=None):
            q = N.new('ShaderNodeMath'); q.operation = op
            for i, v in enumerate((a, b, c_)):
                if v is None: continue
                if isinstance(v, (int, float)): q.inputs[i].default_value = v
                else: L.new(v, q.inputs[i])
            return q.outputs[0]
        x = M('MULTIPLY_ADD', sp.outputs[0], 2., -1.); y = M('MULTIPLY_ADD', sp.outputs[1], 2., -1.); z = M('SQRT', M('MAXIMUM', M('SUBTRACT', 1., M('ADD', M('MULTIPLY', x, x), M('MULTIPLY', y, y))), .01))
        cb = N.new('ShaderNodeCombineColor'); L.new(sp.outputs[0], cb.inputs[0]); L.new(sp.outputs[1], cb.inputs[1]); L.new(M('MULTIPLY_ADD', z, .5, .5), cb.inputs[2])
        nm = N.new('ShaderNodeNormalMap'); nm.uv_map = 'uv'; L.new(cb.outputs[0], nm.inputs[1])
        p = N.new('ShaderNodeBsdfPrincipled'); hs = N.new('ShaderNodeHueSaturation'); hs.inputs['Value'].default_value = .5+.5*s.wet; L.new(c.outputs[0], hs.inputs['Color']); L.new(hs.outputs[0], p.inputs['Base Color'])
        L.new(M('MULTIPLY', sp.outputs[2], s.wet), p.inputs['Roughness']); L.new(nm.outputs[0], p.inputs['Normal']); sh = p.outputs[0]
        if foliage:
            t = N.new('ShaderNodeBsdfTranslucent'); g = N.new('ShaderNodeGamma'); g.inputs[1].default_value = .8; L.new(hs.outputs[0], g.inputs[0]); L.new(g.outputs[0], t.inputs[0]); mx = N.new('ShaderNodeMixShader'); L.new(M('MULTIPLY', n.outputs[1], .5), mx.inputs[0]); L.new(sh, mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); sh = mx.outputs[0]
            tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); L.new(M('GREATER_THAN', c.outputs[1], .45), mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(sh, mx.inputs[2]); sh = mx.outputs[0]
        o = N.new('ShaderNodeOutputMaterial'); L.new(sh, o.inputs[0]); return m
    def load(s, names): s.J.update(decode([n for n in names if n+'_L0' not in s.J]))
    def mesh(s, name, tex, foliage=True, dv=0):
        k = (name, dv)
        if k in s.me: return s.me[k]
        j = s.J[name]; P = np.array(j['pos']).reshape(-1, 3); I = np.array(j['idx']).reshape(-1, 3); me = bpy.data.meshes.new(name); me.from_pydata([B(p) for p in P], [], I.tolist()); lay = me.uv_layers.new(name='uv')
        U = np.array(j['uv']).reshape(-1, 2); lay.data.foreach_set('uv', U[I.ravel()].astype('f4').ravel()); N = np.array(j['nor']).reshape(-1, 3); me.normals_split_custom_set_from_vertices([B(n/np.linalg.norm(n)) for n in N+1e-6]); me.materials.append(s.mat(tex, foliage, dv)); s.me[k] = me; return me
    def put(s, name, tex, pos=(0, 0, 0), yaw=0, sc=1, tilt=(0, 0), dv=0, foliage=True):
        o = bpy.data.objects.new(name, s.mesh(name, tex, foliage, dv)); o.location = B(pos); o.rotation_euler = (tilt[0], tilt[1], yaw); o.scale = (sc,)*3; s.sc.collection.objects.link(o); return o
    def ground(s, tex='forest_leaves_02', size=8, rep=5, dark=.5, bump=True):
        bpy.ops.mesh.primitive_plane_add(size=size); o = bpy.context.object; m = bpy.data.materials.new('g'); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']; mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (rep,)*3; u = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(u.outputs['UV'], mp.inputs[0])
        for f, i, d in (('Diffuse', 'Base Color', 0), ('Rough', 'Roughness', 1), ('nor_gl', 'Normal', 1)):
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = s.img(f'{RAW}/{tex}/{f}.jpg', d); nt.links.new(mp.outputs[0], t.inputs[0]); out = t.outputs[0]
            if i == 'Normal': q = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(out, q.inputs[1]); out = q.outputs[0]
            if i == 'Base Color': q = nt.nodes.new('ShaderNodeHueSaturation'); q.inputs['Value'].default_value = dark; q.inputs['Saturation'].default_value = .8; nt.links.new(out, q.inputs['Color']); out = q.outputs[0]
            nt.links.new(out, p.inputs[i])
        o.data.materials.append(m); return o
    def cam(s, eye, at, fov=50, fstop=None):
        from mathutils import Vector
        c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); s.sc.collection.objects.link(o); o.location = B(eye); d = Vector(B(at))-Vector(B(eye)); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); c.angle = math.radians(fov); s.sc.camera = o
        if fstop: c.dof.use_dof = True; c.dof.focus_distance = d.length; c.dof.aperture_fstop = fstop
    def shot(s, name, exp=0):
        s.sc.view_settings.exposure = exp; s.sc.render.filepath = f'{SHOT}/{name}.png'; t = time.time(); so = os.dup(1); dn = os.open(os.devnull, os.O_WRONLY); os.dup2(dn, 1); bpy.ops.render.render(write_still=True); os.dup2(so, 1); print(f'{SHOT}/{name}.png', f'{time.time()-t:.0f}s', flush=True)
    def litter(s, n, R=1.2, seed=0, c=(0, 0), mix=(.27, .27, .22, .1, .1, .04), lift=.018):
        r = np.random.default_rng(seed); L = ['feuille_hetre_a', 'feuille_hetre_b', 'feuille_hetre_c', 'feuille_chene_a', 'feuille_chene_b', 'feuille_erable_a']; s.load(L)
        for i in range(n):
            k = L[r.choice(6, p=np.array(mix)/sum(mix))]; x, z = r.uniform(-R, R, 2); s.put(k+'_L0', 'prop_litiere', (c[0]+x, r.uniform(0, lift), c[1]+z), r.uniform(0, 6.28), r.uniform(.75, 1.15), (r.normal()*.25+(math.pi if r.random() < .35 else 0), r.normal()*.25), -.25*r.choice(4, p=[.3, .3, .25, .15]))
def compo(v='a', spp=32, Sc=Scene, prep=lambda s: None, tag='compo_'):
    """2x2 m, tous les elements"""
    s = Sc(res=(960, 540), spp=spp); prep(s); s.ground(dark=.32); r = np.random.default_rng(5); al = [os.path.basename(f)[:-5] for f in glob.glob(ROOT+'/assets/props/*.json')]; X = json.load(open(ROOT+'/assets/props/props_sousbois.json')); s.load(list(X)); P = lambda n, x, z, y=None, sc=1, h=0: s.put(n+'_L0', X[n]['tex'], (x, h, z), r.uniform(0, 6.28) if y is None else y, sc)
    s.litter(1500, 1.25, 7, (0, -.1), lift=.035)
    P('fougere_a', -.55, -.55, .4); P('fougere_b', .75, -.35, 2.); P('fougere_c', .2, -1.15, 1.2); P('lierre_a', .55, .45); P('ronce_a', -.75, .15, 5.4); P('ortie_a', 1.05, -.85); P('ortie_a', .9, -1., 2)
    for x, z, k in ((-.25, .25, 1.1), (-.12, .32, .8), (-.2, .13, .7), (.35, .02, 1.2), (.47, -.06, .8), (-.95, .5, 1.2), (-.05, -.5, 1.2), (.1, -.55, .9)): P('mousse_a', x, z, sc=k)
    for x, z, n in ((.05, .12, 'b'), (-.35, .45, 'a'), (.12, -.15, 'a'), (.95, .15, 'b'), (-.15, -.25, 'b'), (-1, -.2, 'a'), (.3, -.5, 'b'), (.6, -.85, 'a')): P('herbe_'+n, x, z, sc=r.uniform(.7, 1.05))
    P('champignon_a', .0, .42, 1.); P('champignon_b', -.28, .26, h=.03); P('champignon_c', .28, .2, 2.)
    for i in range(26): P('brindille_'+'abc'[i % 3], *r.uniform(-1, .8, 2), h=.02+.015*r.random())
    for i in range(14): P(('faine_a', 'gland_a', 'faine_a')[i % 3], *r.uniform(-.7, .7, 2), h=.025)
    for x, z in ((.2, .5), (-.5, .55), (.7, .15)): P('pomme_pin_a', x, z, h=.02)
    if v == 'a': s.cam((0.05, 1.55, 1.75), (0, .12, -.05), 52, 5.6)
    if v == 'b': s.cam((.1, .5, 1.05), (0, .1, .1), 50, 8)
    if v == 'c': s.cam((-.1, .55, .12), (-.6, .3, -.6), 55, 8)
    s.shot(tag+v, .5)
if __name__ == '__main__':
    pr = sys.argv[1]
    if pr == 'leaves':
        s = Scene(); s.ground(); s.litter(520, .55, 1); s.cam((0, .5, .42), (0, 0, 0), 50); s.shot('leaves')
    if pr == 'leafgrid':
        s = Scene(); s.ground(dark=.35); L = ['feuille_hetre_a', 'feuille_hetre_b', 'feuille_hetre_c', 'feuille_chene_a', 'feuille_chene_b', 'feuille_erable_a']; s.load(L)
        for i, k in enumerate(L):
            for j in range(3): s.put(f'{k}_L{j}', 'prop_litiere', ((i-2.5)*.11, .003, (j-1)*.13), 0, 1, dv=-.25*(i % 4))
        s.cam((0, .45, .36), (0, 0, .01), 50); s.shot('leafgrid')
    if pr == 'el':   # el nom dist hauteur_cam cible_y [lods] [tag] [litiere] [fov]
        nm = sys.argv[2]; dist, h, ty = map(float, sys.argv[3:6]); lods = (sys.argv[6] if len(sys.argv) > 6 else '0'); tag = sys.argv[7] if len(sys.argv) > 7 else ''; nl = int(sys.argv[8]) if len(sys.argv) > 8 else 150; fov = float(sys.argv[9]) if len(sys.argv) > 9 else 45
        s = Scene(res=tuple(int(q) for q in os.environ.get("RES", "800x450").split("x")), spp=int(os.environ.get("SPP", 28))); s.ground(dark=.4); names = nm.split(','); s.load(names); gap = float(os.environ.get('GAP', dist*.55)); k = len(names)*len(lods); i = 0
        for n in names:
            for l in lods: s.put(f'{n}_L{l}', s.J[f'{n}_L{l}']['meta']['tex'], ((i-(k-1)/2)*gap, 0, 0), float(os.environ.get('YAW', 0.4))); i += 1
        if nl: s.litter(nl, min(max(dist*.6, .25), 1.1), 3)
        s.cam((0, h, dist), (0, ty, 0), fov, 8 if dist > .5 else 16); s.shot('el_'+(tag or names[0]), float(os.environ.get('EXP', .3)))
    if pr == 'compo': compo(sys.argv[2] if len(sys.argv) > 2 else 'a', int(sys.argv[3]) if len(sys.argv) > 3 else 32)
