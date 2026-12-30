"""Cuit le volume de lumière torique 80x20x80 (2 m) : A = SH L1 de visibilité du ciel (xyz) + moyenne ; B = transmittance solaire.
png 160 x 1600 : colonne 0 = A (RVB = dir*0.5+0.5), colonne 1 = B (R = visibilité moyenne, G = soleil, B = densité de feuillage)"""
import numpy as np, json, os
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); L=160.; nx,ny,nz=80,20,80
J=json.load(open(R+'/assets/world/layout.json')); W=np.load(R+'/raw/world.npz'); H=W['h']
MD={}
for f in('trees.json','trees_conif.json'):
    try: MD.update(json.load(open(R+'/assets/trees/'+f)))
    except Exception as e: print('defaut pour',f)
D=dict(hetre_a=(28,5.0,9),hetre_b=(23,2.6,11),hetre_c=(7,2.2,1.6),chene_a=(25,6,9),chene_b=(19,4,7),sapin_a=(28,3.4,9),sapin_b=(17,2.2,5),sapin_c=(2.6,.8,.1),chandelle_a=(8,.3,7))
LAI=dict(h=1.55,c=1.5,s=2.6)
S=2; gx,gy,gz=nx*S,ny*S,nz*S; v=L/gx; dens=np.zeros((gy,gz,gx)); rng=np.random.default_rng(3)
ys=(np.arange(gy)+.5)*v-1
for t in J['inst'][:J['trees']]:
    n=J['types'][t[0]]; m=MD.get(n); h,r,b=(m['height'],m['crownRadius'],m['crownBase']) if m else D[n]
    if n=='chandelle_a': continue
    x,y,z,s=t[1],t[2],t[3],t[5]; h,r,b=h*s,r*s,b*s; P=9000 if r>2 else 2500
    # points dans le houppier, regroupés en amas (trouées réalistes)
    nc=max(6,int(r*r*2.2)); 
    def crown(k):
        f=rng.random(k)**.8; yy=b+(h-b)*f; prof=np.sin(np.pi*np.clip(f*.85+.12,0,1))**.7 if n[0] in 'hc' else (1-f)*.95+.05
        a=rng.uniform(0,2*np.pi,k); q=np.sqrt(rng.random(k)); return np.stack([x+np.cos(a)*q*r*prof,y+yy,z+np.sin(a)*q*r*prof],1)
    C=crown(nc); p=C[rng.integers(0,nc,P)]+rng.normal(0,1,(P,3))*np.array([.75,.4,.75])*max(.5,r/4)
    i=np.floor((p[:,1]+1)/v).astype(int); k=np.floor(p[:,2]/v).astype(int)%gz; j=np.floor(p[:,0]/v).astype(int)%gx; ok=(i>=0)&(i<gy)
    np.add.at(dens,(i[ok],k[ok],j[ok]),LAI[n[0]]*np.pi*r*r/P/v**3)
sigma=dens*.55     # extinction /m
X=(np.arange(nx)+.5)*2; Y=(np.arange(ny)+.5)*2-1; Zc=(np.arange(nz)+.5)*2
py,pz,px=np.meshgrid(Y,Zc,X,indexing='ij')
hh=lambda x,z: map_coordinates(H,[z/L*1024-.5,x/L*1024-.5],order=1,mode='grid-wrap')
g=hh(px.ravel(),pz.ravel()).reshape(px.shape); py=np.maximum(py,g+.35)
def march(d,step=1.1,far=70):
    tau=np.zeros(px.shape); t=step*.5
    while t<far:
        y=py+d[1]*t
        if y.min()>38: break
        x=px+d[0]*t; z=pz+d[2]*t
        s=map_coordinates(sigma,[(y+1)/v-.5,z/v-.5,x/v-.5],order=1,mode='grid-wrap') if False else sigma[np.clip(((y+1)/v).astype(int),0,gy-1),(z/v).astype(int)%gz,(x/v).astype(int)%gx]*(y<38.9)
        tau+=s*step; t+=step; 
    return np.exp(-tau)
N=40; k=np.arange(N)+.5; cy=1-k/N; ph=np.pi*(1+5**.5)*k; dirs=np.stack([np.cos(ph)*np.sqrt(1-cy**2),cy,np.sin(ph)*np.sqrt(1-cy**2)],1)
V=np.zeros(px.shape); D1=np.zeros(px.shape+(3,))
for d in dirs:
    q=march(d); V+=q/N; D1+=q[...,None]*d/N
sun=np.array([.80,.47,.34]); sun/=np.linalg.norm(sun); s=march(sun,.8)
dn=dens.reshape(ny,S,nz,S,nx,S).mean((1,3,5))
A=np.clip(D1/np.maximum(V,1e-3)[...,None]*.5+.5,0,1)
im=np.zeros((ny*nz,nx*2,3)); im[:,:nx]=A.reshape(ny*nz,nx,3); im[:,nx:]=np.stack([np.sqrt(V),np.sqrt(s),np.clip(dn*2,0,1)],-1).reshape(ny*nz,nx,3)
Image.fromarray(np.round(im*255).astype('uint8')).save(R+'/assets/world/lightvol.png')
print('visibilité au sol moyenne',V[1:3].mean(),'soleil au sol',s[1:3].mean(),'min/max',V[1:3].min(),V[1:3].max())
