"""Couches de sol raccordables 2048² -> assets/tex/ground_<couche>_{c,n}.webp + fragments json. Usage: ground_layers.py [couche ...]"""
import sys,os,json,numpy as np
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS=None
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW=R+'/raw/ground/'; N=2048
LUM=np.array([.2126,.7152,.0722],'f4')
lin=lambda s:np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4).astype('f4')
srgb=lambda l:np.where(l<=.0031308,l*12.92,1.055*np.clip(l,1e-9,None)**(1/2.4)-.055)
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def rd(p,ch=None):
    im=Image.open(p); a=np.asarray(im)
    a=a.astype('f4')/(65535 if a.dtype!=np.uint8 else 255)
    if a.ndim==3: a=a[...,:3]
    return a[...,ch] if ch is not None and a.ndim==3 else a
def down(a,n):
    k=a.shape[0]//n
    return a if k==1 else a.reshape(n,k,n,k,-1).mean((1,3)).squeeze()
def load(d,n=N):
    """dict couleur lin, normale vecteur, rug, haut, ao à n² à partir de fichiers 4K"""
    c=down(lin(rd(d['c'])),n); nn=down(rd(d['n'])*2-1,n)
    r=down(rd(d['r'],0),n); h=down(rd(d['h'],0),n); ao=down(rd(d['ao'],0),n)
    return dict(c=c,n=nn/np.linalg.norm(nn,axis=-1,keepdims=True),r=r,h=h,ao=ao)
def ph(t,n=N): p=RAW+'polyhaven/'+t; return load(dict(c=p+'.diff.jpg',n=p+'.nor.png',r=p+'.rough.jpg',h=p+'.disp.png',ao=p+'.ao.jpg'),n)
def acg(t,n=N): p=RAW+f'ambientcg/{t}/{t}_4K-JPG_'; return load(dict(c=p+'Color.jpg',n=p+'NormalGL.jpg',r=p+'Roughness.jpg',h=p+'Displacement.jpg',ao=p+'AmbientOcclusion.jpg'),n)
def blur(a,s):
    """gaussienne périodique, s en px"""
    n=a.shape[0]; f=np.fft.fftfreq(n)[:,None]**2; g=np.exp(-2*np.pi**2*s*s*(f+np.fft.rfftfreq(n)[None]**2)).astype('f4')
    if a.ndim==2: return np.fft.irfft2(np.fft.rfft2(a)*g,a.shape).astype('f4')
    return np.stack([blur(a[...,i],s) for i in range(a.shape[2])],-1)
def noise(seed,lo,hi,n=N,beta=1.5):
    """bruit gaussien périodique unitaire, fréquences lo..hi cycles par tuile"""
    w=np.random.default_rng(seed).standard_normal((n,n)); k=np.hypot(np.fft.fftfreq(n)[:,None],np.fft.rfftfreq(n)[None])*n
    a=np.where((k>=lo)&(k<=hi),np.maximum(k,1)**-beta,0); x=np.fft.irfft2(np.fft.rfft2(w)*a,(n,n)); return (x/x.std()).astype('f4')
def slope_scale(h,nn,size):
    """amplitude réelle (m) telle que grad(h*H) = pentes de la normale (moindres carrés sur basses fréquences)"""
    n=h.shape[0]; px=size/n; H=blur(h,2.5); sx=blur(-nn[...,0]/np.maximum(nn[...,2],.15),2.5)
    gx=(np.roll(H,-1,1)-np.roll(H,1,1))/(2*px); return float((gx*sx).sum()/(gx*gx).sum())
def hnorm(h,a=.3,b=99.7):
    l,u=np.percentile(h[::3,::3],[a,b]); return np.clip((h-l)/(u-l),0,1),u-l
def flatten(c,sigma,k):
    """retire k des basses fréquences de luminance et la moitié de k en chroma"""
    L=c@LUM; B=blur(L,sigma); m=L.mean(); c=c*(((m/B)**k)[...,None]); ch=blur(c,sigma*1.3); mm=c.mean((0,1)); q=(mm/ch); q/=(q@LUM)[...,None]
    return c*q**(k*.6)
