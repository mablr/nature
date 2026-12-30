"""Cuisson des atlas leaf_{hetre,chene}_{c,n}.webp : rameaux 3D de vraies feuilles rendus en ortho avec Cycles (albedo/normale/transmission) + 8 limbes a plat."""
import numpy as np, sys, os, json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from trees_twig import *; from trees_leaf import C,ROOT,lin2srgb,srgb2lin,smooth; import meshio
import bpy
from scipy import ndimage as nd
from PIL import Image
A=2048
CELLS=[dict(name='rameau_0',rect=(0,0,1024,768),w=.64),dict(name='rameau_1',rect=(1024,0,1024,768),w=.64),dict(name='rameau_2',rect=(0,768,1024,768),w=.64),dict(name='branche',rect=(1024,768,1024,768),w=1.55)]
PAL={'hetre':[[6,6,4,1.5,.7,.3,1.6,.2],[3,5,5,3.5,2,1,2,.4],[1,2.5,3.5,4,3.5,2.4,2,1.1],[4.5,5.5,4.5,2.6,1.6,.8,2,.45]],
     'chene':[[6,6,3,1.5,1,2,.4,.3],[3,4,5,3,2,2,1,.7],[1,2,3,4,4,1.5,2.5,1.6],[4,5,4,2.5,1.5,2,1,.7]]}
def build(sp,k):
    rng=np.random.default_rng(100+k+(50 if sp=='chene' else 0)); T=Twig(); c=CELLS[k]; w=c['w']; h=w*.75; P=pal(PAL[sp][k]); up=np.array([0,0,1.])
    if sp=='hetre':
        if k<3: beech_shoot(T,rng,(0,0,0),(1,rng.normal(0,.05),0),up,.52,.0024,0,leaf=.088,inter=[.034,.036,.033][k],palette=P,droop=.12,latmax=[.50,.56,.46][k],latstart=.10)
        else:
            beech_shoot(T,rng,(0,0,0),(1,0,0),up,1.28,.0065,0,leaf=.088,inter=.048,palette=P,droop=.05,latmax=.50,latstart=.08)
    else:
        if k<3: oak_shoot(T,rng,(0,0,0),(1,0,0),up,w*.72,.0032,0,leaf=.108,palette=P,latmax=.60)
        else: oak_shoot(T,rng,(0,0,0),(1,0,.0),up,w*.82,.0085,0,leaf=.108,palette=P,latmax=.62)
    return T
def tube(p,r,ns):
    d=np.gradient(p,axis=0); d/=np.linalg.norm(d,axis=1)[:,None]; a=np.cross(d,[0.1,.2,1.]); a/=np.linalg.norm(a,axis=1)[:,None]; b=np.cross(d,a)
    t=np.arange(ns)/ns*2*np.pi; V=p[:,None]+r[:,None,None]*(np.cos(t)[None,:,None]*a[:,None]+np.sin(t)[None,:,None]*b[:,None])
    n=len(p); i,j=np.mgrid[0:n-1,0:ns]; j2=(j+1)%ns; F=np.stack([i*ns+j,i*ns+j2,(i+1)*ns+j2,(i+1)*ns+j],-1).reshape(-1,4); return V.reshape(-1,3),F
def leafmesh(rng,L,nu=5,nv=10):
    """feuille cintree : u -.5..+.5 (largeur .625 L), v 0..1"""
    u,v=np.meshgrid(np.linspace(-.5,.5,nu),np.linspace(0,1,nv)); x=u*.625*L; y=v*L; fold=rng.uniform(.10,.45); curl=rng.uniform(.0,.30)*L
    z=np.abs(x)*fold-curl*np.clip(v-.15,0,1)**2*1.0+.012*L*np.sin(v*9+rng.uniform(0,6))*np.sign(u)*np.abs(u)*2*rng.uniform(.3,1.5)
    i,j=np.mgrid[0:nv-1,0:nu-1]; F=np.stack([i*nu+j,i*nu+j+1,(i+1)*nu+j+1,(i+1)*nu+j],-1).reshape(-1,4)
    return np.stack([x,y,z],-1).reshape(-1,3),F,np.stack([u+.5,v],-1).reshape(-1,2)
def sheet(sp):
    L=[np.load(C+f'leaf_{sp}_{i}.npz') for i in range(8)]
    out={}
    al=np.concatenate([l['a'] for l in L],1)
    out['c']=np.dstack([srgb2lin(np.concatenate([l['c'] for l in L],1)),al]); out['n']=np.dstack([np.concatenate([l['n'] for l in L],1)*.5+.5,al])
    out['t']=np.dstack([np.concatenate([l['t'] for l in L],1),np.concatenate([l['r'] for l in L],1),0*al,al]); return out
def img(name,a):
    h,w=a.shape[:2]; im=bpy.data.images.new(name,w,h,float_buffer=True,alpha=True); im.colorspace_settings.name='Non-Color'; im.alpha_mode='CHANNEL_PACKED'
    im.pixels.foreach_set(a[::-1].astype('f4').ravel()); im.pack() if False else None; return im
