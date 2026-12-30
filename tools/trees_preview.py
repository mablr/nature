"""Controle Cycles DES FICHIERS PUBLIES (assets/trees/*.json decodes, webp) : python3 tools/trees_preview.py sortie.png W H spp cam(x,y,z) cible(x,y,z) focale nom:L:x:z[:rot] ..."""
import bpy,numpy as np,sys,os,math,subprocess
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C=R+'/raw/trees/pub/'
out,W,H,spp,cam,tgt,fl=sys.argv[1:8]; items=sys.argv[8:]
subprocess.run(['node',R+'/tools/trees_load.mjs',*sorted({i.split(':')[0] for i in items})],check=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=int(spp); sc.cycles.use_denoising=True; sc.render.threads_mode='FIXED'; sc.render.threads=2; sc.cycles.max_bounces=5; sc.cycles.transparent_max_bounces=48
sc.render.resolution_x=int(W);sc.render.resolution_y=int(H); sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Base Contrast'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']; tc=nt.nodes.new('ShaderNodeTexCoord'); sx=nt.nodes.new('ShaderNodeSeparateXYZ'); mr=nt.nodes.new('ShaderNodeMapRange'); nt.links.new(tc.outputs['Generated'],sx.inputs[0]); nt.links.new(sx.outputs[2],mr.inputs[0]); mr.inputs[1].default_value=-.1; mr.inputs[2].default_value=1; mr.inputs[3].default_value=.55; mr.inputs[4].default_value=1.7; nt.links.new(mr.outputs[0],bg.inputs[1]); bg.inputs[0].default_value=(.90,.96,1,1)
s=bpy.data.lights.new('s','SUN'); s.energy=.9; s.angle=.5; so=bpy.data.objects.new('s',s); so.rotation_euler=(.7,.25,.4); sc.collection.objects.link(so)
_im={}
def im(p,cs):
    k=(p,cs)
    if k not in _im: i=bpy.data.images.load(R+'/assets/tex/'+p); i.colorspace_settings.name=cs; i.alpha_mode='CHANNEL_PACKED'; _im[k]=i
    return _im[k]
