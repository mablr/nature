"""Sapins : squelette procédural -> maillages écorce/rameaux L0-L2. python3 tools/conif_trees.py sapin_a|sapin_b|sapin_c"""
import sys,os,json,math;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from conif_lib import *
import meshio
AT=json.load(open(RAW+'atlas.json')) if os.path.exists(RAW+'atlas.json') else None
class Acc:
    def __init__(s): s.P=[];s.N=[];s.U=[];s.C=[];s.I=[];s.n=0
    def add(s,P,N,U,C,I): s.P.append(P);s.N.append(N);s.U.append(U);s.C.append(C);s.I.append(np.asarray(I)+s.n);s.n+=len(P)
    def out(s,name,meta=None):
        P,N,U,C,I=[np.concatenate(x) for x in (s.P,s.N,s.U,s.C,s.I)];a=np.linalg.norm(np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]),axis=1);I=I[a>1e-10];I,(P,N,U,C)=compact(I,P,N,U,C)
        return dict(name=name,pos=P,nor=norm(N),uv=U,col=np.clip(C,0,1),idx=I,meta=meta)
def frames(P):
    """repère à torsion minimale"""
    T=norm(np.gradient(P,axis=0));X=np.zeros_like(P);r=np.array([1.,0,0]) if abs(T[0,1])>.8 else np.array([0,1.,0]);x=norm(np.cross(r,T[0]))
    for i in range(len(P)): x=norm(x-T[i]*(x@T[i]));X[i]=x
    return T,X,np.cross(T,X)
def ringidx(n,k): i=np.arange(n-1)[:,None]*(k+1)+np.arange(k)[None];i=i.ravel();return np.concatenate([np.stack([i,i+1,i+k+2],1),np.stack([i,i+k+2,i+k+1],1)])
def tube(acc,P,r,k,rep=1,tile=.7,g=(0,0),phase=.5,moss=0.,u0=0.,cap=True):
    n=len(P);T,X,Y=frames(P);a=np.linspace(0,2*np.pi,k+1);c,s=np.cos(a),np.sin(a);D=X[:,None]*c[None,:,None]+Y[:,None]*s[None,:,None];r=np.asarray(r);V=(P[:,None]+D*r[:,None,None]).reshape(-1,3)
    ds=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))];v=ds/tile;U=np.stack([np.broadcast_to(u0+a/(2*np.pi)*rep,(n,k+1)),np.broadcast_to(v[:,None],(n,k+1))],-1).reshape(-1,2)
    G=np.linspace(g[0],g[1],n)[:,None];up=np.clip(D[...,1],0,1);C=np.stack([np.ones((n,k+1)),np.broadcast_to(G,(n,k+1)),np.full((n,k+1),phase),np.clip(moss*(.25+.75*up),0,1)],-1).reshape(-1,4)
    acc.add(V,D.reshape(-1,3),U,C,ringidx(n,k))
