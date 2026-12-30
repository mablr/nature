"""Aide aux rendus de contrôle Cycles. Repère d'entrée Y haut -> Blender Z haut."""
import bpy,numpy as np,os,math
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def reset(w=960,h=540,spp=32,denoise=True,transparent=False,exposure=0.0,sky=1.0,sun=1.5,world=True):
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.render.engine='CYCLES';c=s.cycles;c.device='CPU';c.samples=spp;c.use_denoising=denoise
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=w;s.render.resolution_y=h;s.render.film_transparent=transparent;c.transparent_max_bounces=24;c.max_bounces=5
    s.view_settings.view_transform='AgX';s.view_settings.exposure=exposure
    if world:
        W=bpy.data.worlds.new('w');s.world=W;W.use_nodes=True;n=W.node_tree;bg=n.nodes['Background'];g=n.nodes.new('ShaderNodeTexGradient');t=n.nodes.new('ShaderNodeTexCoord');m=n.nodes.new('ShaderNodeSeparateXYZ');r=n.nodes.new('ShaderNodeValToRGB')
        n.links.new(t.outputs['Generated'],m.inputs[0]);n.links.new(m.outputs['Z'],r.inputs[0]);r.color_ramp.elements[0].color=(.10,.11,.09,1);r.color_ramp.elements[1].color=(.8,.87,.95,1);r.color_ramp.elements[0].position=.0;r.color_ramp.elements[1].position=.8
        n.links.new(r.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=sky
        if sun:
            l=bpy.data.lights.new('s','SUN');l.energy=sun;l.angle=.15;l.color=(1,.95,.88);o=bpy.data.objects.new('s',l);o.rotation_euler=(.75,.25,.6);s.collection.objects.link(o)
    return s
def y2z(p): p=np.asarray(p);return np.stack([p[...,0],-p[...,2],p[...,1]],-1)
def mesh(name,pos,idx,uv=None,nor=None,mat=None,col=None):
    P=y2z(pos).astype('f4');idx=np.asarray(idx);me=bpy.data.meshes.new(name);me.vertices.add(len(P));me.vertices.foreach_set('co',P.ravel())
    me.loops.add(idx.size);me.loops.foreach_set('vertex_index',idx.ravel().astype('i4'));me.polygons.add(len(idx));me.polygons.foreach_set('loop_start',np.arange(0,idx.size,3,dtype='i4'))
    me.polygons.foreach_set('use_smooth',np.ones(len(idx),bool))
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.asarray(uv)[idx.ravel()].astype('f4').ravel())
    me.update(calc_edges=True)
    if col is not None:
        a=me.color_attributes.new('Col','FLOAT_COLOR','POINT');a.data.foreach_set('color',np.asarray(col,'f4').ravel())
    if nor is not None: me.normals_split_custom_set_from_vertices(y2z(nor).astype('f4'))
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
def img(p,data=False):
    i=bpy.data.images.load(p,check_existing=True)
    if data: i.colorspace_settings.name='Non-Color'
    i.alpha_mode='CHANNEL_PACKED';return i
