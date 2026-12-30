"""Relecture : rend les fichiers publies, ciel couvert neutre, AO de sommet appliquee. python3 under_rev.py <tag> <json scene>
scene = {"put":[[nom_Lx,x,y,z,yaw,sc,var],..], "eye":[..],"at":[..],"fov":45,"lit":n,"R":1.,"exp":.3,"f":null,"aud":"ao|vent|flott|nor"}"""
import under_render as U, bpy, sys, json, os, numpy as np, math
def neutral(s, k=.35):
    nt = s.sc.world.node_tree; e = [n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT'][0]; h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value = k; nt.links.new(e.outputs[0], h.inputs['Color']); nt.links.new(h.outputs[0], nt.nodes['Background'].inputs[0])
class S2(U.Scene):
    aud = None
    def mat(s, tex, foliage=True, dv=0):
        new = (tex, foliage, dv) not in s.mats; m = super().mat(tex, foliage, dv)
        if new:
            nt = m.node_tree; a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'col'; sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(a.outputs[0], sp.inputs[0]); hs = [n for n in nt.nodes if n.type == 'HUE_SAT'][0]
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; src = hs.inputs['Color'].links[0].from_socket; nt.links.new(src, mx.inputs[6]); g = nt.nodes.new('ShaderNodeMath'); g.operation = 'POWER'; g.inputs[1].default_value = .4; nt.links.new(sp.outputs[0], g.inputs[0]); nt.links.new(g.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], hs.inputs['Color'])
            if s.aud:
                em = nt.nodes.new('ShaderNodeEmission'); out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]; o = {'ao': sp.outputs[0], 'vent': sp.outputs[1], 'phase': sp.outputs[2], 'flott': a.outputs[1]}[s.aud]; nt.links.new(o, em.inputs[0]); L = out.inputs[0].links[0].from_node
                if L.type == 'MIX_SHADER': nt.links.new(em.outputs[0], L.inputs[2])
                else: nt.links.new(em.outputs[0], out.inputs[0])
        return m
    def mesh(s, name, tex, foliage=True, dv=0):
        new = (name, dv) not in s.me; me = super().mesh(name, tex, foliage, dv)
        if new: j = s.J[name]; c = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.array(j['col'], 'f4'))
        return me
if __name__ == '__main__':
    if sys.argv[1] == 'compo': U.compo(sys.argv[2], 24, S2, neutral, 'rev_compo_'); sys.exit()
    tag = sys.argv[1]; J = json.loads(sys.argv[2]); s = S2(res=tuple(J.get('res', (960, 540))), spp=J.get('spp', 24)); s.aud = J.get('aud'); neutral(s); s.ground(dark=J.get('dark', .38)); s.load(sorted({p[0][:-3] for p in J['put']}))
    for n, x, y, z, yaw, sc, var in J['put']: s.put(n, s.J[n]['meta']['tex'], (x, y, z), yaw, sc, dv=-.25*var)
    if J.get('lit'): s.litter(J['lit'], J.get('R', 1.), 3)
    s.cam(J['eye'], J['at'], J.get('fov', 45), J.get('f')); s.shot('rev_'+tag, J.get('exp', .3))
