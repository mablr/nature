"""Ruisseau : équations de Saint-Venant 2D (grille décalée, amont, mouillé/sec) sur la bande du lit, pente de gravité le long de z.
Sert de référence au solveur GPU et cuit un écoulement déjà établi. python3 -I tools/riviere.py [secondes] -> assets/world/riviere_{fond,etat,flux}.png"""
import numpy as np, json, sys, os, time
from numba import njit, prange
from PIL import Image
import scipy.ndimage as ndi
from scipy.ndimage import map_coordinates, distance_transform_edt
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); L=160.; g=9.81
lay=json.load(open(R+'/assets/world/layout.json')); off=np.array(lay['bande']['off']); N=lay['bande']['n']; C=lay['bande']['c']; dx=L/N
S0=float(os.environ.get("S0",.012)); MAN=.032; NIV=float(os.environ.get("NIV",.05))
r,c=np.meshgrid(np.arange(N),np.arange(C),indexing='ij'); X=(c+off[:,None]+.5)*dx; Z=(r+.5)*dx
im=np.asarray(Image.open(R+'/assets/world/height.png')).astype(float); H=(im[...,0]*256+im[...,1])/65535*24-6; n=H.shape[0]
sol=map_coordinates(H,[Z/L*n-.5,X/L*n-.5],order=1,mode='grid-wrap').astype('f4')
roc=np.fromfile(R+'/raw/riv_roches.bin','<f4').reshape(N,C); b=np.maximum(sol,roc).astype('f4'); b[:,0]=b[:,-1]=9
sh=(np.roll(off,-1)-off).astype(np.int64)          # colonne de la rangée suivante = j - sh ; précédente = j + sh[i-1]
@njit(inline='always',fastmath=True)
def van(a,b): return 2*a*b/(a+b) if a*b>0 else 0.      # limiteur de van Leer
@njit(inline='always',fastmath=True)
def tvd(m2,m1,a,p1,p2,w,cr):                             # dérivée amont limitée (Lax-Wendroff TVD), w : vitesse, cr : Courant
    q=.5*(1-abs(cr))
    if w>0: return (a+q*van(a-m1,p1-a))-(m1+q*van(m1-m2,a-m1))
    return (p1-q*van(p1-a,p2-p1))-(a-q*van(a-m1,p1-a))
