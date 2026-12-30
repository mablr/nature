# Telechargement archive.org : python3 audio_iadl.py id id ... -> raw/audio/ia/<id>.<ext> + <id>.json (licence, description)
import urllib.request,urllib.parse,json,sys,os,re
from concurrent.futures import ThreadPoolExecutor
D='raw/audio/ia/'; os.makedirs(D,exist_ok=True)
def go(i):
  try:
    m=json.load(urllib.request.urlopen('https://archive.org/metadata/'+i,timeout=40)); md=m['metadata']
    F=[f for f in m['files'] if re.search(r'\.(mp3|ogg|flac|wav|aif)$',f['name'],re.I)]
    F.sort(key=lambda f:(not f['name'].lower().endswith('.mp3'),f.get('source')!='original'))
    f=F[0]; p=D+i+os.path.splitext(f['name'])[1].lower()
    if not os.path.exists(p):
      r=urllib.request.Request('https://archive.org/download/%s/%s'%(i,urllib.parse.quote(f['name'])),headers={'Range':'bytes=0-25000000'})
      open(p,'wb').write(urllib.request.urlopen(r,timeout=100).read())
    desc=re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',str(md.get('description',''))))
    json.dump(dict(id=i,title=md.get('title'),creator=md.get('creator'),lic=md.get('licenseurl'),desc=desc,date=md.get('date')),open(D+i+'.json','w'))
    return f"{i} {os.path.getsize(p)//1000}k {f.get('length')} | {md.get('title')} | {md.get('creator')} | {md.get('licenseurl')} | {desc[:260]}"
  except Exception as e: return f'{i} ERR {e}'
if __name__=='__main__':
  with ThreadPoolExecutor(4) as ex:
    for l in ex.map(go,sys.argv[1:]): print(l)
