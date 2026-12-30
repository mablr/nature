"""Generation des feuillus (numpy). python3 tools/trees_gen.py [nom ...] -> assets/trees/<nom>.json, raw/trees/cache/<nom>.npz, assets/trees/trees.json
Squelette : tronc + charpentieres parametriques, puis colonisation d'espace en 2 passes ; diametres par pipe model ; tubes a repere transporte."""
import numpy as np, json, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scipy.spatial import cKDTree; from scipy import ndimage as nd
from trees_twig import *; import meshio
ROOT=meshio.ROOT; C=ROOT+'/raw/trees/cache/'
def ss(a,b,x): t=np.clip((np.asarray(x,float)-a)/(b-a),0,1); return t*t*(3-2*t)
_G={}
def vn(p,f,seed=0):
    """bruit de valeur 3D lisse, ~N(0,1)"""
    if seed not in _G: g=np.random.default_rng(7000+seed).standard_normal((24,24,24)); _G[seed]=g
    q=np.asarray(p,float)*f; b=np.floor(q); r=q-b; r=r*r*(3-2*r); return 1.7*nd.map_coordinates(_G[seed],(b+r).reshape(-1,3).T,order=1,mode='grid-wrap').reshape(q.shape[:-1])
def fb(p,f,seed=0,o=3): return sum(.55**i*vn(p,f*2.03**i,seed+i) for i in range(o))/1.2
NZ=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)
class Mesh:
    def __init__(s): s.V=[];s.U=[];s.C=[];s.F=[];s.W=[];s.N=[];s.n=0;s.w=0
    def add(s,v,u,c,f,w=None,nor=None):
        s.V.append(v);s.U.append(u);s.C.append(c);s.F.append(f+s.n); w=np.arange(len(v)) if w is None else w; s.W.append(w+s.w);s.n+=len(v);s.w+=int(w.max())+1
        if nor is not None: s.N.append(nor)
    def done(s,name,meta=None):
        v=np.concatenate(s.V);u=np.concatenate(s.U);c=np.concatenate(s.C);f=np.concatenate(s.F);w=np.concatenate(s.W); k=np.unique(f); mp=np.zeros(len(v),int); mp[k]=np.arange(len(k)); f=mp[f]; v,u,c,w=v[k],u[k],c[k],w[k]; s.N=[np.concatenate(s.N)[k]] if s.N else s.N
        fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); 
        if s.N: n=np.concatenate(s.N)
        else:
            n=np.zeros((w.max()+1,3)); [np.add.at(n,w[f[:,k]],fn) for k in range(3)]; n=NZ(n)[w]
        return dict(name=name,pos=v,nor=n,uv=u,col=np.clip(c,0,1),idx=f.astype('u4'),meta=meta or {})
def frames(P):
    T=NZ(np.gradient(P,axis=0)); a=np.array([1,0,0.]) if abs(T[0][0])<.8 else np.array([0,0,1.]); X=np.zeros_like(P); x=nz(a-T[0]*np.dot(a,T[0])); X[0]=x
    for i in range(1,len(P)): x=x-T[i]*np.dot(x,T[i]); x=nz(x); X[i]=x
    return T,X,np.cross(X,T)     # x, y : theta croit -> CCW vu de l'exterieur traite dans tube()
def tube(M,P,R,ns,colf,pat=.7,aspect=1.,reps=None,disp=None,v0=0.,surfv=0,cap=True,warp=None,skirt=None):
    """P(n,3) R(n) ns(n) cotes par anneau. reps : None -> u miroir (densite uniforme) sinon liste d'entiers par anneau (nouvel anneau double quand il change)."""
    n=len(P); T,X,Y=frames(P); rings=[]; idx0=0; F=[]; Vv=[];Uu=[];Ww=[];Th=[];Ri=[]; nv=0; nw=0; prev=None; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    rad=[]; 
    for i in range(n):
        m=int(ns[i]); th=np.arange(m+1)/m*2*np.pi; th=th if warp is None else warp(th,i); r=np.full(m+1,R[i]) if disp is None else disp(th,i,R[i]); r[-1]=r[0]; rad.append((th,r))
    circ=np.array([np.hypot(np.diff(r*np.cos(t)),np.diff(r*np.sin(t))).sum() for t,r in rad])
    vv=np.zeros(n)
    if reps is None: vv=v0+s/pat/aspect
    else:
        den=reps/np.maximum(circ,.5)/aspect
        for i in range(1,n): vv[i]=vv[i-1]+(s[i]-s[i-1])*.5*(den[i]+den[i-1])
        vv+=v0
    VS={}
    if surfv:      # anneaux 0..surfv : v decompte la vraie distance parcourue sur la surface (contreforts, racines)
        pv=lambda i:P[i]+rad[i][1][:,None]*(np.cos(rad[i][0])[:,None]*X[i]+np.sin(rad[i][0])[:,None]*Y[i])
        VS[surfv]=np.full(len(rad[surfv][0]),vv[surfv])
        for i in range(surfv-1,-1,-1):
            t0,t1=rad[i][0],rad[i+1][0]; q0,q1=pv(i),pv(i+1); qi=np.stack([np.interp(t0,t1,q1[:,a]) for a in range(3)],1); VS[i]=np.interp(t0,t1,VS[i+1])-np.linalg.norm(q0-qi,axis=1)*.5*(den[i]+den[i+1])
    def ring(i,rp,v):
        nonlocal nv,nw
        if i in VS: v=VS[i][:,None]
        th,r=rad[i]; pos=P[i]+r[:,None]*(np.cos(th)[:,None]*X[i]+np.sin(th)[:,None]*Y[i]); m=len(th)-1
        if rp is None: k=circ[i]/2/pat; u=k*np.abs(1-np.abs(th/np.pi-1)*1.0) ; u=k*(1-np.abs(th/np.pi-1))+v0*3.7
        else: a=np.r_[0,np.cumsum(np.hypot(np.diff(r*np.cos(th)),np.diff(r*np.sin(th))))]; a=a/a[-1]; u=rp*(.35*a+.65*th/(2*np.pi))
        if skirt and i<skirt[0]:      # jupe de racines : coordonnees polaires propres a chaque racine, continues avec l'anneau du dessus -> densite constante
            j=skirt[0]; tj,rj=rad[j]; aj=np.r_[0,np.cumsum(np.hypot(np.diff(rj*np.cos(tj)),np.diff(rj*np.sin(tj))))]; aj/=aj[-1]; rs=np.interp(th,tj,rj); x=r-rs; dn=rp/(2*np.pi*rj.mean()); u=np.interp(th,tj,rp*(.35*aj+.65*tj/(2*np.pi)))+skirt[1](th,np.maximum(x,0))*x*dn
            v=np.interp(th,tj,np.ravel(VS[j]))[:,None]-(np.hypot(x,P[j][1]-P[i][1])*dn/aspect)[:,None]
        Vv.append(pos);Uu.append(np.stack([u,np.broadcast_to(np.ravel(v),(m+1,))],1));Th.append(th);Ri.append(np.full(m+1,i)); return pos,m
    shift=0; prevm=None
    for i in range(n):
        rp=None if reps is None else int(reps[i]); changed=prev is not None and reps is not None and rp!=prevrp
        def put(rp_,v,weld=None):
            nonlocal nv,nw
            pos,m=ring(i,rp_,v); st=nv; nv+=m+1; w=np.arange(m+1); w[-1]=0
            if weld is None: w=w+nw; ws=nw; nw+=m
            else: w=w+weld; ws=weld
            Ww.append(w); return st,m,ws
        cur=put(rp if not changed else prevrp,vv[i]+shift)
        if prev is not None: F.append(zipr(prev[0],prev[1],cur[0],cur[1]))
        if changed: shift=-np.floor(vv[i])+ (vv[i]*.37%1); cur=put(rp,vv[i]+shift,cur[2])
        prev=cur; prevrp=rp
    V=np.concatenate(Vv);U=np.concatenate(Uu);W=np.concatenate(Ww);Th=np.concatenate(Th);Ri=np.concatenate(Ri)
    F=np.concatenate(F)
    if cap: V=np.concatenate([V,[P[-1]+T[-1]*R[-1]*.6]]); U=np.concatenate([U,[U[prev[0]]]]); W=np.r_[W,nw]; Th=np.r_[Th,0]; Ri=np.r_[Ri,n-1]; j=np.arange(prev[1]); F=np.concatenate([F,np.stack([prev[0]+j,np.full(prev[1],nv),prev[0]+j+1],1)])
    M.add(V,U,colf(V,Th,Ri,V-P[Ri]),F,W); return len(F)
def zipr(a,m,b,k):
    """anneaux a (m cotes) et b (k cotes) ; CCW exterieur avec Y=XxT"""
    if m==k: j=np.arange(m); return np.concatenate([np.stack([a+j,b+j,a+j+1],1),np.stack([a+j+1,b+j,b+j+1],1)])
    i=j=0; F=[]
    while i<m or j<k:
        if j>=k or (i<m and (i+1)/m<=(j+1)/k): F.append((a+i,b+j,a+i+1)); i+=1
        else: F.append((a+i,b+j,b+j+1)); j+=1
    return np.array(F)
# ---------------------------------------------------------------- squelette
class Skel:
    def __init__(s): s.P=[];s.par=[];s.kind=[]
    def line(s,pts,par,kind):
        for p in pts: s.P.append(np.array(p,float)); s.par.append(par); s.kind.append(kind); par=len(s.P)-1
        return par
