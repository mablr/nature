# Fabrique assets/audio/*.mp3 a partir de raw/audio (sources CC0 / PDM / CC BY / CC BY-SA). Deterministe.
# python3 audio_build.py lits|sons [filtre]
import sys,os,glob,json,re,subprocess,numpy as np
from scipy.signal import butter,sosfiltfilt,stft,istft
from concurrent.futures import ProcessPoolExecutor
R='raw/audio/'; OUT='assets/audio/'; SR=44100
def path(s):
  k,i=s.split(':')
  p={'ia':R+f'ia/aporee_{i}*','fsd':R+f'fsd/{i}*','in':R+f'inat/*/{i}*'}[k]
  return [f for f in glob.glob(p) if not f.endswith('json')][0]
def load(s,t=0,d=None,ch=1):
  c=['ffmpeg','-v','error','-ss',str(t)]+(['-t',str(d)] if d else [])+['-i',path(s),'-ac',str(ch),'-ar',str(SR),'-f','f32le','-']
  return np.frombuffer(subprocess.run(c,capture_output=True).stdout,np.float32).reshape(-1,ch).astype(np.float64)
def filt(x,lo=None,hi=None,o=2):
  if lo: x=sosfiltfilt(butter(o,lo,'high',fs=SR,output='sos'),x,axis=0)
  if hi: x=sosfiltfilt(butter(o,hi,'low',fs=SR,output='sos'),x,axis=0)
  return x
def db(v): return 10**(v/20)
def rms(x): return np.sqrt(np.mean(x**2))+1e-12
def smooth(e,n):
  n=max(1,int(n)); k=np.hanning(n+2); k/=k.sum(); p=np.pad(e,n,mode='edge'); return np.convolve(p,k,'same')[n:-n]
def level(x,k=.6,win=4.0,lim=9):
  "nivellement lent : le moteur module lui-meme les rafales"
  h=SR//10; n=len(x)//h; e=np.sqrt((x[:n*h].reshape(n,-1)**2).mean(1))+1e-7; e=np.exp(smooth(np.log(e),win*10))
  g=np.clip((np.median(e)/e)**k,db(-lim),db(lim)); return x*np.interp(np.arange(len(x)),np.arange(n)*h+h/2,g)[:,None]
def declick(x,thr=9):
  "adoucit les chocs isoles (micro touche) dans les lits"
  h=SR//200; n=len(x)//h; e=np.abs(x[:n*h]).reshape(n,-1).max(1); m=np.array([np.median(e[max(0,i-100):i+100]) for i in range(0,n,20)]); m=np.interp(np.arange(n),np.arange(0,n,20),m)
  g=np.minimum(1,thr*m/(e+1e-9)); g=-smooth(-np.minimum.reduce([g,np.roll(g,1),np.roll(g,-1)]),5); return x*np.interp(np.arange(len(x)),np.arange(n)*h+h/2,g)[:,None]
def tile(x,L,off,xf=2.5):
  "prolonge une prise courte par fondus enchaines a puissance constante"
  n=int(xf*SR); N=int(L*SR); out=np.zeros((N+n,x.shape[1])); pos=0; s=int(off*SR)%max(1,len(x)-2*n-SR); first=True
  while pos<N:
    seg=x[s:].copy(); s=0; f=np.linspace(0,np.pi/2,n)[:,None]
    if not first: seg[:n]*=np.sin(f)
    seg[-n:]*=np.cos(f); m=min(len(seg),len(out)-pos); out[pos:pos+m]+=seg[:m]; pos+=len(seg)-n; first=False
  return out[:N]
def wide(s,L,a,b,lo=None,hi=None,t=0,d=None):
  x=filt(load(s,t,d),lo,hi); return np.hstack([tile(x,L,a),tile(x,L,b)])
def dn(x,strength=1.6,floor=-20,lo=None,hi=None,ref=20):
  "porte spectrale douce : bruit stationnaire estime par percentile bas de chaque bande"
  x=x[:,0]; f,t,Z=stft(x,SR,nperseg=2048,noverlap=1536); M=np.abs(Z)
  nf=np.percentile(M,ref,axis=1)[:,None]*1.25; g=np.maximum(0,1-(strength*nf/(M+1e-12))**2)
  g=np.apply_along_axis(lambda v:np.convolve(v,[.2,.6,.2],'same'),1,g); g=np.apply_along_axis(lambda v:np.convolve(v,[.25,.5,.25],'same'),0,g)
  g=db(floor)+(1-db(floor))*g
  _,y=istft(Z*g,SR,nperseg=2048,noverlap=1536); y=np.pad(y,(0,max(0,len(x)-len(y))))[:len(x)]
  return filt(y[:,None],lo,hi,3)
def fade(x,a,b):
  x=x.copy(); n=int(a*SR); m=int(b*SR)
  if n: x[:n]*=np.sin(np.linspace(0,np.pi/2,n))[:,None]**2
  if m: x[-m:]*=np.cos(np.linspace(0,np.pi/2,m))[:,None]**2
  return x
