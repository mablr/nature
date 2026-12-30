"""Contrôle visuel des arbres : conif_trees_shot.py nom vue[,vue]  vues: entier pied houppier lod sous hero"""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import conif_rend as R,numpy as np,bpy
nm=sys.argv[1];J=R.loadjson(f'assets/trees/{nm}.json');bk='chandelle' if 'chandelle' in nm else 'sapin';TX=R.ROOT+'/assets/tex/'
P=np.concatenate([J[k][0] for k in J if k.endswith('L0')]);H=P[:,1].max()
def put(l,off=(0,0,0),yaw=0):
    b=R.pbr('b',TX+f'bark_{bk}_c.webp',TX+f'bark_{bk}_n.webp');f=R.pbr('l',TX+'leaf_sapin_c.webp',TX+'leaf_sapin_n.webp',leaf=True)
    # mousse approximative du shader
    n=b.node_tree;q=n.nodes['Principled BSDF'];src=q.inputs['Base Color'].links[0].from_socket;vc=[x for x in n.nodes if x.type=='VERTEX_COLOR'][0];mx=n.nodes.new('ShaderNodeMix');mx.data_type='RGBA';mx.inputs[7].default_value=(.036,.046,.014,1);n.links.new(vc.outputs['Alpha'],mx.inputs[0]);n.links.new(src,mx.inputs[6]);n.links.new(mx.outputs[2],q.inputs['Base Color'])
    for k in J:
        if k.endswith(f'L{l}'): R.add(k,J[k],b if '_bark_' in k else f,off,yaw)
def go(w,h,spp,ex=.6,sky=1.2): s=R.reset(w,h,spp,exposure=ex,sky=sky,sun=2.);s.cycles.max_bounces=4;s.cycles.transparent_max_bounces=40;return s
for v in sys.argv[2].split(','):
    if v=='entier': go(560,900,16);put(0);R.ground();R.cam((H*.12,1.7,H*1.05),(0,H*.5,0),56);
    elif v=='lod':
        go(960,600,16);[put(l,((l-1)*H*.42,0,0)) for l in range(3)];R.ground(200);R.cam((0,H*.35,H*1.35),(0,H*.5,0),56)
    elif v=='pied': go(800,600,24);put(0);R.ground();R.cam((.6,1.5,2.),(0,.75,0),60)
    elif v=='pied2': go(800,600,24);put(1);R.ground();R.cam((.6,1.5,2.),(0,.75,0),60)
    elif v=='houppier': go(900,600,16);put(0);R.ground();R.cam((4,1.7,7),(0,H*.42,0),70)
    elif v=='haut': go(900,600,16);put(0);R.ground();R.cam((2,H*.62,9),(0,H*.62,0),60)
    elif v=='hero': go(900,600,24);put(0);R.ground();R.cam((.5,1.25,1.55),(0,1.0,0),62)
    elif v=='tout': go(700,600,24);put(0);R.ground();R.cam((1,1.5,3.6),(0,1.25,0),52)
    elif v=='brise': go(800,600,24);put(0);R.ground();R.cam((1.4,H+.4,2.4),(0,H-.7,0),50)
    R.render(f'{nm}_{v}.jpg')