def grow(S,A,D,di,dk,inertia,trop,it,rng,first=0,maxch=3,jit=.12):
    P=np.array(S.P);par=list(S.par);kind=list(S.kind); par0=np.array(par); d0=np.where(par0>=0,1,0)[:,None]*(P-P[np.maximum(par0,0)]); dirs=NZ(d0+1e-9); ch=np.bincount(par0[par0>=0],minlength=len(P)); A=A.copy(); ok=np.arange(len(P))>=first
    for _ in range(it):
        if len(A)==0: break
        cand=np.nonzero(ok&(ch<maxch))[0]; t=cKDTree(P[cand]); d,i=t.query(A,distance_upper_bound=di); g=np.isfinite(d); keep=d>dk; 
        if not (g&keep).any(): break
        ii=cand[i[g&keep]]; v=(A[g&keep]-P[ii])/d[g&keep][:,None]; acc=np.zeros_like(P); np.add.at(acc,ii,v); u=np.unique(ii); nd_=NZ(NZ(acc[u])+inertia*dirs[u]+trop+rng.normal(0,jit,(len(u),3))); new=P[u]+D*nd_
        dd,_=t.query(new); z=dd>.45*D; u=u[z];new=new[z];nd_=nd_[z]; A=A[keep]
        if len(u)==0: break
        ch[u]+=1; ch=np.r_[ch,np.zeros(len(u),int)]; P=np.concatenate([P,new]); dirs=np.concatenate([dirs,nd_]); par+=u.tolist(); kind+=[3]*len(u); ok=np.r_[ok,np.ones(len(u),bool)]
        dA,_=cKDTree(new).query(A) if len(A) else (np.zeros(0),0); A=A[dA>dk] if len(A) else A
    S.P=list(P);S.par=par;S.kind=kind; return S
def pipe(S,rtip,r_target_node,r_target,nmin=1.6,nmax=3.4):
    par=np.array(S.par); N=len(par); order=np.arange(N)[::-1]
    ch=np.bincount(par[par>=0],minlength=N)
    def rad(n):
        a=np.where(ch==0,rtip**n,0.)
        for i in order:
            a[i]=a[i]*1.004 if a[i]>0 else rtip**n
            if par[i]>=0: a[par[i]]+=a[i]
        return a**(1/n)
    lo,hi=nmin,nmax
    for _ in range(14):
        m=(lo+hi)/2; r=rad(m)
        if r[r_target_node]>r_target: lo=m
        else: hi=m
    print('   exposant pipe',round(m,2),'r',r[r_target_node].round(3)); return r
def chains(S,r):
    par=np.array(S.par); N=len(par); P=np.array(S.P); kids=[[] for _ in range(N)]
    for i,p in enumerate(par): 
        if p>=0: kids[p].append(i)
    out=[]; st=[(0,-1,0,-1)]
    while st:
        i,p,o,br=st.pop(); c=[i]; me=len(out); out.append(None)
        while kids[c[-1]]:
            k=kids[c[-1]]; j=c[-1]
            if len(k)>1:
                d=P[j]-P[par[j]] if par[j]>=0 else np.array([0,1.,0]); sc=[r[x]*(1+.35*np.dot(nz(P[x]-P[j]),nz(d))) for x in k]; k=[k[a] for a in np.argsort(sc)[::-1]]
                for x in k[1:]: st.append((x,j,o+1,me))
            c.append(k[0])
        out[me]=dict(n=np.array(c),root=p,order=o,parent=br)
    return out
def resample(P,R,step):
    from scipy.interpolate import CubicSpline
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    if len(P)<3: k=np.linspace(0,s[-1],2); return np.stack([np.interp(k,s,P[:,a]) for a in range(3)],1),np.interp(k,s,R),k
    m=max(2,int(np.ceil(s[-1]/step))+1); k=np.linspace(0,s[-1],m); return CubicSpline(s,P)(k),np.interp(k,s,R),k
def simplify(P,R,tol):
    """Douglas-Peucker sur (position, rayon)"""
    Q=np.c_[P,R*2]; keep=np.zeros(len(P),bool); keep[[0,-1]]=True; st=[(0,len(P)-1)]
    while st:
        a,b=st.pop()
        if b<=a+1: continue
        t=Q[b]-Q[a]; L=max(np.dot(t,t),1e-12); x=Q[a+1:b]-Q[a]; k=np.clip(x@t/L,0,1); d=np.linalg.norm(x-k[:,None]*t,axis=1)/tol[a+1:b]; m=int(np.argmax(d))
        if d[m]>1: m+=a+1; keep[m]=True; st+=[(a,m),(m,b)]
    return np.nonzero(keep)[0]
# ---------------------------------------------------------------- grands arbres
SP={
'hetre_a':dict(sp='hetre',seed=3,H=28.6,rb=.375,crown=10.2,cr=5.4,zc=.60,lean=(.45,.25),sinu=.16,reps=4,nroot=8,rootA=(.26,.60),scaf=9,ang=(34,58),ncard=3650,low=[(6.4,2.2,3.6),(8.1,4.9,2.9),(4.7,.4,2.1)],upt=.18,moss=1.7,tort=.05,dead=7,A1=1050,A2=5900),
'hetre_b':dict(sp='hetre',seed=14,H=23.9,rb=.190,crown=10.6,cr=3.05,zc=.62,lean=(1.25,-.5),sinu=.34,reps=2,nroot=6,rootA=(.10,.27),scaf=12,ang=(26,56),ncard=2500,low=[(7.6,1.1,2.3),(9.2,3.9,2.0),(5.3,5.4,1.3)],upt=.24,moss=1.3,tort=.05,dead=9,A1=700,A2=6500),
'chene_a':dict(n2=560,sp='chene',seed=21,H=25.2,rb=.425,crown=8.6,cr=6.6,zc=.58,lean=(-.4,.5),sinu=.30,reps=4,nroot=7,rootA=(.16,.40),scaf=8,ang=(42,74),ncard=3650,low=[(3.9,.7,.55),(5.1,3.3,.9),(5.4,3.7,.5),(6.6,5.3,1.2),(7.4,1.8,.8)],upt=.10,moss=1.9,tort=.52,dead=6,A1=950,A2=3900),
'chene_b':dict(sp='chene',seed=33,H=19.2,rb=.225,crown=7.4,cr=4.1,zc=.60,lean=(1.0,.9),sinu=.62,reps=2,nroot=6,rootA=(.08,.22),scaf=8,ang=(40,76),ncard=2900,low=[(4.3,2.5,2.6),(3.4,5.2,.6),(5.6,.5,.9),(6.3,4.1,.7)],upt=.12,moss=1.6,tort=.58,dead=9,A1=700,A2=5200),
}
def crown_r(q,h):    # rayon relatif de l'enveloppe, h 0..1 dans le houppier
    if q['sp']=='hetre': return np.clip(np.sin(np.pi*np.clip(h,0,1)**(.72 if q['cr']>4 else .95))**(.62 if q['cr']>4 else .8),0,1)*(1-.18*h)
    return np.clip(np.sin(np.pi*np.clip(h*.97+.03,0,1)**.80)**.55,0,1)
def trunk_axis(q,rng,top):
    y=np.arange(0,top+.01,.35); t=y/q['H']; ph=rng.uniform(0,6.28,6); lx,lz=q['lean']; k=q['sinu']
    f=lambda a:(np.sin(y*.33+ph[a])-np.sin(ph[a]))*.6+(np.sin(y*.74+ph[a+1])-np.sin(ph[a+1]))*.30+(np.sin(y*1.7+ph[a+2])-np.sin(ph[a+2]))*.07
    b=ss(0,2.2,y); return np.stack([lx*t**1.35*2+k*f(0)*b,y,lz*t**1.35*2+k*f(3)*b],1)