def pbr(name,c,n=None,leaf=False,wet=0.0,ao=True,scale=1.0,rough=None,nstr=1.0):
    """matériau proche du shader web : albédo, normale RG(B=rug)."""
    m=bpy.data.materials.new(name);m.use_nodes=True;N=m.node_tree.nodes;L=m.node_tree.links;b=N['Principled BSDF']
    t=N.new('ShaderNodeTexImage');t.image=img(c);col=t.outputs[0]
    if ao:
        v=N.new('ShaderNodeVertexColor');v.layer_name='Col';sp=N.new('ShaderNodeSeparateColor');L.new(v.outputs[0],sp.inputs[0]);mx=N.new('ShaderNodeMix');mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=1
        L.new(col,mx.inputs[6]);cc=N.new('ShaderNodeCombineColor')
        for k in range(3): L.new(sp.outputs[0],cc.inputs[k])
        L.new(cc.outputs[0],mx.inputs[7]);col=mx.outputs[2]
    if leaf:
        gg=N.new('ShaderNodeNewGeometry')
    L.new(col,b.inputs['Base Color'])
    if n:
        u=N.new('ShaderNodeTexImage');u.image=img(n,True);s=N.new('ShaderNodeSeparateColor');L.new(u.outputs[0],s.inputs[0]);cb=N.new('ShaderNodeCombineColor');L.new(s.outputs[0],cb.inputs[0]);L.new(s.outputs[1],cb.inputs[1])
        # z reconstruit
        def M(op,a,bv):
            q=N.new('ShaderNodeMath');q.operation=op
            for k,x in enumerate((a,bv)):
                if x is None: continue
                if isinstance(x,(int,float)): q.inputs[k].default_value=x
                else: L.new(x,q.inputs[k])
            return q.outputs[0]
        x=M('SUBTRACT',M('MULTIPLY',s.outputs[0],2.),1.);y=M('SUBTRACT',M('MULTIPLY',s.outputs[1],2.),1.);z=M('SQRT',M('MAXIMUM',M('SUBTRACT',1.,M('ADD',M('MULTIPLY',x,x),M('MULTIPLY',y,y))),.01),None)
        L.new(M('ADD',M('MULTIPLY',z,.5),.5),cb.inputs[2]);nm=N.new('ShaderNodeNormalMap');nm.uv_map='UVMap';nm.inputs[0].default_value=nstr;L.new(cb.outputs[0],nm.inputs['Color']);L.new(nm.outputs[0],b.inputs['Normal'])
        rg=M('MULTIPLY',s.outputs[2],1-.45*wet);L.new(rg,b.inputs['Roughness'])
    if rough is not None: b.inputs['Roughness'].default_value=rough
    if leaf:
        tr=N.new('ShaderNodeBsdfTranslucent');L.new(col,tr.inputs[0]);a=N.new('ShaderNodeMixShader');a.inputs[0].default_value=.25;L.new(b.outputs[0],a.inputs[1]);L.new(tr.outputs[0],a.inputs[2])
        tp=N.new('ShaderNodeBsdfTransparent');f=N.new('ShaderNodeMixShader');th=N.new('ShaderNodeMath');th.operation='GREATER_THAN';th.inputs[1].default_value=.42;L.new(t.outputs[1],th.inputs[0]);L.new(th.outputs[0],f.inputs[0]);L.new(tp.outputs[0],f.inputs[1]);L.new(a.outputs[0],f.inputs[2]);L.new(f.outputs[0],N['Material Output'].inputs[0])
    return m
def cam(pos,look,fov=50,ortho=None):
    from mathutils import Vector
    p=Vector(y2z(pos));l=Vector(y2z(look));c=bpy.data.cameras.new('c');c.angle=math.radians(fov);c.clip_end=1000;c.clip_start=.01
    if ortho: c.type='ORTHO';c.ortho_scale=ortho
    o=bpy.data.objects.new('c',c);o.location=p;o.rotation_euler=(l-p).to_track_quat('-Z','Y').to_euler();bpy.context.scene.collection.objects.link(o);bpy.context.scene.camera=o;return o
def render(path):
    if not os.path.isabs(path): path=os.path.join(ROOT,'shots/conif',path)
    s=bpy.context.scene;s.render.filepath=path;s.render.image_settings.file_format='PNG' if path.endswith('png') else 'JPEG';bpy.ops.render.render(write_still=True)
def loadjson(f):
    """relit un fichier publié (donc quantifié) -> {nom:(pos,nor,uv,col,idx)}"""
    import json,subprocess,tempfile
    d=tempfile.mkdtemp();subprocess.run(['node',ROOT+'/tools/conif_load.mjs',f if os.path.isabs(f) else os.path.join(ROOT,f),d],check=True);H=json.load(open(d+'/h.json'));o={}
    for n,h in H.items():
        r=lambda e,t,k:np.fromfile(f'{d}/{n}.{e}',t).reshape(-1,k)
        o[n]=(r('p','u2',4)[:,:3]/65535*np.array(h['ext'])+h['min'],r('n','i1',4)[:,:3]/127.,r('u','u2',2)/65535*np.array(h['uvExt'])+h['uvMin'],r('c','u1',4)/255.,r('i','u4',3).astype('i8'))
    return o
def add(name,m,mat,off=(0,0,0),yaw=0):
    p,n,u,c,i=m;a=math.radians(yaw);R=np.array([[math.cos(a),0,math.sin(a)],[0,1,0],[-math.sin(a),0,math.cos(a)]]);
    return mesh(name,p@R.T+np.array(off),i,u,n@R.T,mat,c)
def ground(size=60,col=(.045,.032,.02)):
    m=bpy.data.materials.new('g');m.use_nodes=True;m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*col,1);m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.9
    s=size;return mesh('g',[[-s,0,-s],[-s,0,s],[s,0,s],[s,0,-s]],[[0,1,2],[0,2,3]],mat=m)
