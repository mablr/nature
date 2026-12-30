"""Accessoires : troncs couchés, souches, branches, rochers. python3 tools/conif_props.py nom[,nom]  (raw/conif -> assets/props + assets/tex)"""
import sys,os,glob,json;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from conif_lib import *
import conif_glb as G,meshio
def rot(ax,deg):
    a=np.radians(deg);c,s=np.cos(a),np.sin(a);i,j={'x':(1,2),'y':(2,0),'z':(0,1)}[ax];R=np.eye(3);R[i,i]=c;R[j,j]=c;R[i,j]=-s;R[j,i]=s;return R
MOSS=np.array([.031,.041,.0125]);MOSS2=np.array([.064,.074,.0235]);DEAD=np.array([.050,.036,.018])
C={}
def rock(set_,name,size,y,m,res,sat=.35,gain=1.,R=None,sink=.1,extra=0.,tint=(1.,1.,1.),flat=1.): return dict(src=set_,mesh=name,size=size,yaw=y,R=R,moss=m,res=res,sat=sat,gain=gain,sink=sink,tint=tint,n=(12000,1500,250),kind='rock',flat=flat,extra=extra)
C['rocher_a']=rock('rock_moss_set_02','rock11',1.60,20,.62,2048,gain=1.0,sink=.16,extra=.13)
C['rocher_b']=rock('rock_moss_set_02','rock13',1.15,130,.5,2048,sink=.2,gain=.95,tint=(1.03,1.,.96))
C['rocher_c']=rock('rock_moss_set_01','rock05',.72,60,.68,1024,sat=.22,gain=.9,sink=.22)
C['rocher_d']=rock('rock_moss_set_02','rock09',.36,0,.35,1024,sink=.14,gain=.9)
C['tronc_couche_a']=dict(src='dead_tree_trunk',mesh='',kind='log',S=(1.86,1.62,1.62),moss=.55,res=2048,n=(14000,1600,260),sink=.10,gain=1.15,sat=.62)
C['tronc_couche_b']=dict(src='dead_tree_trunk_02',mesh='',kind='log',S=(.78,.72,.72),moss=.52,res=2048,n=(14000,1600,260),sink=.06,gain=.72,sat=.5)
C['souche_a']=dict(src='tree_stump_01',mesh='',kind='stump',S=(1.10,1.75,1.10),r0=.31,k=1.9,y0=.02,moss=.50,res=2048,n=(13000,1600,260),gain=.62,sat=.6)
C['souche_b']=dict(src='proc',mesh='',kind='cut',S=(1,1,1),moss=.50,res=2048,n=(13000,1600,260),gain=1.,sat=1.)
for a,s,mm in (('a',1.5,.36),('b',1.15,.40),('c',.85,.42)): C['branche_'+a]=dict(src='dry_branches_medium_01',mesh='_'+a,kind='branch',S=(s,s,s),moss=mm,res=1024 if a!='a' else 2048,n=(3000,900,380),gain=.62,sat=.75,ty=.46 if a=='a' else .8,sq=.24 if a=='a' else .03)
def fill(a,m,flat=False):
    from scipy.ndimage import gaussian_filter as GF,distance_transform_edt as E
    d=dilate(a,m);f=ss(3,14,E(~m))[...,None];w=m.astype('f4');b=np.zeros_like(a);t=np.full(m.shape,1e-9,'f4')
    for s in (12,48,160):
        k=GF(w,s);g=np.stack([GF(a[...,c]*w,s) for c in range(a.shape[-1])],-1);q=(1-ss(0,.05,t));b=b+g*q[...,None];t=t+k*q
    b=np.where(t[...,None]>1e-6,b/t[...,None],a[m].mean(0))
    if flat: b=b*0+.5
    return d*(1-f)+b*f
def mossmask(P,N,amt,seed,scale=1.,cav=0,extra=0):
    up=N[...,1];n=fbm(P,2.2/scale,3,seed)-.5;f=fbm(P,14/scale,3,seed+5)-.5
    v=up*.62+n*1.15+f*.55+cav+extra;v=v+(vnoise(P,95/scale,seed+3)-.5)*.16;t=.95-amt*1.25
    return ss(t-.07,t+.09,v)
