# Telecharge des sons iNaturalist (medias CC0 / CC BY / CC BY-SA) par espece : raw/audio/inat/<Genre_espece>/<id>.*
import json,os,re,sys,random,urllib.request
from concurrent.futures import ThreadPoolExecutor
R='raw/audio/'; G=[r for r in json.load(open(R+'gbif.json')) if r['ds']=='inat']
random.seed(7); EU={'FR':0,'BE':1,'LU':1,'CH':1,'DE':1,'AT':2,'GB':2,'NL':2,'CZ':2,'SI':2,'PL':2,'IT':2,'DK':2,'ES':2,'IE':3,'SE':3}
N=int(sys.argv[1]); want=sys.argv[2:]
jobs=[]
for s in want:
  c=[r for r in G if r['sp'].startswith(s) and r['country'] in EU]
  random.shuffle(c); c.sort(key=lambda r:(EU[r['country']],'zero' not in r['lic']))
  jobs+=c[:N]
def go(r):
  i=re.search(r'sounds/(\d+)\.(\w+)',r['url']); d=R+'inat/'+r['sp'].replace(' ','_')+'/'; os.makedirs(d,exist_ok=True); p=d+i[1]+'.'+i[2]
  if os.path.exists(p): return
  try:
    q=urllib.request.urlopen(r['url'],timeout=40); n=int(q.headers.get('content-length') or 0)
    if n>4000000: return
    open(p,'wb').write(q.read()); json.dump(r,open(d+i[1]+'.json','w'))
  except Exception as e: print(r['url'],e)
with ThreadPoolExecutor(5) as ex: list(ex.map(go,jobs))
print('ok',len(jobs))