def save(name,x,br,pk=-1.5,lufs=None):
  if lufs is not None:
    x=x*db(lufs)/rms(filt(x,120)); p=np.abs(x).max(); c=db(pk)
    if p>c: # ecreteur doux a anticipation
      h=64; n=len(x)//h+1; e=np.array([np.abs(x[i*h:(i+1)*h]).max() if i*h<len(x) else 0 for i in range(n)]); g=np.minimum(1,c*.97/(e+1e-9)); w=20
      g=np.array([g[max(0,i-w):i+w+1].min() for i in range(n)]); g=smooth(g,w); x=x*np.interp(np.arange(len(x)),np.arange(n)*h+h/2,g)[:,None]
  else: x=x*db(pk)/np.abs(x).max()
  x=np.clip(x,-.98,.98); os.makedirs(OUT,exist_ok=True)
  if not name.startswith('lit_') and not name.startswith('sprite_'): # les ponctuels sont assembles ensuite en planches
    os.makedirs(R+'wav',exist_ok=True); np.save(R+'wav/'+name+'.npy',x.astype(np.float32)); return f'{name} {len(x)/SR:.1f}s'
  subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac',str(x.shape[1]),'-i','-','-map_metadata','-1','-c:a','libmp3lame']+(['-b:a',br] if br.endswith('k') else ['-q:a',br])+[OUT+name+'.mp3'],input=x.astype(np.float32).tobytes(),check=True)
  return f'{name} {len(x)/SR:.1f}s {os.path.getsize(OUT+name+".mp3")//1024}k'
def norm(x): return x/rms(x)
def lits(k):
  if k=='calme':
    L=56; x=norm(level(declick(filt(filt(load('ia:66557',150,L,2),170),320,o=1)),.5))+db(-4)*norm(filt(load('ia:37592',20,L,2),160,9000))
    return save('lit_calme',x,'128k',-3,-27)
  if k=='vent_feuillus':
    L=45; x=norm(level(filt(load('ia:20195',164,L,2),55),.65,3))+db(-6)*norm(wide('fsd:129427',L,2,11,300))
    return save('lit_vent_feuillus',x,'160k',-2,-20)
  if k=='vent_coniferes':
    L=58; x=level(filt(load('ia:51715',520,L,2),45),.55,4); return save('lit_vent_coniferes',x,'128k',-2,-20)
  if k=='pluie_legere':
    L=48; x=norm(declick(filt(load('ia:58350',402,L,2),220)))+db(-3)*norm(wide('fsd:328995',L,1,14,260)); return save('lit_pluie_legere',x,'160k',-2,-22)
  if k=='pluie_forte':
    L=42; x=norm(wide('fsd:423148',L,1.5,9,120,t=1,d=17.5))+db(-3)*norm(declick(filt(load('ia:58350',172,L,2),200)))+db(-7)*norm(wide('fsd:382582',L,.5,4,100)); return save('lit_pluie_forte',x,'160k',-2,-19)
  if k=='gouttes':
    L=44; x=norm(filt(load('ia:65279',62,L,2),1100,o=4))+db(-1)*norm(filt(load('ia:56157',186,L,2),900,o=4))+db(-4)*norm(wide('fsd:71909',L,2,13,700,t=1.5,d=25)); return save('lit_gouttes',x,'128k',-2,-25)
  if k=='ruisseau':
    L=42; x=norm(level(filt(load('ia:32230',22,L,2),110),.4))+db(-5)*norm(wide('fsd:403047',L,.5,3.5,200)); return save('lit_ruisseau',x,'160k',-2,-21)
LITS=['calme','vent_feuillus','vent_coniferes','pluie_legere','pluie_forte','gouttes','ruisseau']
GR={'oiseaux':'rougegorge troglodyte merle pinson mesange sittelle geai pic picnoir','faune':'buse corbeau corneille ramier hulotte cerf','bois':'grincement craque chute gland goutte insecte','pas':'pas','tonnerre':'tonnerre'}
def planches():
  "assemble les ponctuels en planches mp3 + index sons.json : {nom:[planche,debut,duree,niveau dB (300 ms les plus forts)]}"
  idx={}; nat=lambda n:[int(t) if t.isdigit() else t for t in re.split(r'(\d+)',n)]
  for g,pre in GR.items():
    ch=2 if g=='tonnerre' else 1; X=[np.zeros((int(.1*SR),ch))]; t=.1
    for n in sorted((f[:-4] for f in os.listdir(R+'wav') if f.split('_')[0] in pre.split()),key=nat):
      x=np.load(R+'wav/'+n+'.npy').astype(float); x=np.repeat(x,ch,1) if x.shape[1]<ch else x
      w=min(len(x),int(.3*SR)); c=np.cumsum(np.concatenate([[0],(filt(x,150 if g!='tonnerre' else None)**2).mean(1)])); lv=10*np.log10((c[w:]-c[:-w]).max()/w+1e-9)
      idx[n]=[g,round(t,4),round(len(x)/SR,4),round(lv,1)]; X+=[x,np.zeros((int(.12*SR),ch))]; t+=len(x)/SR+int(.12*SR)/SR
    X=np.concatenate(X); print(save('sprite_'+g,X,'5' if g in('faune','tonnerre') else '4',-2))
  json.dump(idx,open(OUT+'sons.json','w'),separators=(',',':')); print(len(idx),'sons')
if __name__=='__main__':
  if sys.argv[1]=='planches': planches(); sys.exit()
  from audio_sons import SONS,son
  J=[(lits,k) for k in LITS] if sys.argv[1]=='lits' else [(son,k) for k in SONS]
  if len(sys.argv)>2: J=[j for j in J if re.search(sys.argv[2],j[1] if isinstance(j[1],str) else j[1][0])]
  with ProcessPoolExecutor(3) as ex:
    for l in [ex.submit(f,k) for f,k in J]: print(l.result())
