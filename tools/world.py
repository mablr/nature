"""Monde torique 160 m : relief, chemin, ruisseau, masques, placement. -> assets/world/{height.png,mask.png,layout.json}
height.png : RG = hauteur 16 bits (y = -6 + v*24/65535), B = profondeur d'eau de flaque (0..12 cm)
mask.png   : R chemin, G mousse, B humidité/berge, (gravier = sous l'eau)"""
import numpy as np, json, os, sys
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT=ROOT+'/assets/world'; os.makedirs(OUT,exist_ok=True)
L=160.0; N=1024; rng=np.random.default_rng(1793)
g=(np.arange(N)+0.5)*L/N; X,Z=np.meshgrid(g,g)       # tableau [iz,ix]
G=lambda a,m: gaussian_filter(a,m/(L/N),mode='wrap')  # flou en mètres
def noise(scale,seed):
    r=np.random.default_rng(seed).standard_normal((N,N)); f=np.fft.fft2(r); k=np.hypot(*np.meshgrid(np.fft.fftfreq(N,L/N),np.fft.fftfreq(N,L/N)))
    a=np.real(np.fft.ifft2(f*np.exp(-(k*scale)**2*3)*np.minimum(1,(k*scale*1.6)**2))); return a/a.std()
sm=lambda a,b,x: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
w=2*np.pi/L
# --- ruisseau le long de z, chemin le long de x (courbes périodiques)
sx=lambda z: 104+7*np.sin(w*z*1+0.7)+3.4*np.sin(w*z*3+2.1)+1.3*np.sin(w*z*7+.4)
pz=lambda x: 66+13*np.sin(w*x+0.35)+5.0*np.sin(w*x*2+1.9)+1.6*np.sin(w*x*5+.8)
def dist_curve(axis):
    t=np.linspace(0,L,6000,endpoint=False)
    c=np.stack([t,pz(t)],1) if axis=='p' else np.stack([sx(t),t],1)
    from scipy.spatial import cKDTree
    c=np.concatenate([c+[i*L,j*L] for i in(-1,0,1) for j in(-1,0,1)])
    d,i=cKDTree(c).query(np.stack([X.ravel(),Z.ravel()],1),workers=2); return d.reshape(N,N), (i%6000).reshape(N,N)*L/6000