def grade(c,mean,sat=1.):
    L=(c@LUM)[...,None]; c=L+(c-L)*sat; c=np.maximum(c,1e-4)
    for _ in range(6): c=np.clip(c*(np.array(mean,'f4')/c.mean((0,1))),.004,.62)
    return c.astype('f4')
def mix(A,B,w):
    o={}
    for k in A: ww=w[...,None] if A[k].ndim==3 else w; o[k]=A[k]*(1-ww)+B[k]*ww
    o['n']/=np.linalg.norm(o['n'],axis=-1,keepdims=True); return o
def heightblend(ha,hb,m,d=.12):
    """m 0..1 masque ; largeur de transition d ; renvoie poids de b"""
    a=ha+(1-m); b=hb+m; t=np.maximum(a,b)-d; wa=np.maximum(a-t,0); wb=np.maximum(b-t,0); return wb/(wa+wb)
def tile(d,k,off=(0,0)): return {q:np.roll(np.tile(v,(k,k)+(1,)*(v.ndim-2)),off,(0,1)) for q,v in d.items()}
def scl(d,s):
    """multiplie le relief par s (normales comprises)"""
    n=d['n']*np.array([s,s,1],'f4'); d['n']=n/np.linalg.norm(n,axis=-1,keepdims=True); d['hm']=d['hm']*s; return d
def withm(d,size): d['hm']=d['h']*slope_scale(d['h'],d['n'],size); d['hm']-=np.median(d['hm']); print('  amplitude source %.3f m'%np.ptp(np.percentile(d['hm'],[.3,99.7]))); return d

def litiere():
    S=2.3; a=withm(ph('forest_leaves_03'),S)
    # feuilles sèches et recourbées -> hêtre d'octobre (cuivre frais en haut, brun décomposé en bas)
    c=a['c']/np.clip(a['ao'],.35,1)[...,None]**.55; L=c@LUM; ch=blur(c/L[...,None],1.2); green=ss(.0,.16,(ch[...,1]-ch[...,0])+.10)
    hn,_=hnorm(a['hm']-blur(a['hm'],60)); reg=noise(3,3,14,beta=1.2)
    cop=np.array([1.86,.85,.29]); och=np.array([1.62,.95,.40]); dec=np.array([1.58,.925,.49])
    fresh=ss(.25,.85,hn+.20*reg)[...,None]; t=dec*(1-fresh)+cop*fresh; g=green[...,None]*.85; t=t*(1-g)+och*g
    v=(ch/ch.mean((0,1)))**np.array([.35,.15,.30]); chn=t*v; chn/=(chn@LUM)[...,None]
    L=L*(1-.45*green); m=L.mean(); L=m*(L/m)**.92
    a['c']=(np.minimum(L,.30)[...,None]*chn).astype('f4'); a['r']=.50+.42*a['r']
    return a,S,[.132,.0765,.0385],.90,dict(flat=.6,sig=.22,lowh=.6)

def d4(d,k,flip=False):
    """symétries du carré (la tuile reste raccordable) ; normales en repère image x droite, y haut"""
    o={}
    for q,v in d.items():
        v=v[:,::-1] if flip else v; v=np.rot90(v,k,(0,1)).copy()
        if q=='n':
            if flip: v[...,0]*=-1
            for _ in range(k%4): v[...,0],v[...,1]=-v[...,1].copy(),v[...,0].copy()
        o[q]=v
    return o

