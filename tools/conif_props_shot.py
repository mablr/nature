import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import conif_rend as R,numpy as np
from PIL import Image
for nm in sys.argv[1].split(','):
    J=R.loadjson(f'assets/props/{nm}.json');ims=[]
    P=J[nm+'_L0'][0].copy();P[:,1]=np.maximum(P[:,1],0);c=(P.max(0)+P.min(0))/2;d=np.linalg.norm(P.max(0)-P.min(0))
    for l,vs in ((0,((.35,.4,1),(-.8,.55,-.7))),(1,((.35,.4,1),)),(2,((.35,.4,1),))):
        s=R.reset(800,450,12,exposure=.5);m=R.pbr('m',R.ROOT+f'/assets/tex/prop_{nm}_c.webp',R.ROOT+f'/assets/tex/prop_{nm}_n.webp');R.add('x',J[f'{nm}_L{l}'],m);R.ground()
        for v in vs:
            v=np.array(v)/np.linalg.norm(v);R.cam(c+v*d*(1.05 if d<3 else .85),c-np.array([0,.03*d,0]),42);f=f'{R.ROOT}/shots/conif/_t{len(ims)}_{nm}.png';R.render(f);ims.append(Image.open(f).convert('RGB'));ims[-1].load();os.remove(f)
    W=Image.new('RGB',(1600,900))
    for i,im in enumerate(ims): W.paste(im,(i%2*800,i//2*450))
    W.save(f'{R.ROOT}/shots/conif/prop_{nm}.jpg',quality=90)