def cutstump(W,seed=4):
    """souche sciée ancienne : flanc cylindrique + départs de racines, plateau pourri. UV : flanc v image .36..1 (bas en bas), plateau disque dans le coin haut gauche"""
    from conif_trees import lobes,rad
    cc=dict(H=30,flare=.17,r0=.27,seed=seed);gr=np.random.default_rng(seed+3);na=6;a0=(np.arange(na)+gr.uniform(-.33,.33,na))/na*2*np.pi;lb=(np.r_[a0,gr.uniform(0,6.28,5)],np.r_[gr.uniform(.17,.30,na),gr.uniform(.07,.13,5)],np.r_[gr.uniform(.30,.85,na),gr.uniform(.05,.12,5)],np.r_[gr.uniform(.075,.15,na),gr.uniform(.2,.5,5)]);rf=lambda y:.262-.035*np.clip(y,0,1);K=220;R_=150
    th=np.linspace(0,2*np.pi,K+1);ci=np.stack([np.cos(th),0*th,np.sin(th)],-1);rim=.46+.030*np.cos(th-1)+.022*(fbm(ci,2.2,3,2)-.5)+.022*(vnoise(ci,22,3)-.5);notch=np.exp(-(np.angle(np.exp(1j*(th-4.2)))/.38)**2);rim-=.13*notch;rim[-1]=rim[0]
    s=np.linspace(0,1,R_);S,TH=np.meshgrid(s,th,indexing='ij');Y=-.24+(np.broadcast_to(rim,S.shape)+.24)*S;R=rad(cc,lb,rf,TH,Y);ct=np.stack([np.cos(TH),Y*1.2,np.sin(TH)],-1);R=R*(1+.05*np.cos(2*TH+.6)+.16*(fbm(ct,2.2,4,6)-.5)+.05*(fbm(ct*np.array([1,.35,1]),9,3,61)-.5));R-=.025*ss(.93,1.,S)+.05*notch*ss(.3,.45,Y);R[:,-1]=R[:,0]
    P1=np.stack([np.cos(TH)*R,Y,-np.sin(TH)*R],-1).reshape(-1,3);U1=np.stack([TH/(2*np.pi)*.998+.001,1-.63*S-.001],-1).reshape(-1,2);i=(np.arange(R_-1)[:,None]*(K+1)+np.arange(K)).ravel();I1=np.concatenate([np.stack([i,i+1,i+K+2],1),np.stack([i,i+K+2,i+K+1],1)])
    q=np.linspace(1,0,60);Q,T2=np.meshgrid(q,th,indexing='ij');Re=np.broadcast_to(R[-1],Q.shape);x=np.cos(T2)*Re*Q;z=-np.sin(T2)*Re*Q;pp=np.stack([x,0*x,z],-1);hc=np.broadcast_to(rim,Q.shape)*Q**2+(1-Q**2)*(.452+.10*x-.05*z);rot_=ss(.62,.30,np.hypot(x+.05,z-.03)/.20+1.3*(fbm(pp,9,3,7)-.5));hc=hc-.060*rot_*(.5+fbm(pp,16,3,9))-.012*fbm(pp,40,3,8)*ss(1,.94,Q)-.005*np.abs(np.sin(np.arctan2(z,x)*3.5+fbm(pp,8,2,3)*4))**14*Q
    P2=np.stack([x,hc,z],-1);P2[0]=P1.reshape(R_,K+1,3)[-1];P2=P2.reshape(-1,3);U2=np.stack([.175+x/.80*.42,.175+z/.80*.42],-1).reshape(-1,2);i=(np.arange(59)[:,None]*(K+1)+np.arange(K)).ravel();I2=np.concatenate([np.stack([i,i+1,i+K+2],1),np.stack([i,i+K+2,i+K+1],1)])+len(P1)
    P=np.concatenate([P1,P2]);U=np.concatenate([U1,U2]);I=np.concatenate([I1,I2]);ar=np.linalg.norm(np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]),axis=1);I=I[ar>1e-12]
    # albédo / normale
    yy,xx=np.mgrid[0:W,0:W]/W;bk=lin(rd('fir_sapling/textures/fir_sapling_branches_diff_2k.jpg')[...,:3]);bn=rd('fir_sapling/textures/fir_sapling_branches_nor_gl_2k.jpg')[...,:3]*2-1;uvb=np.stack([xx*3,yy/.63*.71/.60],-1);A=bilin(bk,uvb)*np.array([.95,.90,.84]);N=bilin(bn,uvb)
    ang=xx*2*np.pi;ph=np.interp((1-yy)/.63,[0,1],[-.24,.47]);p3=np.stack([np.cos(ang)*.3,ph,np.sin(ang)*.3],-1)
    # écorce tombée par plaques -> bois décomposé fibreux
    wd=lin(rd('dead_tree_trunk/textures/dead_tree_trunk_diff_2k.jpg')[880:1990,50:810,:3]);wn_=rd('dead_tree_trunk/textures/dead_tree_trunk_nor_gl_2k.jpg')[880:1990,50:810,:3]*2-1;mir=lambda t:np.abs((t%2)-1);uw=np.stack([mir(xx*4)*.98+.01,mir(ph/.9)*.98+.01],-1);b=ss(.52,.55,fbm(p3,4.5,4,21)+.10*ss(.2,.45,ph));bw=b[...,None];A=A*(1-bw)+bw*bilin(wd,uw,False)*np.array([1.0,.98,.95]);N=N*(1-bw)+bw*bilin(wn_,uw,False);ed=ss(.0,.5,b)*ss(1,.5,b);A*=(1-.55*ed)[...,None]
    d=yy<.355;px=(xx-.175)/.42*.8;pz=(yy-.175)/.42*.8;r=np.hypot(px+.012,pz-.01);pv=np.stack([px,0*px,pz],-1);rr=r+.012*(fbm(pv,7,3,31)-.5);ring=.5+.5*np.sin(rr*2*np.pi/.0042+3*fbm(pv,5,2,32));an=np.arctan2(pz,px);ray=vnoise(np.stack([an*26,r*9,0*r],-1),1,33);ck=ss(.08,.0,np.abs(np.sin(an*2.5+1.2*fbm(pv,6,2,34)))*(r+.03)*8)*ss(.015,.06,r)
    top=np.array([.125,.092,.060])*(.45+.5*ring+.45*ray)[...,None]*(.6+.8*fbm(pv,14,3,35))[...,None];roti=ss(.55,.2,r/.24+.9*(fbm(pv,9,3,7)-.5))[...,None];top=top*(1-roti)+roti*np.array([.060,.030,.016])*(.4+1.2*fbm(pv,55,3,36))[...,None];top*=(1-.75*ck)[...,None];hh=ring*.0006+ray*.0012-ck*.006+.004*fbm(pv,90,2,37)*(.3+roti[...,0]);mp=.8/.42/W;gy,gx=np.gradient(hh,mp);nt=norm(np.stack([-gx,gy,np.ones_like(gx)],-1));A[d]=top[d];N[d]=nt[d]
    return P,U,I,A.astype('f4'),N.astype('f4')