# modes de turbulence synthétique (vecteur d'onde, pulsation, phase, direction orthogonale) : forçage à divergence nulle
FORC=float(os.environ.get('FORC',1.6)); HOR=[0.]; tau=2*np.pi
_m=[(5,4,.9),(-7,11,2.1),(16,9,3.7),(-13,21,5.2)]                      # périodes entières sur 20 m
MO=np.array([[a*tau/5,b_*tau/5*1.,.45*b_*tau/5+1.3,p,-b_/np.hypot(a,b_),a/np.hypot(a,b_)] for a,b_,p in _m])
@njit(parallel=True,fastmath=True,cache=False)
def pas(b,h,u,v,u2,v2,h2,k,fo,k2,fo2,sh,dt,S0,MAN,off,t):
    N,C=h.shape; dx=160./N; g=9.81; e=1e-3
    # u[i,j] : face entre j et j+1 ; v[i,j] : face entre rangée i et i+1 (colonne j de la rangée i)
    for i in prange(N):
        ip=(i+1)%N; im=(i-1)%N; s1=sh[i]; s0=sh[im]
        for j in range(C):
            u2[i,j]=0; v2[i,j]=0
            if j<4 or j>C-5: continue
            jn=j-s1; jp=j+s0; ip2=(i+2)%N; im2=(i-2)%N; jn2=jn-sh[ip]; jp2=jp+sh[im2]; eta=b[i,j]+h[i,j]
            fx=0.; fz=0.; x_=(j+off[i])*dx; z_=i*dx
            if h[i,j]>.03:
                for m in range(4): q_=np.cos(MO[m,0]*x_+MO[m,1]*(z_)-MO[m,2]*t+MO[m,3])*min(k[i,j],.1)*FORC; fx+=MO[m,4]*q_; fz+=MO[m,5]*q_
            # --- u
            hf=max(b[i,j],b[i,j+1]); er=b[i,j+1]+h[i,j+1]; d=max(eta,er)-hf
            if d>e:
                uu=u[i,j]; vv=.25*(v[i,j]+v[i,j+1]+v[im,jp]+v[im,jp+1])
                gl=max(eta,hf)-max(er,hf) if True else 0
                r_=dt/dx; du=tvd(u[i,j-2],u[i,j-1],uu,u[i,j+1],u[i,j+2],uu,uu*r_); dz=tvd(u[im2,jp2],u[im,jp],uu,u[ip,jn],u[ip2,jn2],vv,vv*r_)
                lap=u[i,j-1]+u[i,j+1]+u[im,jp]+u[ip,jn]-4*uu; nu=.0003+.035*max(h[i,j],.02)*k[i,j]**.5
                a=uu-dt/dx*(uu*du+vv*dz)+dt*fx+dt*g*gl/dx+dt*nu*lap/dx**2
                f=g*MAN**2*(uu*uu+vv*vv)**.5/max(d,.012)**(4/3.); u2[i,j]=max(-3.,min(3.,a/(1+dt*f)))
            # --- v
            hf=max(b[i,j],b[ip,jn]); er=b[ip,jn]+h[ip,jn]; d=max(eta,er)-hf
            if d>e and 4<jn<C-5:
                vv=v[i,j]; uu=.25*(u[i,j]+u[i,j-1]+u[ip,jn]+u[ip,jn-1]); gl=max(eta,hf)-max(er,hf)
                r_=dt/dx; du=tvd(v[i,j-2],v[i,j-1],vv,v[i,j+1],v[i,j+2],uu,uu*r_); dz=tvd(v[im2,jp2],v[im,jp],vv,v[ip,jn],v[ip2,jn2],vv,vv*r_)
                lap=v[i,j-1]+v[i,j+1]+v[im,jp]+v[ip,jn]-4*vv; nu=.0003+.035*max(h[i,j],.02)*k[i,j]**.5
                a=vv-dt/dx*(uu*du+vv*dz)+dt*fz+dt*g*(gl/dx+S0)+dt*nu*lap/dx**2
                f=g*MAN**2*(uu*uu+vv*vv)**.5/max(d,.012)**(4/3.); v2[i,j]=max(-3.,min(3.,a/(1+dt*f)))
    for i in prange(N):
        ip=(i+1)%N; im=(i-1)%N; s1=sh[i]; s0=sh[im]
        for j in range(4,C-4):
            jn=j-s1; jp=j+s0; eta=b[i,j]+h[i,j]
            def_=0.
            for q in range(4):
                if q==0: w=u2[i,j]; bi=b[i,j+1]; hi=h[i,j+1]
                elif q==1: w=-u2[i,j-1]; bi=b[i,j-1]; hi=h[i,j-1]
                elif q==2: w=v2[i,j]; bi=b[ip,jn]; hi=h[ip,jn]
                else: w=-v2[im,jp]; bi=b[im,jp]; hi=h[im,jp]
                bf=max(b[i,j],bi); hu=min(max((eta if w>0 else bi+hi)-bf,0),h[i,j] if w>0 else hi); fl=w*hu*dt/dx; lim=.25*(h[i,j] if w>0 else hi); def_+=max(-lim,min(lim,fl))
            h2[i,j]=max(0.,h[i,j]-def_)
            # --- turbulence et écume, transportées par le courant
            uc=.5*(u2[i,j]+u2[i,j-1]); vc=.5*(v2[i,j]+v2[im,jp])
            k1=k[i,j]; f1=fo[i,j]
            ku=k[i,j-1] if uc>0 else k[i,j+1]; kv=k[im,jp] if vc>0 else k[ip,jn]; fu=fo[i,j-1] if uc>0 else fo[i,j+1]; fv=fo[im,jp] if vc>0 else fo[ip,jn]
            ax=min(abs(uc)*dt/dx,.5); az=min(abs(vc)*dt/dx,.5); k1+=ax*(ku-k1)+az*(kv-k1); f1+=ax*(fu-f1)+az*(fv-f1)
            ux=(u2[i,j]-u2[i,j-1])/dx; vz=(v2[i,j]-v2[im,jp])/dx; uz=(u2[ip,jn]-u2[im,jp])/(2*dx); vx=(v2[i,j+1]-v2[i,j-1])/(2*dx)
            S2=2*(ux*ux+vz*vz)+(uz+vx)**2; sp=(uc*uc+vc*vc)**.5; hh=max(h[i,j],.02)
            if h[i,j]<.004: k2[i,j]=0; fo2[i,j]=0; continue
            nt=.09*hh*min(k1,.4)**.5; P=nt*S2+.018*sp**3/hh; k1=k1+dt*P; k1=k1/(1+dt*(k1**.5)*1.0/hh); k2[i,j]=min(k1,.4)
            cv=max(0.,-(ux+vz)-1.2); fr=sp/(g*hh)**.5
            f1+=dt*(min(max(cv-1.,0)*.35,2.)*min(sp*2,1)*min(max(fr-.35,0)*2.5,1)+max(k1-.03,0)*7)*(1-f1); fo2[i,j]=max(0.,f1/(1+dt*.42))