def skeleton(q,rng):
    H,cb,cr=q['H'],q['crown'],q['cr']; S=Skel(); top=H*.80 if q['sp']=='hetre' else H*.66
    ax=trunk_axis(q,rng,top); S.line(ax,-1,0); nT=len(ax); ctr=lambda y:np.stack([np.interp(y,ax[:,1],ax[:,0]),np.interp(y,ax[:,1],ax[:,2])],-1)
    blobs=[]; bk=(.27*cr+.62); az=rng.uniform(0,6.28); hs=cb+(top-cb-.8)*np.linspace(0,1,q['scaf'])**1.15; first=nT
    for i,h in enumerate(hs):     # charpentieres
        az+=2.4+rng.normal(0,.35); hh=h+rng.normal(0,.35)*(i>0); j=int(np.argmin(abs(ax[:,1]-hh))); inc=np.radians(rng.uniform(*q['ang']))*(1-.25*i/q['scaf']); d=np.array([np.sin(inc)*np.cos(az),np.cos(inc),np.sin(inc)*np.sin(az)])
        rel=(hh-cb)/(H-cb); Lmax=(cr*crown_r(q,min(rel+.12,.85))/max(np.sin(inc),.35))*rng.choice([.52,.76,.95,1.12],p=[.18,.32,.32,.18])*rng.uniform(.92,1.08); Lmax=min(Lmax,(H-hh)*.95); p=ax[j].copy(); pts=[]; L=0; w=np.zeros(3)
        while L<Lmax:
            w=.72*w+rng.normal(0,1,3)*q['tort']*.55; out=np.array([d[0],0,d[2]]); f=L/Lmax
            d=nz(d+w*.45+np.array([0,1,0])*(.030 if q['sp']=='hetre' else .022)*(1 if f<.7 else -.6)*1.0+ .012*out); p=p+d*.38; pts.append(p.copy()); L+=.38
        S.line(pts,j,1); m=len(pts); blobs+=[(*pts[a],bk*bw) for bw in [rng.uniform(.72,1.22)] for a in range(int(m*.42),m)]
    blobs+=[(*ax[a],bk*.95) for a in range(nT-int(2.4/.35),nT)]+[(ax[-1][0]+rng.normal(0,.35),ax[-1][1]+dy,ax[-1][2]+rng.normal(0,.35),bk*.9) for dy in np.arange(.5,H-top-1.2,.5)]
    B=np.array(blobs); lowA=[]; first=len(S.P)
    for h,a,L in q['low']:      # branches basses vivantes (hetre) et gourmands (chene)
        j=int(np.argmin(abs(ax[:,1]-h))); inc=np.radians(rng.uniform(58,76)); d=np.array([np.sin(inc)*np.cos(a),np.cos(inc),np.sin(inc)*np.sin(a)]); p=ax[j].copy(); pts=[]; l_=0
        while l_<L: d=nz(d+rng.normal(0,.05+.10*q['tort'],3)+np.array([0,.03-.13*l_/L,0])); p=p+d*.22; pts.append(p.copy()); l_+=.22
        S.line(pts,j,1); X=np.array(pts); m=int(34*L*L+16*L); k_=rng.integers(int(len(X)*.35),len(X),m); rr=.30+.24*L; o=rng.normal(0,.5,(m,3))*rr*np.array([1,.26,1]); lowA.append(X[k_]+o)
    def att(n,p):       # attracteurs dans l'enveloppe, plus denses vers l'exterieur, trouees
        h=rng.uniform(0,1,n*160); w=crown_r(q,h)**2; h=h[rng.uniform(0,1,n*160)<w]; r=np.sqrt(rng.uniform(0,1,len(h)))**p; a=rng.uniform(0,6.28,len(h)); lob=1.10+.20*np.sin(2*a+q['seed']+h*2)+.15*np.sin(3*a+h*6+1.3*q['seed'])+.10*np.sin(5*a-h*9); R=cr*crown_r(q,h)*lob*r; y=cb-.4+h*(H-cb+.2); c=ctr(np.minimum(y,top)); A=np.stack([c[:,0]+R*np.cos(a),y,c[:,1]+R*np.sin(a)],1)
        sy=np.array([1,1.25 if q['sp']=='hetre' else 1.1,1]); dd,ii=cKDTree(B[:,:3]*sy).query(A*sy); A=A[dd<B[ii,3]*(1+.30*fb(A,.62,q['seed']))]; return A[:n]
    fst=int((cb-1.0)/.35); up=np.array([0,q['upt'],0]); ti=(.55,.45) if q['sp']=='hetre' else (.35,.30)
    grow(S,att(q['A1'],.8),.42,5.5,1.05,ti[0],up,60,rng,fst,3,.10 if q['sp']=='hetre' else .22)
    n1=len(S.P); grow(S,np.concatenate([att(q['A2'],.62)]+lowA),.27,1.9,.42,ti[1],up*.25+np.array([0,-.02,0]),40,rng,fst,4,.13 if q['sp']=='hetre' else .22)
    print('   noeuds',n1,len(S.P))
    P=np.array(S.P);par=np.array(S.par);k=np.array(S.kind)   # lissage leger
    for _ in range(2):
        Q=P.copy();cnt=np.ones(len(P)); m=par>=0; np.add.at(Q,par[m],P[m]*.6); np.add.at(cnt,par[m],.6); Q[m]+=P[par[m]]*.6; cnt[m]+=.6; Q/=cnt[:,None]; z=k!=0; P[z]=Q[z]
    S.P=list(P); return S,ax,top
def trunk_disp(q,rng,ys,L,roots=True):
    """relief polaire du tronc : contreforts, cannelures, bosses, cicatrices"""
    n=q['nroot']; th=np.sort((np.arange(n)+rng.uniform(-.32,.32,n))/n*2*np.pi); A=rng.uniform(*q['rootA'],n); hh=rng.uniform(.30,.72,n)*(1+q['rb']); wd=rng.uniform(.17,.29,n); tw=rng.normal(0,.12,n); up=rng.uniform(.035,.115,n)*q['rb']/.375
    kn=[(rng.uniform(0,6.28),rng.uniform(1.2,q['crown']),rng.uniform(.05,.12)*np.sqrt(q['rb']/.375),rng.uniform(.012,.040)*q['rb']/.375) for _ in range(int(16+q['rb']*30))]
    rel_=A/q['rootA'][1]; sc_=(q['rb']/.375)**.7; rx=np.random.default_rng(q['seed']*13+5); A2=np.clip(np.exp(rx.normal(-.55,.62,n)),.10,1.25)*.88*sc_*(.40+.75*rel_); w2=(.060+.075*rel_)*(q['rb']/.375)**.5*rx.uniform(.7,1.55,n); me=rx.normal(0,.30,n); lam=.105*(q['rb']/.375)**.45
    def rootx(t,y,R0):       # etalement radial des racines : crete de hauteur lam*ln(A2/x), section arrondie, trace sinueux
        yv=y+.045*(q['rb']/.375)**.45+.026*(q['rb']/.375)**.45*vn(np.stack([np.cos(t)*3.1,np.full(len(t),.5),np.sin(t)*3.1],1),1.9,19)+.016*vn(np.stack([np.cos(t)*7,np.full(len(t),y*14),np.sin(t)*7],1),1.3,20); E=np.where(yv>=0,np.exp(-np.maximum(yv,0)/lam),1+1.1*(1-np.exp(np.minimum(yv,0)/.11))); X_=np.zeros(len(t))
        for k in range(n):
            lo=np.zeros(len(t)); hi=A2[k]*E+1e-6
            for _ in range(18):
                x=(lo+hi)/2; d=(t-th[k]-me[k]*np.tanh(x/.7)-.10*np.sin(x*5.5+k*2)*np.minimum(x,.8)+np.pi)%(2*np.pi)-np.pi; e=np.abs(d)*(R0+x)/(w2[k]*(1+1.6*np.exp(-x/.16))); g=x-A2[k]*E*np.exp(-e**2); hi=np.where(g>0,x,hi); lo=np.where(g>0,lo,x)
            X_=(X_**4+((lo+hi)/2)**4)**.25
        return X_
    ph=rng.uniform(0,6.28,8); flu=.028 if q['sp']=='hetre' else .038
    def f(t,i,R):
        y=ys[i]; r=np.full(len(t),R)
        r=r*(1+flu*np.sin(2*t+ph[0]+y*.22)+flu*.7*np.sin(3*t+ph[1]-y*.31)+flu*.45*np.sin(5*t+ph[2]+y*.45)*np.exp(-max(y,0)/6))
        yy=max(y,-.12); ex=max(-y-.0,0)
        for k in range(n):
            d=(t-th[k]-tw[k]*max(y,0)*.5+np.pi)%(2*np.pi)-np.pi; D=.60*np.exp(-yy/(.42*hh[k]))+.40*np.exp(-yy/(1.5*hh[k])) if yy>=0 else 1+1.6*-yy
            w=wd[k]*1.45*(R/(R+A[k]*min(D,1)))**1.25+.05*ss(.3,2,y); g=np.exp(-(np.abs(d)/w)**1.6*.7)
            r=r+A[k]*g*D*(1+.9*min(ex,.4)) + up[k]*np.exp(-(d/(w*1.5))**2)*np.exp(-max(y,0)/2.6)
            dv=(t-(th[k]+(th[(k+1)%n]-th[k])%(2*np.pi)/2)+np.pi)%(2*np.pi)-np.pi; r=r-.07*R*np.exp(-(dv/.20)**2)*np.exp(-max(y,0)/1.1)
        r=r+.16*R*np.exp(-max(y,-.1)/.35)
        q3=np.stack([np.cos(t)*R*1.0,np.full(len(t),y),np.sin(t)*R*1.0],1); lowf=np.exp(-max(y,0)/1.8)
        r=r+R*(.016*vn(q3,2.6,11)+.010*vn(q3*[1,.5,1],6.,12))+(.012+.020*lowf)*R/.375*vn(q3*[1,.6,1],5.,13)+.006*vn(q3,13.,14)*(.5+lowf)
        if roots and y<.62: x_=rootx(t,y,q['rb']+.6*A.mean()); r=r+x_*(1+.16*vn(np.stack([np.cos(t)*4,np.full(len(t),y*9),np.sin(t)*4],1),1.7,17))
        for a,hy,s,am in kn:
            d=((t-a+np.pi)%(2*np.pi)-np.pi)*R; e2=(d/s)**2+((y-hy)/(s*.75))**2; r=r+am*np.exp(-e2*.6)-am*.75*np.exp(-e2*3.2)
        if q['sp']=='chene': r=r+.010*np.sin(t*round(17*R/.4+6)+2.2*vn(q3,1.6,15)+y*.6)*R/.4
        return np.maximum(r,.2*R)
    u_=np.linspace(0,2*np.pi,2049); rho=1+0*u_+(2.4*sum(np.exp(-(((u_-th[k]-.4*me[k]+np.pi)%(2*np.pi)-np.pi)/.20)**2) for k in range(n)) if roots else 0); cdf=np.r_[0,np.cumsum(.5*(rho[1:]+rho[:-1]))]; cdf*=2*np.pi/cdf[-1]
    def cen(t,x):       # ecart angulaire a l'axe de la racine la plus proche
        d=np.stack([(t-th[k]-me[k]*np.tanh(x/.7)-.10*np.sin(x*5.5+k*2)*np.minimum(x,.8)+np.pi)%(2*np.pi)-np.pi for k in range(n)]); return np.take_along_axis(d,np.abs(d).argmin(0)[None],0)[0]
    f.cen=cen; f.warp=lambda t,i: (lambda b_:t*(1-b_)+np.interp(t,cdf,u_)*b_)(1-ss(.5,2.0,ys[i])); return f,th,A,hh
