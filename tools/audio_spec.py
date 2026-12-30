# Planche de spectrogrammes : python3 audio_spec.py sortie.png [-t debut,duree] [-c cols] fichiers...
import sys,subprocess,numpy as np
from PIL import Image,ImageDraw
from scipy.signal import stft
a=sys.argv[1:]; out=a.pop(0); T=None; C=2; W=760; H=190
while a and a[0].startswith('-'):
  k=a.pop(0); v=a.pop(0)
  if k=='-t': T=[float(x) for x in v.split(',')]
  if k=='-c': C=int(v)
  if k=='-w': W=int(v)
  if k=='-h': H=int(v)
SR=32000
def load(f,T=None,sr=SR,ch=1):
  c=['ffmpeg','-v','error']+(['-ss',str(T[0]),'-t',str(T[1])] if T else [])+['-i',f,'-ac',str(ch),'-ar',str(sr),'-f','f32le','-']
  x=np.frombuffer(subprocess.run(c,capture_output=True).stdout,np.float32)
  return x if ch==1 else x.reshape(-1,ch)
lut=np.array([[0,0,0],[30,10,80],[120,20,110],[210,50,70],[250,140,30],[255,240,120],[255,255,255]],float)
def cm(v): 
  v=np.clip(v,0,1)*(len(lut)-1); i=np.minimum(v.astype(int),len(lut)-2); f=(v-i)[...,None]
  return (lut[i]*(1-f)+lut[i+1]*f).astype(np.uint8)
def spec(x):
  if len(x)<4096: x=np.pad(x,(0,4096-len(x)))
  hop=max(64,len(x)//W); n=2048
  f,t,Z=stft(x,SR,nperseg=n,noverlap=n-min(hop,n//2) ,boundary=None) if hop<=n//2 else (None,None,None)
  if Z is None:
    k=np.arange(0,len(x)-n,hop); Z=np.stack([np.fft.rfft(x[i:i+n]*np.hanning(n))/(n/2) for i in k],1); f=np.fft.rfftfreq(n,1/SR)
  P=20*np.log10(np.abs(Z)+1e-7)
  fy=np.geomspace(50,15500,H)[::-1]; P=P[np.clip(np.searchsorted(f,fy),1,len(f)-1)]
  P=P+ (10*np.log10(fy/1000))[:,None]*.8
  hi=np.percentile(P,99.7); im=Image.fromarray(cm((P-(hi-65))/65)).resize((W,H)); return im
if __name__!="__main__": a=[]
rows=[]
for f in a:
  x=load(f,T); 
  if not len(x): print('vide',f); continue
  im=Image.new('RGB',(W,H+16)); im.paste(spec(x),(0,16)); d=ImageDraw.Draw(im)
  rms=20*np.log10(np.sqrt(np.mean(x**2))+1e-9); pk=20*np.log10(np.abs(x).max()+1e-9)
  d.text((3,2),f"{f.split('/')[-1]} {len(x)/SR:.1f}s rms{rms:.0f} pk{pk:.0f}",fill=(255,255,255))
  for hz in(100,1000,4000,8000): 
    y=16+int(H*(1-np.log(hz/50)/np.log(15500/50))); d.line((0,y,5,y),fill=(0,255,120)); 
  for s in range(1,10): d.line((W*s//10,16+H-5,W*s//10,16+H),fill=(0,255,120))
  rows.append(im)
if __name__!="__main__": rows=[Image.new("RGB",(8,8))]
R=(len(rows)+C-1)//C; S=Image.new('RGB',(W*C+4*(C-1),(H+20)*R))
for i,im in enumerate(rows): S.paste(im,((i%C)*(W+4),(i//C)*(H+20)))
if __name__=="__main__": S.save(out)
