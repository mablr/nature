# Recherche archive.org : python3 audio_ia.py "requete lucene" [regex titre]
import urllib.request,urllib.parse,json,sys,re
p=[('q',sys.argv[1]),('rows','1000'),('output','json')]+[('fl[]',f) for f in('identifier','title','licenseurl','creator','date')]
d=json.load(urllib.request.urlopen('https://archive.org/advancedsearch.php?'+urllib.parse.urlencode(p),timeout=50))
if 'response' not in d: print(d); sys.exit()
r=d['response']; print('found',r['numFound'])
for x in r['docs']:
  l=x.get('licenseurl','') or ''
  if 'nc' in l or 'nd' in l.replace('/cc0','') and 'by-nd' in l or not l: continue
  t=str(x.get('title'))
  if len(sys.argv)>2 and not re.search(sys.argv[2],t,re.I): continue
  print(x['identifier'][:80],'|',t[:90],'|',x.get('creator'),'|',l.split('org/')[-1],'|',str(x.get('date'))[:10])
