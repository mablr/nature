"""Outils communs du lot conifères : bruit, rastérisation UV, simplification, dilatation, normales."""
import numpy as np,os,json,subprocess,tempfile
from numba import njit
from PIL import Image
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));RAW=os.path.join(ROOT,'raw/conif/')
Image.MAX_IMAGE_PIXELS=None
def rd(p,size=None,box=None):
    im=Image.open(p if os.path.isabs(p) else RAW+p)
    if im.mode=='I;16': im=Image.fromarray((np.asarray(im)>>8).astype('u1'))
    if box: im=im.crop(box)
    if size: im=im.resize((size,size) if np.isscalar(size) else size,Image.LANCZOS)
    a=np.asarray(im).astype('f4')/255
    return a
def lin(s): s=np.asarray(s,'f4');return np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4).astype('f4')
def srgb(l): l=np.clip(l,0,1);return np.where(l<=.0031308,l*12.92,1.055*l**(1/2.4)-.055).astype('f4')
def u8(a): return np.clip(np.round(np.asarray(a)*255),0,255).astype('u1')
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def norm(v): return v/(np.linalg.norm(v,axis=-1,keepdims=True)+1e-12)
@njit(cache=True)
def _h(x,y,z,s):
    n=(x*374761393+y*668265263+z*2147483647*3+s*1274126177)&0xffffffff
    n=((n^(n>>13))*1274126177)&0xffffffff;n=((n^(n>>16))*2246822519)&0xffffffff
    return ((n^(n>>15))&0xffffff)/16777215.0
@njit(cache=True)
def _vn(P,s,out):
    for i in range(P.shape[0]):
        x=P[i,0];y=P[i,1];z=P[i,2];ix=int(np.floor(x));iy=int(np.floor(y));iz=int(np.floor(z));fx=x-ix;fy=y-iy;fz=z-iz
        fx=fx*fx*fx*(fx*(fx*6-15)+10);fy=fy*fy*fy*(fy*(fy*6-15)+10);fz=fz*fz*fz*(fz*(fz*6-15)+10);v=0.0
        for a in range(2):
            for b in range(2):
                for c in range(2): v+=_h(ix+a,iy+b,iz+c,s)*(fx if a else 1-fx)*(fy if b else 1-fy)*(fz if c else 1-fz)
        out[i]=v
def vnoise(P,freq=1.,seed=0):
    P=np.asarray(P,'f8');sh=P.shape[:-1];o=np.empty(int(np.prod(sh)));_vn(P.reshape(-1,3)*freq+100.,seed,o);return o.reshape(sh)
def fbm(P,freq=1.,oct=4,seed=0,gain=.5):
    s=0;a=1;t=0
    for k in range(oct): s=s+a*vnoise(P,freq*2.03**k,seed+k*17);t+=a;a*=gain
    return s/t
def vnormals(P,I,weld=True):
    P=np.asarray(P,'f8')
    if weld:
        _,inv=np.unique(np.round(P*1e5).astype('i8'),axis=0,return_inverse=True);inv=inv.ravel()
    else: inv=np.arange(len(P))
    a,b,c=P[I[:,0]],P[I[:,1]],P[I[:,2]];f=np.cross(b-a,c-a);N=np.zeros((inv.max()+1,3))
    for k in range(3): np.add.at(N,inv[I[:,k]],f)
    return norm(N)[inv]
@njit(cache=True)
def _rast(uv,I,W,H,tri,bar):
    for t in range(I.shape[0]):
        x0=uv[I[t,0],0]*W-.5;y0=uv[I[t,0],1]*H-.5;x1=uv[I[t,1],0]*W-.5;y1=uv[I[t,1],1]*H-.5;x2=uv[I[t,2],0]*W-.5;y2=uv[I[t,2],1]*H-.5
        d=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(d)<1e-12: continue
        for y in range(max(0,int(np.floor(min(y0,y1,y2)))),min(H-1,int(np.ceil(max(y0,y1,y2))))+1):
            for x in range(max(0,int(np.floor(min(x0,x1,x2)))),min(W-1,int(np.ceil(max(x0,x1,x2))))+1):
                b1=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/d;b2=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/d;b0=1-b1-b2
                if b0>=-1e-4 and b1>=-1e-4 and b2>=-1e-4: tri[y,x]=t;bar[y,x,0]=b0;bar[y,x,1]=b1;bar[y,x,2]=b2
def rast(uv,I,W,H=None):
    """raster UV (v=0 ligne 0). -> tri (-1 vide), bar"""
    H=H or W;tri=np.full((H,W),-1,'i4');bar=np.zeros((H,W,3),'f4');_rast(np.asarray(uv,'f8'),np.asarray(I,'i8'),W,H,tri,bar);return tri,bar
