# Telechargement de clips FSD50K : python3 audio_fsddl.py id ... -> raw/audio/fsd/<id>.wav
import urllib.request,sys,os,csv
from concurrent.futures import ThreadPoolExecutor
D='raw/audio/fsd/'
S={r['fname']:s for s in('dev','eval') for r in csv.DictReader(open(D+s+'.csv'))}
def go(i):
  p=D+i+'.wav'
  if os.path.exists(p): return
  try: open(p,'wb').write(urllib.request.urlopen('https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/clips/%s/%s.wav'%(S[i],i),timeout=60).read())
  except Exception as e: print(i,e); os.path.exists(p) and os.remove(p)
with ThreadPoolExecutor(4) as ex: list(ex.map(go,sys.argv[1:]))
