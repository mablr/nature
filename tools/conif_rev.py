"""Relecture DA : fichiers publiés, ciel couvert, sol de litière, distances réelles. conif_rev.py objet:lod:x:z:yaw[,...] camx,camy,camz lookx,looky,lookz fov sortie [w h spp expo]"""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import conif_rend as R,numpy as np,bpy
TX=R.ROOT+'/assets/tex/'
def mossmix(m,uvmul=1.7):
    """mousse du moteur : texture ground_mousse pilotée par col.A"""
    t=m.node_tree;N,L=t.nodes,t.links;q=N['Principled BSDF'];src=q.inputs['Base Color'].links[0].from_socket;vc=[x for x in N if x.type=='VERTEX_COLOR'][0]
    uv=N.new('ShaderNodeUVMap');mp=N.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=(uvmul,)*3;L.new(uv.outputs[0],mp.inputs[0]);im=N.new('ShaderNodeTexImage');im.image=R.img(TX+'ground_mousse_c.webp');L.new(mp.outputs[0],im.inputs[0])
    r=N.new('ShaderNodeMapRange');r.inputs[1].default_value=.25;r.inputs[2].default_value=.62;L.new(vc.outputs['Alpha'],r.inputs[0]);x=N.new('ShaderNodeMix');x.data_type='RGBA';L.new(r.outputs[0],x.inputs[0]);L.new(src,x.inputs[6]);L.new(im.outputs[0],x.inputs[7]);L.new(x.outputs[2],q.inputs['Base Color'])
def setup(w,h,spp,expo,fogc=(.62,.68,.70)):
    s=R.reset(w,h,spp,exposure=expo,sun=0,world=False);s.render.threads=3;s.cycles.max_bounces=4;s.cycles.transparent_max_bounces=32;W=bpy.data.worlds.new('w');s.world=W;W.use_nodes=True;n=W.node_tree;L=n.links;bg=n.nodes['Background'];t=n.nodes.new('ShaderNodeTexCoord');m=n.nodes.new('ShaderNodeSeparateXYZ');r=n.nodes.new('ShaderNodeValToRGB');L.new(t.outputs['Generated'],m.inputs[0]);L.new(m.outputs['Z'],r.inputs[0]);E=r.color_ramp.elements;E[0].color=(.05,.055,.04,1);E[1].color=(*[1.5*c for c in fogc],1);E[1].position=.75;e=E.new(.02);e.color=(*[.55*c for c in fogc],1);L.new(r.outputs[0],bg.inputs[0]);return s
def floor(size=40):
    m=R.pbr('sol',TX+'ground_litiere_c.webp',TX+'ground_litiere_n.webp',ao=False);n=60;g=np.linspace(-size,size,n*2+1);g=np.sign(g)*np.abs(g/size)**2*size;X,Z=np.meshgrid(g,g,indexing='ij');Y=.03*np.sin(X*1.7)*np.cos(Z*1.3)*np.minimum(1,np.hypot(X,Z)/2)
    k=n*2+1;i=(np.arange(k-1)[:,None]*k+np.arange(k-1)).ravel();P=np.stack([X,Y,Z],-1).reshape(-1,3);I=np.concatenate([np.stack([i,i+1,i+k+1],1),np.stack([i,i+k+1,i+k],1)]);R.mesh('sol',P,I,P[:,[0,2]]/2.*[1,-1],None,m)
def place(spec):
    C={}
    for it in spec.split(','):
        nm,l,x,z,yaw=(it.split(':')+['0']*5)[:5];tree=os.path.exists(f'{R.ROOT}/assets/trees/{nm}.json')
        if nm not in C:
            J=R.loadjson(f'assets/{"trees" if tree else "props"}/{nm}.json')
            if tree:
                bk='chandelle' if 'chandelle' in nm else 'sapin';b=R.pbr('b',TX+f'bark_{bk}_c.webp',TX+f'bark_{bk}_n.webp',nstr=1.3);mossmix(b);f=R.pbr('l',TX+'leaf_sapin_c.webp',TX+'leaf_sapin_n.webp',leaf=True)
            else: b=f=R.pbr('m',TX+f'prop_{nm}_c.webp',TX+f'prop_{nm}_n.webp')
            C[nm]=(J,b,f)
        J,b,f=C[nm]
        for k in J:
            if k.endswith('L'+l): R.add(k,J[k],f if '_leaf_' in k else b,(float(x),0,float(z)),float(yaw))
if __name__=='__main__':
    a=sys.argv;v=lambda s:[float(x) for x in s.split(',')];w,h,spp,ex=(a[6:]+['900','560','20','.9'][len(a)-6:])[:4];setup(int(w),int(h),int(spp),float(ex));bpy.context.scene.cycles.use_denoising=int(spp)<40;place(a[1]);floor();R.cam(v(a[2]),v(a[3]),float(a[4]));R.render('rev/'+a[5])