dp,tp=dist_curve('p'); ds,ts=dist_curve('s')
# --- relief
h=1.9*noise(46,1)+0.62*noise(17,2)+0.17*noise(6,3)
h=h-h.mean()+3.1
val=sm(1.5,34,ds); h=h*(0.18+0.82*val)+0.55*(1-val)+0.55*val            # vallon
h=np.maximum(h,0.28+0.10*noise(9,4)*val+0.35*val)
_k=sm(2.2,13,ds); h=h*_k+(0.34+0.10*h+0.07*noise(5,31))*(1-_k)       # berges basses : l'eau affleure la forêt, ce n'est plus un canal
# chemin : lissage longitudinal + profil creux
hs=G(h,3.2); creux=0.10+0.75*sm(0.2,1.0,0.5+0.5*np.sin(w*tp*1+4.1))*sm(9,26,ds)
wid=1.25+0.18*np.sin(tp*0.9)+0.12*noise(5,5)
pm=1-sm(wid*0.55,wid*1.5,dp)
bank=np.exp(-((dp-wid*1.75)/0.8)**2)*creux*0.45
h=h*(1-(1-sm(wid,wid*3.2,dp)))+hs*(1-sm(wid,wid*3.2,dp)); h=h-creux*(1-sm(wid*0.7,wid*1.9,dp))+bank
rut=np.exp(-((dp-0.62)/0.17)**2)*0.055*(0.5+0.5*np.tanh(noise(4,6)))+np.exp(-(dp/0.2)**2)*-0.02
h-=rut*pm
# lit du ruisseau : mouilles, radiers, étranglements, berge concave raide et grève douce en rive convexe
side=np.sign(((X-sx(ts)+L/2)%L)-L/2); _e=.05
curv=(sx(ts+_e)-2*sx(ts)+sx(ts-_e))/_e**2; cv=np.tanh(curv*14)            # >0 : le lit tourne vers +x, la rive creusée est en -x
hw=np.clip(1.22+.46*np.sin(w*6*ts+1.1)+.30*np.sin(w*11*ts+4.0)+.20*np.sin(w*17*ts+2.2),.62,1.95)
rif=sm(.15,.85,np.sin(w*13*ts+.6)+.35*np.sin(w*5*ts+2.)); ford=np.exp(-((dp)/2.2)**2); rif=np.maximum(rif,ford)
hw=hw*(1-ford)+1.75*ford
depth=(.44*(1-rif)+.13*rif)*(1.25/hw)**.35+.035*noise(1.4,8)*(1-rif*.4); depth=np.clip(depth,.09,.62)
sg=side*ds+cv*.22*hw*(1-rif); outer=(side*cv<0)*np.abs(cv)               # axe d'écoulement rejeté vers l'extérieur du virage
edge=hw*(1+.13*noise(1.1,7)+.07*noise(.45,32)); q=np.abs(sg)/edge
inside=np.clip(1-np.maximum(q,0)**2.4,0,1); bw=(1.55-1.05*outer)*(1-ford)+2.2*ford      # largeur du talus
t_=np.clip((np.abs(sg)-edge)/bw,0,1); rise=t_*t_*(3-2*t_)*(1-outer*.0)
bed=1-rise
h=np.where(q<1,-depth*inside,h*rise+.0)
sw=edge
h+=0.05*noise(1.6,9)*(1-pm*0.7)*(1-bed)+0.018*noise(0.55,10)*(1-pm*.5)
# buttes au pied d'arbres / souches chablis
for _ in range(46):
    cx,cz=rng.uniform(0,L,2); r=rng.uniform(.8,2.4); a=rng.uniform(.12,.42)*(1 if rng.random()<.6 else -1)
    ddx=(X-cx+L/2)%L-L/2; ddz=(Z-cz+L/2)%L-L/2; h+=a*np.exp(-(ddx**2+ddz**2)/r**2)*sm(2.2,4,dp)*sm(3,5,ds)
# flaques : cuvettes sur le chemin + quelques creux en sous-bois
pn=noise(2.6,11); pud=np.clip((pn-0.95)*0.12,0,0.09)*sm(0.35,0.8,pm)*sm(2.6,4,ds)
pn2=noise(5,12); pud2=np.clip((pn2-2.2)*0.14,0,0.12)*sm(2,3,dp)*sm(4,7,ds)
pud=np.maximum(pud,pud2)
flat=G(h,1.0); k=sm(0,0.03,pud); lvl=h*(1-k)+flat*k                      # surface d'eau ~ relief lissé
h2=lvl-pud*k; water=np.clip((flat-h2)*k,0,0.12); h=h2
# --- masques
slope=np.hypot(np.gradient(h,L/N,axis=0),np.gradient(h,L/N,axis=1))
moss=np.clip(0.30+0.33*noise(7,13)+0.16*noise(1.7,14)+0.55*np.exp(-((ds-2.4)/2.2)**2)+0.4*sm(.35,.8,slope),0,1)*(1-pm)*(1-bed)
wetm=np.clip(np.exp(-(np.maximum(ds-sw*1.2,0)/1.3)**2)+0.75*pm*np.clip(.6+.4*noise(5,15),0,1)+sm(0,.03,water),0,1)
v=np.clip(np.round((h+6)/24*65535),0,65535).astype(np.uint32)
Image.fromarray(np.stack([v>>8,v&255,np.round(water/0.12*255).astype(np.uint32)],-1).astype('uint8')).save(OUT+'/height.png')
Image.fromarray((np.stack([np.clip(pm,0,1),moss,wetm],-1)*255).astype('uint8')).save(OUT+'/mask.png')
S=lambda a,x,z: map_coordinates(a,[[z/L*N-.5],[x/L*N-.5]],order=1,mode='grid-wrap')[0]
# --- placement
T=[];  # [type,x,y,z,rot,scale,tilt,tiltdir,rayon]
def far(x,z,r):
    for t in T:
        dx=(t[1]-x+L/2)%L-L/2; dz=(t[3]-z+L/2)%L-L/2
        if dx*dx+dz*dz<(r+t[8])**2: return False
    return True
