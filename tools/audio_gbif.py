# Inventaire GBIF des sons d'especes, filtre sur la licence du MEDIA (pas celle de la fiche).
import urllib.request,urllib.parse,json,time,re
from concurrent.futures import ThreadPoolExecutor
sp="Erithacus rubecula|Troglodytes troglodytes|Turdus merula|Fringilla coelebs|Parus major|Periparus ater|Cyanistes caeruleus|Garrulus glandarius|Dendrocopos major|Dryocopus martius|Buteo buteo|Corvus corax|Corvus corone|Columba palumbus|Strix aluco|Cervus elaphus|Sitta europaea|Regulus regulus|Bombus|Certhia familiaris".split('|')
DS={'asa':'b7ec1bf8-819b-11e2-bad2-00145eb45e9a','obs':'8a863029-f435-446a-821e-275f4f641165','inat':'50c9509d-22c7-4a22-a47d-8c48425ef4a7'}
def ok(l):
  l=(l or '').lower()
  return ('publicdomain/zero' in l or '/by/' in l or '/by-sa/' in l)
def job(a):
  s,ds=a; out=[]; off=0
  while off<1200:
    p=[('datasetKey',DS[ds]),('scientificName',s),('mediaType','Sound'),('limit',300),('offset',off)]
    if ds!='asa': p+=[('license','CC0_1_0'),('license','CC_BY_4_0')]
    try: d=json.load(urllib.request.urlopen('https://api.gbif.org/v1/occurrence/search?'+urllib.parse.urlencode(p),timeout=50))
    except Exception as e: print('err',a,e); break
    for x in d['results']:
      for m in x['media']:
        if m.get('type')=='Sound' and ok(m.get('license')):
          out.append(dict(sp=s,ds=ds,url=m['identifier'],lic=m['license'],author=m.get('rightsHolder') or m.get('creator') or x.get('recordedBy') or x.get('rightsHolder'),country=x.get('countryCode'),date=(x.get('eventDate') or '')[:10],ref=x.get('references') or m.get('references') or 'https://www.gbif.org/occurrence/%s'%x['key'],key=x['key'],rem=(x.get('occurrenceRemarks') or '')[:200],beh=x.get('behavior'),desc=(m.get('description') or m.get('title') or '')[:200]))
    if d['endOfRecords']: break
    off+=300
  return out
with ThreadPoolExecutor(4) as ex: R=sum(ex.map(job,[(s,d) for s in sp for d in DS]),[])
json.dump(R,open('raw/audio/gbif.json','w'),indent=0)
from collections import Counter
for k,v in sorted(Counter((r['sp'],r['ds'],r['lic'].split('/')[-3]+r['lic'].split('/')[-2] if 0 else re.sub('.*(zero|by-sa|by)/.*',r'\1',r['lic'])) for r in R).items()): print(k,v)
