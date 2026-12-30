"""Audit chiffre des arbres publies : python3 tools/trees_audit.py [noms]. Couverture projetee (cote / dessus), teinte, AO, normales, distance feuilles-bois, densite UV, budgets."""
import numpy as np,sys,os,subprocess,json
from PIL import Image; from scipy.spatial import cKDTree
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C=R+'/raw/trees/pub/'; names=sys.argv[1:] or ['hetre_a','hetre_b','hetre_c','hetre_d','chene_a','chene_b']
subprocess.run(['node',R+'/tools/trees_load.mjs',*names],check=True); BUD={'hetre_c':(60000,12000,1200),'hetre_d':(6000,1500,300)}
rd=lambda n:[np.fromfile(C+f'{n}.{k}','f4').reshape(-1,d) for k,d in(('p',3),('n',3),('u',2),('c',4))]+[np.fromfile(C+n+'.i','u4').reshape(-1,3).astype(int)]
tx={s:(np.asarray(Image.open(R+f'/assets/tex/leaf_{s}_c.webp')).astype('f4')/255) for s in('hetre','chene')}; rng=np.random.default_rng(0)
def pts(p,n,u,c,f,N):
    a=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]); ar=np.linalg.norm(a,axis=1)/2; k=rng.choice(len(f),N,p=ar/ar.sum()); r=rng.random((N,2)); m=r.sum(1)>1; r[m]=1-r[m]; w=np.c_[1-r.sum(1),r]; g=lambda q:(q[f[k]]*w[...,None]).sum(1); return g(p),g(u),g(c),ar.sum(),g(n)
for nm in names:
    s='chene' if 'chene' in nm else 'hetre'; T=tx[s]; bud=BUD.get(nm,(90000,22000,3000)); big=nm not in BUD; out=[]
    for l in range(3):
        b=rd(f'{nm}_bark_L{l}');lf=rd(f'{nm}_leaf_L{l}'); N=900000; P,U,K,A,Nn=pts(*lf,N); x=(U[:,0]%1*2047).astype(int);y=((1-U[:,1])*2047).clip(0,2047).astype(int); t=T[y,x]; o=t[:,3]>.4
        if l==0: mn,mx=P.min(0),P.max(0)
        res=.05 if big else (.02 if nm=='hetre_c' else .008)
        def cov(i,j): g=np.zeros(tuple((np.ceil((mx-mn)[[i,j]]/res)+1).astype(int)),bool); q=((P[o]-mn)[:,[i,j]]/res).astype(int); q=np.clip(q,0,np.array(g.shape)-1); g[q[:,0],q[:,1]]=1; return g
        S,D=cov(0,1),cov(0,2)
        # densite UV du bois (m par unite u,v)
        p,n,u,c,f=b; e1,e2=p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]; du1,du2=u[f[:,1]]-u[f[:,0]],u[f[:,2]]-u[f[:,0]]; det=du1[:,0]*du2[:,1]-du1[:,1]*du2[:,0]; ok=abs(det)>1e-9; Pu=(e1*du2[:,1:]-e2*du1[:,1:])[ok]/det[ok][:,None]; Pv=(e2*du1[:,:1]-e1*du2[:,:1])[ok]/det[ok][:,None]; ar=np.linalg.norm(np.cross(e1,e2),axis=1)[ok]/2; lu,lv=np.linalg.norm(Pu,axis=1),np.linalg.norm(Pv,axis=1); od=np.argsort(lu); cw=np.cumsum(ar[od])/ar.sum(); q=lambda z,v=lu:np.interp(v,cw,z[od]).round(2)
        od2=np.argsort(lv); cw2=np.cumsum(ar[od2])/ar.sum(); fn=np.cross(e1,e2); fl=(np.einsum('ij,ij->i',fn,n[f].mean(1))<0).mean()
        d,_=cKDTree(p).query(lf[0][:: (9 if big and l==0 else 6)]); im=lf[1]
        print(f"{nm} L{l} tris {len(f)+len(lf[4])}/{bud[l]}{' !!' if len(f)+len(lf[4])>bud[l] else ''} | feuille aire {A*o.mean():.0f} m2 couv cote {S.mean():.3f} dessus {D.mean():.3f} teinte {(t[o,:3].mean(0)*255).round().astype(int)} AO {K[o,0].mean():.2f} vent {K[o,1].mean():.2f} Ny {Nn[o,1].mean():.2f} nor<0:{(im[:,1]<0).mean():.2f} | m/u p5-50-95 {np.interp([.05,.5,.95],cw,lu[od]).round(2)} m/v {np.interp([.05,.5,.95],cw2,lv[od2]).round(2)} faces inversees {fl:.3f} | AO bois {c[:,0].mean():.2f} mousse>.3 {(c[:,3]>.3).mean():.2f} | dist attache-bois p50/p90/p99 {np.percentile(d,[50,90,99]).round(2)}")
