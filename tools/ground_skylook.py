import sys,os,glob,numpy as np; sys.path.insert(0,os.path.dirname(__file__))
from ground_hdr import read_hdr; from PIL import Image, ImageDraw
R=os.path.join(os.path.dirname(__file__),'..'); L=sorted(glob.glob(R+'/raw/ground/sky/*_1k.hdr'))
S=Image.new('RGB',(3*640,-(-len(L)//3)*165))
for k,p in enumerate(L):
    a=read_hdr(p); h,w,_=a.shape; Y=a@[.2126,.7152,.0722]
    el=(0.5-(np.arange(h)+.5)/h)*np.pi; W=np.cos(el)[:,None]*np.ones(w); up=el>0
    m=(Y*W)[up].sum()/W[up].sum(); i=np.unravel_index(Y.argmax(),Y.shape)
    col=(a*W[...,None])[up].reshape(-1,3).sum(0)/W[up].sum(); col/=col@[.2126,.7152,.0722]
    n=os.path.basename(p)[:-15]; print(f'{n:30s} mean {m:.3f} max/mean {Y.max()/m:.0f} sunEl {np.degrees(el[i[0]]):.1f} u {i[1]/w:.2f} col {col.round(2)} hor/zen {np.median(Y[int(h*.45):int(h*.49)])/np.median(Y[:h//8]):.2f}')
    x=a[:h//2]/m*.45; x=np.clip(1-np.exp(-x*1.6),0,1)**(1/2.2)
    im=Image.fromarray((x*255).astype('uint8')).resize((640,160)); ImageDraw.Draw(im).text((4,4),n+f' el{np.degrees(el[i[0]]):.0f}',fill=(255,255,0),stroke_width=2,stroke_fill=0)
    S.paste(im,((k%3)*640,(k//3)*165))
S.save(R+'/shots/ground/skies.jpg',quality=88)