class AO:
    def __init__(s,pts,area,ext,k=.62,cell=.6):
        s.o=ext[0]-1;s.c=cell; n=np.ceil((ext[1]-ext[0]+2)/cell).astype(int); s.g=np.zeros(n); i=np.clip(((pts-s.o)/cell).astype(int),0,n-1); np.add.at(s.g,tuple(i.T),area/cell**3); s.g=nd.gaussian_filter(s.g,.7); s.k=k
    def __call__(s,p,far=11.):
        D=[(0,1,0)]+[(np.cos(a)*.6,.8,np.sin(a)*.6) for a in np.arange(5)*1.2566]+[(np.cos(a)*.92,.39,np.sin(a)*.92) for a in np.arange(6)*1.047+.4]; W=[1.2]+[1.]*5+[.55]*6; tot=0
        for d,w in zip(D,W):
            od=0
            for t in np.arange(.45,far,.75): od=od+nd.map_coordinates(s.g,((p+np.array(d)*t-s.o)/s.c-.5).T,order=1,mode='constant')*.75
            tot=tot+w*np.exp(-s.k*od)
        return tot/sum(W)
def ang(th): return np.stack([np.cos(th),np.sin(th)],-1)
def moss_mask(p,nor,q,big=1.):
    """mousse : contreforts, bas du cote nord (-Z), dessus des grosses branches ; plaques bruitees"""
    y=p[...,1]; n=nor; no=ss(-.35,.85,-n[...,2]+.25*n[...,0]); lim=q['moss']*(.35+1.0*no)*(1+.35*fb(p,1.1,31)); low=ss(1.05,.15,y/np.maximum(lim,.12)); foot=ss(.62,-.05,y+.22*fb(p,1.9,33))*.70*(.35+.65*ss(-.9,.5,fb(p,3.3,37)))
    m=np.maximum(low*(.25+.75*no),foot*(.45+.55*ss(-.2,.6,n[...,1]))); m=m+.8*ss(.35,.9,n[...,1])*big; e=ss(0,.35,m); return np.clip(m*1.12+e*(.24*fb(p,2.6,41)+.20*fb(p,9.,45))-.10,0,1)
def cards(cells,rng,pos,ax,up,scale,which,grid,curl,flip=True,fr_=(-.10,.42)):
    """cartes de rameaux cintrees : grille (nu,nv) ; renvoie v,uv,f, bord libre 0..1"""
    nu,nv=grid; n=len(pos); ax=NZ(ax); y=NZ(np.cross(up,ax)); z=np.cross(ax,y); a=np.linspace(0,1,nu); b=np.linspace(0,1,nv); aa,bb=np.meshgrid(a,b,indexing='ij'); aa=aa.ravel();bb=bb.ravel()
    U=np.array([c['uv'] for c in cells]);S=np.array([c['size'] for c in cells]);ST=np.array([c['stem'] for c in cells]); w=S[which]*scale[:,None]; st=(ST[which]-U[which][:,:2])/(U[which][:,2:]-U[which][:,:2]); fl=rng.random(n)<.5
    lx=(aa[None]-st[:,:1])*w[:,:1]; ly=(bb[None]-st[:,1:])*w[:,1:]; hb=np.abs(ly)/(w[:,1:]*.5); fold=rng.uniform(*fr_,n)[:,None]; dr=(curl*rng.uniform(.3,1.7,n))[:,None]
    lz=-dr*(lx/w[:,:1]).clip(0)**2*w[:,:1]-fold*np.abs(ly)*(.35+.65*hb)+ (rng.normal(0,.05,(n,nu*nv))*w[:,1:] if nu*nv>6 else 0); s=np.where(fl,-1,1)[:,None]
    V=pos[:,None]+lx[...,None]*ax[:,None]+(s*ly)[...,None]*y[:,None]+lz[...,None]*z[:,None]
    uv=np.stack([U[which][:,:1]+aa*(U[which][:,2:3]-U[which][:,:1]),U[which][:,1:2]+bb*(U[which][:,3:]-U[which][:,1:2])],-1)
    i,j=np.mgrid[0:nu-1,0:nv-1]; q=(i*nv+j).ravel(); F=np.concatenate([np.stack([q,q+nv,q+nv+1],1),np.stack([q,q+nv+1,q+1],1)])
    F=np.repeat(F[None],n,0); F[fl]=F[fl][:,:,::-1]; F=(F+np.arange(n)[:,None,None]*nu*nv).reshape(-1,3); fr=np.clip(np.hypot(aa[None],0)*np.ones((n,1)),0,1)
    V2=V.reshape(-1,3); fn=np.cross(V2[F[:,1]]-V2[F[:,0]],V2[F[:,2]]-V2[F[:,0]]); N=np.zeros_like(V2); [np.add.at(N,F[:,k],fn) for k in range(3)]; return V2,uv.reshape(-1,2),F,fr.ravel(),NZ(N)
_al={}
def pcov(sp,V,uv,F,mn,mx,res):
    """couverture projetee reelle (cote, dessus) : points tires sur les triangles, alpha teste a 0.4"""
    if sp not in _al: from PIL import Image; _al[sp]=np.asarray(Image.open(ROOT+f'/assets/tex/leaf_{sp}_c.webp').split()[3])>102
    g=np.random.default_rng(1); a=np.linalg.norm(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]),axis=1); k=g.choice(len(F),700000,p=a/a.sum()); q=g.random((len(k),2)); m=q.sum(1)>1; q[m]=1-q[m]; w=np.c_[1-q.sum(1),q]; P=(V[F[k]]*w[...,None]).sum(1); u=(uv[F[k]]*w[...,None]).sum(1)
    P=P[_al[sp][((1-u[:,1])*2047).clip(0,2047).astype(int),(u[:,0]*2047).clip(0,2047).astype(int)]]; out=[]
    for i,j in((0,1),(2,1),(0,2)): n=np.ceil((mx-mn)[[i,j]]/res).astype(int)+1; z=np.clip(((P-mn)[:,[i,j]]/res).astype(int),0,n-1); b=np.zeros(n,bool); b[z[:,0],z[:,1]]=1; out.append(b.sum()*res*res)
    return np.array(out)
def calib(sp,f0,make,mn,mx,res,it=4):
    """cherche l'echelle des cartes pour que la couverture projetee du LOD egale celle de L0"""
    c0=pcov(sp,*f0,mn,mx,res); k=1.
    for _ in range(it): k*=np.clip((c0/pcov(sp,*make(k),mn,mx,res)).mean(),.6,1.6)**.8
    return float(k)
