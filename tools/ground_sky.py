"""Ciels -> assets/sky/<nom>_512.png (RGBE empilé), <nom>_bg.webp, sky.json"""
import sys,os,json,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ground_hdr import read_hdr; from PIL import Image; from scipy import ndimage as ndi
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LUM=np.array([.2126,.7152,.0722]); W,H=2048,1024
srgb=lambda l:np.where(l<=.0031308,l*12.92,1.055*np.clip(l,1e-9,None)**(1/2.4)-.055)
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
el=(.5-(np.arange(H)+.5)/H)*np.pi; az=((np.arange(W)+.5)/W-.5)*2*np.pi
def grids(h,w):
    e=(.5-(np.arange(h)+.5)/h)*np.pi; a=((np.arange(w)+.5)/w-.5)*2*np.pi; A,E=np.meshgrid(a,e)
    return np.stack([np.cos(E)*np.cos(A),np.sin(E),np.cos(E)*np.sin(A)],-1),np.cos(E)*(np.pi/h)*(2*np.pi/w)
D,dO=grids(H,W)
def Y(d):
    x,y,z=d[...,0],d[...,1],d[...,2]; o=np.ones_like(x)
    return np.stack([.282095*o,.488603*y,.488603*z,.488603*x,1.092548*x*y,1.092548*y*z,.315392*(3*z*z-1),1.092548*x*z,.546274*(x*x-y*y)],-1)
AL=np.array([np.pi]+[2*np.pi/3]*3+[np.pi/4]*5)
# nom: (source, saturation, contraste, teinte, échelle relative, k du fond)
CFG=dict(overcast=('mud_road',.45,1.0,(1.,1.,1.),1.0,1.15),mist=('kloofendal_misty_morning',.35,.8,(.99,1.,1.015),.45,.95),storm=('overcast_soil',1.,1.75,(.97,1.,1.05),.22,.55),sunny=('sunflowers',.95,1.,(1.03,.985,1.02),1.6,.62))
def smooth_wrap(a,s):
    return np.stack([ndi.gaussian_filter(a[...,i],s,mode=('nearest','wrap')) for i in range(3)],-1)