HC={}
def hull(cell,pr,st):
    """largeurs gauche/droite aux noeuds : interpolées linéairement elles contiennent toute la silhouette (rien n'est tronqué)"""
    key=(cell,len(st),round(float(st[0]),4))
    if key in HC: return HC[key]
    R=len(pr);n=len(st);y=(np.arange(2*R+1))/(2*R);l=np.array([min(pr[max(0,min(R-1,k))][0] for k in ((i-1)//2,i//2)) for i in range(2*R+1)]);r=np.array([max(pr[max(0,min(R-1,k))][1] for k in ((i-1)//2,i//2)) for i in range(2*R+1)])
    m=(y>=st[0]-1e-6)&(y<=st[-1]+1e-6);y=y[m];o=[]
    for v in (.5-l[m],r[m]-.5):
        w=np.array([v[(y>=st[max(0,i-1)]-1e-6)&(y<=st[min(n-1,i+1)]+1e-6)].max() for i in range(n)])
        for _ in range(3):
            for i in range(n):
                lo,hi=.012,w[i]
                for _k in range(9):
                    mid=(lo+hi)/2;t=w.copy();t[i]=mid
                    if (np.interp(y,st,t)>=v-1e-4).all(): hi=mid
                    else: lo=mid
                w[i]=hi
        o.append(w)
    HC[key]=np.stack([.5-o[0]-.004,.5+o[1]+.004],1).clip(0,1);return HC[key]
def card(acc,cell,o,d,up,L,rg,seg=3,fold=.35,bend=.0,g=(.5,1.),phase=.5,cn=None,wide=1.,flip=False,fl=1.,cross=True):
    """carte de rameau ajustée à la silhouette ; o base, d direction, up normale approx, L longueur réelle"""
    m=AT[cell];W,H=m['size'];sc=L/(H*(m['top']-m['base']));y=norm(np.asarray(d,'f8'));x=norm(np.cross(y,up));z=np.cross(x,y);z=z*1.
    pr=np.array(m['prof']);R=len(pr);st=np.linspace(m['base']*.4,min(1,m['top']+.004),seg+1);P=[];U=[];C=[];N=[]
    ex=hull(cell,pr,st)
    rx,ry,rw,rh=m['rect'];hh=st*H*sc;cen=np.zeros(3)
    ang=bend*np.linspace(0,1,seg+1);py=np.zeros(seg+1);pz=np.zeros(seg+1)
    for i in range(1,seg+1): dl=hh[i]-hh[i-1];am=(ang[i]+ang[i-1])/2;py[i]=py[i-1]+dl*math.cos(am);pz[i]=pz[i-1]-dl*math.sin(am)
    cols=[0,1,2] if cross else [0,2]
    for i in range(seg+1):
        l,r=ex[i];yy=y*math.cos(ang[i])-z*math.sin(ang[i]);zz=z*math.cos(ang[i])+y*math.sin(ang[i])
        for j in cols:
            u=(l,.5,r)[j];dx=(u-.5)*W*sc*wide;uu=1-u if flip else u;ddx=dx
            P.append(np.asarray(o)+y*py[i]+z*pz[i]-y*hh[0]*0+x*dx*math.cos(fold if cross else 0)-zz*abs(dx)*math.sin(fold if cross else 0));U.append((rx+uu*rw,ry+st[i]*rh))
            t=i/seg;C.append((1,g[0]+(g[1]-g[0])*t,phase,fl*min(1,.75*t+abs(dx)/(W*sc)*.6)));N.append(zz+x*np.sign(dx)*math.sin(fold)*.9)
    k=len(cols);I=[]
    for i in range(seg):
        for j in range(k-1): a=i*k+j;I+=[(a,a+1,a+k+1),(a,a+k+1,a+k)]
    N=norm(np.array(N));
    if cn is not None: N=norm(N*.62+np.asarray(cn)*.55)
    acc.add(np.array(P),N,np.array(U),np.array(C),np.array(I))
SP=dict(
 sapin_a=dict(H=28.5,r0=.31,cb=10.2,cr=3.75,dead=(2.0,12.2),wh=.42,nb=(5,7),flare=.42,reps=3,seed=11,sp=.222,L0k=(64,32,16),bsize=.60),
 sapin_b=dict(H=17.2,r0=.145,cb=4.4,cr=2.3,dead=(1.1,5.6),wh=.36,nb=(4,6),flare=.17,reps=1,seed=23,sp=.195,L0k=(40,20,10),bsize=.55),
 sapin_c=dict(H=2.62,r0=.027,cb=.10,cr=.98,seed=37,reps=1,flare=.015))
def trunkpath(c,rg):
    H=c['H'];ph=rg.uniform(0,6.28,4);A=.004*H if H>5 else .012*H
    def f(y): y=np.asarray(y,'f8');t=y/H;return np.stack([A*(np.sin(t*2.6+ph[0])-math.sin(ph[0]))+A*.35*np.sin(t*7+ph[1])*np.minimum(1,t*4),y,A*(np.sin(t*2.2+ph[2])-math.sin(ph[2]))+A*.35*np.sin(t*6+ph[3])*np.minimum(1,t*4)],-1)
    def r(y): t=np.clip(np.asarray(y,'f8')/H,0,1);return c['r0']*(.985*(1-t)**.80*(1-.10*np.exp(-((t-.25)/.2)**2)*0)+.015)
    return f,r
def lobes(c,rg):
    """départs de racines : 5-6 grosses crêtes + crêtes secondaires étroites"""
    n=6 if c['H']>20 else 5;m=n+4;a0=np.sort((np.arange(n)+rg.uniform(-.30,.30,n))/n*2*np.pi);a0=np.r_[a0,rg.uniform(0,2*np.pi,4)]
    return a0,np.r_[rg.uniform(.15,.27,n),rg.uniform(.08,.14,4)],np.r_[rg.uniform(.75,1.75,n),rg.uniform(.3,.7,4)]*c['flare'],np.r_[rg.uniform(.13,.30,n),rg.uniform(.10,.22,4)]*(1 if c['H']>20 else .6)
def rad(c,lb,rf,th,y):
    a0,w,a,h=lb;r=rf(np.maximum(y,0));d=0
    for i in range(len(a0)):
        q=np.angle(np.exp(1j*(th-a0[i]-.25*np.exp(-np.maximum(y,-.5)/.3)*math.sin(i*2.3))));ww=w[i]*(1+1.6*np.clip(y,0,.9));d=d+a[i]*np.exp(-np.abs(q/ww*(1+.25*np.sin(i*1.7)*np.sign(q)))**2.7)*np.exp(-(y+.05)/h[i])*.52
    fl=c['flare']*.28*np.exp(-np.maximum(y,-.4)/.35)
    d=d*(.72+.56*fbm(np.stack([np.cos(th)*1.0,np.asarray(y)*1.2+0*th,np.sin(th)*1.0],-1),3.1,3,c.get('seed',4)))
    return r+np.minimum(d,c['flare']*3.2)+fl
BH=None
def trunk(acc,c,lod,rg0):
    global BH
    rg=np.random.default_rng(c['seed']);f,rf=trunkpath(c,rg);lb=lobes(c,rg);H=c['H'];ks={0:c['L0k'],1:(20,10,10),2:(6,5,4)}[lod]
    if lod==0: sec=[(np.r_[np.arange(-.4,1.0,.045),np.linspace(1.0,2.6,22)[1:]],ks[0]),(np.arange(2.6,min(10,H*.45),.28),ks[1]),(np.linspace(min(10,H*.45),H*.985,34),ks[2])]
    elif lod==1: sec=[(np.r_[-.4,-.15,0,.12,.28,.5,.85,1.4,2.6],ks[0]),(np.linspace(2.6,H*.98,16),ks[1])]
    else: sec=[(np.r_[-.4,.0,.3,1.,H*.3,H*.6,H*.95],ks[0])]
    # v intégré sur une grille commune -> même texture pour tous les LOD
    yy=np.linspace(-.4,H,1500);tq=np.linspace(0,2*np.pi,48,endpoint=False);rm=np.array([rad(c,lb,rf,tq,y).mean() for y in yy]);rm=np.maximum(rm,.5*c['r0']);v=np.r_[0,np.cumsum(np.diff(yy)*c['reps']/(2*np.pi*(rm[1:]+rm[:-1])/2))]
    if lod==0 and BH is None: BH=rd('../../assets/tex/bark_sapin_n.webp')[...,3]
    for j,(ys,k) in enumerate(sec):
        if j: ys=np.r_[sec[j-1][0][-1]-.05,ys[1:]]
        th=np.linspace(0,2*np.pi,k+1);Y,TH=np.meshgrid(ys,th,indexing='ij');R=rad(c,lb,rf,TH,Y);C0=f(np.maximum(Y,0));C0[...,1]=Y;dirv=np.stack([np.cos(TH),0*TH,-np.sin(TH)],-1)
        # inégalités du fût
        lum=(fbm(np.stack([np.cos(TH)*1.5,Y*.9,np.sin(TH)*1.5],-1),1.3,3,c['seed'])-.5)*.10*rf(np.maximum(Y,0));R=R+lum
        P=C0+dirv*R[...,None];U=np.stack([TH/(2*np.pi)*c['reps'],np.interp(Y,yy,v)],-1);N=np.cross(np.gradient(P,axis=1,edge_order=1),np.gradient(P,axis=0));N=-N if (N[...,0]*dirv[...,0]+N[...,2]*dirv[...,2]).mean()<0 else N;N=norm(N);e=norm(N[:,0]+N[:,-1]);N[:,0]=e;N[:,-1]=e
        if lod==0 and j==0:
            h=bilin(BH,np.stack([U[...,0]%1,1-U[...,1]%1],-1));fade=ss(2.6,2.0,Y)*np.where(TH*0+1>0,1,1);dd=(h-.5)*.016*fade*min(1,c['r0']/.2);dd[:,-1]=dd[:,0];P=P+N*dd[...,None]
        side=.5+.5*np.cos(TH-2.2);ns=fbm(P*np.array([.31/c['r0'],1,.31/c['r0']])**.8,2.6,3,5);ms=ss(.56,1.02,(1-ss(.0,1.9,Y))*.75+.35*side+1.55*(ns-.5)+.85*(fbm(P*np.array([1,.30,1]),10,3,51)-.5)+.18*np.clip(N[...,1],0,1)+.15)*.95;ms*=ss(5,1.5,Y)
        ao=.45+.55*ss(-.15,.55,Y);crev=np.clip((R-rad(c,lb,rf,TH+.18,Y)*.5-rad(c,lb,rf,TH-.18,Y)*.5)*6,-.35,.0);ao=np.clip(ao+crev*ss(.9,.1,Y),0,1)
        C=np.stack([ao,.0+.22*(np.maximum(Y,0)/H)**1.6,np.full_like(Y,.5),ms],-1);I=ringidx(len(ys),k);acc.add(P.reshape(-1,3),N.reshape(-1,3),U.reshape(-1,2),C.reshape(-1,4),I)
    return f,rf
def skeleton(c):
    rg=np.random.default_rng(c['seed']+1);f,rf=trunkpath(c,np.random.default_rng(c['seed']));H=c['H'];B=[];y=c['dead'][0];az=rg.uniform(0,6.28)
    while y<H-.25:
        t=(y-c['cb'])/(H-c['cb']);n=int(rg.integers(*c['nb']))+(2 if t<0 else 0);az+=1.1+rg.uniform(-.2,.2)
        for i in range(n+ (2 if t>.0 else 1)):
            inter=i>=n;a=az+(i+rg.uniform(-.22,.22))/n*6.283;yb=y+rg.uniform(-.06,.06) if not inter else y+rg.uniform(.1,c['wh'])
            tt=(yb-c['cb'])/(H-c['cb']);p=np.clip(tt,0,1);R=c['cr']*(1-p)**.72*(.62+.38*ss(0,.16,p))*(1.0+.0*p)+.12
            live=tt>rg.uniform(-.05,.10);cq=np.array([math.cos(a)*.9,yb/(H*.085),math.sin(a)*.9]);irr=float(fbm(cq[None],1.15,2,c['seed']+3)[0]);R*=np.interp(irr,[.22,.40,.62,.80],[.42,.80,1.10,1.34]);L=R*rg.uniform(.70,1.14)*(.55 if inter else 1)
            if live and rg.random()<.09: L*=rg.uniform(.35,.6)
            if live and irr<.30 and rg.random()<.45: continue
            if not live:
                q=rg.random();L=rg.uniform(.03,.22) if q<.24 else (rg.uniform(.3,.9) if q<.55 else rg.uniform(.9,1.9)*min(1,c['cr']/2.6));L*=ss(c['dead'][0]-2.5,c['dead'][0]+3.,yb)*.6+.4
                if rg.random()<.12: continue
            e0=(math.radians(np.interp(p,[0,.35,.75,1],[-14,-4,22,48]))+rg.uniform(-.12,.12)) if live else rg.uniform(-.42,.10)
            n_=9;s=np.linspace(0,1,n_);sag=np.interp(p,[0,.5,1],[.42,.25,.0]) if live else rg.uniform(.05,.55);upt=np.interp(p,[0,.6,1],[.50,.3,.1]) if live else rg.uniform(0,.15);el=e0-sag*s*1.6*(1 if live else L/1.5)+upt*s**2*1.8;az_=a+np.cumsum(rg.normal(0,.045 if live else .10,n_))
            d=np.stack([np.cos(el)*np.cos(az_),np.sin(el),-np.cos(el)*np.sin(az_)],-1);b=f(yb)+d[0]*rf(yb)*.55*np.array([1,0,1]);P=np.concatenate([b[None],b+np.cumsum((d[1:]+d[:-1])/2*(L+rf(yb)*.4)/(n_-1),0)])
            if not live: P=gnarl(P,L,rg)
            rb=min((.0055+.0068*L) if live else (.0036+.0048*min(L,1.6)+rg.uniform(0,.0035)),float(rf(yb))*.55)
            B.append(dict(P=P,L=L,live=bool(live),r=rb,phase=float(rg.random()),t=p,seed=int(rg.integers(1<<30)),y=yb))
        y+=c['wh']*np.interp(t,[0,.7,1],[1,.95,.62])*rg.uniform(.75,1.25)
    return B
def gnarl(P,L,rg):
    """branche morte : coudes aux noeuds annuels, légère ondulation (9 points conservés)"""
    d=np.diff(P,axis=0);n=len(d);k=rg.normal(0,.13,(n,3))*np.array([1,.8,1]);k[0]=0;s=np.linalg.norm(d,axis=1,keepdims=True);q=norm(d+s*(k+.35*np.cumsum(k,0)*.5));return np.concatenate([P[:1],P[0]+np.cumsum(q*s*rg.uniform(.75,1.25,(n,1)),0)])
def fan(acc,b,P,L,lod,ph,G,mo,brk):
    """charpente L0 d'une branche morte : empattement, renflements, bout cassé, ramilles courbes par paires"""
    rg=np.random.default_rng(b['seed']+5);k=5 if b['y']<5 else 4;r=b['r'];rr=r*(1-.60*np.linspace(0,1,9))*(1+rg.uniform(-.07,.16,9));d0=norm(P[1]-P[0]);e=norm(P[8]-P[7])
    if L<.25: tube(acc,np.stack([P[0],P[3],P[8],P[8]+e*r*.7]),[r*2.1,r*1.15,r*.85,r*.12],k,rep=.12,tile=.5,g=G,phase=ph,moss=mo);return []
    q=np.concatenate([P[:1],P[:1]+d0*(L*.035+r*1.4),P[1:]]);w=np.r_[r*2.3,r*1.25,rr[1:]]
    if brk: q=np.concatenate([q,q[-1:]+e*r*.9]);w=np.r_[w,r*.06]
    else: w[-1]=r*.12
    if b['y']>7: q=q[[0,1,3,5,7]+list(range(9,len(q)))];w=w[[0,1,3,5,7]+list(range(9,len(w)))]
    tube(acc,q,w,k,rep=.12,tile=.5,g=G,phase=ph,moss=mo);out=[]
    for _ in range(int(1+L*2.1)):
        t=rg.uniform(.16,.9);p,dr=at(P,t);side=norm(np.cross(dr,[0,1,0])+rg.normal(0,.12,3))
        for sd in (1,-1):
            if rg.random()<.32: continue
            a=math.radians(rg.uniform(36,64));v=norm(dr*math.cos(a)+side*sd*math.sin(a)+[0,rg.uniform(-.35,.12),0]);l=rg.uniform(.10,.46)*min(1,L)*(1.15-.6*t);
            if rg.random()<.25: l*=.35
            c1=norm(v+rg.normal(0,.16,3)+[0,-.10,0]);c2=norm(c1+rg.normal(0,.20,3)+dr*.25);r1=r*(1-.6*t)*rg.uniform(.34,.52);pp=np.stack([p-v*r*.3,p+v*l*.36,p+v*l*.36+c1*l*.34,p+v*l*.36+c1*l*.34+c2*l*.30]);tube(acc,pp,[r1*1.5,r1,r1*.75,r1*(.45 if rg.random()<.5 else .15)],3,rep=.08,tile=.5,g=(G[0]+(G[1]-G[0])*t,G[1]+.08),phase=ph,moss=mo*.6);out.append((pp,v,l))
    return out
def at(P,t): x=t*(len(P)-1);i=min(int(x),len(P)-2);return P[i]+(P[i+1]-P[i])*(x-i),norm(P[i+1]-P[i])
def voxao(leafpts,area,Q,Rmax,H):
    """occlusion du houppier : grille de densité de feuillage, transmittance vers le ciel"""
    cs=max(.28,H/90) if H>5 else .07;lo=np.array([-Rmax-1,-.5,-Rmax-1]);sh=np.ceil((np.array([Rmax+1,H+1,Rmax+1])-lo)/cs).astype(int);G=np.zeros(sh);np.add.at(G,tuple(((leafpts-lo)/cs).astype(int).T),area/cs**3)
    rg=np.random.default_rng(1);D=norm(rg.normal(size=(20,3)));D[:,1]=np.abs(D[:,1])*.85+.12;D=norm(D);o=np.zeros(len(Q))
    for d in D:
        tau=np.zeros(len(Q))
        for s in np.arange(1.,26)*cs*1.05:
            q=((Q+d*s-lo)/cs).astype(int);k=((q>=0)&(q<sh)).all(1);tau[k]+=G[tuple(q[k].T)]*cs
        o+=np.exp(-.42*tau)
    return o/len(D)
def build(nm):
    c=SP[nm];H=c['H'];B=skeleton(c);out=[];leafpts=[];ar=[]
    for lod in (0,1,2):
        bk,lf=Acc(),Acc();f,rf=trunk(bk,c,lod,None);live=[b for b in B if b['live']]
        for b in B:
            rg=np.random.default_rng(b['seed']);P=b['P'];L=b['L'];n=len(P);ph=b['phase'];g0=.10+.22*(b['y']/H)**1.6;ax=np.array([P[-1][0],0,P[-1][2]]);
            if b['live']:
                s=np.linspace(0,1,n);r=b['r']*(1-s)**.8+.0022;G=(g0,.75)
                if lod==0: tube(bk,P[[0,1,2,4,6,8]] if L>.8 else P[[0,3,8]],(r[[0,1,2,4,6,8]] if L>.8 else r[[0,3,8]]),4 if L>1.2 else 3,g=G,phase=ph,moss=.35 if b['t']<.4 else .1)
                elif lod==1 and L>.6: tube(bk,P[[0,3,7]],r[[0,3,7]]*[1,1,.5],3,g=G,phase=ph,moss=.2)
                if lod<2:
                    sp=c['sp']*(1 if lod==0 else 1.42);d0=.16*L+.05;kk=1. if lod==0 else 1.2;j=0
                    y=max(d0,.10)
                    while y<L*.96:
                        t=y/L;p,dr=at(P,t);side=norm(np.cross(dr,[0,1,0]))
                        for sd in (1,-1):
                            q=rg.random(5)
                            if q[0]<.17: continue   # trouées : le ciel perce entre les rameaux
                            l=min(1.0,(.40+.42*(1-t))*min(1,L/1.6+.25))*(.78+.44*q[1])*min(1,(t+.12)/.3)*kk*c['bsize']/.62;a=math.radians(60-24*t+(q[2]-.5)*22);dp=(.10+.55*(1-t)*(1-.6*b['t']))*(.4+1.2*q[3])
                            v=dr*math.cos(a)+side*sd*math.sin(a)-np.array([0,dp,0]);up=np.array([0,1.,0])+side*sd*(.1+.5*(q[4]-.4))+rg.normal(0,.12,3);cn=norm(np.array([p[0]-f(p[1])[0],.55*L+.4,p[2]-f(p[1])[2]]))
                            gg=G[0]+(G[1]-G[0])*t;card(lf,'S0' if q[1]+q[3]<1 else 'S1',p,v,up,l,rg,seg=3 if lod==0 else 2,fold=.16+.34*q[4],bend=.10+.65*q[2],g=(gg,min(1,gg+.35)),phase=(ph+.13*q[4])%1,cn=cn,flip=q[4]<.5,cross=lod==0)
                            if lod==0: leafpts.append(p+norm(v)*l*.5);ar.append(l*l*.55)
                        y+=sp*rg.uniform(.75,1.25)*(1 if L>1 else .8)
                    p,dr=at(P,.80);card(lf,'S0',p,dr,np.array([0,1.,0])+rg.normal(0,.15,3),min(.9,.28+.25*L)*kk,rg,seg=3 if lod==0 else 2,fold=.25,bend=-.1,g=(.7,1),phase=ph,cn=norm(dr+[0,.6,0]),cross=lod==0)
                else:
                    p=P[0];e=P[-1];Lt=L+.16;cn=norm(np.array([e[0]*.8,.9,e[2]*.8]));dr=norm(P[6]-P[0]);w=1.05 if L>1.2 else 1.25
                    card(lf,'S0',p,dr,np.array([0,1.,0])+rg.normal(0,.25,3),Lt,rg,seg=2,bend=.12,g=(g0,.9),phase=ph,cn=cn,flip=rg.random()<.5,cross=False,wide=.74*min(1.12,1.35/Lt+.38))
                    sd=norm(np.cross(dr,[0,1,0]))*(1 if rg.random()<.5 else -1);card(lf,'S1',p-np.array([0,.06*L,0]),dr,sd+np.array([0,rg.uniform(-.1,.7),0])+rg.normal(0,.15,3),Lt*.97,rg,seg=1,g=(g0,.9),phase=ph,cn=cn,cross=False,wide=.42*min(1.12,1.35/Lt+.38))
            else:
                r=b['r']*(1-.62*np.linspace(0,1,n));brk=rg.random()<.75;G=(g0*.6,g0*.6+.25*min(1,L));mo=.25 if rg.random()<.5 else .05
                tw=fan(bk,b,P,L,lod,ph,G,mo,brk) if lod==0 else []
                if lod==0: pass
                elif lod==1:
                    if L>.12: tube(bk,P[[0,5,8]] if L>.7 else P[[0,8]],r[[0,5,8]]*[1.3,1.,.6] if L>.7 else r[[0,8]]*[1.3,.7],3,g=G,phase=ph,moss=mo)
                elif L>1.: tube(bk,P[[0,8]],r[[0,8]]*[1.6,1.2],3,g=G,phase=ph)
                if L>.38:
                    # brindilles fines en cartes, toujours greffées sur du bois : bout de branche, ramilles, puis côtés
                    rg=np.random.default_rng(b['seed']+9);J_=[(at(P,.70)[0],at(P,.70)[1],min(.95,.30+.38*L))]
                    if lod==0: J_+=[(pp[1],norm(pp[2]-pp[0]),l*1.0+.16) for pp,v,l in tw if l>.12 and rg.random()<.75]
                    for _ in range({0:int(.6+L*1.3),1:1 if L>.6 else 0,2:0}[lod]):
                        t=rg.uniform(.18,.62);p,dr=at(P,t);sd=norm(np.cross(dr,[0,1,0]))*(1 if rg.random()<.5 else -1);J_.append((p,dr*.8+sd*.7+[0,rg.uniform(-.4,.1),0],(1-.5*t)*L*rg.uniform(.45,.75)))
                    if lod==2 and L<.9: J_=[]
                    for p,v,l in J_: card(lf,'D0' if rg.random()<.5 else 'D1',p,v,np.array([0,1.,0])+rg.normal(0,.55,3),float(np.clip(l,.22,.95))*[1,1.08,1.35][lod],rg,seg=[2,1,1][lod],bend=rg.uniform(-.1,.45) if lod<2 else 0,g=(G[0],G[1]+.15),phase=ph,cross=False,flip=rg.random()<.5,fl=.35)
        # flèche
        if lod<2:
            for k in range(6 if lod==0 else 4):
                a=k*2.4;q=k/5;p=f(H*(.985-.040*q));sp_=.10+.62*q;card(lf,'T0' if k%2==0 else 'S1',p,np.array([math.cos(a)*sp_*(k>0),1-.45*q,math.sin(a)*sp_*(k>0)]),[math.cos(a),0.2,math.sin(a)],(.42 if k==0 else .34+.45*q)*(1 if H>20 else .8),rg,seg=2,fold=.4,g=(.35,.9),phase=.3,cn=norm(np.array([math.cos(a),.6,math.sin(a)])),cross=lod==0)
        if lod==0: LP=np.array(leafpts);LA=np.array(ar);k=rg.permutation(len(LP))
        for acc,nmx in ((bk,'bark'),(lf,'leaf')):
            m=acc.out(f'{nm}_{nmx}_L{lod}');q=voxao(LP,LA,m['pos'],c['cr']*1.3,H);a=np.clip(.16+.84*q,0,1);m['col'][:,0]=np.clip(m['col'][:,0]*a,0,1);out.append(m)
    finish(nm,c,out,B)
def finish(nm,c,out,B,species='sapin',leaf='leaf_sapin',bark='bark_sapin'):
    meshio.save(f'assets/trees/{nm}.json',out);P=np.concatenate([m['pos'] for m in out if 'L0' in m['name']]);lv=[b for b in B if b['live']] if B else []
    cr=float(np.quantile(np.hypot(*out[1]['pos'][:,[0,2]].T),.97)) if B else .5
    e={nm:dict(file=f'assets/trees/{nm}.json',height=round(float(P[:,1].max()),2),crownRadius=round(cr,2),crownBase=c['cb'],trunkRadius=c['r0'],species=species,barkTex=bark,leafTex=leaf,lod=[[m['name'] for m in out if m['name'].endswith(f'L{l}')] for l in range(3)])}
    os.makedirs(RAW+'meta',exist_ok=True);json.dump(e,open(RAW+f'meta/{nm}.json','w'));o={}
    for n in ('sapin_a','sapin_b','sapin_c','chandelle_a'):
        if os.path.exists(RAW+f'meta/{n}.json'): o.update(json.load(open(RAW+f'meta/{n}.json')))
    json.dump(o,open(ROOT+'/assets/trees/trees_conif.json','w'),indent=1)
    for l in range(3): print(nm,f'L{l}',sum(len(m['idx']) for m in out if m['name'].endswith(f'L{l}')))
def sapling(nm):
    c=SP[nm];H=c['H'];rg=np.random.default_rng(c['seed']);f,rf=trunkpath(c,rg);br=[];y=c['cb'];az=0
    while y<H-.12:
        t=y/H;n=int(rg.integers(5,7)) if t<.85 else 4;az+=.8
        for i in range(n+4):
            inter=i>=n;yb=y+rg.uniform(-.015,.015) if not inter else y+rg.uniform(.04,.22);tt=min(yb/H,1);R=c['cr']*(1-tt)**.78*(.80+.2*ss(0,.12,tt));L=(R*rg.uniform(.78,1.12) if not inter else R*rg.uniform(.30,.62))+.05;a=az+(i+rg.uniform(-.25,.25))/n*6.283
            if yb>H-.08: continue
            e0=math.radians(np.interp(tt,[0,.4,.8,1],[2,14,32,55]))+rg.uniform(-.14,.14);s=np.linspace(0,1,8);el=e0-.55*s*(1-tt)+.5*s**2;az_=a+np.cumsum(rg.normal(0,.05,8));d=np.stack([np.cos(el)*np.cos(az_),np.sin(el),-np.cos(el)*np.sin(az_)],-1);b=f(yb);P=np.concatenate([b[None],b+np.cumsum((d[1:]+d[:-1])/2*L/7,0)]);P[1:]+=np.cumsum(rg.normal(0,.0065*L**.5,(7,3)),0);P[:,1]=np.maximum(P[:,1],.035+.02*np.arange(8)/8);br.append(dict(P=P,L=L,t=tt,phase=float(rg.random()),seed=int(rg.integers(1<<30)),live=True))
        y+=np.interp(t,[0,.6,1],[.20,.27,.24])*rg.uniform(.85,1.15)
    out=[];LP=[];LA=[]
    for lod in (0,1,2):
        bk,lf=Acc(),Acc();ys=[np.r_[-.4,-.1,-.02,0,.03,.08,.2,np.linspace(.35,H-.05,14)],np.r_[-.2,0,.1,np.linspace(.5,H-.05,4)],np.r_[-.1,.8,H-.05]][lod]
        k={0:12,1:5,2:3}[lod];r=rf(np.maximum(ys,0))*(1+.9*np.exp(-np.maximum(ys,-.02)/.03))+.002;P=f(np.maximum(ys,0));P[:,1]=ys;tube(bk,P,r,k,rep=1,tile=.35,g=(0,.45),moss=.4)
        for b in br:
            rg=np.random.default_rng(b['seed']);P=b['P'];L=b['L'];ph=b['phase'];tt=b['t'];s=np.linspace(0,1,8);r=(.0016+.0055*L)*(1-s)**.8+.0011;g0=.05+.4*tt;G=(g0,.8)
            if lod==0: tube(bk,P if L>.35 else P[[0,1,3,5,7]],r*np.r_[1.7,1.1,np.ones(6)] if L>.35 else r[[0,1,3,5,7]],5 if L>.5 else 3,tile=.35,g=G,phase=ph)
            elif lod==1 and L>.4: tube(bk,P[[0,3,7]],r[[0,3,7]],3,tile=.35,g=G,phase=ph)
            if lod<2:
                y=.05+.05*L;stp=.040 if lod==0 else .074
                while y<L*.97:
                    t=y/L;p,dr=at(P,t);side=norm(np.cross(dr,[0,1,0]))
                    for sd in (1,-1):
                        q=rg.random(6);l=min(.31,.07+.62*L*(1-t)*.62+.02)*(.75+.45*q[0])*min(1,.45+t*2.2)*(1 if lod==0 else 1.22);a=math.radians(58-16*t+(q[1]-.5)*20);v=dr*math.cos(a)+side*sd*math.sin(a)+np.array([0,(q[2]-.55)*.45,0]);up=np.array([0,1.,0])+side*sd*(q[3]-.5)*.55+rg.normal(0,.11,3);gg=G[0]+(G[1]-G[0])*t;cell=(['T0','T1','T2','T3'][int(q[4]*4)] if l>.13 else 'T3') if lod==0 else ('S0' if q[4]<.5 else 'S1');cn=norm(np.array([p[0]-0,.35,p[2]])+1e-3)
                        card(lf,cell,p,v,up,max(l,.09),rg,seg=(3 if l>.2 else 2) if lod==0 else 1,fold=.18+.34*q[2],bend=.05+.5*q[5],g=(gg,min(1,gg+.3)),phase=(ph+.2*q[0])%1,cn=cn,flip=q[5]<.5,cross=True,wide=1.05 if lod==0 else 1.2)
                        if lod==0: LP.append(p+norm(v)*l*.5);LA.append(l*l*.42)
                    for _k in range(2 if lod==0 else 1):  # pousses hors du plan : volume et aiguilles vues de face
                        if rg.random()<.12: continue
                        a=rg.uniform(-.5,3.6);u_=np.cross(side,dr);u_=u_ if u_[1]>0 else -u_;v=dr*.85+side*math.cos(a)*.55+u_*math.sin(a)*.65;l=rg.uniform(.09,.20)*min(1,.5+L)*(1 if lod==0 else 1.25);card(lf,['T3','T2','T0','T1'][int(rg.integers(4))],p,v,rg.normal(0,1,3),l,rg,seg=2 if lod==0 else 1,fold=.4,bend=.1,g=(G[0],1),phase=(ph+.1*_k)%1,cn=norm(np.array([p[0],.35,p[2]])+1e-3),cross=True);(LP.append(p+v*l*.5),LA.append(l*l*.4)) if lod==0 else 0
                    y+=stp*rg.uniform(.75,1.25)
                p,dr=at(P,.86);[card(lf,'T0' if k_ else 'T2',p,dr+rg.normal(0,.08,3),np.array([0,1.,0]) if not k_ else side+[0,.3,0],np.clip(.10+.2*L,.1,.3)*(1 if lod==0 else 1.2),rg,seg=3 if lod==0 else 1,fold=.35,bend=-.15,g=(.7,1),phase=ph,cn=norm(dr+[0,.4,0]),cross=True) for k_ in range(2 if lod==0 else 1)]
            else:
                if L<.13: continue
                dr=norm(P[6]-P[0]);cn=norm(np.array([dr[0],.5,dr[2]]));sd=norm(np.cross(dr,[0,1,0]));fl_=rg.random()<.5
                card(lf,'S0' if fl_ else 'S1',P[0],dr,np.array([0,1.,0])+sd*rg.uniform(-.35,.35),(L+.05)*1.03,rg,seg=2 if L>.40 else 1,bend=.15,g=(g0,.9),phase=ph,cn=cn,cross=False,wide=.74,flip=rg.random()<.5)
                if L>.15: card(lf,'S1' if fl_ else 'S0',at(P,.18)[0],dr+[0,.10,0]+sd*rg.uniform(-.25,.25),sd*.8+[0,rg.uniform(-.6,.6),0],L*.84,rg,seg=1,g=(g0,.9),phase=ph,cn=cn,cross=False,wide=.66)
        for k_ in range([4,2,2][lod]):
            a=k_*1.57;card(lf,['T0','T2','T0','T3'][k_],f(H-.24-.03*k_)*[1,1,1],[.12*math.cos(a)*(k_>0),1,.12*math.sin(a)*(k_>0)],[math.cos(a),0,math.sin(a)],.30-.03*k_,rg,seg=[3,1,1][lod],fold=.4,g=(.5,1),phase=.4,cn=norm(np.array([math.cos(a),.5,math.sin(a)])),cross=lod==0)
        if lod==2:   # coeur du houppier : cartes verticales croisées (masque le tronc entre les étages)
            for k_ in range(4): a=k_*.785;y0=[.10,.10,H*.36,H*.36][k_];card(lf,'S0' if k_%2 else 'S1',f(y0),[0,1,0],[math.cos(a),0,math.sin(a)],H*.52,rg,seg=2,g=(.05,.35),phase=.2+.2*k_,cn=np.array([math.cos(a),.4,math.sin(a)]),cross=False,wide=[.72,.72,.5,.5][k_])
        if lod==0: LP=np.array(LP);LA=np.array(LA)
        for acc,nmx in ((bk,'bark'),(lf,'leaf')):
            m=acc.out(f'{nm}_{nmx}_L{lod}');q=voxao(LP,LA*.55,m['pos'],c['cr']*1.3,H);m['col'][:,0]=np.clip(.22+.95*q,0,1);out.append(m)
    finish(nm,c,out,br)
def snag(nm):
    c=dict(H=7.9,r0=.215,flare=.27,reps=1,seed=71,cb=0.,cr=1.);H=c['H'];TX=rd('../../assets/tex/bark_chandelle_n.webp')[...,3];rg=np.random.default_rng(c['seed']);f0,rf0=trunkpath(dict(c,H=30),rg);lb=lobes(dict(c,H=30),np.random.default_rng(9));tilt=lambda y:np.stack([.035*y+.0035*y**2,0*y,.012*y],-1)
    f=lambda y:f0(np.asarray(y,'f8'))+tilt(np.asarray(y,'f8'));rf=lambda y:c['r0']*(1-.055*np.maximum(np.asarray(y,'f8'),0))
    ang=np.linspace(0,2*np.pi,721);jag=(.95*np.exp(-(np.angle(np.exp(1j*(ang-1.1)))/.62)**2)+.45*np.exp(-(np.angle(np.exp(1j*(ang-3.6)))/.35)**2));ci=np.stack([np.cos(ang),0*ang,np.sin(ang)],-1);jag=jag*(.75+.5*fbm(ci,9,2,3))+.42*(fbm(ci,16,3,4)-.4)+.10*(vnoise(ci,60,5)-.5);top=H-1.35+np.clip(jag,-.1,1.35)
    U=lambda th,y:np.stack([th/(2*np.pi)+.37*y/2.0+.21,y/2.0],-1);tex=lambda uv:bilin(TX,np.stack([uv[...,0]%1,1-uv[...,1]%1],-1));LOD=[(80,150),(20,18),(7,6)];out=[];WU=lambda t:.385+.17*np.abs(((t*2)%2)-1)
    pl=np.random.default_rng(5);plates=[]
    for _ in range(4000):
        th=pl.uniform(0,6.28);y=pl.uniform(.5,6.3);a=tex(U(np.array([th]),np.array([y])))[0];w=pl.uniform(.10,.24);h=pl.uniform(.16,.5);e=[tex(U(np.array([th+sd*w/rf(y)]),np.array([y])))[0] for sd in (1,-1)]
        if a>.6 and min(e)<.4 and all(abs(y-q['y'])>.22 or abs(np.angle(np.exp(1j*(th-q['th']))))>.9 for q in plates): plates.append(dict(th=th,y=y,w=w,h=h,sd=1 if e[0]<e[1] else -1,c=pl.uniform(.012,.06)))
        if len(plates)>=18: break
    br=[]
    for i in range(17):
        y=pl.uniform(1.6,6.4);a=pl.uniform(0,6.28);L=pl.choice([.06,.12,.25,.7,1.3])*pl.uniform(.7,1.2);e=pl.uniform(-.35,.25);s_=np.linspace(0,1,7);az=a+np.cumsum(pl.normal(0,.10,7));el=e-.25*s_*L;d=np.stack([np.cos(el)*np.cos(az),np.sin(el),-np.cos(el)*np.sin(az)],-1);b=f(y)+d[0]*rf(y)*.7*np.array([1,0,1]);P_=np.concatenate([b[None],b+np.cumsum((d[1:]+d[:-1])/2*(L+rf(y)*.3)/6,0)]);P_=gnarl(gnarl(P_,L,pl),L,pl);br.append(dict(P=P_,L=L,r=.013+.014*min(L,1)+pl.uniform(0,.008),phase=float(pl.random()),y=y,seed=int(pl.integers(1<<30)),live=False))
    for lod,(k,n) in enumerate(LOD):
        A=Acc();th=np.linspace(0,2*np.pi,k+1);s_=np.linspace(0,1,n+1);s_=np.r_[-.4,-.2,s_*1.] if lod<2 else np.r_[-.4,s_];S_,TH=np.meshgrid(s_,th,indexing='ij');hT=np.interp(TH,ang,top);hT[:,-1]=hT[:,0];y0=H-1.35-.6;Y=np.where(S_<0,S_,np.where(S_*H<y0,S_*H,y0+(hT-y0)*np.clip((S_*H-y0)/(H-y0),0,1)));base=rad(dict(c,H=30),lb,lambda y:rf(y),TH,Y);uv=U(TH,Y);m=ss(.38,.58,tex(uv));R=base+lum_(TH,Y)*.02;m[:,-1]=m[:,0]
        if lod<2: R=R-.016*(1-m)
        D=np.stack([np.cos(TH),0*TH,-np.sin(TH)],-1);C0=f(np.maximum(Y,0));C0[...,1]=Y;P=C0+D*R[...,None];P0=C0+D*(R+(.016*(1-m) if lod<2 else 0))[...,None];Ng=lambda P:(lambda N:norm(N*np.sign((N*D).sum(-1).mean())))(np.cross(np.gradient(P,axis=1),np.gradient(P,axis=0)));N=norm(Ng(P0)*.7+Ng(P)*.3);e=norm(N[:,0]+N[:,-1]);N[:,0]=e;N[:,-1]=e
        ns=fbm(P,2.6,3,5);side=.5+.5*np.cos(TH-2.);ms=ss(.55,.95,(1-ss(.0,1.7,Y))*.85+.35*side+1.25*(ns-.5)+.85*(fbm(P*np.array([1,.30,1]),10,3,51)-.5)+.12)*.95;ao=(.4+.6*ss(-.1,.5,Y));C=np.stack([ao,.12*(np.maximum(Y,0)/H)**1.5,0*Y+.5,ms],-1);r_=lambda a,q:a.reshape(-1,q);A.add(r_(P,3),r_(N,3),r_(uv,2),r_(C,4),ringidx(len(s_),k))
        # cavité intérieure
        q=np.linspace(0,1,[7,3,2][lod]);Q,TH2=np.meshgrid(q,th,indexing='ij');h2=np.interp(TH2,ang,top);h2[:,-1]=h2[:,0];Yi=h2-(h2-(H-1.35-.45))*Q;Ro=np.broadcast_to(R[-1],Q.shape);Ri=Ro*(1-.30*np.minimum(Q*3.5,1)-.70*np.clip((Q-.80)/.20,0,1))*(1+.10*(fbm(np.stack([np.cos(TH2)*3,Yi*.8,np.sin(TH2)*3],-1),3,3,8)-.5)*np.minimum(Q*6,1));Ri[:,-1]=Ri[:,0];Di=np.stack([np.cos(TH2),0*TH2,-np.sin(TH2)],-1);Ci=f(Yi);Ci[...,1]=Yi;Pi=Ci+Di*Ri[...,None];Ni=norm(-Di+np.array([0,.25,0]))
        I=ringidx(len(q),k);A.add(r_(Pi,3),r_(Ni,3),np.stack([WU(TH2/np.pi*2),Yi/2],-1).reshape(-1,2),np.stack([1-.75*np.minimum(Q*1.3,1),0*Q+.1,0*Q+.5,.35*Q],-1).reshape(-1,4),I)
        if lod<2:
            g2=np.random.default_rng(3)
            for i in range(46 if lod==0 else 8):
                t=g2.uniform(0,6.28);h=np.interp(t,ang,top);L=g2.uniform(.07,.20)*(1+.8*(h>H-.7));d=np.array([np.cos(t),0,-np.sin(t)]);b=f(h)*[1,0,1]+[0,h-.22,0]+d*float(rf(h))*g2.uniform(.80,.93);v=norm(np.array([0,1,0])+d*g2.uniform(-.1,.22)+g2.normal(0,.06,3));w=g2.uniform(.008,.026);PP=np.stack([b,b+v*(.2+L*.45),b+v*(L+.22)+g2.normal(0,.012,3)]);tube(A,PP,[w,w*.6,.0012],4,rep=.05,u0=g2.uniform(.38,.52),tile=2.,g=(.1,.1),moss=0)
            for p_ in plates[:26 if lod==0 else 10]:
                nu,nv=(7,8) if lod==0 else (3,3);a,b=np.meshgrid(np.linspace(0,1,nu),np.linspace(0,1,nv));w=p_['w'];sd=p_['sd'];rr=float(rf(p_['y']))+(rad(dict(c,H=30),lb,rf,np.array([p_['th']]),np.array([p_['y']]))[0]-float(rf(p_['y'])));je=.16*(fbm(np.stack([a*2+p_['th'],b*3,0*a],-1),3,3,2)-.5);pf_=(.30+.70*np.sin(np.pi*np.clip(b*.9+.05,0,1))**.7)*(.72+.75*vnoise(np.stack([b*5+p_['th']*9,0*b,0*b],-1),1,6));t=p_['th']+sd*(a*pf_-.40)*w/rr;y=p_['y']+((b-.5)*(1-.35*a)+.22*a*(vnoise(np.stack([a*4,b*2+p_['th']*7,0*b],-1),1,9)-.5))*p_['h'];cu=p_['c']*(a**1.8)*(.35+.9*b);r1=rr+.004+cu;d=np.stack([np.cos(t),0*t,-np.sin(t)],-1);c0=f(y);c0[...,1]=y;pf=c0+d*r1[...,None];uvv=U(p_['th']+(t-p_['th'])*.9,y);nn=np.cross(np.gradient(pf,axis=1),np.gradient(pf,axis=0));nn=norm(nn*np.sign((nn*d).sum(-1).mean()));i0=(np.arange(nv-1)[:,None]*nu+np.arange(nu-1)).ravel();qd=np.concatenate([np.stack([i0,i0+1,i0+nu+1],1),np.stack([i0,i0+nu+1,i0+nu],1)]);cc=np.stack([0*a+.95,0*a+.05,0*a+.5,0*a+.12],-1)
                if sd<0: qd=qd[:,::-1]
                A.add(r_(pf,3),r_(nn,3),r_(uvv,2),r_(cc,4),qd);th_=.007*np.sin(np.pi*np.clip(a*.92+.04,0,1))*np.sin(np.pi*np.clip(b*.94+.03,0,1));cc=cc.copy();cc[...,0]=.42;uw=uvv.copy();uw[...,0]=.40+.1*a;A.add(r_(pf-nn*th_[...,None],3),r_(-nn,3),r_(uw,2),r_(cc,4),qd[:,::-1])
            for i,(t,y,w) in enumerate(((2.1,1.35,.085),(2.35,1.95,.060),(1.75,2.5,.048),(5.2,3.1,.07),(2.2,3.6,.05))):   # amadouviers
                a,b=np.meshgrid(np.linspace(-1,1,13 if lod==0 else 6),np.linspace(0,1,9 if lod==0 else 4));an=a*np.pi/2;pr=np.array([[0,.62],[.45,.55],[.82,.30],[1.,.05],[1.02,-.10],[.93,-.20],[.6,-.17],[.25,-.12],[0,-.12]]);rx=np.interp(b,np.linspace(0,1,9),pr[:,0]);yy=np.interp(b,np.linspace(0,1,9),pr[:,1])+.035*np.sin(rx*22);d0=np.array([np.cos(t),0,-np.sin(t)]);sx=np.cross([0,1,0],d0);rr=float(rad(dict(c,H=30),lb,rf,np.array([t]),np.array([y]))[0])-.012;q0=f(y)*[1,0,1]+[0,y,0]+d0*rr;p=q0+(d0*(np.cos(an)*rx*w*1.05)[...,None]+sx*(np.sin(an)*rx*w*1.15)[...,None]+np.array([0,1,0])*(yy*w*1.2)[...,None]);nn=np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0));cen=q0+d0*w*.4;nn=norm(nn*np.sign((nn*(p-cen)).sum(-1).mean()));nv,nu=a.shape;i0=(np.arange(nv-1)[:,None]*nu+np.arange(nu-1)).ravel();qd=np.concatenate([np.stack([i0,i0+1,i0+nu+1],1),np.stack([i0,i0+nu+1,i0+nu],1)]);fv=r_(p,3);fn=np.cross(fv[qd[:,1]]-fv[qd[:,0]],fv[qd[:,2]]-fv[qd[:,0]]);
                if (fn*(fv[qd].mean(1)-cen)).sum()<0: qd=qd[:,::-1]
                A.add(fv,r_(nn,3),np.stack([.44+.05*a,y/2+.03*yy],-1).reshape(-1,2),np.stack([np.where(yy<-.1,.55,1.),0*a,0*a+.5,0*a],-1).reshape(-1,4),qd)
        for b in br:
            g2=np.random.default_rng(b['seed']);r=b['r']*(1-.55*np.linspace(0,1,7))*np.r_[2.1,1.25,.95,1.08,.92,1.05,.80]
            if lod==0:
                tube(A,b['P'],r,7,rep=.17,u0=.385,tile=2.,g=(.05,.2),phase=b['phase'],moss=.45)
                e=b['P'][-1];v=norm(e-b['P'][-2]);[tube(A,np.stack([e-v*.02+g2.normal(0,r[-1]*.45,3),e+v*g2.uniform(.012,.05)*min(1,r[-1]/.008)+g2.normal(0,.003,3)]),[r[-1]*.55,.001],3,rep=.04,u0=.42,tile=2.,g=(.2,.2)) for _ in range(5)]
                if b['L']>.6:
                    for _ in range(4): t=g2.uniform(.3,.9);p,dr=at(b['P'],t);v=norm(dr*.6+g2.normal(0,.6,3));l=g2.uniform(.1,.45);w2=norm(v+g2.normal(0,.28,3)+[0,-.1,0]);w3=norm(w2+g2.normal(0,.3,3));tube(A,np.stack([p-v*b['r']*.4,p+v*l*.35,p+v*l*.35+w2*l*.35,p+v*l*.35+w2*l*.35+w3*l*.3]),[b['r']*.62,b['r']*.36,b['r']*.27,b['r']*.10],4,rep=.12,u0=.40,tile=2.,g=(.12,.3),phase=b['phase'],moss=.2)
            elif lod==1: tube(A,b['P'][[0,3,6]],r[[0,3,6]],4,rep=.17,u0=.385,tile=2.,g=(.05,.2),phase=b['phase'],moss=.45)
            elif b['L']>.5: tube(A,b['P'][[0,6]],r[[0,6]]*1.2,3,rep=.17,u0=.385,tile=2.,g=(.05,.2),phase=b['phase'],moss=.45)
        out.append(A.out(f'{nm}_bark_L{lod}'))
    P0=out[0]['pos'];finish(nm,dict(c,cb=0.),out,None,species='chandelle',leaf=None,bark='bark_chandelle')
def lum_(TH,Y): return 2*(fbm(np.stack([np.cos(TH)*1.5,Y*.9,np.sin(TH)*1.5],-1),1.6,3,12)-.5)
if __name__=='__main__':
    for n in sys.argv[1:]: {'sapin_c':sapling,'chandelle_a':snag}.get(n,build)(n)
