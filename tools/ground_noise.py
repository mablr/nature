"""Bruits : bluenoise_128.png noise_fog.png noise2d.webp lens_dirt.webp droplet_n.webp"""
import os,sys,numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=R+'/assets/tex/'
u8=lambda x:(np.clip(x,0,1)*255+.5).astype('uint8')
def norm(x,a=.05,b=99.95): l,u=np.percentile(x,[a,b]); return np.clip((x-l)/(u-l),0,1)
def bluenoise(n,seed,sig=1.9):
    rng=np.random.default_rng(seed); r=8; q=np.exp(-(np.arange(-r,r+1)**2)/(2*sig*sig)); K=np.outer(q,q); ix=np.arange(-r,r+1)
    def add(E,p,s): E[np.ix_((p[0]+ix)%n,(p[1]+ix)%n)]+=s*K
    M=np.zeros((n,n),bool); E=np.zeros((n,n)); k0=n*n//10
    for i in rng.permutation(n*n)[:k0]: M.flat[i]=1; add(E,divmod(i,n),1)
    while True:                                        # répartition initiale
        c=np.argmax(np.where(M,E,-1)); M.flat[c]=0; add(E,divmod(c,n),-1); v=np.argmin(np.where(M,1e9,E)); M.flat[v]=1; add(E,divmod(v,n),1)
        if v==c: break
    rk=np.zeros((n,n),int); M1=M.copy(); E1=E.copy()
    for k in range(k0-1,-1,-1): c=np.argmax(np.where(M1,E1,-1)); M1.flat[c]=0; add(E1,divmod(c,n),-1); rk.flat[c]=k
    for k in range(k0,n*n): v=np.argmin(np.where(M,1e9,E)); M.flat[v]=1; add(E,divmod(v,n),1); rk.flat[v]=k
    return rk