def simule(T,h,u,v,k,fo,niv=True,S=S0):
    u2,v2,h2,k2,f2=[np.zeros_like(h) for _ in range(5)]; t=0; dt=.0095
    m0=h.sum()
    while t<T:
        pas(b,h,u,v,u2,v2,h2,k,fo,k2,f2,sh,dt,S,MAN,off,HOR[0]); HOR[0]+=dt; h,h2=h2,h; u,u2=u2,u; v,v2=v2,v; k,k2=k2,k; fo,f2=f2,fo; t+=dt
    return h,u,v,k,fo
def diag(h,u,v,k,fo,tag):
    im=(np.arange(N)-1)%N; w=h>.01; Q=[ (np.where(v[i]!=0,v[i]*h[i],0)).sum()*dx for i in range(0,N,128)]
    sp=np.hypot(u,v); eta=b+h
    print(tag,'vol',round(float(h.sum()*dx*dx),1),'Q l/s',np.round(np.array(Q)*1000).astype(int)[::3],'v moy',round(float(sp[w].mean()),2),'p95',round(float(np.percentile(sp[w],95)),2),'max',round(float(sp.max()),2),'Fr p95',round(float(np.percentile(sp[w]/np.sqrt(g*h[w]),95)),2),'eta',np.round(np.percentile(eta[w],[2,50,98]),2),'ecume',round(float(fo[w].mean()),3),'k',round(float(k[w].mean()),4))
if __name__=='__main__':
    T=float(sys.argv[1]) if len(sys.argv)>1 else 40
    h=np.maximum(NIV-b,0).astype('f4'); u,v,k,fo=[np.zeros_like(h) for _ in range(4)]
    f=R+'/raw/riv_etat.npz'
    if '--suite' in sys.argv and os.path.exists(f): d=np.load(f); h,u,v,k,fo=[d[x] for x in 'huvkf']
    MO_=0; t0=time.time(); n_=int(T//10)
    for i in range(n_): h,u,v,k,fo=simule(10,h,u,v,k,fo); diag(h,u,v,k,fo,f'{(i+1)*10}s ({time.time()-t0:.0f}s)')
    # moyenne et agitation sur 6 s : l'état moyen amorce le GPU, l'écart type dit si l'écoulement vit
    a=[np.zeros(h.shape) for _ in range(6)]; n_=60
    for i in range(n_):
        h,u,v,k,fo=simule(.1,h,u,v,k,fo)
        for q,x in zip(a,(h,u,v,k,fo,v.astype(float)**2)): q+=x
    a=[x/n_ for x in a]; w=a[0]>.03; et=np.sqrt(np.maximum(a[5]-a[2]**2,0)); print('écart type de v : moyenne',round(float(et[w].mean()),3),'p95',round(float(np.percentile(et[w],95)),3),'m/s ; écume',round(float(a[4][w].mean()),3),'k',round(float(a[3][w].mean()),4))
    P=lambda n,*c: Image.fromarray(np.stack([np.clip(np.round(x),0,255) for x in c],-1).astype('uint8')).save(R+f'/assets/world/riviere_{n}.png',optimize=True)
    d16=lambda x,m: (lambda q:(q>>8,q&255))(np.clip(np.round(x*65535/m),0,65535).astype(np.int64))
    em=roc>np.where(h>.004,b+h,9)-.0; em=(roc>sol+.01)&(a[0]<.004)&(roc<2)&(ndi.binary_dilation(a[0]>.01,iterations=3)); sd=distance_transform_edt(~em)*dx
    P('fond',*d16(b+2,12),np.minimum(sd,1.02)/1.02*255); P('etat',*d16(a[0],1.5),a[4]*255); P('flux',a[1]/2.54*127+128,a[2]/2.54*127+128,a[3]/.4*255)
    np.savez(f,h=h,u=u,v=v,k=k,f=fo,b=b,sol=sol,roc=roc)