def charts(n,I):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(I)*2),(np.r_[I[:,0],I[:,1]],np.r_[I[:,1],I[:,2]])),(n,n)))[1]
def fixcharts(Lj,Pd,uv,lab):
    """LOD : un triangle à cheval sur plusieurs îlots UV est rattaché en entier à l'îlot dominant (sinon : traînées de texture)"""
    from scipy.spatial import cKDTree
    R=Lj.copy();l=lab[Lj];bad=np.nonzero((l[:,0]!=l[:,1])|(l[:,1]!=l[:,2]))[0]
    if len(bad):
        T=cKDTree(Pd);cen=Pd[Lj[bad]].mean(1);q=T.query(cen,k=12)[1];sub={}
        for t,qq in zip(bad,q):
            v,c=np.unique(lab[qq],return_counts=True);b=v[np.argmax(c+.5*np.isin(v,l[list(bad).index(t)] if False else lab[Lj[t]]))]
            if b not in sub: ix=np.nonzero(lab==b)[0];sub[b]=(ix,cKDTree(Pd[ix]))
            ix,k=sub[b]
            for j in range(3):
                if lab[Lj[t,j]]!=b: R[t,j]=ix[k.query(Pd[Lj[t,j]])[1]]
    u,inv=np.unique(np.stack([Lj.ravel(),R.ravel()],1),axis=0,return_inverse=True);return inv.reshape(-1,3),Pd[u[:,0]],uv[u[:,1]],len(bad)
