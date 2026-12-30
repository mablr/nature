# Classe les prises d'une espece par rapport signal/fond dans sa bande et fabrique une planche des meilleures fenetres
import sys,glob,json,numpy as np,subprocess
from scipy.signal import butter,sosfilt
from PIL import Image,ImageDraw
sys.path.insert(0,'tools')
sys.argv,av=['x','/dev/null'],sys.argv
B={'Erithacus':(3000,9000),'Troglodytes':(3000,9000),'Turdus':(1500,8000),'Fringilla':(2000,8000),'Parus':(2500,8000),'Periparus':(3000,9000),'Cyanistes':(3500,9500),'Garrulus':(1200,6000),'Dendrocopos':(500,8000),'Dryocopus':(700,6000),'Buteo':(1200,5000),'Corvus':(500,3500),'Columba':(300,900),'Strix':(500,1600),'Cervus':(120,1500),'Sitta':(1500,6000),'Regulus':(5000,9500)}
import audio_spec as A
def main(sp,n=18,win=9):
  lo,hi=next(v for k,v in B.items() if sp.startswith(k)); R=[]
  for j in glob.glob(f'raw/audio/inat/{sp}*/*.json'):
    m=json.load(open(j)); f=[x for x in glob.glob(j[:-5]+'.*') if not x.endswith('json')]
    if not f: continue
    x=A.load(f[0])
    if len(x)<A.SR*1.5: continue
    s=sosfilt(butter(4,[lo,min(hi,15500)],'band',fs=A.SR,output='sos'),x)
    h=A.SR//20; k=len(s)//h; e=np.sqrt((s[:k*h].reshape(k,h)**2).mean(1))+1e-7
    w=min(k,int(win*20)); c=np.convolve(np.sort(e)[::-1][:1]*0+e,np.ones(w),'valid'); i=int(np.argmax([np.percentile(e[q:q+w],92) for q in range(0,max(1,k-w+1),5)]))*5
    seg=e[i:i+w]; snr=20*np.log10(np.percentile(seg,95)/np.percentile(e,8)) ; 
    tot=np.sqrt((x[i*h:(i+w)*h]**2).mean()); inb=np.sqrt((seg**2).mean()); snr2=20*np.log10(inb/ (tot+1e-9))
    R.append((snr+1.0*snr2,snr,f[0],i/20,m))
  R.sort(key=lambda r:-r[0]); W,H=500,120; S=Image.new('RGB',(3*504,(H+18)*((min(n,len(R))+2)//3))); A.W,A.H=W,H
  for q,r in enumerate(R[:n]):
    x=A.load(r[2],(r[3],win)); im=Image.new('RGB',(W,H+16)); im.paste(A.spec(x),(0,16)); m=r[4]
    pk=np.abs(x).max()
    ImageDraw.Draw(im).text((2,2),f"{r[2].split('/')[-1]} t{r[3]:.1f} snr{r[1]:.0f} pk{pk:.2f} {m['country']} {m['date'][:7]} {'CC0' if 'zero' in m['lic'] else 'BY'} {m['rem'][:40]}".encode('latin1','replace').decode('latin1'),fill=(255,255,255)); S.paste(im,(q%3*504,q//3*(H+18)))
  S.save(f"shots/audio/sp_{sp.replace(' ','_')}.png")
for s in av[1:]: main(s)