def mat(tex,leaf):
    m=bpy.data.materials.new(tex); m.use_nodes=True; nt=m.node_tree; N=nt.nodes.new; L=nt.links.new; b=nt.nodes['Principled BSDF']; out=nt.nodes['Material Output']
    c=N('ShaderNodeTexImage'); c.image=im(tex+'_c.webp','sRGB'); n=N('ShaderNodeTexImage'); n.image=im(tex+'_n.webp','Non-Color'); a=N('ShaderNodeVertexColor'); a.layer_name='col'; sp=N('ShaderNodeSeparateColor'); L(a.outputs[0],sp.inputs[0])
    s=N('ShaderNodeSeparateColor'); L(n.outputs[0],s.inputs[0]); cb=N('ShaderNodeCombineColor'); L(s.outputs[0],cb.inputs[0]); L(s.outputs[1],cb.inputs[1]); cb.inputs[2].default_value=.9; nm=N('ShaderNodeNormalMap'); nm.uv_map='uv'; L(cb.outputs[0],nm.inputs['Color']); nm.inputs['Strength'].default_value=1; L(nm.outputs[0],b.inputs['Normal']); L(s.outputs[2],b.inputs['Roughness']); b.inputs['Specular IOR Level'].default_value=.4
    if leaf:
        tr=N('ShaderNodeBsdfTranslucent'); hs=N('ShaderNodeMixRGB'); hs.blend_type='MULTIPLY'; hs.inputs[0].default_value=1; L(c.outputs[0],hs.inputs[1]); hs.inputs[2].default_value=(1.5,1.45,.75,1); L(hs.outputs[0],tr.inputs[0]); mx=N('ShaderNodeMixShader'); mu=N('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=.55; L(n.outputs[1],mu.inputs[0]); L(mu.outputs[0],mx.inputs[0]); L(b.outputs[0],mx.inputs[1]); L(tr.outputs[0],mx.inputs[2]); L(c.outputs[0],b.inputs['Base Color'])
        t=N('ShaderNodeBsdfTransparent'); m2=N('ShaderNodeMixShader'); g=N('ShaderNodeMath'); g.operation='GREATER_THAN'; g.inputs[1].default_value=.4; L(c.outputs[1],g.inputs[0]); L(g.outputs[0],m2.inputs[0]); L(t.outputs[0],m2.inputs[1]); L(mx.outputs[0],m2.inputs[2]); L(m2.outputs[0],out.inputs[0])
        ml=N('ShaderNodeMixRGB'); ml.blend_type='MULTIPLY'; ml.inputs[0].default_value=1; L(c.outputs[0],ml.inputs[1]); ml.inputs[2].default_value=(.8,.8,.8,1); L(ml.outputs[0],b.inputs['Base Color'])
    else:
        # memes regles que src/materials.js : mousse = masque col.A + bruit + hauteur, texture ground_mousse ; AO col.R ; ecorce mouillee
        ge=N('ShaderNodeNewGeometry'); tc=N('ShaderNodeTexCoord'); ns=N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=1.6; ns.inputs['Detail'].default_value=5; L(tc.outputs['Object'],ns.inputs['Vector'])
        def M(op,*v):
            q=N('ShaderNodeMath'); q.operation=op
            for i,x in enumerate(v): L(x,q.inputs[i]) if hasattr(x,'links') else setattr(q.inputs[i],'default_value',x)
            return q.outputs[0]
        uvn=N('ShaderNodeUVMap'); uvn.uv_map='uv'; mp=N('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.7,1.7,1.7); L(uvn.outputs[0],mp.inputs[0]); mc=N('ShaderNodeTexImage'); mc.image=im('ground_mousse_c.webp','sRGB'); L(mp.outputs[0],mc.inputs[0]); mn=N('ShaderNodeTexImage'); mn.image=im('ground_mousse_n.webp','Non-Color'); L(mp.outputs[0],mn.inputs[0])
        sn=N('ShaderNodeSeparateXYZ'); L(ge.outputs['Normal'],sn.inputs[0]); A=a.outputs['Alpha']; mk=M('ADD',M('MULTIPLY',A,1.25),M('MULTIPLY',M('SUBTRACT',ns.outputs[0],.5),.9)); mk=M('ADD',mk,M('MULTIPLY',sn.outputs[2],.3)); mk=M('ADD',mk,M('MULTIPLY',M('SUBTRACT',mn.outputs[1],n.outputs[1]),.35)); mk=M('MULTIPLY',M('SUBTRACT',mk,.36),3.2); mk=M('MINIMUM',M('MAXIMUM',mk,0.),1.); mk=M('MULTIPLY',mk,M('MINIMUM',M('MULTIPLY',A,5.),1.))
        mo=N('ShaderNodeMixRGB'); L(c.outputs[0],mo.inputs[1]); L(mc.outputs[0],mo.inputs[2]); L(mk,mo.inputs[0]); wt=N('ShaderNodeMixRGB'); wt.blend_type='MULTIPLY'; wt.inputs[0].default_value=1; L(mo.outputs[0],wt.inputs[1]); k=M('MULTIPLY',sp.outputs[0],float(os.environ.get('MOUILLE','.62'))); cc=N('ShaderNodeCombineColor'); [L(k,cc.inputs[i]) for i in range(3)]; L(cc.outputs[0],wt.inputs[2]); L(wt.outputs[0],b.inputs['Base Color'])
        mm=N('ShaderNodeMixRGB'); L(cb.outputs[0],mm.inputs[1]); s2=N('ShaderNodeSeparateColor'); L(mn.outputs[0],s2.inputs[0]); c2=N('ShaderNodeCombineColor'); L(s2.outputs[0],c2.inputs[0]); L(s2.outputs[1],c2.inputs[1]); c2.inputs[2].default_value=.9; L(c2.outputs[0],mm.inputs[2]); L(mk,mm.inputs[0]); L(mm.outputs[0],nm.inputs['Color'])
    return m
T=lambda a:np.stack([a[:,0],-a[:,2],a[:,1]],1)
def mesh(name,z,tex,leaf):
    p,n,uv,co=[np.fromfile(C+f'{name}.{k}','f4').reshape(-1,d) for k,d in(('p',3),('n',3),('u',2),('c',4))]; ix=np.fromfile(C+name+'.i','u4').reshape(-1,3); me=bpy.data.meshes.new(name); p=T(p); nt_=len(ix); me.vertices.add(len(p)); me.vertices.foreach_set('co',p.astype('f4').ravel()); me.loops.add(nt_*3); me.loops.foreach_set('vertex_index',ix.astype('i4').ravel()); me.polygons.add(nt_); me.polygons.foreach_set('loop_start',np.arange(nt_,dtype='i4')*3); me.update()
    u=me.uv_layers.new(name='uv'); u.data.foreach_set('uv',uv[ix.ravel()].astype('f4').ravel()); a=me.color_attributes.new('col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',co.astype('f4').ravel()); me.polygons.foreach_set('use_smooth',[True]*nt_); me.normals_split_custom_set_from_vertices(T(n).tolist()); me.materials.append(mat(tex,leaf)); return me
cache={}
for it in items:
    q=it.split(':'); nm,l,x,zz=q[0],q[1],float(q[2]),float(q[3]); rot=float(q[4]) if len(q)>4 else 0
    z=None
    s_='chene' if nm.startswith('chene') else 'hetre'
    for part in ('bark','leaf'):
        k=f'{nm}_{part}_L{l}'
        if len(q)>5 and part!=q[5]: continue
        if k not in cache: cache[k]=mesh(k,z,f'{part}_{s_}',part=='leaf')
        o=bpy.data.objects.new(k,cache[k]); o.location=(x,-zz,0); o.rotation_euler=(0,0,math.radians(rot)); sc.collection.objects.link(o)
# sol : litiere si dispo
bpy.ops.mesh.primitive_grid_add(x_subdivisions=200,y_subdivisions=200,size=60); g=bpy.context.object; rr=np.random.default_rng(1)
from scipy import ndimage as nd
hh=nd.gaussian_filter(rr.standard_normal((201,201)),3,mode='wrap'); hh=hh/hh.std()*.035
for v,h in zip(g.data.vertices,hh.ravel()): v.co.z=h-.03
gm=bpy.data.materials.new('g'); gm.use_nodes=True; b=gm.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.075,.045,.025,1); b.inputs['Roughness'].default_value=.8
if os.path.exists(R+'/assets/tex/ground_litiere_c.webp'):
    N=gm.node_tree.nodes.new; L=gm.node_tree.links.new; t=N('ShaderNodeTexImage'); t.image=im('ground_litiere_c.webp','sRGB'); tc=N('ShaderNodeTexCoord'); mp=N('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.5,.5,.5); L(tc.outputs['Object'],mp.inputs[0]); L(mp.outputs[0],t.inputs[0]); L(t.outputs[0],b.inputs['Base Color'])
g.data.materials.append(gm)
from mathutils import Vector
cv=lambda s:Vector((lambda a:(a[0],-a[2],a[1]))([float(v) for v in s.split(',')]))
ca=bpy.data.cameras.new('c'); ca.lens=float(fl); co=bpy.data.objects.new('c',ca); co.location=cv(cam); co.rotation_euler=(cv(tgt)-cv(cam)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(co); sc.camera=co
if os.environ.get('BRUME'):      # brume analytique : melange avec une emission selon la distance camera
    for m in bpy.data.materials:
        if not m.node_tree: continue
        nt=m.node_tree; N=nt.nodes.new; b=nt.nodes.get('Principled BSDF')
        if not b: continue
        lk=list(b.outputs[0].links)[0]; tgt=lk.to_socket; tgt2=None
        if tgt.node.type=='MIX_SHADER': src=tgt.node.outputs[0]; tgt=list(src.links)[0].to_socket
        else: src=b.outputs[0]
        cd=N('ShaderNodeCameraData'); mu=N('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=-float(os.environ['BRUME']); ex=N('ShaderNodeMath'); ex.operation='EXPONENT'; e=N('ShaderNodeEmission'); e.inputs[0].default_value=(.60,.65,.68,1); e.inputs[1].default_value=.75; mx=N('ShaderNodeMixShader'); L=nt.links.new
        L(cd.outputs['View Distance'],mu.inputs[0]); L(mu.outputs[0],ex.inputs[0]); L(ex.outputs[0],mx.inputs[0]); L(e.outputs[0],mx.inputs[1]); L(src,mx.inputs[2]); L(mx.outputs[0],tgt)
sc.render.filepath=out if out.startswith('/') else R+'/shots/feuillus/'+out; bpy.ops.render.render(write_still=True)