def build(nm):
    if C[nm]['src']=='proc': return build2(nm,*cutstump(C[nm]['res']))
    c=C[nm];src=c['src'];M=[m for m in G.load(f'{RAW}{src}/{src}.gltf') if m['name'].endswith(c['mesh'])];assert len(M)==1,[m['name'] for m in M]
    m=M[0];P=m['pos'].astype('f8');uv=m['uv'].copy();I=m['idx'];k=c['kind'];seed=sum(map(ord,nm));T=sorted(glob.glob(f'{RAW}{src}/textures/*'));tx=lambda s:[t for t in T if s in os.path.basename(t)]
    box=None;W=c['res']
    if k=='rock':
        lo=uv.min(0);sz=max((uv.max(0)-lo).max(),1e-3);px=4096
        a=np.floor(lo*px)/px;sz=np.ceil(sz*px)/px;box=tuple(int(round(v*px)) for v in (a[0],a[1],a[0]+sz,a[1]+sz));uv=(uv-a)/sz
    tex=lambda s:rd(tx(s)[0],W,box)
    alb=lin(tex('_diff_')[...,:3]);nm0=tex('_nor_gl_')[...,:3]*2-1
    if tx('_arm_'): arm=tex('_arm_');ao0,ro0=arm[...,0],arm[...,1]
    else: ro0=tex('_rough_');ro0=ro0 if ro0.ndim==2 else ro0[...,0];ao0=np.ones((W,W),'f4')
    build2(nm,P,uv,I,alb,nm0,ao0,ro0)