clair=(47.,97.,9.5)   # clairière
nz=noise(24,20)
sap=np.clip((nz-0.35)*1.4,0,1)     # sapinière
def put(name,x,z,r,s,sink=0.05,tilt=0.0):
    T.append([name,x%L,float(S(h,x%L,z%L))-sink,z%L,rng.uniform(0,2*np.pi),s,rng.normal(0,1)*tilt,rng.uniform(0,2*np.pi),r])
def scatter(n,rad,pick,mp,ms,cl=1.0,sink=.05,tilt=.02,smin=.85,smax=1.15,acc=None):
    c=0
    for _ in range(n*14):
        if c>=n: break
        x,z=rng.uniform(0,L,2); r=rad*rng.uniform(.75,1.3)
        if S(dp,x,z)<mp or S(ds,x,z)<ms: continue
        if np.hypot(x-clair[0],z-clair[1])<clair[2]*cl: continue
        if acc and rng.random()>acc(x,z): continue
        if not far(x,z,r): continue
        nme=pick(x,z)
        if nme: put(nme,x,z,r,rng.uniform(smin,smax),sink,tilt); c+=1
    print('scatter',c,'/',n)
q=lambda x,z: S(sap,x,z)
# arbres « acteurs » placés à la main près du départ et de la clairière
start=(20.0,float(pz(20.0)))
for nme,x,dz,s in [('hetre_a',26.5,3.6,1.05),('hetre_a',14.0,-4.2,.95),('chene_a',41,-5.2,1.0),('hetre_a',58,4.6,1.1),('sapin_a',33,6.8,1.0),('hetre_c',24.2,-3.3,1.),('hetre_c',36,3.7,1.1)]:
    put(nme,x,float(pz(x))+dz,1.0,s)
scatter(300,1.9,lambda x,z: rng.choice(['hetre_a','chene_a'],p=[.72,.28]) if rng.random()>q(x,z) else 'sapin_a',2.6,3.0)
scatter(360,1.15,lambda x,z: rng.choice(['hetre_b','chene_b'],p=[.78,.22]) if rng.random()>q(x,z) else 'sapin_b',2.1,2.4,tilt=.045)
scatter(14,1.2,lambda x,z:'chandelle_a',3.2,3)
scatter(330,1.0,lambda x,z:'hetre_c' if rng.random()>q(x,z)*.8 else 'sapin_c',2.0,2.2,.55,tilt=.06,smin=.6,smax=1.2,acc=lambda x,z: .35+.65*(S(noise(13,21),x,z)>0.1) if False else 1)
trees=len(T)
# accessoires
for nme,x,z,s in [('tronc_couche_a',clair[0]+1.5,clair[1]-2.5,1.0),('souche_a',clair[0]-4.2,clair[1]+1.2,1.0),('souche_b',29.0,float(pz(29))-2.6,1.0),('tronc_couche_b',11.5,float(pz(11.5))+3.4,1.0)]: put(nme,x,z,.6,s,.04)
scatter(20,1.4,lambda x,z: rng.choice(['tronc_couche_a','tronc_couche_b']),3.4,3.6,.6,.05,.03,.8,1.15)
scatter(26,.6,lambda x,z: rng.choice(['souche_a','souche_b']),1.9,2.6,.8,.05,.03,.75,1.2)
scatter(190,.35,lambda x,z: rng.choice(['branche_a','branche_b','branche_c']),1.0,1.6,.3,.0,.05,.7,1.3)
rk=noise(16,22)
scatter(150,.55,lambda x,z: rng.choice(['rocher_a','rocher_b','rocher_c','rocher_d']),1.5,2.2,.7,.12,.12,.6,1.5,acc=lambda x,z: float(np.clip(S(rk,x,z)-.5,0.03,1)))
# rochers du ruisseau : blocs émergés sur les radiers et dans les étranglements, galets ailleurs
c=0; RF=lambda x,z:S(rif,x,z)
barre=np.zeros(N); RAY=dict(rocher_a=.78,rocher_c=.36,rocher_d=.18)
def passe(nm,x,z,s_,part=.42):                       # le courant garde toujours plus de la moitié de la section
    r=RAY[nm]*s_; i=np.arange(int((z-r)/L*N),int((z+r)/L*N)+1)%N; w_=2*float(S(hw,x%L,z))
    if (barre[i]+2*r).max()>part*w_: return False
    barre[i]+=2*r; return True