def leafcol(ao,wind,ph,fr,k): return np.stack([ao,np.clip(wind+.05*fr,0,1),ph,np.clip(.08+.92*fr**1.2,0,1)],1)
def big(name):
    q=SP[name]; rng=np.random.default_rng(q['seed']); sp=q['sp']; cells=json.load(open(C+f'atlas_{sp}.json'))[:4]; print(name)
    S,ax,top=skeleton(q,rng); P=np.array(S.P);par=np.array(S.par); jc=int((q['crown']-.6)/.35)
    r=pipe(S,.0042 if sp=='hetre' else .0048,jc,q['rb']*(.84 if sp=='hetre' else .86)); H=q['H']
    iT=np.arange(len(ax)); y=ax[:,1]; low=q['rb']*(1+.03*(1.3-y)/1.3)*(1-.155*ss(0,q['crown'],y)*(y>1.3)*1.0); r[iT]=np.where(y<=y[jc],np.interp(y,[0,1.3,y[jc]],[q['rb']*1.05,q['rb'],r[jc]]),r[iT])
    Cc=chains(S,r); N=len(P); par_ch=np.zeros(N,int)
    # branche porteuse, phase, souplesse
    seg=np.r_[0,np.linalg.norm(P[1:]-P[np.maximum(par[1:],0)],axis=1)]; flex=np.zeros(N); br=np.zeros(N,int); bl=np.zeros(N)
    for ci,c in enumerate(Cc):
        for j in c['n']:
            if par[j]>=0: flex[j]=flex[par[j]]+seg[j]*.0105/(r[j]+.0105)
    ph0=.5; phase=np.full(N,ph0); 
    for ci,c in enumerate(Cc):
        if c['order']==0: continue
        if c['order']==1: c['ph']=rng.random(); d=np.cumsum(seg[c['n']]); phase[c['n']]=ph0+(c['ph']-ph0)*ss(0,1.6,d)
        else: c['ph']=Cc[c['parent']]['ph']; phase[c['n']]=phase[c['root']]+(c['ph']-phase[c['root']])*ss(0,1.2,np.cumsum(seg[c['n']]))
    f0=np.percentile(flex[r<.008],70); G=1-np.exp(-1.9*flex/f0); G=G/np.percentile(G,97); G=np.clip(G*ss(0,3,P[:,1]),0,1)
    # ---- points d'attache du feuillage
    dirs=NZ(P-P[np.maximum(par,0)]+1e-9); ch=np.bincount(par[par>=0],minlength=N); thin=np.nonzero((r<(.0125 if sp=='hetre' else .014))&((P[:,1]>q['crown']-1.)|(np.arange(N)>=len(ax))))[0]
    base=P[thin]; dd=dirs[thin]; w=np.where(ch[thin]==0,2.2,1.)*seg[thin]*(.06+.94*ss(-.9,.25,fb(P[thin],.55,71))); ctr=np.array([np.interp(q['crown']+(H-q['crown'])*.45,ax[:,1],ax[:,0]),q['crown']+(H-q['crown'])*.45,np.interp(q['crown']+(H-q['crown'])*.45,ax[:,1],ax[:,2])]); rad3=np.array([q['cr'],(H-q['crown'])*.55,q['cr']])
    def leafset(n,scale,cellw,grid,rng,tilt,curl,fr_=(-.10,.42)):
        # echantillonnage stratifie (couverture uniforme le long des rameaux)
        cw=np.cumsum(w)/w.sum(); k=np.searchsorted(cw,(np.arange(n)+rng.uniform(.0,1,n))/n).clip(0,len(thin)-1); node=thin[k]; tip=ch[node]==0
        d=dirs[node]; flat=np.array([1,.30 if sp=='hetre' else .62,1]); d=NZ(d*flat+.18*NZ((P[node]-ctr)/rad3)*np.array([1,.25,1])); side=np.where(np.arange(n)%2==0,1,-1)*np.where(tip&(rng.random(n)<.6),.15,1.)*rng.uniform(.45,1.15,n); u0=np.array([0,1.,0]); hx=NZ(np.cross(u0,d)); a=NZ(d*np.cos(side)[:,None]+hx*np.sin(side)[:,None]); a[:,1]+=rng.normal(-.06 if sp=='hetre' else .06,.13 if sp=='hetre' else .28,n); a=NZ(a)
        up=NZ(u0+rng.normal(0,tilt,(n,3))+.25*NZ((P[node]-ctr)/rad3)); pos=P[node]-d*0+ (P[np.maximum(par[node],0)]-P[node])*rng.uniform(0,.8,n)[:,None]*(~tip)[:,None]
        z=fb(pos,.55,51)+.55*rng.standard_normal(n)+.5*NZ((pos-ctr)/rad3)[:,1]; t=np.argsort(np.argsort(z))/n; cu=np.cumsum(cellw)/np.sum(cellw); wh=np.searchsorted(cu,t).clip(0,3)
        if cellw[3]>0: wh=np.where(rng.random(n)<cellw[3]/np.sum(cellw),3,np.searchsorted(np.cumsum(cellw[:3])/max(np.sum(cellw[:3]),1e-9),t).clip(0,2)) if sum(cellw[:3])>0 else np.full(n,3)
        sc=scale*rng.uniform(.80,1.2,n); V,uv,F,fr,Nn=cards(cells,rng,pos,a,up,sc,wh,grid,curl,True,fr_); return pos,node,wh,sc,V,uv,F,fr,Nn,grid[0]*grid[1]
    cov=np.array([c['coverage']*c['size'][0]*c['size'][1] for c in cells]); area=lambda s:(cov[s[2]]*s[3]**2).sum()
    L0=leafset(q['ncard'],.98,[.44,.36,.20,0],(3,3),np.random.default_rng(q['seed']+1),.46,.42); A0=area(L0)
    F1=(.15,.85); F2=(.35,1.25); n1=int(q['ncard']*.62); mk1=lambda k:leafset(n1,k,[.40,.32,.18,.10],(2,3),np.random.default_rng(q['seed']+2),.52,.0,F1); n2=q.get('n2',int(q['ncard']*.135)+95); mk2=lambda k:leafset(n2,k,[0,0,0,1],(2,3),np.random.default_rng(q['seed']+3),.62,.0,F2)
    mn,mx=L0[4].min(0),L0[4].max(0); g3=lambda z:(z[4],z[5],z[6]); k1=calib(sp,g3(L0),lambda k:g3(mk1(k)),mn,mx,.05); k2=calib(sp,g3(L0),lambda k:g3(mk2(k)),mn,mx,.05); L1=mk1(k1); L2=mk2(k2)
    print('   echelles cartes L1 %.2f L2 %.2f  surface foliaire %.0f m2  rameaux fins %d'%(k1,k2,A0,len(thin)))
    ext=(P.min(0),P.max(0)); ao=AO(L0[0],cov[L0[2]]*L0[3]**2,ext); ms=[]
    leaves=[]
    for l,LL in enumerate((L0,L1,L2)):
        pos,node,wh,sc,V,uv,F,fr,Nn,nv=LL; a=ao(V); a=.30+.70*a**.8; Nn=Nn*np.repeat(np.where(Nn.reshape(-1,nv,3).sum(1)[:,1]<0,-1,1),nv)[:,None]; sph=NZ((V-ctr)/rad3**1.0); nn=NZ(.55*Nn+.45*sph+np.array([0,.12,0])); rg=np.random.default_rng(q['seed']+9); ph=np.repeat(np.clip(phase[node]+rg.uniform(-.07,.07,len(node)),0,1),nv); M=Mesh(); M.add(V,uv,leafcol(a,np.repeat(G[node],nv),ph,fr,1),F,nor=nn); leaves.append(M)
    # ---- bois
    ysT=None; asp=2. if sp=='hetre' else 1.; pat=.62 if sp=='hetre' else .55
    dis,rth,rA,rhh=trunk_disp(q,np.random.default_rng(q['seed']+4),None or [0],None); barks=[]
    for l in range(3):
        M=Mesh(); trngseed=q['seed']+4; cnt={'tronc':0,'br':0}
        for ci,c in enumerate(Cc):
            nodes=c['n']; o=c['order']
            if o==0:
                lim=[0,.02,.05][l]; k=nodes; pp=P[k]; rr=r[k]
                if l==0: yy=np.r_[-.42,-.31,-.22,-.15,-.10,-.06,-.03,-.008,.008,.022,.037,.053,.070,.090,.113,.14,.17,.205,.245,.29,np.arange(.335,.80,.045),np.arange(.80,2.2,.085),np.arange(2.2,5,.19),np.arange(5,y[-1],.36)]
                elif l==1: yy=np.r_[-.42,-.18,-.06,0,.03,.065,.11,.18,.28,.42,.6,.8,1.15,1.6,2.2,3.0,4.0,5.2,np.arange(6.5,y[-1],1.25)]
                else: yy=np.r_[-.4,.05,.5,1.5,np.linspace(4.5,y[-1]*.98,5)]
                s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pp,axis=0),axis=1))]; mt=pp[:,1]<=y[-1]; from_i=len(ax)
                Pt=np.stack([np.interp(yy,pp[:from_i,1],pp[:from_i,0]),yy,np.interp(yy,pp[:from_i,1],pp[:from_i,2])],1); Rt=np.interp(yy,pp[:from_i,1],rr[:from_i])
                if l<2 and len(pp)>from_i: e=pp[from_i:]; er=rr[from_i:]; Pt=np.concatenate([Pt,e]); Rt=np.r_[Rt,er]
                else: Rt[-1]*=.6
                nsd=lambda R,yv:np.clip({0:np.where(yv<.5,144,np.where(yv<.9,104,np.where(yv<2.2,72,np.where(yv<5,52,np.where(yv<q['crown'],36,R*2*np.pi/.055))))),1:np.where(yv<.6,44,np.where(yv<3,24,np.where(yv<q['crown'],16,R*2*np.pi/.09))),2:np.where(yv<1,10,np.where(yv<q['crown'],7,5))}[l],{0:5,1:4,2:3}[l],144).astype(int)
                ns=nsd(Rt,Pt[:,1]); ns=np.minimum.accumulate(ns); 
                if l==0 and q['rb']<.3: ns=(ns*np.where(Pt[:,1]<2.2,.80,.72)).clip(5).astype(int)
                f,_,_,_=trunk_disp(q,np.random.default_rng(trngseed),Pt[:,1],None,l<2); ex=np.where(Pt[:,1]<y[-1]+.1,1,0)
                reps=np.maximum(1,np.round(np.where(Pt[:,1]<q['crown'],q['reps'],2*np.pi*Rt/pat/ .95))).astype(int); reps=np.minimum.accumulate(np.minimum(reps,q['reps']))
                def colf(V,Th,Ri,rel,ps=(Pt,Rt)):
                    n_=NZ(rel); yv=V[:,1]; rr_=np.linalg.norm(rel,axis=1)
                    # concavite : compare au voisinage angulaire
                    aoo=np.ones(len(V))
                    for i in np.unique(Ri[yv<q['crown']]):
                        m=np.nonzero(Ri==i)[0]; x=rr_[m]; env=np.maximum(nd.gaussian_filter1d(x,len(m)*.045,mode='wrap'),0); aoo[m]=np.clip(1-2.6*np.clip(env-x,0,1)/np.maximum(x,.05),.35,1)
                    aoo*=1-.45*ss(.22,-.02,yv); slope=np.zeros(len(V)); nn=n_.copy(); nn[:,1]+=.9*ss(.5,.0,yv)*np.clip((rr_/ps[1][Ri]-1.1),0,1); nn=NZ(nn)
                    g=np.interp(yv,P[iT][:,1],G[iT]); return np.stack([aoo*(.74+.26*ao(V)),g,np.full(len(V),ph0),moss_mask(V,nn,q,0.)],1)
                cnt['tronc']+=tube(M,Pt,Rt,ns,colf,pat,asp,reps,f,v0=.0,surfv=int(np.searchsorted(Pt[:,1],.8)) if l<2 else 0,warp=f.warp,skirt=(int(np.searchsorted(Pt[:,1],.21)),f.cen) if l<2 else None); continue
            pr=r[c['root']]; pp=np.concatenate([P[c['root']][None],P[nodes]]); rr=np.r_[min(r[nodes[0]]*1.45,pr*.92),r[nodes]]; R0=r[nodes[0]]
            if l==1 and R0<.011: continue
            if l==2 and (R0<.035 or o>1): continue
            if len(pp)==2: pp=np.stack([pp[0],pp.mean(0),pp[1]]); rr=np.array([rr[0],rr[1],rr[1]*.7])
            rr=rr.copy(); rr[-1]*=.6
            if len(pp)>2: rr[1]=max(rr[1],min(rr[1]*1.18,rr[0]))
            if R0>.03 and l==0: pp,rr,_=resample(pp,rr,.24)
            jj=np.interp(np.arange(len(pp)),np.linspace(0,len(pp)-1,len(nodes)+1),np.arange(len(nodes)+1)); gg=np.r_[G[c['root']],G[nodes]]; fx=np.r_[phase[c['root']],phase[nodes]]
            tol=np.maximum(rr*{0:.42,1:1.1,2:2.2}[l],{0:.0085,1:.03,2:.12}[l]); kp=simplify(pp,rr,tol)
            if len(kp)<3 : kp=np.unique(np.r_[0,min(1,len(pp)-1),len(pp)-1])
            Pt=pp[kp];Rt=rr[kp]; gt=np.interp(jj[kp],np.arange(len(gg)),gg); ft=np.interp(jj[kp],np.arange(len(gg)),fx)
            ns=np.clip(2*np.pi*Rt/{0:.040,1:.07,2:.2}[l],{0:3 if R0<.010 else 4,1:3,2:3}[l],{0:22,1:9,2:4}[l]).astype(int)
            if l==0 and R0>.012: ns=np.maximum(ns,5)
            ns=np.minimum.accumulate(ns); rs=rng.uniform(0,1) if False else (ci*.6180339)%1
            dsp=None
            if l==0 and R0>.03: 
                sd=ci%17; dsp=lambda t,i,R,Pt=Pt,sd=sd: R*(1+.09*vn(np.stack([np.cos(t)*R*3,np.full(len(t),i*.37),np.sin(t)*R*3],1)+sd,1.6,21)+.05*np.sin(2*t+i*.5+sd))
            def colb(V,Th,Ri,rel,gt=gt,ft=ft,Rt=Rt):
                n_=NZ(rel); mo=moss_mask(V,n_,q,1.)*ss(.018,.10,Rt[Ri])*(.35+.65*ss(H*.85,q['crown'],V[:,1])); a=ao(V)*(1-.18*np.clip(-n_[:,1],0,1)); return np.stack([(.48+.52*a)*(.60+.40*ss(.003,.022,Rt[Ri])),gt[Ri],ft[Ri],mo],1)
            big_=2*np.pi*R0>.62 and l<2; reps=np.maximum(1,np.round(2*np.pi*Rt/pat)).astype(int) if big_ else None
            if big_: reps=np.minimum.accumulate(reps)
            cnt['br']+=tube(M,Pt,Rt,ns,colb,pat,asp,reps,dsp,v0=rs)
        # branches mortes basses + moignons
        rd=np.random.default_rng(q['seed']+6)
        for i in range(q['dead']):
            h=rd.uniform(3.2,q['crown']-.5) if i>1 else rd.uniform(2.2,4.5); a=rd.uniform(0,6.28); L=rd.uniform(.35,2.3) if i%3 else rd.uniform(.05,.14); r0=rd.uniform(.009,.019); d=np.array([np.cos(a),rd.uniform(-.05,.5),np.sin(a)]); p=np.array([np.interp(h,ax[:,1],ax[:,0]),h,np.interp(h,ax[:,1],ax[:,2])]); R=np.interp(h,ax[:,1],r[iT]); p=p+np.array([np.cos(a),0,np.sin(a)])*R*.8; subs=[(p,nz(d),L+R*.2,r0,0)]
            while subs:
                p,d,L_,r_,lv=subs.pop(0); n=max(3,int(L_/.13)+1); pts=[p]; w=np.zeros(3)
                for k in range(n): w=.6*w+rd.normal(0,.07+q['tort']*.25,3); d=nz(d+w-np.array([0,.05*k/n,0])); p=p+d*L_/n; pts.append(p); 
                if lv<2 and L_>.45: subs+=[(pts[k],nz(d+rd.normal(0,.75,3)),L_*(1-k/n)*rd.uniform(.35,.75),r_*.55,lv+1) for k in range(2,n-1) if rd.random()<.36]
                if l==2 or (l==1 and lv>0): continue
                pts=np.array(pts); kp=np.arange(len(pts)) if l==0 else np.unique([0,len(pts)//2,len(pts)-1]); Rt=np.linspace(r_,r_*.45,len(pts))[kp]; Rt[0]*=1.5; g=np.linspace(np.interp(p[1],P[iT][:,1],G[iT]),.5,len(pts))[kp]
                cnt['br']+=tube(M,pts[kp],Rt,np.full(len(kp),5 if l==0 and lv==0 else 3),lambda V,Th,Ri,rel,g=g:np.stack([.45+.5*ao(V),g[Ri]*.6,np.full(len(V),ph0),.25*ss(-.2,.8,NZ(rel)[:,1])],1),pat,asp,None,v0=i*.21)
        barks.append(M); print('   L%d bois'%l,cnt)
    out=[]; Rx=np.hypot(P[:,0]-ctr[0],P[:,2]-ctr[2])
    for l in range(3): out+=[barks[l].done(f'{name}_bark_L{l}',dict(tex=f'bark_{sp}',uvAspect=asp)),leaves[l].done(f'{name}_leaf_L{l}',dict(tex=f'leaf_{sp}'))]
    info=dict(height=float(max(P[:,1].max(),L0[4][:,1].max())),crownRadius=float(np.percentile(Rx[thin],97)+.35),crownBase=float(np.percentile(L0[4][:,1],6)),trunkRadius=float(q['rb']),species='Fagus sylvatica' if sp=='hetre' else 'Quercus petraea',sp=sp)
    return out,info
# ---------------------------------------------------------------- jeunes hetres (feuille a feuille)
def small(name):
    c=name=='hetre_c'; rng=np.random.default_rng(77 if c else 91); H=6.9 if c else 1.45; r13=.045 if c else .0095; sp='hetre'; cells=json.load(open(C+f'atlas_{sp}.json')); lc=[x for x in cells if x['kind']=='feuille']; asp=2.;pat=.5; q=dict(moss=.75 if c else .12); up=np.array([0,1.,0])
    n=int(H/.12)+1 if c else 26; y=np.linspace(0,H,n); ph=rng.uniform(0,6.28,6); A=.10*H/6.9*(1 if c else 1.4); w=1.0 if c else 4.2
    f=lambda a:A*((np.sin(y*w*.9+ph[a])-np.sin(ph[a]))*1.3+(np.sin(y*w*2.3+ph[a+1])-np.sin(ph[a+1]))*.45); ax=np.stack([f(0)+.035*y*(y/H)+(.75 if c else .12)*(y/H)**3.5,y,f(3)-.02*y-(.35 if c else .05)*(y/H)**4],1)
    zz=.012*(1 if c else .5)*ss(.5*H,H,y)*np.where(np.arange(n)%2,1,-1); ax[:,0]+=zz; Rt=r13*np.interp(y/H,[0,.05,.19,.6,.9,1],[1.45,1.15,1.,.62,.24,.05]) if c else r13*np.interp(y/H,[0,.08,.5,1],[1.35,1.,.62,.22])
    boughs=[]; h=.72 if c else .26; az=rng.uniform(0,6.28); 
    while h<H-.12*(3 if c else 1):
        t=(h-(.8 if c else .2))/(H-(.8 if c else .2)); L=((1.05+1.15*ss(0,.30,t))*(1-.80*ss(.38,1.05,t))*rng.choice([.45,.8,1,1.15],p=[.14,.2,.4,.26])*(1 if h>1.3 else 1.25)+.10 if c else .50*(1-.65*t)+.06)*rng.uniform(.70,1.18); az+=np.pi*(1+rng.normal(0,.20))+(.85 if c else .7); inc=np.radians(rng.uniform(52,84)-24*t+(16*ss(2.,1.,h) if c else 0))
        if c and len(boughs) in (6,11): inc=np.radians(27+4*len(boughs)/11); L=2.7-.06*len(boughs)*1.5
        boughs.append((h,az,L,inc)); h+=(rng.uniform(.125,.31) if c else rng.uniform(.042,.085))*(1.15-.35*t)
    P0=pal([4.2,5.0,4.0,2.5,1.5,.8,1.9,.4]); T=Twig(); own=[]; zone=[]
    for b,(h,az,L,inc) in enumerate(boughs):
        p=np.array([np.interp(h,y,ax[:,0]),h,np.interp(h,y,ax[:,2])]); d=np.array([np.sin(inc)*np.cos(az),np.cos(inc),np.sin(inc)*np.sin(az)]); a0,l0=len(T.lines),len(T.leaves); r0=min(.0032+.0054*L,np.interp(h,y,Rt)*.62) if c else .0016+.0025*L; sh=rng.normal(0,.55)
        P1=lambda g,sh=sh: int(np.clip(P0(g)+ (1 if g.random()<sh else 0) - (1 if g.random()<-sh else 0),0,7))
        big_shoot(T,rng,p,d,nz(up+rng.normal(0,.17,3)),L,r0,0,c,P1); own+=[b]*(len(T.lines)-a0); zone+=[b]*(len(T.leaves)-l0)
    beech_shoot(T,rng,ax[-1],nz(ax[-1]-ax[-3]+[.35,0,.2]),nz(np.array([-.35,.9,.1])),.34 if c else .16,.0026 if c else .0015,1,leaf=.08,inter=.033,palette=P0); k=len(T.lines)-len(own); own+=[len(boughs)]*k; zone+=[len(boughs)]*(len(T.leaves)-len(zone))
    bph=np.random.default_rng(5).random(len(boughs)+1); lv=T.leaves; pos=np.array([l[0] for l in lv]);la=NZ(np.array([l[1] for l in lv]));ln=np.array([l[2] for l in lv]);sz=np.array([l[3] for l in lv]);kd=np.array([l[4] for l in lv]); zone=np.array(zone); own=np.array(own)
    print(name,'feuilles',len(lv),'pousses',len(T.lines),'branches',len(boughs))
    org=np.array([[np.interp(b[0],y,ax[:,0]),b[0],np.interp(b[0],y,ax[:,2])] for b in boughs]+[ax[-1]]); Lb=np.array([b[2] for b in boughs]+[.4]); hw=lambda z: .30*ss(.5,H,z)
    gw=lambda p,o:np.clip(hw(p[...,1])+.68*np.clip(np.linalg.norm(p-org[o],axis=-1)/(Lb.max()*.95),0,1)**1.1,0,1)
    ext=(np.minimum(pos.min(0),ax.min(0)),np.maximum(pos.max(0),ax.max(0))); ao=AO(pos,sz**2*.38,ext,.75,.28 if c else .10); aof=lambda p:.30+.70*ao(p,5. if c else 1.4)**.9 if c else .45+.55*AO.__call__(ao,p,1.4)
    # L0 : vraies feuilles, 6 sommets / 4 triangles (pli sur la nervure + cintrage)
    m=len(lv); rg=np.random.default_rng(8); B=np.array([lc[k]['uv'] for k in kd]); asx=np.array([lc[k]['aspect'] for k in kd]); fold=rg.uniform(.12,.55,m); curl=rg.uniform(-.05,.34,m); tw=rg.normal(0,.10,m); xs=np.array([-1,0,1,-1,0,1.])*.5; ys=np.array([0,0,0,1,1,1.]); wd=sz*asx
    X=NZ(np.cross(la,ln)); lx=xs[None]*wd[:,None]; ly=ys[None]*sz[:,None]; lz=np.abs(lx)*fold[:,None]-curl[:,None]*sz[:,None]*ys[None]**2+tw[:,None]*lx*ys[None]*1.2; lz[:,[0,2]]-= (curl*sz*.10)[:,None]
    V=pos[:,None]+lx[...,None]*X[:,None]+ly[...,None]*la[:,None]+lz[...,None]*ln[:,None]; uv=np.stack([B[:,:1]+(xs+.5)*(B[:,2:3]-B[:,:1]),B[:,1:2]+(ys*.988+.010)*(B[:,3:]-B[:,1:2])],-1)
    F=np.array([[0,1,4],[0,4,3],[1,2,5],[1,5,4]]); F=(F[None]+np.arange(m)[:,None,None]*6).reshape(-1,3); V=V.reshape(-1,3); M0=Mesh(); fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); Nn=np.zeros_like(V); [np.add.at(Nn,F[:,k],fn) for k in range(3)]; Nn=NZ(Nn); sg=np.where(Nn.reshape(m,6,3).sum(1)[:,1]<0,-1,1); Nn=NZ(Nn*np.repeat(sg,6)[:,None]*.85+.15*up)
    hi=np.repeat(pos[:,1]>3.1,2) if c else np.zeros(2*m,bool); F4=F.reshape(m,4,3); far=pos[:,1]>3.1 if c else np.zeros(m,bool)   # au-dessus de 3.1 m : 2 triangles par feuille
    b0=np.arange(m)*6; F=np.concatenate([F4[~far].reshape(-1,3),np.stack([b0,b0+2,b0+5],1)[far],np.stack([b0,b0+5,b0+3],1)[far]])
    ph_=np.repeat(np.clip(bph[zone]+rg.uniform(-.05,.05,m),0,1),6); M0.add(V,uv.reshape(-1,2),np.stack([aof(V),np.repeat(gw(pos,zone),6),ph_,np.tile([.05,0,.05,1,.8,1],m)],1),F,nor=Nn)
    # L1/L2 : cartes posees sur les pousses de niveau 1 et sur les branches
    ar0=(sz**2*np.array([lc[k]['aspect']*lc[k]['coverage'] for k in kd])).sum(); cov=np.array([x['coverage']*x['size'][0]*x['size'][1] for x in cells[:4]]); Ls=[M0]
    cen=ax[np.argmin(abs(y-H*.5))]; 
    for l in (1,2):
        rg=np.random.default_rng(60+l); pp=[];aa=[];uu=[];sc=[];oo=[];wh=[]
        for (pt,rd,lvl),o in zip(T.lines,own):
            Ls_=np.linalg.norm(np.diff(pt,axis=0),axis=1).sum(); 
            if lvl<2:      # L2 = memes attaches que L1, sous-echantillonnees 
                st=.0 if lvl==1 else .55; d=pt[-1]-pt[int(st*(len(pt)-1))]; pp.append(pt[int(st*(len(pt)-1))]);aa.append(nz(d));sc.append((Ls_*(1-st)+.05)/.56);oo.append(o);wh.append(rg.choice(3,p=[.42,.36,.22]))
        pp=np.array(pp);aa=np.array(aa);sc=np.clip(np.array(sc),.35,1.5);oo=np.array(oo);wh=np.array(wh); 
        nmax={(True,1):880,(True,2):196,(False,1):100,(False,2):62}[(c,l)]
        if len(pp)>nmax: k=np.sort(rg.permutation(len(pp))[:nmax]) if l==1 else np.sort(rg.choice(len(pp),nmax,False,p=sc**1.5/(sc**1.5).sum())); pp,aa,sc,oo,wh=pp[k],aa[k],sc[k],oo[k],wh[k]
        while l==1 and ar0/(cov[wh]*sc**2).sum()<.45: k=np.sort(rg.permutation(len(pp))[:int(len(pp)*.96)]); pp,aa,sc,oo,wh=pp[k],aa[k],sc[k],oo[k],wh[k]
        gr=(3,3) if (c and l==1) else (2,3); s=np.sqrt(ar0/(cov[wh]*sc**2).sum()); pp=pp+aa*(sc*.56*max(1-s,0)*.8)[:,None]; sc=sc*s; sd_=int(rg.integers(1e9)); mk=lambda k:cards(cells[:4],np.random.default_rng(sd_),pp,aa,NZ(up+np.random.default_rng(sd_+1).normal(0,.12,(len(pp),3))),sc*k,wh,gr,.12,True,(.05,.55) if l==1 else (.05,.6)); f0=(M0.V[0],M0.U[0],M0.F[0]); kc=calib('hetre',f0,lambda k:mk(k)[:3],f0[0].min(0),f0[0].max(0),.02 if c else .008); print('   L%d cartes %d facteur %.2f x %.2f'%(l,len(pp),s,kc)); V,uv,F,fr,Nn=mk(kc); nv=gr[0]*gr[1]; Nn=Nn*np.repeat(np.where(Nn.reshape(-1,nv,3).sum(1)[:,1]<0,-1,1),nv)[:,None]; Nn=NZ(.85*Nn+.15*up+.15*NZ(V-cen)+np.repeat(np.random.default_rng(70+l).normal(0,.46,(len(pp),3)),nv,0)); Nn[:,1]=np.abs(Nn[:,1]); o=np.repeat(oo,nv); M=Mesh(); M.add(V,uv,np.stack([aof(V),gw(V,o),np.clip(bph[o],0,1),np.clip(.1+.9*fr,0,1)],1),F,nor=Nn); Ls.append(M)
    out=[]; barks=[]
    for l in range(3):
        M=Mesh(); st={0:1,1:3,2:9}[l] if c else {0:1,1:3,2:8}[l]; kp=np.unique(np.r_[np.arange(0,n,st),n-1]); n0=n
        if l==0 and c:
            yf=np.unique(np.r_[np.arange(0,3.0,.030),np.arange(3.0,4.6,.06),np.arange(4.6,H,.12),H]); from scipy.interpolate import CubicSpline
            axF=CubicSpline(y,ax)(yf); RtF=np.interp(yf,y,Rt)
        else: axF,RtF=ax[kp],Rt[kp]
        yb=np.r_[-.25,-.10,-.03] if l==0 else np.r_[-.2]; Pt=np.concatenate([np.stack([0*yb,yb,0*yb],1)*(1 if c else .4)+[0,0,0],axF]); Rb=np.r_[np.array([2.3,1.75,1.55])[:len(yb)]*r13,RtF]
        ns=np.maximum(np.interp(Rb/r13,[0,.3,1,2],{0:[5,10,20,28],1:[3,5,8,9],2:[3,3,4,5]}[l]),3).astype(int); ns=np.minimum.accumulate(ns) if c else np.full(len(Rb),{0:7,1:4,2:3}[l]); rng2=np.random.default_rng(3); ra=np.sort(rng2.uniform(0,6.28,4)); ins=[(b[1]%(2*np.pi),b[0],min(.0032+.0054*b[2],.02) if c else .0025) for b in boughs]; eyes=[(rng2.uniform(0,6.28),rng2.uniform(.25,4.),rng2.uniform(.010,.019),rng2.uniform(.0018,.0045)) for _ in range(22)] if c else []; dA=lambda t,a:(t-a+np.pi)%(2*np.pi)-np.pi
        def dsp(t,i,R,Pt=Pt): 
            yv=Pt[i][1]; q3=np.stack([np.cos(t)*R*2.5,np.full(len(t),yv),np.sin(t)*R*2.5],1); r_=R*(1+.075*vn(q3,5,61)+.075*vn(q3,2.0,62)+.035*np.sin(2*t+yv*1.3+1)+.03*np.sin(3*t-yv*2.1)+sum(.55*np.exp(-(((t-a+np.pi)%(2*np.pi)-np.pi)/.38)**2) for a in ra)*np.exp(-max(yv,-.1)/(.09 if c else .03)))
            if l==0:
                for a,h_,rb_ in ins:
                    if abs(yv-h_)<.12: e=dA(t,a)*R; dy=yv-h_; r_=r_+1.15*rb_*np.exp(-(e/(rb_*1.7+.004))**2-((dy+.010)/(rb_*2.6+.006))**2)+.32*rb_*np.exp(-((dy-rb_*1.6+.9*np.abs(e))/(.006))**2)*np.exp(-(e/(rb_*3.2))**2)     # bourrelet + pli en chevron
                for a,h_,s_,am in eyes:
                    if abs(yv-h_)<.07: e=dA(t,a)*R; e2=(e/s_)**2+((yv-h_)/(s_*.8))**2; r_=r_+am*np.exp(-e2*.55)-am*.9*np.exp(-e2*3.4)+am*.5*np.exp(-((yv-h_-s_*1.1+.55*np.abs(e))/.005)**2)*np.exp(-(e/(s_*2))**2)
                r_=r_+(.0011*vn(q3*[1,7,1],7.,63) if c else 0)
            return r_
        def cav(V,Ri,rel):
            q_=np.linalg.norm(rel,axis=1); o=np.ones(len(V))
            for i in np.unique(Ri): m_=np.nonzero(Ri==i)[0]; x=q_[m_]; o[m_]=np.clip(1-5*np.clip(nd.gaussian_filter1d(x,max(len(m_)*.06,.5),mode='wrap')-x,0,1)/np.maximum(x,.004),.45,1)
            return o
        cb=lambda V,Th,Ri,rel:np.stack([np.clip((.62+.38*aof(V))*(.60+.40*ss(.001,.016,Rb[Ri]))*(1-.45*ss(.10,-.02,V[:,1]))*cav(V,Ri,rel),0,1),hw(V[:,1]),np.full(len(V),.5),moss_mask(V,NZ(rel),q,0)],1); a=tube(M,Pt,Rb,ns,cb,pat,asp,None,dsp)
        for (pt,rd,lvl),o in zip(T.lines,own):
            if l==1 and lvl>(1 if c else 0): continue
            if l==1 and lvl==1 and len(pt)<9: continue
            if l==2 and (lvl>0 or (not c) or np.linalg.norm(pt[-1]-pt[0])<.8): continue
            if l==2: kk=np.array([0,len(pt)//2,len(pt)-1])
            else: kk=simplify(pt,rd,np.maximum(rd*.9,.0042 if l==0 else .02))
            if l==0 and len(kk)>4 and lvl==1: kk=kk[np.unique(np.linspace(0,len(kk)-1,4 if pt[0][1]>3.1 else 5).astype(int))]
            if len(kk)<3: kk=np.unique([0,len(pt)//2,len(pt)-1])
            if l==0 and lvl==2: kk=kk[[0,-1]] if c and pt[0][1]>3.1 else np.array([0,len(pt)//2,len(pt)-1])
            p_=pt[kk];r_=np.maximum(rd[kk],.0010).copy(); r_[0]*=1.25
            if l==0 and lvl==0: q1=p_[0]+(p_[1]-p_[0])*min(.35,3.2*r_[0]/max(np.linalg.norm(p_[1]-p_[0]),1e-6)); p_=np.insert(p_,1,q1,0); r_=np.r_[r_[0]*1.35,r_[0]*.86,r_[1:]]
            b=org[o]; pb=bph[o]
            def cbr(V,Th,Ri,rel,o=o,pb=pb,r_=r_): g=gw(V,np.full(len(V),o)); d=np.linalg.norm(V-org[o],axis=1); return np.stack([(.35+.65*aof(V))*(.55+.45*ss(.001,.014,r_[Ri])),g,.5+(pb-.5)*ss(0,.25,d),.30*ss(.3,1,NZ(rel)[:,1])*(np.maximum(.001,rd[0])>.006)],1)
            a+=tube(M,p_,r_,np.full(len(p_),(6 if lvl==0 and c else 3) if l==0 else 3),cbr,pat,asp,None,v0=(o*.618)%1,cap=lvl==0)
        if l==0 and c:      # bourgeons fusiformes aux extremites visibles
            for p_,d_,u_,L_,rr in T.buds[::3]: q_=np.linspace(0,1,3); a+=tube(M,p_+np.outer(q_*L_,d_),np.array([.0012,.0019,.0002]),np.full(3,3),lambda V,Th,Ri,rel:np.stack([np.full(len(V),.8),gw(V,np.full(len(V),0))*0+.6,np.full(len(V),.5),0*V[:,0]],1),pat,asp,None,cap=False) if False else 0
        barks.append(M); print('   L%d bois %d'%(l,a))
    for l in range(3): out+=[barks[l].done(f'{name}_bark_L{l}',dict(tex='bark_hetre',uvAspect=2.)),Ls[l].done(f'{name}_leaf_L{l}',dict(tex='leaf_hetre'))]
    R=np.hypot(pos[:,0],pos[:,2]); return out,dict(height=float(pos[:,1].max()+.05),crownRadius=float(np.percentile(R,98)),crownBase=float(np.percentile(pos[:,1],1)),trunkRadius=float(r13 if c else .0062),species='Fagus sylvatica',sp='hetre')
def big_shoot(T,rng,p,d,up,L,r0,level,c,pal_):
    """branche maitresse etalee en strate : axe arque + lateraux distiques portant des ramilles feuillees"""
    p=np.array(p,float); d=nz(d); droop_=.16*float(ss(2.2,.9,p[1])) if c else 0; inter=(.085 if c else .05); n=max(4,int(L/inter)); st=L/n; pts=[p.copy()]; sd=1 if rng.random()<.5 else -1; nodes=[]; bend=rng.normal(0,.016); lb=rng.uniform(.18,.85) if c else .25; hg=rng.uniform(.25,1.0) if c else .5; vb=rng.normal(0,.055,n); fin=np.array([d[0],0,d[2]]); fin=nz(fin)
    for i in range(n):
        f=(i+1)/n; u=nz(up-d*np.dot(up,d)); d=rot(d,u,bend+rng.normal(0,.035)); tgt=nz(fin+np.array([0,(.10-droop_)-(.24+.22*lb)*f+vb[max(i-1,0):i+2].sum(),0])); d=nz(d+(tgt-d)*(.10+.05*f)); h=rot(d,u,sd*.055); p=p+h*st; pts.append(p.copy()); nodes.append((p.copy(),d.copy(),sd,f)); sd=-sd
    T.lines.append((np.array(pts),r0*(1-.80*np.linspace(0,1,n+1)**.85),0))
    for q,dd,s,f in nodes[1:]:
        u=nz(up-dd*np.dot(up,dd)); Ll=(.50*L*(1-.70*f)+.06)*rng.uniform(.55,1.15)*ss(.0,.25,f+.05)
        if f<.10 or rng.random()<.08: continue
        a=nz(rot(dd,u,s*rng.uniform(.70,1.0))+u*rng.normal(-.05,.11)); beech_shoot(T,rng,q,a,nz(u+rng.normal(0,.12,3)),max(Ll,.09),r0*.42*(1-.6*f)+.0009,1,leaf=.084 if c else .078,inter=.040 if c else .036,palette=pal_,droop=lb*rng.uniform(.5,1.5),latmax=.52,latstart=.22,maxlat=6,hang=hg)
    beech_shoot(T,rng,pts[-1],d,nz(up-d*np.dot(up,d)),.16 if c else .09,r0*.22,1,leaf=.08,inter=.036,palette=pal_,hang=hg)
if __name__=='__main__':
    names=sys.argv[1:] or ['hetre_a','hetre_b','hetre_c','hetre_d','chene_a','chene_b']; J=ROOT+'/assets/trees/trees.json'
    for nme in names:
        out,info=(small if nme in('hetre_c','hetre_d') else big)(nme); meshio.save(f'assets/trees/{nme}.json',out); lod={}
        for l in range(3): b,f=len(out[2*l]['idx']),len(out[2*l+1]['idx']); lod[f'L{l}']=dict(tris=b+f,bark=b,leaf=f)
        np.savez(C+nme+'.npz',**{f"{m['name']}.{k}":m[k] for m in out for k in('pos','nor','uv','col','idx')})
        T=json.load(open(J)) if os.path.exists(J) else {}; s=info.pop('sp'); T[nme]=dict(file=f'assets/trees/{nme}.json',**{k:(round(v,3) if isinstance(v,float) else v) for k,v in info.items()},barkTex=f'bark_{s}',leafTex=f'leaf_{s}',barkUvAspect=2 if s=='hetre' else 1,lod=lod)
        json.dump({f'leaf_{x}':json.load(open(C+f'atlas_{x}.json')) for x in ('hetre','chene') if os.path.exists(C+f'atlas_{x}.json')},open(ROOT+'/assets/trees/atlas_feuillus.json','w'),indent=1); json.dump(T,open(J,'w'),indent=1); print(nme,info,{k:v['tris'] for k,v in lod.items()})