def interp(A,I,tri,bar,m): J=I[tri[m]];b=bar[m];return (A[J]*b[...,None]).sum(1)
def tangents(P,uv,I):
    """T,B par triangle (axes u et v croissants)"""
    a,b,c=I.T;e1=P[b]-P[a];e2=P[c]-P[a];d1=uv[b]-uv[a];d2=uv[c]-uv[a];r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1];r=np.where(np.abs(r)<1e-14,1e-14,r)[:,None]
    return (e1*d2[:,1:]-e2*d1[:,1:])/r,(e2*d1[:,:1]-e1*d2[:,:1])/r
def frame(T,B,N):
    """base orthonormée type three (T,B projetés perpendiculaires à N)"""
    T=norm(T-N*(T*N).sum(-1,keepdims=True));B2=np.cross(N,T);s=np.sign((B2*B).sum(-1,keepdims=True));s[s==0]=1;return T,B2*s
def dilate(img,m,maxd=None):
    from scipy.ndimage import distance_transform_edt as E
    d,(y,x)=E(~m,return_indices=True);o=img[y,x];return o
def bilin(img,uv,wrap=True):
    H,W=img.shape[:2];x=uv[...,0]*W-.5;y=uv[...,1]*H-.5;x0=np.floor(x).astype('i8');y0=np.floor(y).astype('i8');fx=(x-x0)[...,None].astype('f4');fy=(y-y0)[...,None].astype('f4')
    if img.ndim==2: img=img[...,None]
    g=lambda a,b:img[b%H,a%W] if wrap else img[np.clip(b,0,H-1),np.clip(a,0,W-1)]
    r=(g(x0,y0)*(1-fx)+g(x0+1,y0)*fx)*(1-fy)+(g(x0,y0+1)*(1-fx)+g(x0+1,y0+1)*fx)*fy
    return r[...,0] if r.shape[-1]==1 else r
def triplanar(img,P,N,scale,sharp=4):
    w=np.abs(N)**sharp;w/=w.sum(-1,keepdims=True)+1e-9;o=0
    for k,(a,b) in enumerate(((2,1),(0,2),(0,1))):
        s=bilin(img,np.stack([P[...,a],P[...,b]],-1)/scale+k*.37)
        o=o+s*(w[...,k:k+1] if s.ndim>w.ndim-1 else w[...,k])
    return o
def simplify(P,uv,N,I,targets,flags=None,wuv=1.,wnor=.3,chain=False):
    d=tempfile.mkdtemp();
    for n,a,t in (('pos.f32',P,'f4'),('uv.f32',uv,'f4'),('nor.f32',N,'f4'),('idx.u32',I,'u4')): np.ascontiguousarray(a,dtype=t).tofile(f'{d}/{n}')
    json.dump(dict(targets=targets,flags=flags or [[]]*len(targets),wuv=wuv,wnor=wnor,chain=chain),open(d+'/args.json','w'))
    print(subprocess.run(['node',ROOT+'/tools/conif_simp.mjs',d],check=True,capture_output=True,text=True).stdout.strip().replace('\n',' | '))
    return [np.fromfile(f'{d}/out{i}.u32','u4').reshape(-1,3).astype('i8') for i in range(len(targets))]
def compact(I,*A): u,inv=np.unique(I,return_inverse=True);return inv.reshape(-1,3),[a[u] for a in A]
def subdiv(P,uv,I):
    """subdivision par milieu (coutures UV conservées par indices distincts)"""
    E=np.sort(np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]]),1);u,inv=np.unique(E,axis=0,return_inverse=True);inv=inv.ravel()+len(P);n=len(I);a,b,c=inv[:n],inv[n:2*n],inv[2*n:]
    P2=np.concatenate([P,(P[u[:,0]]+P[u[:,1]])/2]);U2=np.concatenate([uv,(uv[u[:,0]]+uv[u[:,1]])/2]);i,j,k=I.T
    return P2,U2,np.concatenate([np.stack(x,1) for x in ((i,a,c),(a,j,b),(c,b,k),(a,b,c))])
def subdiv_to(P,uv,I,n):
    while len(I)*4<=n*2: P,uv,I=subdiv(P,uv,I)
    return P,uv,I
def ao_rays(P,N,V,I,n=64,dist=1.,seed=1,ground=True):
    """AO par lancer de rayons (BVH Blender)."""
    import bpy
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    b=BVHTree.FromPolygons([tuple(x) for x in V],[tuple(int(k) for k in t) for t in I]);r=np.random.default_rng(seed);o=np.zeros(len(P))
    D=norm(r.normal(size=(n,3)))
    for i in range(len(P)):
        nn=N[i];p=Vector(P[i]+nn*.004*max(dist,.3));h=0.;w=0.
        for d in D:
            c=float(d@nn)
            if c<0: d=-d;c=-c
            w+=c
            if ground and d[1]<-.05 and (p[1]+d[1]*dist)<0: h+=c*.6;continue
            q=b.ray_cast(p,Vector(d),dist)
            if q[0] is not None: h+=c*(1-.5*q[3]/dist)
        o[i]=1-h/max(w,1e-6)
    return o
