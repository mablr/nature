# Recherche dans FSD50K : python3 audio_fsdq.py "regex texte" ["regex label"] ; licences CC0 / CC BY seulement
import json,csv,re,sys
D='raw/audio/fsd/'
lab={}
for s in('dev','eval'):
  for r in csv.DictReader(open(D+s+'.csv')): lab[r['fname']]=(s,r['labels'])
M={}
for s in('dev','eval'): M.update(json.load(open(D+s+'_clips_info_FSD50K.json')))
q=re.compile(sys.argv[1],re.I); L=re.compile(sys.argv[2],re.I) if len(sys.argv)>2 else None
for k,m in M.items():
  l=m['license']
  if not('zero' in l or re.search(r'/by/',l)): continue
  t=m['title']+' | '+' '.join(m['tags'])+' | '+m['description']
  if not q.search(t): continue
  if L and not L.search(lab[k][1]): continue
  print(k,lab[k][0],'CC0' if 'zero' in l else 'BY',m['uploader'],'|',m['title'][:50],'|',lab[k][1][:50],'|',re.sub(r'\s+',' ',re.sub('<[^>]+>','',m['description']))[:130])