def mat(name,im,mode):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); N=nt.nodes.new; out=N('ShaderNodeOutputMaterial'); em=N('ShaderNodeEmission')
    if im is not None:
        tx=N('ShaderNodeTexImage'); tx.image=im; tx.interpolation='Linear'; tr=N('ShaderNodeBsdfTransparent'); mx=N('ShaderNodeMixShader'); gt=N('ShaderNodeMath'); gt.operation='GREATER_THAN'; gt.inputs[1].default_value=.5
        nt.links.new(tx.outputs['Alpha'],gt.inputs[0]); nt.links.new(gt.outputs[0],mx.inputs[0]); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(em.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0]); src=tx.outputs['Color']
    else: nt.links.new(em.outputs[0],out.inputs[0]); src=None
    if mode=='n':
        if src is not None: nm=N('ShaderNodeNormalMap'); nm.uv_map='uv'; nt.links.new(src,nm.inputs['Color']); no=nm.outputs[0]
        else: no=N('ShaderNodeNewGeometry').outputs['Normal']
        a=N('ShaderNodeVectorMath'); a.operation='MULTIPLY_ADD'; a.inputs[1].default_value=(.5,)*3; a.inputs[2].default_value=(.5,)*3; nt.links.new(no,a.inputs[0]); nt.links.new(a.outputs[0],em.inputs[0])
    elif src is not None: nt.links.new(src,em.inputs[0])
    else:
        if mode=='c':
            ns=N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=90; r=N('ShaderNodeValToRGB'); nt.links.new(ns.outputs[0],r.inputs[0]); r.color_ramp.elements[0].position=.35; r.color_ramp.elements[1].position=.68
            r.color_ramp.elements[0].color=(.055,.042,.032,1); r.color_ramp.elements[1].color=(.125,.100,.075,1); nt.links.new(r.outputs[0],em.inputs[0])
        else: em.inputs[0].default_value=(.02,.7,0,1)
    return m