def do_blue():
    a=np.stack([bluenoise(128,s) for s in(1,2,3)],-1); im=(a*256//(128*128)).astype('uint8'); Image.fromarray(im).save(T+'bluenoise_128.png',optimize=True)
    f=np.abs(np.fft.fft2(im[...,0]/255.-.5))**2; k=np.hypot(np.fft.fftfreq(128)[:,None],np.fft.fftfreq(128)[None]); print('blue: spectre bas/haut %.4f'%(f[(k>0)&(k<.12)].mean()/f[k>.35].mean()),'corr',np.corrcoef(im.reshape(-1,3).T)[0,1:].round(3),'histo',np.bincount(im[...,0].ravel()).min(),np.bincount(im[...,0].ravel()).max())
def pfbm(shape,f0,oc,seed,g=.5):
    """perlin périodique ND, fréquence f0 cellules par période"""
    D=len(shape); out=np.zeros(shape); a=1; rng=np.random.default_rng(seed)
    for o in range(oc):
        f=f0*2**o; G=rng.standard_normal((f,)*D+(D,)); G/=np.linalg.norm(G,axis=-1,keepdims=True); P=np.stack(np.meshgrid(*[np.arange(s)/s*f for s in shape],indexing='ij'),-1); I=np.floor(P).astype(int); F=P-I; U=F**3*(F*(F*6-15)+10); s=0
        for c in np.ndindex(*(2,)*D):
            c=np.array(c); w=np.prod(np.where(c==1,U,1-U),-1); s=s+w*(G[tuple(((I+c)%f)[...,d] for d in range(D))]*(F-c)).sum(-1)
        out+=a*s; a*=g
    return out
def worley(shape,f,seed,k=1):
    D=len(shape); rng=np.random.default_rng(seed); g=np.stack(np.meshgrid(*[np.arange(f)]*D,indexing='ij'),-1).reshape(-1,D); p=((g+rng.random(g.shape))/f)%1
    P=np.stack(np.meshgrid(*[(np.arange(s)+.5)/s for s in shape],indexing='ij'),-1).reshape(-1,D); d,_=cKDTree(p,boxsize=1).query(P,k=k); return (d*f).reshape(shape+((k,) if k>1 else ()))
def do_fog():
    s=(64,)*3; pe=norm(pfbm(s,4,4,11)); wo=lambda f,sd:1-np.clip(worley(s,f,sd)/1.05,0,1); w1=.625*wo(4,12)+.25*wo(8,13)+.125*wo(16,14)
    pw=norm(w1+(1-w1)*(pe*1.0) if 0 else (pe-(-(1-w1)*.9))/(1.9)); g=norm(.65*wo(8,15)+.35*wo(16,16)); b=norm(pfbm(s,8,3,17,.6))
    V=np.stack([pw,g,b],-1); A=V.reshape(8,8,64,64,3).transpose(0,2,1,3,4).reshape(512,512,3); Image.fromarray(u8(A)).save(T+'noise_fog.png',optimize=True)
    print('fog moy',V.reshape(-1,3).mean(0).round(3),'saut raccord/interne z',(np.abs(V[0]-V[-1]).mean()/np.abs(V[1]-V[0]).mean()).round(2),'x',(np.abs(V[:,:,0]-V[:,:,-1]).mean()/np.abs(V[:,:,1]-V[:,:,0]).mean()).round(2))
def do_2d():
    s=(1024,)*2; r=norm(pfbm(s,4,6,21,.52)); g=norm(pfbm(s,32,4,22,.6)); w=worley(s,24,23,2); b=norm(np.clip(w[...,1]-w[...,0],0,1)*.6+.4*(1-np.clip(w[...,0],0,1)))
    A=u8(np.stack([r,g,b],-1)); Image.fromarray(A).save(T+'noise2d.webp','WEBP',lossless=True,method=6,quality=100); print('2d',os.path.getsize(T+'noise2d.webp')//1024,'Ko',A.reshape(-1,3).mean(0).round(1))
def do_lens():
    H,W=1024,2048; rng=np.random.default_rng(31); a=np.zeros((H,W)); yy,xx=np.mgrid[:H,:W].astype('f4')
    def disc(cy,cx,r,amp,soft,ring,sq=1.,th=0.):
        m=int(r*2.2+8); y0,y1=max(0,int(cy-m)),min(H,int(cy+m)); x0,x1=max(0,int(cx-m)),min(W,int(cx+m))
        if y1<=y0 or x1<=x0: return
        Y,X=yy[y0:y1,x0:x1]-cy,xx[y0:y1,x0:x1]-cx; u=X*np.cos(th)+Y*np.sin(th); v=(-X*np.sin(th)+Y*np.cos(th))*sq; an=np.arctan2(v,u); d=np.hypot(u,v)*(1+.03*np.sin(an*2+cx)+.02*np.sin(an*3+cy)+.012*np.sin(an*7))
        f=1/(1+np.exp((d-r)/soft)); a[y0:y1,x0:x1]+=amp*f*(1-ring+ring*np.clip(d/r,0,1.2)**4)
    for _ in range(520): disc(rng.random()*H,rng.random()*W,rng.lognormal(1.5,.55),rng.uniform(.03,.20),rng.uniform(1.2,3),.15)           # poussières
    for _ in range(120): disc(rng.random()*H,rng.random()*W,rng.uniform(10,34),rng.uniform(.02,.085),rng.uniform(1.6,5),rng.uniform(.3,.75),rng.uniform(.88,1.12),rng.random()*3)   # gouttelettes séchées hors foyer
    for _ in range(26): disc(rng.random()*H,rng.random()*W,rng.uniform(38,95),rng.uniform(.012,.040),rng.uniform(4,12),rng.uniform(.3,.7),rng.uniform(.8,1.2),rng.random()*3)
    sm=ndi.gaussian_filter(rng.standard_normal((H,W)),(5,110)); sm=ndi.rotate(sm/sm.std(),-24,reshape=False,mode='reflect',order=1); mk=norm(ndi.gaussian_filter(rng.standard_normal((H,W)),150)); a+=.009*np.clip(sm,0,2.5)*np.clip(mk*2-.9,0,1)   # essuyage
    for _ in range(9):                                                                                                                     # fibres
        t=np.linspace(0,1,260); th=rng.random()*6.28; L=rng.uniform(60,190); ang=th+np.cumsum(rng.standard_normal(260))*.05; px=rng.random()*W+np.cumsum(np.cos(ang))*L/260; py=rng.random()*H+np.cumsum(np.sin(ang))*L/260; F=np.zeros((H,W)); ok=(px>=0)&(px<W)&(py>=0)&(py<H); np.add.at(F,(py[ok].astype(int),px[ok].astype(int)),1); a+=np.minimum(ndi.gaussian_filter(F,2.4)*.6,.028)
    a=ndi.gaussian_filter(a,1.6).reshape(512,2,1024,2).mean((1,3)); a+=.010*norm(ndi.gaussian_filter(rng.standard_normal((512,1024)),60)); e=np.clip(a*1.0,0,.6)
    c=np.stack([e*1.0,e*.985,e*.95],-1); Image.fromarray(np.clip(c**(1/2.2)*255+rng.random(c.shape),0,255).astype('uint8')).save(T+'lens_dirt.webp','WEBP',quality=92,method=6); print('lens moy lin %.4f max %.2f'%(e.mean(),e.max()))
def do_drops():
    n=512; k=4; N=n*k; rng=np.random.default_rng(41); z=np.zeros((N,N),'f4'); occ=[]; g=np.arange(N)
    sizes=np.concatenate([rng.uniform(11,20,34),rng.uniform(6,11,130),rng.uniform(3,6,420),rng.uniform(1.6,3,900)])*k
    P=np.zeros((0,3))
    for r in sizes:
        for _ in range(60):
            c=rng.random(2)*N
            if len(P):
                d=np.abs(P[:,:2]-c); d=np.minimum(d,N-d); 
                if (np.hypot(d[:,0],d[:,1])<(P[:,2]+r)*1.04+1.2*k).any(): continue
            P=np.vstack([P,[c[0],c[1],r]]); break
        else: continue
        m=int(r*1.5)+2; o=np.arange(-m,m+1); X,Y=np.meshgrid(o,o); a=np.arctan2(Y,X); q=np.hypot(X,Y)/r*(1+.055*np.sin(2*a+c[0])+.035*np.sin(3*a+c[1])+.02*np.sin(5*a+r))
        th=rng.uniform(1.05,1.35); R0=1/np.sin(th); h=(np.sqrt(np.clip(R0**2-q**2,0,None))-R0*np.cos(th)).clip(0)*r*np.clip((1-q)*1e9,0,1); iy=(Y+int(c[0]))%N; ix=(X+int(c[1]))%N; z[iy,ix]=np.maximum(z[iy,ix],h)
    M=(z>0).astype('f4'); zz=np.where(M>0,z,0); gx=(np.roll(zz,-1,1)-np.roll(zz,1,1))/2; gy=(np.roll(zz,1,0)-np.roll(zz,-1,0))/2; gx=np.clip(gx,-2.2,2.2); gy=np.clip(gy,-2.2,2.2)
    dn=lambda x:x.reshape(n,k,n,k).mean((1,3)); gx,gy,M=dn(gx),dn(gy),dn(M); nz=1/np.sqrt(1+gx*gx+gy*gy); I=np.stack([-gx*nz*.5+.5,-gy*nz*.5+.5,M],-1)
    Image.fromarray(u8(I)).save(T+'droplet_n.webp','WEBP',lossless=True,method=6); print('gouttes',len(P),'couverture %.2f'%M.mean(),os.path.getsize(T+'droplet_n.webp')//1024,'Ko')
F=dict(blue=do_blue,fog=do_fog,d2=do_2d,lens=do_lens,drops=do_drops)
for k in sys.argv[1:] or F: F[k]()