def splat_sticks(d,S,cnt,Lr,Wr,cols,seed,lift=1.0,curve=.12):
    """aiguilles / brindilles : cylindres couchés, couleur+normale+hauteur, périodiques, suréchantillonnés 2x"""
    n=N*2; px=S/n; rng=np.random.default_rng(seed); C=np.zeros((n,n,3),'f4'); W=np.zeros((n,n),'f4'); Z=np.zeros((n,n),'f4'); NX=np.zeros((n,n),'f4'); NY=np.zeros((n,n),'f4')
    clump=noise(seed+1,2,10,512,1.2); k=0
    while k<cnt:
        x,y=rng.random(2)*n
        if clump[int(y)*512//n,int(x)*512//n]+rng.normal()*.8<0: continue
        k+=1; l=rng.uniform(*Lr)/px; w=rng.uniform(*Wr)/px; th=rng.random()*6.2832; cu=rng.normal()*curve; r=int(l/2+w+3)
        X,Y=np.meshgrid(np.arange(-r,r+1),np.arange(-r,r+1)); u=X*np.cos(th)+Y*np.sin(th); v=-X*np.sin(th)+Y*np.cos(th); v=v-cu*(u*u/(l+1e-6)-l*.08)
        tp=np.clip((l/2-np.abs(u))/(w*2.2),0,1)**.5; ww=w*.5*np.maximum(tp,.001); q=v/ww; M=np.clip(ww-np.abs(v)+.5,0,1)*(np.abs(u)<l/2)
        if M.max()<=0: continue
        iy=(Y+int(y))%n; ix=(X+int(x))%n; q=np.clip(q,-1,1); hz=np.sqrt(1-q*q*.95)*w*.5*px*2*lift
        col=np.array(cols[rng.integers(len(cols))])*rng.uniform(.6,1.35)*(1+.12*np.sin(u*.21+k))[...,None]
        nx=-np.sin(th)*q*.75; ny=-(np.cos(th)*q*.75)      # image y vers le bas -> G inversé
        A=M[...,None]; C[iy,ix]=C[iy,ix]*(1-A)+col*A; Z[iy,ix]=Z[iy,ix]*(1-M)+hz*M; NX[iy,ix]=NX[iy,ix]*(1-M)+nx*M; NY[iy,ix]=NY[iy,ix]*(1-M)+ny*M; W[iy,ix]=np.maximum(W[iy,ix],M)
    w=down(W,N); dv=np.maximum(w,1e-3); z=down(Z,N)
    d['c']=d['c']*(1-w[...,None])+down(C,N)/1.*np.minimum(1,w/dv)[...,None]
    sh=np.clip(blur(w,2.2)*1.0-w,0,1); d['c']=d['c']*(1-.45*sh)[...,None]          # contact
    nx=down(NX,N); ny=down(NY,N); q=d['n']*np.array([1,1,1]); q=q*(1-w[...,None]*.7)+np.stack([nx,ny,w*.7],-1); d['n']=(q/np.linalg.norm(q,axis=-1,keepdims=True)).astype('f4')
    d['hm']=(d['hm']+z).astype('f4'); d['r']=(d['r']*(1-w)+.72*w).astype('f4'); return d

def humus():
    S=2.35; a=withm(ph('mud_forest'),S); b=withm(ph('forest_ground_06'),S)
    c=a['c']; mx=c.max(-1); gr=ss(.02,.16,(c[...,1]-np.maximum(c[...,0],c[...,2]))/np.maximum(mx,1e-3)+.10)*(mx>.012)
    m=ss(.05,.30,blur(gr.astype('f4'),12)*2.4); m=np.maximum(m,.8*ss(.7,1.5,noise(21,2,8,beta=1.5)))
    b['c']=(b['c']*((a['c'].mean((0,1))*.80)/b['c'].mean((0,1)))).astype('f4')
    # les plantes sont en relief dans la source : on ramène la hauteur sous le masque au niveau bas local
    a['hm']=np.where(gr>.2,np.minimum(a['hm'],blur(a['hm'],25)),a['hm']).astype('f4')
    q=gr[...,None]*.9; Lq=(a['c']@LUM)[...,None]*.6*np.array([1.45,.93,.55]); a['c']=(a['c']*(1-q)+Lq*q).astype('f4')
    d=mix(a,b,m.astype('f4')); d['c']=d['c']/np.clip(d['ao'],.4,1)[...,None]**.4
    L=np.maximum((d['c']@LUM)[...,None],1e-5); m0=float(L.mean()); sa=ss(.35,.75,1-d['c'].min(-1)/np.maximum(d['c'].max(-1),1e-5))[...,None]; hi=ss(1.6*m0,4*m0,L)*(1-.9*sa); d['c']=d['c']*(1-hi)+L*np.array([1.66,.88,.33])*hi; L2=np.where(L>1.8*m0,1.8*m0+1.5*m0*(1-np.exp(-(L-1.8*m0)/(2.6*m0))),L); d['c']=d['c']*L2/L   # débris clairs -> brun mouillé
    n2=noise(23,4,300,beta=1.0); d['c']=(d['c']*np.exp(.16*n2)[...,None]).astype('f4'); d=scl(d,1.4)
    need=[(.115,.058,.024),(.085,.045,.022),(.15,.082,.036),(.055,.034,.020)]
    d=splat_sticks(d,S,15000,(.010,.024),(.0011,.0018),need,31,1.0,.10)
    d=splat_sticks(d,S,300,(.03,.11),(.0018,.0045),[(.075,.042,.016),(.105,.060,.022),(.045,.026,.011),(.06,.038,.017)],37,1.0,.11)
    d['r']=.62+.36*d['r']
    return d,S,[.055,.0375,.0240],.95,dict(flat=.9,sig=.16,lowh=.7)

def patches(src,S,sS,seed,cell,rot=True,dh=.10,edge=.35):
    """tapis raccordable S m fait de fragments (décalés/tournés) d'une source périodique sS m, joints par la hauteur"""
    n=N; g=round(S/cell); rng=np.random.default_rng(seed); ns=src['h'].shape[0]; Y,X=np.meshgrid((np.arange(n)+.5)/n*g,(np.arange(n)+.5)/n*g,indexing='ij')
    wob=[noise(seed+i,3,60,beta=1.1)*.16 for i in(1,2)]; Yw=Y+wob[0]; Xw=X+wob[1]
    jit=rng.uniform(.12,.88,(g,g,2)); par=rng.random((g,g,3)); best=[]
    CH=[('c',3),('n',3),('r',1),('hm',1),('ao',1)]; bl=np.concatenate([src[k].reshape(ns,ns,-1) for k,_ in CH],-1)
    hn,_=hnorm(src['hm']); acc=np.zeros((n,n,9),'f4'); aw=np.full((n,n),-9.,'f4'); W=np.zeros((n,n),'f4')
    D=[]; ids=[]
    fy=np.floor(Yw).astype(int); fx=np.floor(Xw).astype(int)
    for dy in(-1,0,1):
        for dx in(-1,0,1):
            cy=fy+dy; cx=fx+dx; j=jit[cy%g,cx%g]; D.append(np.hypot(Yw-cy-j[...,0],Xw-cx-j[...,1])); ids.append((cy%g)*g+cx%g)
    D=np.stack(D,-1); ids=np.stack(ids,-1); o=np.argsort(D,-1)[...,:2]; D=np.take_along_axis(D,o,-1); ids=np.take_along_axis(ids,o,-1); out=[]; hh=[]
    for q in(0,1):
        p=par.reshape(-1,3)[ids[...,q]]; th=(p[...,2]*6.2832 if rot else 0*p[...,2]); ct,st=np.cos(th),np.sin(th)
        # coordonnées réelles ; rotation autour de l'origine -> discontinue au raccord : on tourne autour du centre de cellule déroulé
        cy=(ids[...,q]//g)+jit.reshape(-1,2)[ids[...,q],0]; cx=(ids[...,q]%g)+jit.reshape(-1,2)[ids[...,q],1]
        ry=(Y-cy+g/2)%g-g/2; rx=(X-cx+g/2)%g-g/2; k=S/g/sS*ns
        u=(ct*rx-st*ry)*k+p[...,0]*ns; v=(st*rx+ct*ry)*k+p[...,1]*ns
        cr=[v.astype('f4'),u.astype('f4')]; s=np.stack([ndi.map_coordinates(bl[...,i],cr,order=1,mode='grid-wrap') for i in range(bl.shape[-1])],-1)
        # normale : repère image (x droite, y haut)
        nx,ny=s[...,3].copy(),-s[...,4]; s[...,3]=ct*nx+st*ny; s[...,4]=-(-st*nx+ct*ny); out.append(s); hh.append(ndi.map_coordinates(hn,cr,order=1,mode='grid-wrap'))
    e=np.clip((D[...,1]-D[...,0])/edge,0,1)*.5; w=heightblend(hh[0],hh[1],.5-e,dh)[...,None]; m=out[0]*(1-w)+out[1]*w; d={}; i=0
    for k,c in CH: d[k]=m[...,i:i+c].squeeze().astype('f4'); i+=c
    d['n']/=np.linalg.norm(d['n'],axis=-1,keepdims=True); d['h']=d['hm']; return d

def addrelief(d,z,S):
    px=S/N; gx=(np.roll(z,-1,1)-np.roll(z,1,1))/(2*px); gy=(np.roll(z,1,0)-np.roll(z,-1,0))/(2*px); q=d['n']/np.maximum(d['n'][...,2:],.12); q[...,0]-=gx; q[...,1]-=gy; q[...,2]=1
    d['n']=(q/np.linalg.norm(q,axis=-1,keepdims=True)).astype('f4'); d['hm']=(d['hm']+z).astype('f4'); return d

def mousse():
    S=1.8; a=withm(acg('Moss001',1024),.45); d=patches(a,S,.45,41,.225)
    c=d['c']/np.clip(d['ao'],.3,1)[...,None]**.35; L=c@LUM; ch=c/L[...,None]; gg=blur(ch[...,1]-ch[...,0],2.5); print('  vert',np.percentile(gg,[5,25,50,75,95])); g=ss(np.percentile(gg,3),np.percentile(gg,22),gg)[...,None]
    # vert profond un peu olive ; débris bruns assombris
    v=noise(43,2,18,beta=1.4)[...,None]; tg=np.array([.90,1.10,.30])*(1-ss(-.6,1.8,v))+np.array([1.12,1.03,.27])*ss(-.6,1.8,v)
    br=np.array([1.40,.96,.30]); t=tg*g+br*(1-g); chn=t*(blur(ch,1.5)/ch.mean((0,1)))**(np.array([.30,.10,.25])*(.35+.65*g)); chn/=(chn@LUM)[...,None]; L=np.where(g[...,0]>.5,L,np.minimum(L,np.percentile(L,72)))*(.62+.38*g[...,0])
    d['c']=(L[...,None]*chn).astype('f4')
    # coussins : dômes de 8-25 cm
    r=np.random.default_rng(45); z=np.zeros((512,512),'f4'); yy,xx=np.mgrid[:512,:512]
    for _ in range(150):
        cy,cx=r.random(2)*512; R0=r.uniform(.05,.15)/S*512; e=r.uniform(.8,1.25); q=np.hypot(((yy-cy+256)%512-256)*e,((xx-cx+256)%512-256)/e)/R0; z=np.maximum(z,np.sqrt(np.clip(1-q*q,0,1))*R0/512*S*.26*r.uniform(.6,1.1))
    z=ndi.zoom(np.pad(blur(z,4),8,'wrap'),4,order=3)[32:-32,32:-32]; z=blur(z,3)+.003*noise(46,8,60,beta=1.2)
    cav=np.clip(1+ (z-blur(z,40))*22,.55,1.25); d['c']=(d['c']*cav[...,None]).astype('f4')
    d=scl(d,1.5); d=addrelief(d,z,S); d['r']=.88+.11*d['r']
    return d,S,[.060,.067,.0195],.88,dict(flat=.35,sig=.28,lowh=.25)

def boue():
    S=2.6; b=withm(ph('brown_mud_03',1024),1.3); V=[tile(b,2),tile(d4(b,1),2,(410,230)),tile(d4(b,2,True),2,(812,630))]
    d=V[0]
    for i,v in enumerate(V[1:]):
        hd,_=hnorm(d['hm']); hb,_=hnorm(v['hm']); w=heightblend(hd,hb,ss(-.35,.55,noise(51+i,1,4,beta=1.)),.10); d=mix(d,v,w.astype('f4'))
    d=scl(d,.8)
    d['c']=(d['c']/np.clip(d['ao'],.35,1)[...,None]**.5).astype('f4')
    L=d['c']@LUM; d['c']=(d['c']*((blur(L,2)/L.mean())**-.25)[...,None]).astype('f4')
    # la terre reste plus lisse et tassée dans les creux
    hn,_=hnorm(d['hm']); d['r']=np.clip(.34+.5*d['r']-.16*(1-ss(.15,.5,hn)),.2,1).astype('f4')
    d=splat_sticks(d,S,1500,(.010,.022),(.0012,.0018),[(.13,.07,.03),(.09,.05,.025)],55,1.,.1)
    return d,S,[.108,.076,.050],1.0,dict(flat=.75,sig=.2,lowh=.35)

def gravier():
    S=2.16; d=withm(ph('ganges_river_pebbles'),S); c=d['c']/np.clip(d['ao'],.4,1)[...,None]**.35; L=c@LUM; ch=c/L[...,None]; m=L.mean()
    Lb=blur(L,14); Lc=m*(Lb/m)**.62; Lc=np.where(Lc>1.35*m,1.35*m+.30*(Lc-1.35*m),Lc); L2=Lc*(L/np.maximum(Lb,1e-4))**1.15;   # galets clairs assombris, grain conservé
    hn,_=hnorm(d['hm']-blur(d['hm'],90))
    ch=ch*.55+.45*np.array([1.12,.985,.80]); ch/=(ch@LUM)[...,None]
    silt=1-ss(.12,.42,hn); L2=L2*(1-.55*silt); br=np.array([1.32,.95,.62]); s=silt[...,None]*.6; ch=ch*(1-s)+br*s       # limon et algues entre les galets
    alg=ss(.2,1.6,noise(61,2,12,beta=1.4))[...,None]*.45*(1-silt[...,None]); ch=ch*(1-alg)+np.array([1.02,1.05,.50])*alg
    d['c']=(L2[...,None]*ch).astype('f4'); d['r']=np.clip(.30+.55*d['r']+.12*silt,0,1).astype('f4')
    return d,S,[.080,.067,.050],1.0,dict(flat=.6,sig=.25,lowh=.4)

SRC=dict(litiere=['Poly Haven forest_leaves_03'],humus=['Poly Haven mud_forest','Poly Haven forest_ground_06'],mousse=['ambientCG Moss001'],boue=['Poly Haven brown_mud_03'],gravier=['Poly Haven ganges_river_pebbles'])
SPEC=dict(litiere=.6,humus=.45,mousse=.22,boue=1.,gravier=1.)   # multiplicateur conseillé de F0=0.04
QN=dict(humus=85,mousse=85)
def out(name):
    print(name); d,S,mean,sat,o=globals()[name](); px=N/S
    c=grade(flatten(d['c'],o['sig']*px,o['flat']),mean,sat)
    h=d['hm']; lo=blur(h,.28*px); lo=lo-lo.mean(); d=addrelief(d,-o['lowh']*lo,S); hn,amp=hnorm(d['hm'],.15,99.85); amp=float(amp)
    print('  H=%.4f m  (vérif pentes %.4f)  rug %.2f±%.2f  h moy %.2f'%(amp,slope_scale(hn,d['n'],S),d['r'].mean(),d['r'].std(),hn.mean()))
    rng=np.random.default_rng(1); q=lambda x:np.clip(x*255+rng.random(x.shape),0,255).astype('uint8')
    T=R+'/assets/tex/ground_'+name
    kw=dict(method=5,exact=True)
    Image.fromarray(q(srgb(c))).save(T+'_c.webp','WEBP',quality=90,use_sharp_yuv=True,**kw)
    nn=d['n']; I=np.concatenate([nn[...,:2]*.5+.5,np.clip(d['r'],0,1)[...,None],hn[...,None]],-1)
    Image.fromarray((np.clip(I,0,1)*255+.5).astype('uint8')).save(T+'_n.webp','WEBP',quality=QN.get(name,90),alpha_quality=85,use_sharp_yuv=True,**kw)
    e=lin(np.asarray(Image.open(T+'_c.webp').convert('RGB'))/255.)
    json.dump(dict(sizeM=S,heightM=round(amp,4),meanLinear=[round(float(x),4) for x in e.mean((0,1))],meanHeight=round(float(hn.mean()),3),meanRough=round(float(np.clip(d['r'],0,1).mean()),3),specular=SPEC[name],sources=SRC[name]),open(RAW+name+'.json','w'))
    print('  ',[os.path.getsize(T+s)//1024 for s in('_c.webp','_n.webp')],'Ko',e.mean((0,1)))
if __name__=='__main__':
    for n in sys.argv[1:] or list(SRC): out(n)
    J={n:json.load(open(RAW+n+'.json')) for n in SRC if os.path.exists(RAW+n+'.json')}; json.dump(J,open(R+'/assets/tex/ground.json','w'),indent=1)