def bake(sp):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=28; sc.cycles.use_denoising=False; sc.render.threads_mode='FIXED'; sc.render.threads=2; sc.cycles.transparent_max_bounces=40; sc.cycles.max_bounces=1
    sc.render.film_transparent=True; sc.view_settings.view_transform='Raw'; sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_mode='RGBA'; sc.render.image_settings.color_depth='32'; sc.cycles.filter_width=1.1
    S=sheet(sp); ims={k:img(k,v) for k,v in S.items()}; M={k:(mat('l'+k,ims[k],k),mat('w'+k,None,k)) for k in 'cnt'}
    AC=np.zeros((A,A,4)); AN=np.zeros((A,A,4)); AN[...,0:2]=.5; AN[...,2]=.55; AC[...,:3]=.1; meta=[]
    for k,c in enumerate(CELLS):
        T=build(sp,k); rng=np.random.default_rng(900+k); V=[];F=[];U=[];mi=[]; n=0
        for p,r,l in T.lines:
            v,f=tube(p,np.maximum(r,.0009),8); V.append(v);F.append(f+n);U.append(np.zeros((f.size,2)));mi+=[1]*len(f);n+=len(v)
        for p,d,u,L,r in T.buds:
            q=np.linspace(0,1,7); v,f=tube(p+np.outer(q*L,d),np.array([1,1.5,1.8,1.7,1.3,.7,.1])*max(r,.0011),8); V.append(v);F.append(f+n);U.append(np.zeros((f.size,2)));mi+=[1]*len(f);n+=len(v)
        for p,ax,nn,L,kd in T.leaves:
            v,f,uv=leafmesh(rng,L); x=np.cross(ax,nn); v=p+v[:,:1]*x+v[:,1:2]*ax+v[:,2:]*nn
            uv=uv.copy(); uv[:,0]=(uv[:,0]*.998+.001+kd)/8; V.append(v);F.append(f+n);U.append(uv[f].reshape(-1,2));mi+=[0]*len(f);n+=len(v)
        V=np.concatenate(V);F=np.concatenate(F);U=np.concatenate(U)
        me=bpy.data.meshes.new('s'); me.from_pydata(V.tolist(),[],F.tolist()); uvl=me.uv_layers.new(name='uv'); uvl.data.foreach_set('uv',U.ravel()); me.polygons.foreach_set('use_smooth',[True]*len(F)); 
        ob=bpy.data.objects.new('s',me); sc.collection.objects.link(ob); me.materials.append(M['c'][0]); me.materials.append(M['c'][1]); me.polygons.foreach_set('material_index',mi); me.update()
        e0=(V[:,0].min(),V[:,0].max(),V[:,1].min(),V[:,1].max()); w=max((e0[1]-min(e0[0],0))*1.025,(e0[3]-e0[2])/.75*1.02); h=w*.75; cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=w; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co)
        ext=(V[:,0].max(),V[:,1].min(),V[:,1].max()); oy=(ext[1]+ext[2])/2; ox=max(.008*w,-V[:,0].min()+.004); co.location=(w/2-ox,oy,2); cam.clip_end=5; sc.camera=co
        X,Y,WW,HH=c['rect']; sc.render.resolution_x=WW; sc.render.resolution_y=HH; res={}
        print(sp,k,'feuilles',len(T.leaves),'ext',ext,'cadre',w-ox,h/2)
        for mode in 'cnt':
            me.materials[0]=M[mode][0]; me.materials[1]=M[mode][1]; fn=C+f'bake_{sp}.exr'; sc.render.filepath=fn; bpy.ops.render.render(write_still=True)
            im=bpy.data.images.load(fn); im.colorspace_settings.name='Non-Color'; a=np.empty(WW*HH*4,'f4'); im.pixels.foreach_get(a); bpy.data.images.remove(im); res[mode]=a.reshape(HH,WW,4)[::-1]
        a=res['c'][...,3]; a[:3]=0;a[-3:]=0;a[:,-3:]=0; m=a>.35; un=lambda r:r[...,:3]/np.maximum(r[...,3:],1e-3)
        idx=nd.distance_transform_edt(~m,return_distances=False,return_indices=True); D=lambda x:x[idx[0],idx[1]]
        col=D(un(res['c'])); no=un(res['n'])*2-1; no[no[...,2]<0]*=-1; no=D(no); no/=np.linalg.norm(no,axis=-1,keepdims=True)+1e-9; tt=D(un(res['t']))
        AC[Y:Y+HH,X:X+WW]=np.dstack([lin2srgb(col),a]); AN[Y:Y+HH,X:X+WW]=np.dstack([no[...,:2]*.5+.5,tt[...,1],tt[...,0]])
        meta.append(dict(name=c['name'],kind='branche' if k==3 else 'rameau',uv=[X/A,1-(Y+HH)/A,(X+WW)/A,1-Y/A],size=[w,h],stem=[(X+ox/w*WW)/A,1-(Y+HH/2+oy/h*HH)/A],axis='+u',leaves=len(T.leaves),coverage=float((a>.5).mean())))
        b=meta[-1]; yy,xx=np.nonzero(a>.1); x0,x1,y0,y1=max(xx.min()-3,0),min(xx.max()+4,WW),max(yy.min()-3,0),min(yy.max()+4,HH)   # cadrage serre
        b.update(uv=[(X+x0)/A,1-(Y+y1)/A,(X+x1)/A,1-(Y+y0)/A],size=[w*(x1-x0)/WW,h*(y1-y0)/HH],coverage=float((a[y0:y1,x0:x1]>.5).mean()))
        for o in (ob,co): bpy.data.objects.remove(o)
    for i in range(8):
        d=np.load(C+f'leaf_{sp}_{i}.npz'); z=496/1024; g=lambda x,o=1:nd.zoom(nd.gaussian_filter(x,(.8,.8)+(0,)*(x.ndim-2)),(z,z)+(1,)*(x.ndim-2),order=1,mode='nearest',grid_mode=True)
        c=g(d['c']);a=g(d['a']);n=g(d['n']);t=g(d['t']);r=g(d['r']); hh,ww=a.shape; o=(ww-256)//2; X=i*256; Y=1536+8; sl=(slice(Y,Y+hh),slice(X,X+256)); cl=(slice(None),slice(o,o+256))
        a=a.copy()[cl]; a[:,:2]=0; a[:,-2:]=0
        AC[1536:,X:X+256,:3]=c[cl][hh//2,128]; AC[sl]=np.dstack([c[cl],a]); nn=n[cl]/np.linalg.norm(n[cl],axis=-1,keepdims=True); AN[sl]=np.dstack([nn[...,:2]*.5+.5,r[cl],t[cl]])
        meta.append(dict(name=f'feuille_{i}',kind='feuille',uv=[X/A,1-(Y+hh)/A,(X+256)/A,1-Y/A],base=[(X+128)/A,1-(Y+hh*.988)/A],tip=[(X+128)/A,1-(Y+hh*.02)/A],aspect=256/hh,coverage=float((a>.5).mean())))
    ac=(np.clip(AC,0,1)*255+.5).astype('u1'); an=(np.clip(AN,0,1)*255+.5).astype('u1')
    meshio.tex(f'assets/tex/leaf_{sp}_c.webp',ac,91); meshio.tex(f'assets/tex/leaf_{sp}_n.webp',an,93)
    json.dump(meta,open(C+f'atlas_{sp}.json','w'),indent=1)
    bg=np.full((A,A,3),205,'u1'); al=AC[...,3:]; Image.fromarray((ac[...,:3]*al+bg*(1-al)).astype('u1')).resize((1400,1400)).save(ROOT+f'/shots/feuillus/atlas_{sp}.png')
    Image.fromarray(an[...,:3]).resize((1000,1000)).save(ROOT+f'/shots/feuillus/atlas_{sp}_n.png'); Image.fromarray(an[...,3]).resize((1000,1000)).save(ROOT+f'/shots/feuillus/atlas_{sp}_t.png')
if __name__=='__main__':
    for sp in sys.argv[1:] or ['hetre','chene']: bake(sp)
