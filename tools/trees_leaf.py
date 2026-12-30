"""Limbes individuels de hetre et de chene sessile (numpy) : couleur, hauteur, normale, transmission, opacite.
Geometrie des nervures procedurale ; grain du tissu repris du scan CC0 ambientCG LeafSet009.
Sortie : raw/trees/cache/leaf_<sp>_<i>.npz (H=1024,W=640 ; base du petiole en bas) + planche de controle."""
import numpy as np, os, sys
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C=ROOT+'/raw/trees/cache/'
H,W=1024,640
# longueur du cadre : 1 unite = longueur limbe+petiole ; pixel carre
def srgb2lin(c): c=np.asarray(c,float); return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def lin2srgb(c): c=np.clip(c,0,1); return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)
def noise(rng,shape,sig,aspect=1):
    n=rng.standard_normal(shape); n=nd.gaussian_filter(n,(sig*aspect,sig),mode='wrap'); return n/n.std()
def fbm(rng,shape,sig,o=4,g=.55):
    r=0;a=1;t=0
    for i in range(o): r=r+a*noise(rng,shape,max(sig/2**i,.6)); t+=a*a; a*=g
    return r/np.sqrt(t)
def smooth(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
_sc=None
def scan_grain():
    """haute frequence multiplicative du tissu (scan LeafSet009), 1024x640"""
    global _sc
    if _sc is None:
        im=np.asarray(Image.open(ROOT+'/raw/trees/LeafSet009/LeafSet009_2K-PNG_Color.png').convert('RGB'),float)/255
        L=srgb2lin(im)@np.array([.25,.65,.1])
        _sc=[]
        for (cx,cy) in ((340,490),(1020,480),(1680,540),(335,1490),(1010,1530),(1700,1500)):   # centres des feuilles
            p=L[cy-250:cy+250,cx-155:cx+155]; q=p/nd.gaussian_filter(p,28); q=np.clip(q,.55,1.6)
            _sc.append(nd.zoom(q,(H/500,W/310),order=1)[:H,:W])
    return _sc
RAMP={ # chlorophylle 0..1 -> sRGB (feuilles seches/fatiguees d'octobre, peu saturees)
 'hetre':[(0,(84,54,33)),(.16,(124,80,44)),(.34,(156,116,60)),(.52,(150,130,66)),(.68,(114,116,60)),(.84,(82,98,46)),(1,(60,80,40))],
 'chene':[(0,(80,55,36)),(.16,(116,82,48)),(.34,(146,112,58)),(.52,(138,122,62)),(.68,(104,108,56)),(.84,(74,90,46)),(1,(56,75,40))]}
def ramp(sp,g):
    k=np.array([a for a,_ in RAMP[sp]]); v=srgb2lin(np.array([b for _,b in RAMP[sp]])/255.)
    return np.stack([np.interp(g,k,v[:,i]) for i in range(3)],-1)
def leaf(sp,seed,g0,brown=0.,holes=1):
    rng=np.random.default_rng(seed); yy,xx=np.mgrid[0:H,0:W]
    y=1-(yy+.5)/H; x=((xx+.5)-W/2)/H                         # unites : hauteur du cadre
    pet=.125 if sp=='hetre' else .10; L=.965-pet
    bend=rng.uniform(-.035,.035); xc=bend*np.sin(np.pi*np.clip((y-.02)/.95,0,1))   # nervure principale arquee
    x=x-xc; s=(y-pet-.01)/L; t=x/L; a=np.abs(t); side=t>0
    asym=np.where(side,1+rng.uniform(-.05,.05),1+rng.uniform(-.05,.05))
    if sp=='hetre':
        npair=int(rng.integers(8,10)); W0=rng.uniform(.262,.292); cot=.98; curv=.55
        S=np.clip(s,1e-4,1); p=rng.uniform(.80,.90)
        env=W0*np.sin(np.pi*S**p)**.70*(1-.50*smooth(.74,1,S))
    else:
        npair=int(rng.integers(5,7)); W0=rng.uniform(.222,.245); cot=.92; curv=.75
        S=np.clip(s,1e-4,1); p=rng.uniform(1.18,1.32)
        env=W0*np.sin(np.pi*S**p)**.80*(1-.1*smooth(.0,.35,.35-S)); 
    env=env*asym
    s0=s-a*cot+curv*a*a*.9+ (0 if sp=='hetre' else .0)         # coordonnee oblique : constante le long d'une nervure secondaire
    first,last=(.045,.90) if sp=='hetre' else (.10,.88)
    off=np.where(side,.18,-.18)*(1 if sp=='hetre' else 1.3)      # nervures legerement alternes
    q=np.clip((s0-first)/(last-first),-.3,1.3); q=np.where(q>0,np.abs(q)**.93,q)
    wob=.05*noise(rng,(H,W),70)
    k=q*(npair-1)+off+wob; ki=np.round(k); fr=k-ki               # fr 0 sur la nervure, +-.5 entre
    if sp=='hetre':
        jit=rng.uniform(.8,1.2,40)[(ki.astype(int)+10+20*side)%40]
        margin=1+.010*jit*np.cos(2*np.pi*fr)*smooth(.03,.2,s)*smooth(1,.8,s)+.007*noise(rng,(H,W),30)
    else:
        jit=rng.uniform(.75,1.2,40)[(ki.astype(int)+10+20*side)%40]
        d=.40*smooth(.10,.34,s)*(1-.45*smooth(.80,1.,s))*jit      # profondeur des sinus
        sinus=np.abs(2*fr)**2.2
        margin=(1.10-d*sinus)*(1+.02*noise(rng,(H,W),26))
    sd=(env*margin-a)*L*H                                           # distance signee approx (px) au bord
    sd=np.where((s>0)&(s<1),sd,-50)
    inside=nd.binary_opening(sd>0,iterations=2) if sp=='hetre' else sd>0
    lab,n=nd.label(inside); 
    if n>1: inside=lab==(1+np.argmax(nd.sum(inside,lab,range(1,n+1))))
    if sp=='chene':                                                 # arrondit lobes et sinus
        inside=nd.gaussian_filter(inside.astype(float),9)>.5
    # morsures et trous
    dmg=np.zeros((H,W),bool)
    for _ in range(rng.poisson(1.2*holes)):
        ys,xs=np.nonzero(inside); j=rng.integers(len(ys)); r=rng.uniform(5,17)
        dmg|=((yy-ys[j])**2+((xx-xs[j])*rng.uniform(.6,1.6))**2)<(r*(1+.28*noise(rng,(H,W),9)))**2
    if rng.random()<.35*holes:
        e=inside&~nd.binary_erosion(inside,iterations=4); ys,xs=np.nonzero(e); j=rng.integers(len(ys)); r=rng.uniform(18,42)
        dmg|=((yy-ys[j])**2+(xx-xs[j])**2)<(r*(1+.25*noise(rng,(H,W),12)))**2
    blade=inside&~dmg
    de=nd.distance_transform_edt(np.pad(blade,1))[1:-1,1:-1]
    din=nd.distance_transform_edt(np.pad(inside,1))[1:-1,1:-1]
    # petiole
    pw=(4.2+3.2*smooth(.05,0,y)+1.6*smooth(pet-.03,pet+.02,y)); petm=(np.abs(x)*H<pw)&(y>.012)&(y<pet+.04)
    alpha=np.clip(de+.0,0,1); al=np.maximum(alpha,petm)
    # nervures (px)
    dk=np.gradient(k,axis=0)**2+np.gradient(k,axis=1)**2; dv=np.abs(fr)/np.sqrt(dk+1e-9); dv=np.minimum(dv,200)
    valid=(k>-.5+0)&(k<npair-.5)
    mid=np.abs(x)*H; mw=1.6+3.6*(1-np.clip(s,0,1))**1.1
    vm=np.exp(-(mid/mw)**2)
    along=a/np.maximum(env*margin,1e-3); vw=.9+1.7*(1-np.clip(along,0,1))
    vs=np.exp(-(dv/vw)**2)*valid*smooth(1.02,.85,along)
    # tertiaires en echelle + reticule
    lad=(a*1.0+.35*s)*H/11.5+1.1*noise(rng,(H,W),16)+ki*1.7; lf=np.abs(lad-np.round(lad)); vt=np.exp(-(lf/.085)**2)*(.45+.4*(np.abs(fr)<.42))
    pts=rng.uniform(0,1,(9000,2))*(H,W); d2,_=cKDTree(pts).query(np.stack([yy.ravel(),xx.ravel()],1),k=2,workers=2)
    ret=np.exp(-((d2[:,1]-d2[:,0]).reshape(H,W)/1.1)**2)
    veins=np.clip(vm+vs*.9,0,1); fine=np.clip(.55*vt+.35*ret,0,1)*(1-veins)
    pleat=np.abs(np.sin(np.pi*np.clip(np.abs(fr),0,.5)))
    # chlorophylle : se retire des bords et entre nervures, reste le long des nervures
    big=fbm(rng,(H,W),90,3); med=fbm(rng,(H,W),26,4)
    edge=np.exp(-din/70); gr=scan_grain()[seed%6]
    if seed%2: gr=gr[:,::-1]
    # senescence dirigee par l'anatomie : la chlorophylle recule des marges vers la nervure principale, par bandes entre nervures secondaires
    # (chaque champ internervaire a son propre retard), et reste en liseres le long des nervures ; le bruit libre n'est qu'un appoint
    turn=np.clip(1.75-1.6*g0,.25,1.15); lag=rng.normal(0,1,64)[(np.floor(k).astype(int)+20+31*side)%64]; lagn=rng.normal(0,1,64)[(np.floor(k).astype(int)+21+31*side)%64]; fk=k-np.floor(k); lagS=lag*(1-smooth(.35,.65,fk))+lagn*smooth(.35,.65,fk)
    halo=np.exp(-dv/(9+9*(1-np.clip(along,0,1))))*valid*np.clip(1.15-along,0,1)+.9*np.exp(-mid/22)
    g=g0+turn*(.30*(.42-np.clip(along,0,1.05)**1.5)+.055*lagS*smooth(.05,.4,along)+.26*(halo-.22))+.030*big+.020*med+.020*fbm(rng,(H,W),5,3)+.035*(vt-.3)*turn-.12*edge*(.6+.4*np.tanh(big))
    # necroses : bords bruns, taches
    nec=smooth(.15,.9,brown*1.5*np.exp(-din/85)+.42*brown+.30*med*brown+.18*big*brown+.10*fbm(rng,(H,W),7,3)*brown)
    holeedge=np.exp(-((de)/5.)**2)*(nd.distance_transform_edt(~dmg)<9) if dmg.any() else 0
    nec=np.clip(nec+.8*holeedge,0,1)
    if brown>.9: nec=np.maximum(nec,.97)
    spots=np.zeros((H,W))
    for _ in range(int(rng.integers(8,34))):
        cy,cx=rng.uniform(.1,.95)*H,rng.uniform(.15,.85)*W; r=rng.gamma(2.,2.2)+1.5
        y0,y1,x0,x1=[int(v) for v in (max(cy-40,0),min(cy+40,H),max(cx-40,0),min(cx+40,W))]
        sub=np.exp(-(((yy[y0:y1,x0:x1]-cy)**2+(xx[y0:y1,x0:x1]-cx)**2)/r**2)**1.6); spots[y0:y1,x0:x1]=np.maximum(spots[y0:y1,x0:x1],sub)
    g=np.clip(g,0,1)*(1-nec)+nec*(.10+.035*med+(.022*lagS+.07*(halo-.3) if brown>.9 else 0)); g=np.clip(g*(1-.7*spots)+.08*spots,0,1)
    col=ramp(sp,g)
    col*= (1+.62*(gr-1))[...,None]*(1+.035*med)[...,None]*(1+.05*pleat*valid-.03)[...,None]
    vc=ramp(sp,np.clip(g*.72+.10,0,1))*1.36+.016                    # nervures plus claires, jaunatres
    if brown>.6: vc=col*.72
    vv=np.clip(vm+vs*.95,0,1)[...,None]; col=col*(1-.70*vv)+vc*.70*vv; col*=(1-.17*fine*(1-.6*nec))[...,None]
    pc=srgb2lin(np.array([112,84,52])/255.)*(1+.15*noise(rng,(H,W),5))[...,None]
    pm=petm&~blade; col[pm]=pc[pm]
    col=np.clip(col,.012,.55)
    # hauteur (px) : gonflement entre nervures, nervure principale en creux, cloques, ondulation
    hgt=10.5*pleat*valid*smooth(.0,.10,a)*smooth(1.0,.72,along)+7*(1-np.exp(-(mid/14)**2))-1.0*vs-.55*fine+.75*fbm(rng,(H,W),14,3)+7*noise(rng,(H,W),60)*np.exp(-din/90)
    hgt=nd.gaussian_filter(hgt,1.0); hgt[pm]=(6*np.sqrt(np.clip(1-(np.abs(x)*H/pw)**2,0,1)))[pm]
    gy,gx=np.gradient(hgt); nz=np.ones_like(gx)*1.35; N=np.stack([-gx,gy,nz],-1); N/=np.linalg.norm(N,axis=-1,keepdims=True)
    tr=np.clip(.92-.55*veins-.13*fine-.38*nec-.25*spots+.05*med,.05,1); tr[pm]=.04
    rough=np.clip(.52+.16*nec+.05*med-.05*veins,.3,.9); rough[pm]=.65
    # dilatation des couleurs
    m=al>.5; idx=nd.distance_transform_edt(~m,return_distances=False,return_indices=True)
    col=col[idx[0],idx[1]]; N=N[idx[0],idx[1]]; tr=tr[idx[0],idx[1]]; rough=rough[idx[0],idx[1]]
    # contour antialias
    al=nd.gaussian_filter(m.astype(float),.7)
    return dict(c=lin2srgb(col).astype('f4'),a=al.astype('f4'),n=N.astype('f4'),t=tr.astype('f4'),r=rough.astype('f4'))
SPEC={'hetre':[(11,.90,0,1),(12,.82,.05,1),(13,.74,.12,1),(14,.66,.1,.6),(15,.54,.22,1),(16,.42,.35,1),(17,.79,.3,1),(18,.25,1.0,.6)],
      'chene':[(31,.92,0,1),(32,.85,.05,1),(33,.76,.12,1),(34,.67,.18,.6),(35,.53,.25,1),(36,.82,.32,1),(37,.40,.4,1),(38,.22,1.0,.6)]}
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    def job(a):
        sp,i,(sd,g,b,h)=a; d=leaf(sp,sd,g,b,h); np.savez(C+f'leaf_{sp}_{i}.npz',**d)
        bg=np.full((H,W,3),.93); return sp,i,(d['c']*d['a'][...,None]+bg*(1-d['a'][...,None]))
    J=[(sp,i,s) for sp in SPEC for i,s in enumerate(SPEC[sp])]
    S=np.ones((2*512,8*320,3))
    import multiprocessing as mp
    with mp.Pool(3) as p:
        for sp,i,im in p.imap_unordered(job,J): 
            r=0 if sp=='hetre' else 1; S[r*512:r*512+512,i*320:i*320+320]=im.reshape(512,2,320,2,3).mean((1,3))
    Image.fromarray((S*255).astype('u1')).save(ROOT+'/shots/feuillus/limbes.png')
