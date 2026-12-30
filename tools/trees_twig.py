"""Rameaux feuilles : generateur commun (cuisson des cartes + hetre_c/d feuille a feuille). Repere local quelconque, numpy."""
import numpy as np
def nz(v): v=np.asarray(v,float); return v/max(np.linalg.norm(v),1e-9)
def rot(v,ax,a):
    ax=nz(ax); c,s=np.cos(a),np.sin(a); return v*c+np.cross(ax,v)*s+ax*np.dot(ax,v)*(1-c)
class Twig:
    """polylignes [(pts(n,3), rad(n), profondeur 0..1)] et feuilles [(pos, axe, normale, longueur, type)]"""
    def __init__(s): s.lines=[]; s.leaves=[]; s.buds=[]
def beech_shoot(T,rng,p,d,up,L,r0,level,leaf=.078,inter=.036,lateral=True,droop=.10,palette=None,bare=0.,latmax=.55,latstart=.12,maxlat=99,dens=1.,hang=0.):
    """pousse plagiotrope en zigzag, feuilles alternes-distiques dans le plan (d, up^d), ramilles laterales alternes."""
    p=np.array(p,float); d=nz(d); up=nz(up-d*np.dot(up,d)); n=max(3,int(L/inter)); st=L/n; pts=[p.copy()]; side=1 if rng.random()<.5 else -1
    zz=.13 if level else .09; cur=d.copy(); bend=rng.normal(0,.030)
    nodes=[]
    for i in range(n):
        f=(i+1)/n; cur=rot(cur,up,bend+rng.normal(0,.028)); cur=nz(cur+np.array([0,0,0])-up*droop*st*(1.2-f)+up*.02*f)
        h=rot(cur,up,side*zz); p=p+h*st; pts.append(p.copy()); nodes.append((p.copy(),cur.copy(),side,f)); side=-side
    rad=r0*(1-.72*np.linspace(0,1,n+1)**.9); T.lines.append((np.array(pts),rad,level))
    T.buds.append((pts[-1],cur,up,.017,rad[-1]))
    nl=0
    for i,(q,c,sd,f) in enumerate(nodes):
        u=nz(up-c*np.dot(up,c)); islat=False
        if lateral and level<2 and f>latstart and f<.90 and nl<maxlat:
            Ll=L*latmax*(1-.72*f)*rng.uniform(.65,1.2)*(1 if level==0 else .8)
            if Ll>.075 and rng.random()<.86:
                a=sd*rng.uniform(.72,.98); dl=rot(c,u,a); dl=nz(dl+u*rng.normal(0,.07))
                beech_shoot(T,rng,q,dl,nz(u+.12*rng.normal(size=3)),Ll,r0*(1-.6*f)*.62,level+1,leaf,inter,Ll>.2,droop,palette,0,.5,.2,dens=dens,hang=hang); islat=True; nl+=1
        if f<bare or rng.random()>dens: continue
        if islat and rng.random()<.6: continue
        a=sd*rng.uniform(.70,1.12); ax=rot(c,u,a); ax=nz(ax-u*(rng.uniform(.0,.30)+hang*rng.gamma(1.6,.30))+u*(.06+.10*hang)*rng.normal())
        nn=nz(u-ax*np.dot(u,ax)); nn=rot(nn,ax,rng.normal(0,.27+.22*hang)); nn=nz(nn)
        sz=leaf*rng.uniform(.78,1.14)*(.72+.42*np.sin(np.pi*min(f*.85+.12,1))); T.leaves.append((q,ax,nn,sz,palette(rng)))
    ax=nz(cur-up*(rng.uniform(.0,.25)+.45*hang*rng.random())); nn=nz(up-ax*np.dot(up,ax)); T.leaves.append((pts[-1],ax,rot(nn,ax,rng.normal(0,.25)),leaf*rng.uniform(.7,.95),palette(rng)))
def oak_shoot(T,rng,p,d,up,L,r0,level,leaf=.098,palette=None,latmax=.6,wide=1.):
    """pousse de chene : segments anguleux, feuilles en bouquets terminaux + quelques-unes le long"""
    p=np.array(p,float); d=nz(d); n=max(3,int(L/.035)); st=L/n; pts=[p.copy()]; cur=d.copy(); nodes=[]; az=rng.uniform(0,6.28); kink=rng.normal(0,.05)
    for i in range(n):
        f=(i+1)/n; cur=rot(cur,up,kink+rng.normal(0,.075)); cur=nz(cur+up*(rng.normal(0,.035)+.018)); 
        if rng.random()<.13: kink=rng.normal(0,.10)
        p=p+cur*st; pts.append(p.copy()); nodes.append((p.copy(),cur.copy(),f))
    rad=r0*(1-.6*np.linspace(0,1,n+1)); T.lines.append((np.array(pts),rad,level)); T.buds.append((pts[-1],cur,up,.007,rad[-1]*1.6))
    sd=1 if rng.random()<.5 else -1; last=0
    for i,(q,c,f) in enumerate(nodes):
        u=nz(up-c*np.dot(up,c)); w=np.cross(u,c)
        if level<2 and .15<f<.88 and f-last>.13/ max(L/.5,.6) :
            Ll=L*latmax*(1-.6*f)*rng.uniform(.6,1.25)
            if Ll>.06 and rng.random()<.8:
                last=f; dl=rot(c,u,sd*rng.uniform(.65,1.05)); dl=nz(dl+u*rng.normal(.05,.16)); oak_shoot(T,rng,q,dl,nz(up+.2*rng.normal(size=3)),Ll,r0*.6*(1-.5*f),level+1,leaf,palette,latmax,wide); sd=-sd
        if f>.35 and level>0 and rng.random()<.38 or (level==2 and rng.random()<.3):
            a=rng.choice([-1,1])*rng.uniform(.7,1.2); ax=nz(rot(c,u,a)+u*rng.normal(0,.25)); nn=nz(u-ax*np.dot(u,ax)); T.leaves.append((q,ax,rot(nn,ax,rng.normal(0,.35)),leaf*rng.uniform(.65,1.0),palette(rng)))
    m=int(rng.integers(5,8)); u=nz(up-cur*np.dot(up,cur)); a0=rng.uniform(-.2,.2)
    for j in range(m):
        a=(j-(m-1)/2)/(m/2)*1.75*wide+a0+rng.normal(0,.12); ax=nz(rot(cur,u,a)+u*(rng.normal(-.06,.22))); nn=nz(u-ax*np.dot(u,ax))
        T.leaves.append((pts[-1]-cur*rng.uniform(0,.02),ax,rot(nn,ax,rng.normal(0,.30)),leaf*rng.uniform(.68,1.12),palette(rng)))
def pal(w):
    w=np.cumsum(np.array(w,float)/np.sum(w)); return lambda rng:int(np.searchsorted(w,rng.random()))