def build2(nm,P,uv,I,alb,nm0,ao0=None,ro0=None):
    c=C[nm];k=c['kind'];W=c['res'];seed=sum(map(ord,nm));ao0=np.ones((W,W),'f4') if ao0 is None else ao0;ro0=np.full((W,W),.85,'f4') if ro0 is None else ro0
    # --- mise en place
    c0=(P.max(0)+P.min(0))/2
    if k=='rock':
        P=(P-c0)@rot('y',c['yaw']).T;s=c['size']/max(np.ptp(P[:,0]),np.ptp(P[:,2]));P*=s;
        # enfoncé jusqu'à sa section la plus large pour qu'il ne paraisse pas posé en équilibre
        from scipy.spatial import ConvexHull
        ys=np.linspace(P[:,1].min(),P[:,1].max(),26);ar=np.array([ConvexHull(P[np.abs(P[:,1]-y)<np.ptp(P[:,1])*.05][:,[0,2]]).volume if (np.abs(P[:,1]-y)<np.ptp(P[:,1])*.05).sum()>20 else 0 for y in ys]);yw=ys[np.argmax(ar>=.90*ar.max())]
        P[:,1]-=max(yw,np.quantile(P[:,1],.02)+c['sink']*np.ptp(P[:,1]))+c['extra'];print('section large y',round(float(yw),3))
    elif k=='log':
        P=(P-c0)*np.array(c['S']);
        if nm=='tronc_couche_b': P=P@rot('z',-3.).T
        # redresse la courbure pour qu'il repose au sol
        x=P[:,0];bins=np.linspace(x.min(),x.max(),14);bot=np.array([np.quantile(P[(x>=a)&(x<=b),1],.03) for a,b in zip(bins[:-1],bins[1:])]);cc=np.polyfit((bins[1:]+bins[:-1])/2,bot,3);P[:,1]-=np.polyval(cc,x)*(.85 if nm.endswith('a') else .7);P[:,1]-=np.quantile(P[:,1],.03)+c['sink']
        P[:,2]-=np.median(P[:,2])
    elif k=='stump':
        P[:,1]*=1;top=P[P[:,1]>np.quantile(P[:,1],.93)];P-=np.array([top[:,0].mean(),0,top[:,2].mean()]);P*=np.array(c['S']);r=np.hypot(P[:,0],P[:,2]);th=np.arctan2(P[:,2],P[:,0])
        A0=np.array([.25,1.35,2.2,3.35,4.45,5.5]);AW=np.array([.24,.16,.26,.20,.28,.17]);AL=np.array([1.,.65,.9,1.,.75,.85]);lob=sum(l*np.exp(-np.abs(np.angle(np.exp(1j*(th-a-.35*(r-.3)*np.sin(3*a))))/w)**2.4) for a,w,l in zip(A0,AW,AL));lob=lob*(.8+.4*fbm(P,5,2,3));d=np.maximum(0,r-c['r0']*(.94+.22*lob));P[:,1]-=c['k']*d**1.25/(.30+1.75*lob);P[:,1]-=c['y0'];I=I[P[I][...,1].max(1)>-.24];I,(P,uv)=compact(I,P,uv)
        _,iv=np.unique(np.round(P*1e5).astype('i8'),axis=0,return_inverse=True);iv=iv.ravel();nb=iv.max()+1;E_=iv[np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]])];dg=np.maximum(np.bincount(E_.ravel(),minlength=nb),1)[:,None];Q=np.zeros((nb,3));Q[iv]=P;wf=ss(.42,.24,Q[:,1:2])
        for _ in range(14): Z=np.zeros_like(Q);np.add.at(Z,E_[:,0],Q[E_[:,1]]);np.add.at(Z,E_[:,1],Q[E_[:,0]]);Q=Q+(Z/dg-Q)*.6*wf
        P=Q[iv]
    elif k=='branch':
        P=(P-c0)*np.array(c['S']);w_,V_=np.linalg.eigh(np.cov(P.T));V_=V_[:,::-1];V_[:,2]*=np.sign(np.linalg.det(V_));V_=V_[:,[0,2,1]]*np.array([1,1,-1]);V_=V_*np.array([1,1,np.sign(np.linalg.det(V_))]);P=P@V_
        # pose d'équilibre : face de l'enveloppe convexe donnant le centre de gravité le plus bas, puis branche tassée dans la litière
        from scipy.spatial import ConvexHull
        h=ConvexHull(P);cg=P[h.vertices].mean(0)*.3+P.mean(0)*.7;q=h.equations;hh=-(q[:,:3]@cg+q[:,3])+.6*np.abs(q[:,0]);nn=-q[np.argmin(hh),:3];ax=norm(np.array([1.,0,0])-nn*nn[0]);P=P@np.stack([ax,nn,np.cross(ax,nn)],1);P[:,1]-=P[:,1].min();yv=np.quantile(P[:,1],.90);P[:,1]=np.where(P[:,1]<yv,P[:,1]*c.get('ty',.70),yv*c.get('ty',.70)+(P[:,1]-yv)*.85);P[:,1]-=np.quantile(P[:,1],c.get('sq',.16));print('hauteur',P[:,1].min().round(3),P[:,1].max().round(3))
    # --- haute définition + mousse en relief
    P,uv,I=subdiv_to(P,uv,I,150000 if k!='branch' else 90000)
    N=vnormals(P,I);T1,B1=tangents(P,uv,I)
    Ls=np.ptp(P,axis=0).max();sc={'rock':np.clip(Ls/1.3,.35,1.),'log':.8,'stump':.7,'cut':.6,'branch':.3}[k]
    ex=(lambda Q:.30*ss(.30,.02,Q[...,1])-.10) if k=='cut' else (lambda Q:0*Q[...,0]) if k!='stump' else (lambda Q:.30*ss(.38,.08,Q[...,1])-.12)
    mv=mossmask(P,N,c['moss'],seed,sc,extra=ex(P))
    th={'rock':.016*sc+.002,'log':.013,'stump':.007,'cut':.010,'branch':.003}[k]
    cush=.55*fbm(P,4.5/sc,2,seed+8)+.45*fbm(P,15/sc,3,seed+9);D=mv*th*(.35+1.7*ss(.3,.72,cush));_,inv=np.unique(np.round(P*1e5).astype('i8'),axis=0,return_inverse=True);inv=inv.ravel();nb=inv.max()+1;d_=np.bincount(inv,D)/np.bincount(inv);E_=inv[np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]])];dg=np.bincount(E_.ravel(),minlength=nb)
    for _ in range(5): d_=.4*d_+.6*(np.bincount(E_[:,0],d_[E_[:,1]],nb)+np.bincount(E_[:,1],d_[E_[:,0]],nb))/np.maximum(dg,1)
    D=d_[inv];Pd=P+N*D[:,None]
    N2=vnormals(Pd,I)
    # --- LOD
    n0,n1,n2=c['n'];L=simplify(Pd,uv,N2,I,[n0,n1,n2],[[],[],['Permissive']],wuv=.35,wnor=.12)
    if len(L[1])>n1*1.25: L[1]=simplify(Pd,uv,N2,I,[n1],[['Permissive']],wuv=1.,wnor=.12)[0]
    # --- cuisson en espace UV
    tri,bar=rast(uv,I,W);mk=tri>=0;t=tri[mk];p=interp(Pd,I,tri,bar,mk);n=norm(interp(N2,I,tri,bar,mk));n0_=norm(interp(N,I,tri,bar,mk));p0=interp(P,I,tri,bar,mk)
    # v image vers le bas : la normale GL (Y+) pointe vers -v image
    Tt,Bt=frame(T1[t],-B1[t],n);nd=nm0[mk];nd=np.stack([nd[:,0],nd[:,1],np.maximum(nd[:,2],.05)],-1);wn=norm(Tt*nd[:,:1]+Bt*nd[:,1:2]+n*nd[:,2:])
    a=alb[mk]*c['gain'];g=a@np.array([.2126,.7152,.0722]);a=g[:,None]*(1-c['sat'])+a*c['sat'];a*=np.array(c.get('tint',(1,1,1)));ao=ao0[mk];ro=ro0[mk]
    if k=='rock':
        a=a/(1+1.6*g)[:,None]*1.1;a*=(.80+.45*fbm(p0,2.5/sc,3,seed+31))[:,None];sp=vnoise(p0,420,3);a*=(.86+.28*sp)[:,None]
        ln=fbm(p0,9/sc,4,seed+40);li=ss(.60,.66,ln)*ss(-.2,.4,n0_[:,1])*.55;a=a*(1-li[:,None])+li[:,None]*np.array([.21,.22,.18])*(.7+.6*sp)[:,None]
        # base sombre et humide au contact du sol
        a*=(.55+.45*ss(-.02,.22*sc+.05,p0[:,1]))[:,None]
    if k=='stump':
        bk=lin(rd('fir_sapling/textures/fir_sapling_branches_diff_2k.jpg')[...,:3]);bn=rd('fir_sapling/textures/fir_sapling_branches_nor_gl_2k.jpg')[...,:3]*2-1
        ang=np.arctan2(p0[:,2],p0[:,0]);uvb=np.stack([ang/(2*np.pi)*3,p0[:,1]/.62],-1);fl=ss(.62,.46,p0[:,1]/P[:,1].max()+.25*(fbm(p0,6,3,8)-.5))
        ta=np.stack([-np.sin(ang),0*ang,np.cos(ang)],-1);bb=np.array([0,1.,0])[None]
        cb=bilin(bk,uvb)*1.0;nb=bilin(bn,uvb);fib=fbm(p0*np.array([1,.12,1]),60,3,5)
        soil=np.array([.030,.021,.013])*(.6+.9*fib)[:,None];w=ss(.16,.02,p0[:,1]+.1*(fbm(p0,8,3,9)-.5));cb=cb*(1-.6*w[:,None])+soil*.6*w[:,None]
        a=a*(1-fl[:,None])+cb*fl[:,None];wb=norm(n+ (-ta)*nb[:,:1]*1.0+bb*nb[:,1:2]*1.0);wn=norm(wn*(1-fl[:,None])+wb*fl[:,None])
    if k=='cut': a*=(.72+.5*fbm(p0,5,3,3)*1.1)[:,None]*(.55+.45*ss(-.02,.16,p0[:,1]))[:,None]
    if k in('log','branch'):
        a*=(.75+.5*fbm(p0,5/sc,3,seed+3))[:,None]
        if k=='log': a*=(.55+.45*ss(-.02,.16,p0[:,1]))[:,None]
    cav=(1-ao)*.35+(g/max(g.mean(),1e-4)<.6)*.06
    f=mossmask(p0,wn*.35+n0_*.65,c['moss'],seed,sc,cav=cav,extra=ex(p0))
    # albédo mousse : grain réel ambientCG Moss002, teinte vert profond, coussins plus clairs, zones brunes
    ms=lin(rd('Moss002/Moss002_2K-PNG_Color.png')[...,:3]);ms/=ms.mean((0,1));mn=rd('Moss002/Moss002_2K-PNG_NormalGL.png')[...,:3]*2-1;mscale=.42 if k!='branch' else .22
    grain=triplanar(ms,p,n,mscale);gn=triplanar(mn,p,n,mscale);cu=ss(.3,.72,.55*fbm(p0,4.5/sc,2,seed+8)+.45*fbm(p0,15/sc,3,seed+9));hue=fbm(p0,3.5/sc,3,seed+77)
    mc=MOSS*(1-cu[:,None])+MOSS2*cu[:,None];mc=mc*(1-ss(.55,.72,hue)[:,None]*.35)+DEAD*(ss(.55,.72,hue)*.35)[:,None]
    gl=grain@np.array([.3,.6,.1]);mc=mc*(gl[:,None]**1.25*.75+.25)*(.72+.55*vnoise(p,260,4))[:,None]
    wm=norm(n+(gn[:,:1]*Tt+gn[:,1:2]*Bt)*.9+(np.stack([vnoise(p,240,s) for s in(1,2,3)],-1)-.5)*.75)
    f=f[:,None];a=a*(1-f)+mc*f;wn=norm(wn*(1-f)+wm*f);f=f[:,0]
    ro=np.clip(ro,.35,1)*(1-f)+.93*f;ao=ao*(1-f)+f*np.clip(.5+.55*cu,0,1)*np.clip(.55+.5*gl,0,1)
    # aiguilles et débris bruns tombés sur le dessus
    from PIL import ImageDraw
    rg=np.random.default_rng(seed);area=np.linalg.norm(np.cross(Pd[I[:,1]]-Pd[I[:,0]],Pd[I[:,2]]-Pd[I[:,0]]),axis=1).sum()/2;mpp=np.sqrt(area/mk.sum());im=Image.new('L',(W*2,W*2));dr=ImageDraw.Draw(im);yy,xx=np.nonzero(mk);nl_=int(area*{'rock':260,'log':300,'stump':420,'cut':500,'branch':60}[k])
    for q in rg.integers(0,len(yy),nl_):
        if wn[q,1]<rg.uniform(.1,.8): continue
        L_=rg.uniform(.010,.022)/mpp*2;an=rg.uniform(0,6.28);x_,y_=xx[q]*2,yy[q]*2;dr.line((x_,y_,x_+np.cos(an)*L_,y_+np.sin(an)*L_),fill=int(rg.uniform(110,255)),width=max(1,int(round(.0022/mpp*2))))
    nd_=(np.asarray(im.resize((W,W),Image.BOX)).astype('f4')/255)[mk][:,None]*.8;tone=vnoise(p,35,11)[:,None];a=a*(1-nd_)+nd_*(np.array([.105,.062,.030])*tone+np.array([.05,.034,.02])*(1-tone))
    # --- normale tangente relative au maillage L0
    I0,(P0,U0,X0)=compact(L[0],Pd,uv,N2);NL=vnormals(P0,I0);TL,BL=tangents(P0,U0,I0);tr2,br2=rast(U0,I0,W);ok=(tr2>=0)&mk
    Nn=np.zeros((W,W,3));Nn[mk]=wn;nl=norm(interp(NL,I0,tr2,br2,ok));Ta,Ba=frame(TL[tr2[ok]],-BL[tr2[ok]],nl);w=Nn[ok];x=(w*Ta).sum(1);y=(w*Ba).sum(1);z=np.maximum((w*nl).sum(1),.12);q=1/np.sqrt(x*x+y*y+z*z)
    A=np.zeros((W,W,3),'f4');A[mk]=a;N_=np.zeros((W,W,4),'f4');N_[...,:2]=.5;N_[ok,0]=x*q*.5+.5;N_[ok,1]=y*q*.5+.5;R=np.zeros((W,W,2),'f4');R[mk,0]=ro;R[mk,1]=ao;N_[...,2:]=R
    A=fill(A,mk);N_[...,2:]=fill(N_[...,2:],mk);N_[...,:2]=fill(N_[...,:2],ok,True)
    meshio.tex(f'assets/tex/prop_{nm}_c.webp',u8(srgb(A)),90);meshio.tex(f'assets/tex/prop_{nm}_n.webp',u8(N_),84 if W>1024 else 90)
    print(nm,'albedo moyen',a.mean(0).round(3),'mousse',f.mean().round(2),'texels',mk.mean().round(2))
    # --- maillages
    lab=charts(len(Pd),I);out=[];ref=None
    for j,Lj in enumerate(L):
        Ij,Pj,Uj,nb_=fixcharts(Lj,Pd,uv,lab);Nj=vnormals(Pj,Ij);print(f'L{j} triangles réparés',nb_);ar=np.linalg.norm(np.cross(Pj[Ij[:,1]]-Pj[Ij[:,0]],Pj[Ij[:,2]]-Pj[Ij[:,0]]),axis=1);Ij=Ij[ar>1e-10]
        if j==0:
            w_,iv=np.unique(np.round(Pj*1e4).astype('i8'),axis=0,return_inverse=True);iv=iv.ravel();fi=np.zeros(len(w_),int);fi[iv]=np.arange(len(Pj));AO=ao_rays(Pj[fi],Nj[fi],Pj,Ij,40,max(.25,Ls*.35),seed)[iv];MM=mossmask(Pj,Nj,c['moss'],seed,sc,extra=ex(Pj));from scipy.spatial import cKDTree;ref=cKDTree(Pj);cl=(AO,MM)
        if j==0: N0_=Nj
        else:   # normales lissées depuis L0 : la normal map est cuite relativement à elles
            q=ref.query(Pj,k=[6,24][j-1])[1];nq=N0_[q];w=np.clip((nq*Nj[:,None]).sum(-1,keepdims=True)+.15,0,None);Nj=norm((nq*w).mean(1)+.30*Nj)
        q=ref.query(Pj,k=[1,1,30,90][j+1] if j else [1])[1];col=np.stack([cl[0][q].mean(1),0*Pj[:,0],np.full(len(Pj),.5),cl[1][q].mean(1)],-1)
        out.append(dict(name=f'{nm}_L{j}',pos=Pj,nor=Nj,uv=np.stack([Uj[:,0],1-Uj[:,1]],-1),col=col,idx=Ij))
    meshio.save(f'assets/props/{nm}.json',out)
    P0=out[0]['pos'];r=np.hypot(P0[:,0],P0[:,2])[P0[:,1]>0].max();cr={'rock':np.quantile(np.hypot(P0[:,0],P0[:,2])[P0[:,1]>0],.7),'log':.3,'stump':.32,'cut':.32,'branch':0}[k]
    e={nm:dict(file=f'assets/props/{nm}.json',tex=f'prop_{nm}',radius=round(float(r),3),height=round(float(P0[:,1].max()),3),lod=[f'{nm}_L{j}' for j in range(3)],colliderRadius=round(float(cr),3),kind=k,min=P0.min(0).round(3).tolist(),max=P0.max(0).round(3).tolist())}
    if k=='log': e[nm]['collider']=dict(type='capsule',axis='x',x0=e[nm]['min'][0],x1=e[nm]['max'][0],r=.24 if nm.endswith('a') else .2)
    os.makedirs(RAW+'meta',exist_ok=True);json.dump(e,open(RAW+f'meta/{nm}.json','w'))
def merge():
    o={}
    for n in C:
        f=RAW+f'meta/{n}.json'
        if os.path.exists(f): o.update(json.load(open(f)))
    json.dump(o,open(ROOT+'/assets/props/props_bois.json','w'),indent=1)
if __name__=='__main__':
    for n in (sys.argv[1].split(',') if len(sys.argv)>1 else C): build(n)
    merge()