def build(n):
    src,sat,con,tint,rel,k=CFG[n]; a=read_hdr(f'{R}/raw/ground/sky/{src}_4k.hdr'); a=a.reshape(H,2,W,2,3).mean((1,3)); info={}
    if n=='sunny':
        # élévation comprimée 43° -> 28° (loi monotone el^p) puis azimut -> +X+Z
        L=a@LUM; i=np.unravel_index(L.argmax(),L.shape); e0=el[i[0]]; e1=np.radians(28.); p=np.log(e1/(np.pi/2))/np.log(e0/(np.pi/2))
        es=np.where(el>0,(np.pi/2)*(np.clip(el,1e-6,None)/(np.pi/2))**(1/p),el); rows=(.5-es/np.pi)*H-.5; shift=.625*W-.5-i[1]
        Yr,X=np.meshgrid(rows,np.arange(W)-shift,indexing='ij'); a=np.stack([ndi.map_coordinates(a[...,c],[Yr,X],order=1,mode='grid-wrap') for c in range(3)],-1); L=a@LUM; m=(L*dO)[:H//2].sum()/dO[:H//2].sum(); i=np.unravel_index(L.argmax(),L.shape); s=D[i]
        # centroïde du disque
        w=np.where(L>L.max()*.3,L,0)*dO; s=(D*w[...,None]).sum((0,1)); s/=np.linalg.norm(s)
        ang=np.degrees(np.arccos(np.clip(D@s,-1,1))); ring=np.median(L[(ang>5)&(ang<7)]); print('  anneau 5-7° L/moy',ring/m,'max',L.max()/m)
        T=ring*1.25; Ln=np.where(L>T,T*(1+.9*(1-np.exp(-(L/T-1)*.35))),L); near=1-ss(9,16,ang); Ln=L*(1-near)+Ln*near
        # couleur du coeur : celle de l'anneau (les pixels proches du disque sont saturés)
        rc=np.median(a[(ang>5)&(ang<8)],0); rc/=rc@LUM; core=(1-ss(1.5,6,ang))[...,None]; col=a/L[...,None]*(1-core)+rc*core
        b=Ln[...,None]*col; g=smooth_wrap(b,3.); t=(1-ss(2.5,6,ang))[...,None]; b=b*(1-t)+g*t; rem=np.clip(a-b,0,None); ds=(rem*dO[...,None]*(ang<16)[...,None]).sum((0,1)); a=b
        info=dict(sunDir=[round(float(x),4) for x in s],sunElevationDeg=round(float(np.degrees(np.arcsin(s[1]))),2),sunAzimuthDeg_atan2zx=round(float(np.degrees(np.arctan2(s[2],s[0]))),2),_rem=ds)
    L=(a@LUM)[...,None]; up=slice(0,H//2); m=(L[up,:,0]*dO[up]).sum()/dO[up].sum(); a=(L+(a-L)*sat)*np.array(tint)
    if con!=1: L=(a@LUM)[...,None]; g=np.exp((np.log(np.maximum(L,1e-6))*dO[...,None])[up].sum()/dO[up].sum()); a=a*(L/g)**(con-1)
    if n=='storm':   # zénith aussi sombre que le reste, hautes lumières comprimées
        L=(a@LUM); pr=ndi.gaussian_filter1d(L.mean(1),30); a=a*((pr.mean()/pr)**.62)[:,None,None]; L=(a@LUM)[...,None]; mm=np.median(L[up]); a=a*np.where(L>1.6*mm,(1.6*mm+1.3*mm*(1-np.exp(-(L-1.6*mm)/(1.3*mm))))/L,1)
    if n=='sunny':   # voile doré du matin autour du soleil et vers l'horizon
        ang=np.degrees(np.arccos(np.clip(D@s,-1,1))); q=(np.exp(-(ang/38)**2)*.85+np.exp(-(np.degrees(np.abs(el))[:,None]/9)**2)*.35).clip(0,1)[...,None]; a=a*(1-q+q*np.array([1.13,1.,.76]))
    # hémisphère inférieur : l'horizon se fond dans une couleur de sol brumeux (rebond brun sombre) pour l'éclairage
    hz=a[(el>np.radians(1.))&(el<np.radians(5))].mean(0); hz=smooth_wrap(np.repeat(hz[None],8,0),40)[0][None]; q=ss(np.radians(0),np.radians(26),-el)[:,None,None]; hz=hz*(1-q)+hz.mean(1,keepdims=True)*q; t=1-ss(np.radians(-1.),np.radians(1.5),el); t=t[:,None,None]
    bg=a*(1-t)+hz*t
    mean=(a*dO[...,None])[up].sum((0,1))/dO[up].sum(); lumm=mean@LUM; grd=mean*np.array([.13,.095,.06])*1.0
    f=(1-ss(np.radians(-10),np.radians(-.5),el))[:,None,None]; env=bg*(1-f)+grd*f
    raw=m; sc=1/lumm; env=env*sc; bg=bg*sc; mean=mean*sc
    # --- 512x256 RGBE empilé
    e=env.reshape(256,4,512,4,3); w=dO.reshape(256,4,512,4)[...,None]; e=(e*w).sum((1,3))/w.sum((1,3)); mx=np.maximum(e.max(-1),1e-9); E=np.ceil(np.log2(mx)+1e-9); rgb=np.round(e/2.**E[...,None]*255); 
    im=np.concatenate([rgb,np.repeat((E+128)[...,None],3,-1)],0).astype('uint8'); Image.fromarray(im).save(f'{R}/assets/sky/{n}_512.png',optimize=True)
    chk=im[:256]/255.*2.**(im[256:].astype(float)-128); print('  err rgbe max',np.abs(chk/e-1).max())
    d,o=grids(256,512); sh=np.einsum('hwc,hwk,hw->kc',chk,Y(d),o); up2=d[...,1]>0; print('  lum moy sup',(chk@LUM*o)[up2].sum()/o[up2].sum())
    # --- fond visible
    rng=np.random.default_rng(3); c=1-np.exp(-k*bg); Image.fromarray(np.clip(srgb(c)*255+rng.random(c.shape)-.0,0,255).astype('uint8')).save(f'{R}/assets/sky/{n}_bg.webp','WEBP',quality=93,method=5,use_sharp_yuv=True)
    J=dict(source='Poly Haven '+src+'_puresky (CC0)',env=f'{n}_512.png',bg=f'{n}_bg.webp',sourceMeanLuminance=round(float(raw),4),relativeScale=rel,meanColorUpper=[round(float(x),4) for x in mean],horizonColor=[round(float(x),4) for x in (hz[-1].mean(0)*sc)],zenithColor=[round(float(x),4) for x in (bg[:120].mean((0,1)))],groundColor=[round(float(x),4) for x in grd*sc],bgK=k,maxLuminance=round(float((env@LUM).max()),2),
        shRadiance=[[round(float(x),5) for x in r] for r in sh],shIrradiance=[[round(float(x),5) for x in r] for r in sh*AL[:,None]])
    Eup=float((sh*AL[:,None]*Y(np.array([0,1.,0]))[:,None]).sum(0)@LUM); J['skyIrradianceUp']=round(Eup,3)
    if '_rem' in info:
        q=info.pop('_rem')*sc; J['removedSunNormalIrradiance']=[round(float(x),2) for x in q]; J['removedSunToSkyUp']=round(float(q@LUM)/Eup,2); J['suggestedSunColor']=[1.,.80,.56]; J['suggestedSunNormalIrradiance']=round(4.*Eup,2)
    J.update(info); print(n,{k:v for k,v in J.items() if k[:2]!='sh'}); return J
def main():
    J=dict(_doc=dict(
        envFormat='PNG RVB opaque 512x512, donnees brutes (colorSpace=NoColorSpace, filtre nearest, sans mipmaps, colorSpaceConversion none). Moitie HAUTE (lignes 0-255) = mantisse RVB, moitie BASSE (lignes 256-511) = exposant E replique sur RVB. radiance = (RVB8/255) * 2^(E8-128). Decoder avant tout filtrage (ex. dans une Float/HalfFloat 512x256).',
        mapping='equirectangulaire three.js : u=atan2(z,x)/(2pi)+0.5, v(haut->bas)=0.5-asin(y)/pi ; monde Y haut',
        bgFormat='sRGB 2048x1024, couleur lineaire = 1-exp(-bgK*L) par canal ; inverse L = -ln(1-c)/bgK, meme normalisation que env',
        normalisation='luminance moyenne (ponderee angle solide) de l hemisphere superieur = 1.0 ; multiplier par relativeScale pour l ecart d exposition entre meteos (echelle photometrique plausible, overcast = 1 ~ 2500 cd/m2 ; valeurs choisies, pas mesurees). sourceMeanLuminance = moyenne brute du HDRI.',
        lowerHemisphere='sous l horizon : fondu -0.5..-10 deg vers groundColor (rebond de sous-bois) dans env ; couleur d horizon prolongee dans bg',
        sh='9 lignes x RVB, base reelle standard Y haut, ordre [Y00, Y1-1(y), Y10(z), Y11(x), Y2-2(xy), Y2-1(yz), Y20(3z2-1), Y21(xz), Y22(x2-y2)], constantes .282095 .488603 1.092548 .315392 .546274 (= THREE.SphericalHarmonics3). shRadiance : coefficients de radiance, directement utilisables dans THREE.LightProbe. shIrradiance = shRadiance * [pi, 2pi/3 x3, pi/4 x5] : E(n)=somme c_i*Y_i(n), radiosite diffuse = albedo/pi*E.',
        sun='sunny : disque retire et adouci, halo garde ; ajouter une directionnelle depuis sunDir (vers le soleil). removedSunNormalIrradiance = eclairement normal retire du HDRI, memes unites ; suggestedSun* = proposition artistique (matin d octobre voile).'))
    for n in CFG: J[n]=build(n)
    json.dump(J,open(R+'/assets/sky/sky.json','w'),indent=1,ensure_ascii=False)
main()
