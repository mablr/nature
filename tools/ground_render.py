"""Contrôle : plan 6x6 m déplacé, à hauteur d'oeil. ground_render.py couche out.png [wet 0..1] [sun 0|1] [eye] [pitch°]"""
import sys,os,json,math,numpy as np,bpy
from PIL import Image
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name,out=sys.argv[1:3]; wet=float(sys.argv[3]) if len(sys.argv)>3 else .6; sun=int(sys.argv[4]) if len(sys.argv)>4 else 0; eye=float(sys.argv[5]) if len(sys.argv)>5 else 1.6; pitch=float(sys.argv[6]) if len(sys.argv)>6 else 28
JJ=json.load(open(R+'/assets/tex/ground.json')); mixm=name.startswith('mix'); sky=name.split(':')[1] if ':' in name else 'sunny'
J=dict(sizeM=6.,heightM=.06,specular=.6) if mixm else JJ[name]; S=J['sizeM']; H=J['heightM']
def rdt(q): return np.asarray(Image.open(R+f'/assets/tex/ground_{q}_c.webp').convert('RGB')).astype('f4')/255.,np.asarray(Image.open(R+f'/assets/tex/ground_{q}_n.webp').convert('RGBA')).astype('f4')/255.
if not mixm: c,n=rdt(name)
else:   # mélange par hauteur des 5 couches sur 6x6 m (contrôle d'harmonie)
    M=2048; yy,xx=np.mgrid[:M,:M]/M*6; rng=np.random.default_rng(5); from scipy import ndimage as ndi
    def ns(sd,f): g=np.random.default_rng(sd).standard_normal((M//8,M//8)); g=ndi.gaussian_filter(g,M/8/f,mode='wrap'); return ndi.zoom(g/g.std(),8,order=1)
    C=N0=H0=None; path=np.abs(xx-3-.5*np.sin(yy*1.1)); cr=np.abs(xx-.9-.25*np.sin(yy*1.7))
    W=dict(litiere=np.full((M,M),.55),humus=.5+.5*ns(1,9),mousse=.15+.75*ns(2,8),boue=1.7-2.6*path+.25*ns(3,14),gravier=1.9-2.6*cr+.2*ns(4,14)); T_=np.full((M,M),-9.); acc=[]
    for q in W:
        a,b=rdt(q); S0=JJ[q]['sizeM']; iy=(yy/S0*2048).astype(int)%2048; ix=(xx/S0*2048).astype(int)%2048; a=a[iy,ix]; b=b[iy,ix].copy(); w=np.clip(W[q],-.5,1.3)+b[...,3]*.55; b[...,3]=(b[...,3]-.5)*JJ[q]['heightM']/.06+.4; acc.append((w,a,b)); T_=np.maximum(T_,w)
    sm=0; c=0; n=0
    for w,a,b in acc: k=np.clip(w-T_+.10,0,None); sm=sm+k; c=c+a*k[...,None]; n=n+b*k[...,None]
    c=c/sm[...,None]; n=n/sm[...,None]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def img(nm,a,cs):
    h,w=a.shape[:2]; i=bpy.data.images.new(nm,w,h,float_buffer=True,is_data=cs!='sRGB'); b=np.ones((h,w,4),'f4'); b[...,:a.shape[2]]=a[::-1]; i.pixels.foreach_set(b.ravel()); i.pack(); return i
lin=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); lin=lin*(1-.42*wet)
nx,ny=n[...,0]*2-1,n[...,1]*2-1; nz=np.sqrt(np.clip(1-nx*nx-ny*ny,.02,1)); 
ro=np.clip(n[...,2]*(1-.45*wet),.08,1)
I=[img('c',lin,'L'),img('n',np.stack([nx,ny,nz],-1)*.5+.5,'L'),img('r',ro[...,None].repeat(3,-1),'L')]
G=1100; xs=np.linspace(-3,3,G); X,Y=np.meshgrid(xs,xs); from scipy import ndimage as ndi
hh=n[...,3]; K=hh.shape[0]; Z=ndi.map_coordinates(hh,[(-Y/S*K)%K,(X/S*K)%K],order=1,mode='grid-wrap')*H
me=bpy.data.meshes.new('g'); v=np.stack([X,Y,Z],-1).reshape(-1,3); q=np.arange(G*G).reshape(G,G); f=np.stack([q[:-1,:-1],q[:-1,1:],q[1:,1:],q[1:,:-1]],-1).reshape(-1,4)
me.vertices.add(len(v)); me.vertices.foreach_set('co',v.ravel().astype('f4')); me.loops.add(f.size); me.loops.foreach_set('vertex_index',f.ravel()); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start',np.arange(0,f.size,4)); me.polygons.foreach_set('use_smooth',np.ones(len(f),bool)); me.update(); 
o=bpy.data.objects.new('g',me); sc.collection.objects.link(o)
m=bpy.data.materials.new('m'); m.use_nodes=True; T=m.node_tree; B=next(x for x in T.nodes if x.type=='BSDF_PRINCIPLED'); g=T.nodes.new('ShaderNodeNewGeometry'); mp=T.nodes.new('ShaderNodeVectorMath'); mp.operation='SCALE'; mp.inputs['Scale'].default_value=1/S; T.links.new(g.outputs['Position'],mp.inputs[0])
def tx(i): t=T.nodes.new('ShaderNodeTexImage'); t.image=I[i]; T.links.new(mp.outputs[0],t.inputs[0]); return t.outputs[0]
nm=T.nodes.new('ShaderNodeNormalMap'); nm.space='OBJECT'; T.links.new(tx(1),nm.inputs['Color']); T.links.new(nm.outputs[0],B.inputs['Normal']); T.links.new(tx(0),B.inputs['Base Color']); T.links.new(tx(2),B.inputs['Roughness']); B.inputs['IOR'].default_value=1.38; B.inputs['Specular IOR Level'].default_value=.5*J['specular']; me.materials.append(m)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; W=w.node_tree; bg=next(x for x in W.nodes if x.type=='BACKGROUND'); e=W.nodes.new('ShaderNodeTexEnvironment'); e.image=bpy.data.images.load(R+'/raw/ground/sky/mud_road_puresky_1k.hdr'); W.links.new(e.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.7 if sun else 1.6
if sun:
    l=bpy.data.lights.new('s','SUN'); l.energy=5; l.color=(1,.82,.6); l.angle=.01; L=bpy.data.objects.new('s',l); L.rotation_euler=(math.radians(62),0,math.radians(145)); sc.collection.objects.link(L)
if mixm:   # vérifie le décodage RGBE, l'orientation et l'échelle soleil/ciel de sky.json
    K=json.load(open(R+'/assets/sky/sky.json'))[sky]; a=np.asarray(Image.open(R+'/assets/sky/'+K['env'])).astype(float); h=a[:256]/255*2.**(a[256:]-128); e.image=img('sky',np.roll(h,256,1),'L'); bg.inputs[1].default_value=1.; 
    if 'sunDir' in K:
        l=bpy.data.lights.new('s','SUN'); l.energy=K['suggestedSunNormalIrradiance']; l.color=K['suggestedSunColor']; l.angle=.0093; L=bpy.data.objects.new('s',l); d=K['sunDir']; from mathutils import Vector; L.rotation_euler=Vector((d[0],-d[2],d[1])).to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(L)
C=bpy.data.cameras.new('c'); C.lens=26; k=bpy.data.objects.new('c',C); k.location=(0,-2.7,eye); k.rotation_euler=(math.radians(90-pitch),0,0); sc.collection.objects.link(k); sc.camera=k
if mixm and len(sys.argv)>7: k.location=(0,2.7,eye); k.rotation_euler=(math.radians(90-pitch),0,math.radians(180))
sc.render.engine='CYCLES'; sc.cycles.samples=32; sc.cycles.use_denoising=True; sc.cycles.max_bounces=3; sc.render.threads_mode='FIXED'; sc.render.threads=2; sc.render.resolution_x=960; sc.render.resolution_y=540; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=(0 if 'sunny' in name else .3) if mixm else 1.0; sc.render.filepath=os.path.abspath(out); bpy.ops.render.render(write_still=True)