def rk_(nm,x,z,s_,r,sink): put(nm,x,z,r,s_,sink,.12)
for _ in range(6000):
    if c>=64: break
    z=rng.uniform(0,L); x=float(sx(z))+rng.uniform(-1.05,1.05)*float(S(hw,sx(z)%L,z))
    if S(dp,x%L,z)<2.0 or rng.random()>.18+.82*RF(x%L,z): continue
    nm=str(rng.choice(['rocher_a','rocher_c'],p=[.7,.3])); s_=float(rng.uniform(.5,1.2))*(1.9 if nm=='rocher_c' else 1)
    if not far(x%L,z,.42*s_ if nm=='rocher_a' else .26*s_): continue
    if not passe(nm,x,z,s_,.55): continue
    rk_(nm,x,z,s_,.5*s_ if nm=='rocher_a' else .3*s_,.06*s_); c+=1
print('blocs',c); c=0
for _ in range(6000):
    if c>=260: break
    z=rng.uniform(0,L); x=float(sx(z))+rng.normal(0,.9)*float(S(hw,sx(z)%L,z))
    if S(dp,x%L,z)<1.7 or not far(x%L,z,.2): continue
    nm=str(rng.choice(['rocher_a','rocher_c','rocher_d'],p=[.3,.25,.45])); s_=float(rng.choice([.30,.45,.62],p=[.4,.4,.2]))*(1.9 if nm=='rocher_d' else 1)
    if not passe(nm,x,z,s_,.6): continue
    rk_(nm,x,z,s_,.16,.04); c+=1
# pas japonais du gué
fz=[z for z in np.linspace(0,L,4000) if abs(pz(sx(z)%L)-z)<.03]; print('gué z',fz[:3])
types=sorted({t[0] for t in T})
lay=dict(L=L,types=types,trees=trees,start=start,clair=clair,inst=[[types.index(t[0])]+[round(float(v),3) for v in t[1:]] for t in T],
 path=[[round(float(x),2),round(float(pz(x)),2)] for x in np.linspace(0,L,161)[:-1]],stream=[[round(float(sx(z)),2),round(float(z),2)] for z in np.linspace(0,L,161)[:-1]])
NB,CB=3072,160; _z=(np.arange(NB)+.5)*L/NB                              # bande de calcul du ruisseau : cellules de 5,2 cm, décalées rangée par rangée
lay['bande']=dict(n=NB,c=CB,off=[int(v) for v in np.round(sx(_z)/(L/NB)-CB/2)])
json.dump(lay,open(OUT+'/layout.json','w'))
np.savez_compressed(ROOT+'/raw/world.npz',h=h.astype('f4'),hw=hw.astype('f4'),rif=rif.astype('f4'),pm=pm,ds=ds,dp=dp,water=water)
print('h',h.min(),h.max(),'arbres',trees,'total',len(T),{t:sum(1 for u in T if u[0]==t) for t in types})
if '--view' in sys.argv:
    im=np.clip((h+0.5)/9,0,1)[...,None]*np.array([200,190,170]); ly=np.clip(0.5+ (np.gradient(h,axis=1)-np.gradient(h,axis=0))*5,0,1)[...,None]
    im=im*(.4+.9*ly); im[h<0]=[60,90,140]; im=im*(1-pm[...,None]*.4)+np.array([150,110,70])*pm[...,None]*.4; im[water>.01]=[90,140,220]
    from PIL import ImageDraw; I=Image.fromarray(np.clip(im,0,255).astype('uint8')); d=ImageDraw.Draw(I)
    col=dict(hetre_a=(255,170,40),hetre_b=(255,210,90),hetre_c=(250,250,120),chene_a=(200,90,30),chene_b=(220,130,80),sapin_a=(20,110,40),sapin_b=(40,160,70),sapin_c=(90,220,120),chandelle_a=(255,255,255))
    for t in T:
        r=(t[8]*2.2 if t[0] in col else 1.5); x,z=t[1]/L*N,t[3]/L*N; d.ellipse([x-r,z-r,x+r,z+r],fill=col.get(t[0],(255,60,200)))
    I.save(ROOT+'/shots/world.png')
