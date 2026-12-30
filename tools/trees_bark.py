"""Ecorces raccordables 2048^2 : hetre (scan Poly Haven chinese_hackberry_bark, 1:2 compresse en v -> uvAspect 2) et chene (tree_bark_03 demousse). CC0.
c : albedo sRGB (A=255) ; n : RG normale GL, B rugosite, A hauteur"""
import numpy as np, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from PIL import Image; from scipy import ndimage as nd
from trees_leaf import srgb2lin,lin2srgb,noise,fbm,smooth,ROOT; import meshio
R=ROOT+'/raw/trees/bark/'; S=2048
def ld(n,mode='RGB'): 
    a=np.asarray(Image.open(R+n)); 
    if a.dtype==np.uint16 or a.dtype==np.int32: a=a/65535.
    elif a.dtype==np.uint8: a=a/255.
    return a.astype('f4')
def half(a): return .5*(a[0::2]+a[1::2])
def nrm(n): n=n*2-1; n[...,2]=np.maximum(n[...,2],.05); return n/np.linalg.norm(n,axis=-1,keepdims=True)
def hetre():
    rng=np.random.default_rng(5); c=srgb2lin(ld('chinese_hackberry_bark_diff.jpg')); h=ld('chinese_hackberry_bark_disp.png'); n=nrm(ld('chinese_hackberry_bark_nor_gl.png')[...,:3]); r=ld('chinese_hackberry_bark_rough.jpg'); r=r if r.ndim==2 else r[...,0]
    c=half(c);h=half(h);n=half(n);r=half(r); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    L=c@np.array([.3,.6,.1]); low=nd.gaussian_filter(L,160,mode='wrap'); D=np.log(np.maximum(L,.004)/np.median(L)); Dl=nd.gaussian_filter(D,130,mode='wrap'); D=D-.75*Dl
    chrom=c/np.maximum(L,.004)[...,None]; chrom=chrom/chrom.reshape(-1,3).mean(0)
    lich=smooth(.45,1.05,nd.gaussian_filter(D,1.2,mode='wrap'))
    ns=lambda sy,sx: (lambda z:z/z.std())(nd.gaussian_filter(rng.standard_normal((S,S)),(sy,sx),mode='wrap'))
    big=ns(150,110)*.6+ns(55,60)*.5+ns(18,30)*.35
    # nappes pales de lichen crustace a bord net + mouchetures
    e=ns(26,48)+.55*ns(9,16)+.30*ns(3,5)+.45*ns(110,90); pale=smooth(.95,1.45,e); pale2=smooth(1.25,1.5,ns(12,22)+.3*ns(3,5)+.35*ns(90,90))
    streak=ns(260,14)+.6*ns(120,6); wr=ns(1.1,26)*.6+ns(1.6,60)*.4
    D=D+.55*(D-nd.gaussian_filter(D,2.2,mode='wrap')); lum=.225*np.exp(.52*D+.085*big+.07*streak-.075*np.abs(wr)+.055*ns(.8,1.1)+.05*ns(2,4))
    base=np.array([1.035,1.0,.895]); grn=np.array([.93,1.03,.78]); wm=np.array([1.10,.99,.84])
    g=smooth(-.1,1.7,-big+.8*streak)[...,None]; w=smooth(.2,1.6,ns(70,50))[...,None]
    tint=base*(1-.55*g)+grn*.55*g; tint=tint*(1-.35*w)+wm*.35*w
    col=lum[...,None]*tint*(chrom**.30)
    lc=np.array([.375,.385,.345])
    for m,a,k in ((lich,.50,1.),(pale*np.clip(.75+.25*ns(40,40),0,1),.24,.95),(pale2,.36,1.04)): col=col*(1-a*m[...,None])+lc*k*(.70+.30*np.exp(.6*D)*np.exp(.06*ns(.8,1.1)))[...,None]*a*m[...,None]
    dark=smooth(2.3,3.1,ns(1.2,2.6)+.6*ns(40,40)); col*=(1-.38*dark)[...,None]
    dk=nd.gaussian_filter(h,30,mode='wrap')-h; col*=np.exp(-5.*np.clip(dk,0,.12))[...,None]
    hh=(h-nd.gaussian_filter(h,220,mode='wrap')); hh=np.clip(.5+hh*3.2+.010*wr+.035*(lich+.6*pale)*.6,0,1)
    dy,dx=np.gradient(nd.gaussian_filter(.9*wr*.6+1.6*(lich*.8+pale*.7+pale2*.6)-1.5*dark+.35*ns(1.2,1.6),.8,mode='wrap')); n2=n.copy(); n2[...,0]=n[...,0]*1.25-dx*.55; n2[...,1]=n[...,1]*1.25+dy*.45; n2/=np.linalg.norm(n2,axis=-1,keepdims=True)
    ro=np.clip(.62+.5*(r-r.mean())+.10*lich+.07*pale+.03*big,.35,.95); return col,n2,ro,hh
