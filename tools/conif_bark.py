"""Écorces raccordables : bark_sapin (scan fir_tree_01) et bark_chandelle (écorce décollée + bois mort argenté)."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from conif_lib import *
import meshio
def pnoise(n,lo,hi,seed,aniso=(1,1),beta=1.):
    """bruit périodique passe-bande (cycles/tuile), normalisé 0..1 par rang"""
    r=np.random.default_rng(seed).normal(size=(n,n));fy=np.fft.fftfreq(n)*n/aniso[1];fx=np.fft.rfftfreq(n)*n/aniso[0];q=np.sqrt(fy[:,None]**2+fx[None]**2);w=np.where((q>0),np.exp(-(q/hi)**2)*(1-np.exp(-(q/lo)**2))/np.maximum(q,.5)**beta,0);z=np.fft.irfft2(np.fft.rfft2(r)*w,(n,n));z/=z.std();return (.5+.5*np.tanh(z*.9)).astype('f4')
def integrate(n):
    """normale GL -> hauteur périodique (Frankot-Chellappa)"""
    gx=-n[...,0]/np.maximum(n[...,2],.2);gy=n[...,1]/np.maximum(n[...,2],.2);N=len(gx);fx=np.fft.fftfreq(N)[None]*2*np.pi;fy=np.fft.fftfreq(N)[:,None]*2*np.pi;d=fx**2+fy**2;d[0,0]=1;Z=(-1j*fx*np.fft.fft2(gx)-1j*fy*np.fft.fft2(gy))/d;Z[0,0]=0;return np.real(np.fft.ifft2(Z))
def fromh(h,k):
    gx=(np.roll(h,-1,1)-np.roll(h,1,1))*.5*k;gy=(np.roll(h,-1,0)-np.roll(h,1,0))*.5*k;return norm(np.stack([-gx,gy,np.ones_like(gx)],-1))
from scipy.ndimage import gaussian_filter as GF
def n01(h,a=1,b=99): l,u=np.percentile(h,[a,b]);return np.clip((h-l)/(u-l),0,1)
def base():
    c=lin(rd('fir_sapling/textures/fir_sapling_branches_diff_2k.jpg')[...,:3]);n=rd('fir_sapling/textures/fir_sapling_branches_nor_gl_2k.jpg')[...,:3]*2-1;r=rd('fir_sapling/textures/fir_sapling_branches_arm_2k.jpg');h=integrate(n);h=h-GF(h,70,mode='wrap');return c,norm(n),r,n01(h)
def sapin():
    c,n,arm,h=base();S=2048;g=c.mean(-1,keepdims=True);lo=np.stack([GF(c[...,k],160,mode='wrap') for k in range(3)],-1);c=c/lo*(lo*.35+.65*lo.mean((0,1)))  # retire les grandes taches qui se répètent
    c=c/c.mean((0,1))*np.array([.098,.086,.072])
    m=c.mean((0,1));c=m*(c/m)**1.18;cre=ss(.42,.12,h)[...,None];c=c*(1-cre*.45)*(1-cre*np.array([.0,.12,.22]))
    a=pnoise(S,2,9,1);gris=(ss(.45,.8,a)*ss(.35,.7,h))[...,None]*.5;c=c*(1-gris)+gris*np.array([.150,.150,.135])*(.55+.9*(c.mean(-1,keepdims=True)/.085*.5))
    l=pnoise(S,10,60,2);d=pnoise(S,2,5,3);l=l+.22*(pnoise(S,120,500,7)-.5)+.25*(pnoise(S,40,140,8)-.5);li=(ss(.72,.92,l)*ss(.45,.8,d)*ss(.25,.6,h))[...,None]*.55;c=c*(1-li)+li*np.array([.215,.235,.185])*(.75+.5*pnoise(S,60,400,4)[...,None])
    al=(ss(.55,.85,pnoise(S,1.5,6,5,(1,.5)))*ss(.2,.6,1-h*.5))[...,None]*.27;c=c*(1-al)+al*np.array([.050,.062,.026])*(.6+.8*c.mean(-1,keepdims=True)/.085)
    ro=np.clip(arm[...,1]*.9+.06*cre[...,0],.6,.95);nn=norm(n*np.array([1.25,1.25,1]))
    print('bark_sapin moyenne',c.mean((0,1)));meshio.tex('assets/tex/bark_sapin_c.webp',u8(srgb(c)),90);meshio.tex('assets/tex/bark_sapin_n.webp',u8(np.stack([nn[...,0]*.5+.5,nn[...,1]*.5+.5,ro,h],-1)),93)
def boisreel(S,seed=5):
    """bois mort scanné (dead_tree_trunk) rendu raccordable par semis de pièces à bord bruité"""
    c=lin(rd('dead_tree_trunk/textures/dead_tree_trunk_diff_2k.jpg')[880:1990,50:810,:3]);n=rd('dead_tree_trunk/textures/dead_tree_trunk_nor_gl_2k.jpg')[880:1990,50:810,:3]*2-1;c=c/np.stack([GF(c[...,k],110) for k in range(3)],-1)
    h,w=c.shape[:2];rg=np.random.default_rng(seed);C=np.zeros((S,S,3),'f4');N=np.zeros((S,S,3),'f4');Wt=np.full((S,S),1e-6,'f4');nz=pnoise(S,12,120,41,(1,.12));yy,xx=np.mgrid[0:h,0:w];e=np.minimum(np.minimum(xx,w-1-xx)/(w*.5),np.minimum(yy,h-1-yy)/(h*.5))
    pos=[(x,y) for x in np.arange(0,S,w*.42) for y in np.arange(0,S,h*.42)]
    for i,(x,y) in enumerate(pos):
        x=int(x+rg.uniform(-60,60));y=int(y+rg.uniform(-120,120));f=rg.random()<.5;cc,nn=(c[:,::-1],n[:,::-1]*np.array([-1,1,1])) if f else (c,n);Y=(y+yy)%S;X=(x+xx)%S;a=np.clip(e+.5*(nz[Y,X]-.5)*ss(0,.15,e),0,1)*rg.uniform(.7,1);a=(a**9).astype('f4');C[Y,X]+=cc*a[...,None];N[Y,X]+=nn*a[...,None];Wt[Y,X]+=a
    return C/Wt[...,None],norm(N/Wt[...,None])
def chandelle():
    """tuile 1.25 m (u) x 2 m (v). A = hauteur ; >0.5 = plaque d'écorce restante"""
    S=2048;yy,xx=np.mgrid[0:S,0:S]/S;cb,nb,arm,hb=base()
    # bois : fibres longitudinales, gerces, galeries de scolytes
    fib=pnoise(S,20,700,11,(1,.035),.55);fib2=pnoise(S,6,120,12,(1,.03),.8);wv=pnoise(S,2,8,13,(1,.5));tone=pnoise(S,1.5,7,14,(1,.35));crack=pnoise(S,8,70,15,(1,.018),.9);cr=ss(.075,.0,np.abs(crack-.5))*ss(.45,.75,pnoise(S,2,12,16,(1,.25)))
    # ondulation du fil du bois
    wx=(pnoise(S,1,5,31)-.5)*.020+(pnoise(S,4,16,32)-.5)*.003;W=lambda a:bilin(a,np.stack([xx+wx,yy],-1));fib,fib2,crack=W(fib),W(fib2),W(crack);cr=ss(.060,.0,np.abs(crack-.5))*ss(.5,.8,pnoise(S,2,12,16,(1,.25)))
    hw=.55*fib+.45*fib2-1.1*cr
    gal=np.zeros((S,S),'f4');from PIL import ImageDraw;im=Image.new('L',(S*2,S*2));dr=ImageDraw.Draw(im);rg=np.random.default_rng(3)
    for _ in range(16):
        x,y=rg.uniform(0,S*2,2);L=rg.uniform(90,170);
        for ox in(-S*2,0,S*2):
            for oy in(-S*2,0,S*2):
                r2=np.random.default_rng(int(x*7+y));dr.line([(x+ox,y+oy-L/2),(x+ox+4,y+oy+L/2)],fill=255,width=7)
                for q in np.linspace(-.46,.46,26):
                    for sd in(-1,1):
                        l=r2.uniform(60,150);p=[(x+ox,y+oy+q*L)];an=q*1.3
                        for k in range(7): an+=r2.normal(0,.12)+q*.12;p.append((p[-1][0]+sd*l/7*np.cos(an),p[-1][1]+l/7*np.sin(an)))
                        dr.line(p,fill=190,width=4)
    gal=np.asarray(im.resize((S,S),Image.BOX)).astype('f4')/255
    w=np.array([.215,.200,.172])*(1-tone[...,None])+np.array([.145,.112,.078])*tone[...,None];w=w*(.55+.8*fib[...,None])*(.75+.5*fib2[...,None]);
    wc,wnn=boisreel(S);wc=wc.mean(-1,keepdims=True)*.65+wc*.35;w=(w/ w.mean((0,1)))**.35;w=w/w.mean((0,1))*np.array([.175,.158,.130])*wc**1.15;w*=(1-.7*cr)[...,None]*(1-.22*gal)[...,None];rot_=ss(.55,1.,wv+.35*(fib2-.5))[...,None]*.45;w=w*(1-rot_)+rot_*np.array([.105,.052,.026])*(.5+fib[...,None])
    pt=(pnoise(S,250,900,18)>.93)*ss(.6,.8,pnoise(S,2,9,19));w*=(1-.6*GF(pt.astype('f4'),1.,mode='wrap'))[...,None]
    # plaques d'écorce
    edge=pnoise(S,10,160,21,(1,.6),1.2);big=.62*pnoise(S,1.2,4,22,(1.2,.45),1.6)+.0;v=big+.20*(edge-.5);t=np.percentile(v,46);mk=ss(t-.004,t+.004,v);dist=np.clip((v-t)/.05,0,1)
    # rétraction : fentes verticales dans l'écorce
    sp=bilin(pnoise(S,4,40,23,(1,.12),1.),np.stack([xx+(pnoise(S,6,40,33)-.5)*.02,yy],-1));sl=ss(.03,.0,np.abs(sp-.5))*ss(.4,.7,pnoise(S,2,8,24));mk=mk*(1-ss(.3,.7,sl))
    cb=cb/cb.mean((0,1))*np.array([.088,.074,.060]);cb=cb*(.62+.6*dist[...,None]);al=ss(.55,.85,pnoise(S,1.5,7,25))[...,None]*.5;cb=cb*(1-al)+al*np.array([.055,.064,.030])*(.5+hb[...,None]);li=(ss(.74,.94,pnoise(S,12,70,26)+.22*(pnoise(S,120,500,28)-.5)+.25*(pnoise(S,40,140,29)-.5))*ss(.4,.7,pnoise(S,2,6,27)))[...,None]*.55;cb=cb*(1-li)+li*np.array([.21,.23,.175])
    # bord interne brun-roux + ombre sur le bois
    sh=GF(mk,9,mode='wrap')*(1-mk);w=w*(1-.75*np.clip(sh*2,0,1))[...,None];lim=ss(.25,.0,dist)*mk;cb=cb*(1-.55*lim[...,None])+.55*lim[...,None]*np.array([.075,.043,.024])
    c=w*(1-mk[...,None])+cb*mk[...,None]
    hw=.6*n01(GF(wc[...,0],1.2,mode='wrap'))-.6*cr;H=(hw*.12+.10-.05*gal)*(1-mk)+mk*(.62+.24*hb+.10*dist);n=fromh(H,95/4);n=norm(np.concatenate([n[...,:2]*(.35+.65*ss(.0,.1,GF(mk,3,mode='wrap')))[...,None]+wnn[...,:2]*1.1*(1-mk[...,None]),n[...,2:]],-1));N2=norm(nb*np.array([1.2,1.2,1]));k=(mk*ss(0,.4,dist))[...,None];n=norm(np.concatenate([(n*(1-k)+(N2+n*.4)*k)[...,:2],np.maximum(n[...,2:],.3)],-1))
    ro=np.clip(.78+.12*mk-.08*fib*(1-mk),.5,.95);print('chandelle moyenne',c.mean((0,1)),'écorce',mk.mean())
    meshio.tex('assets/tex/bark_chandelle_c.webp',u8(srgb(c)),90);meshio.tex('assets/tex/bark_chandelle_n.webp',u8(np.stack([n[...,0]*.5+.5,n[...,1]*.5+.5,ro,np.clip(H,0,1)],-1)),93)
if __name__=='__main__': sapin();chandelle()