def chene():
    rng=np.random.default_rng(6); c=srgb2lin(ld('tree_bark_03_diff.jpg')); h=ld('tree_bark_03_disp.png'); n=nrm(ld('tree_bark_03_nor_gl.png')[...,:3]); r=ld('tree_bark_03_rough.jpg'); r=r if r.ndim==2 else r[...,0]
    x=(np.arange(S)+.5)/S; wx=smooth(.235,.30,x)*smooth(.86,.80,x)       # 1 = zone propre (chene nu)
    sh=(int(.37*S),S//2); f=lambda a:np.roll(a,sh,(0,1))
    e=np.array([1]);  hn=(h-nd.gaussian_filter(h,60,mode='wrap'))
    W=np.repeat(wx[None],S,0); edge=4*W*(1-W); W=np.clip(W+edge*np.clip((hn-f(hn))*14,-.5,.5)+edge*.12*nd.gaussian_filter(rng.standard_normal((S,S)),12,mode='wrap')*12,0,1); W=smooth(.25,.75,W)
    mix=lambda a:(a*(W[...,None] if a.ndim==3 else W)+f(a)*(1-(W[...,None] if a.ndim==3 else W)))
    h=h-nd.gaussian_filter(h,200,mode='wrap'); c,h,n,r=[mix(a) for a in (c,h,n,r)]; n/=np.linalg.norm(n,axis=-1,keepdims=True)
    L=c@np.array([.3,.6,.1]); chrom=c/np.maximum(L,.01)[...,None]; chrom/=chrom.reshape(-1,3).mean(0); Ll=nd.gaussian_filter(L,120,mode='wrap'); L=L/Ll
    ns=lambda sy,sx: (lambda z:z/z.std())(nd.gaussian_filter(rng.standard_normal((S,S)),(sy,sx),mode='wrap'))
    ha=h-nd.gaussian_filter(h,45,mode='wrap'); hs=ha.std(); cre=smooth(.2,-2.0,ha/hs); rid=smooth(.3,1.6,ha/hs)
    big=ns(120,60); lum=.140*L**1.15*np.exp(.13*big+.05*ns(8,5))*(1-.58*cre)*(1+.16*rid)
    tint=np.array([1.09,1.0,.85])*(1-cre[...,None])+np.array([1.24,.98,.72])*cre[...,None]; g=(smooth(.3,1.8,ns(200,80)+.3*ns(20,10))*(1-cre))[...,None]; tint=tint*(1-.5*g)+np.array([.95,1.04,.74])*.5*g
    col=lum[...,None]*tint*chrom**.45
    li=(smooth(1.15,1.5,ns(16,12)+.5*ns(5,4)+.5*ns(90,60))*smooth(-.6,.5,ha/hs))[...,None]; col=col*(1-.45*li)+np.array([.27,.285,.235])*.45*li
    n=n.copy(); n[...,:2]*=1.3; n/=np.linalg.norm(n,axis=-1,keepdims=True)
    return col,n,np.clip(.80+.5*(r-r.mean())+.05*cre,.5,1),np.clip(.55+h/(5.5*h.std()),0,1)
if __name__=='__main__':
    for sp in sys.argv[1:] or ['hetre','chene']:
        col,n,ro,h=globals()[sp](); c=lin2srgb(np.clip(col,.012,.6)); print(sp,'moyenne sRGB',(c.reshape(-1,3).mean(0)*255).round(),'lin',col.reshape(-1,3).mean(0).round(3),'h',h.mean(),h.std())
        o=np.full((S,S,4),255,'u1'); o[...,:3]=(c*255+.5).astype('u1'); meshio.tex(f'assets/tex/bark_{sp}_c.webp',o[...,:3],90)
        d=np.dstack([n[...,:2]*.5+.5,ro,h]); meshio.tex(f'assets/tex/bark_{sp}_n.webp',(np.clip(d,0,1)*255+.5).astype('u1'),92)
        W=Image.new('RGB',(2000,1000)); a=o[...,:3]
        if sp=='hetre': a=np.repeat(a,2,0)
        W.paste(Image.fromarray(np.tile(a,(1 if sp=='hetre' else 2,2,1))).resize((1000,1000),Image.LANCZOS),(0,0)); W.paste(Image.fromarray(a[600:1600,600:1600]),(1000,0)); W.save(ROOT+f'/shots/feuillus/ecorce_{sp}.jpg',quality=90)
