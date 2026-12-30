# Genere assets/CREDITS_son.md depuis les tables de fabrication et les metadonnees des sources
import json,re,glob,collections
R='raw/audio/'; T=open('tools/audio_sons.py').read(); B=open('tools/audio_build.py').read()
U=collections.OrderedDict()
def use(src,n): U.setdefault(src,[]); n in U[src] or U[src].append(n)
for blk in re.split(r"if k==",B[B.index('def lits'):B.index('LITS=[')])[1:]:
  for q in re.findall(r"'((?:ia|fsd):\d+)'",blk): use(q,'lit_'+blk[1:blk.index("'",1)])
import sys; sys.path.insert(0,'tools'); import audio_sons as S
for t in (S.O,S.T,S.B,S.I,S.C):
  for r in t: use(r[1],r[0])
for r in S.CH: [use(c[0],r[0]) for c in r[1:] if isinstance(c,tuple)]
for r in S.P: use(r[2],r[0])
for r in S.PS+S.PB: use(r[1],r[0])
use('ia:41249','chute_4, gland'); use('ia:65279','goutte')
fsd={}; [fsd.update(json.load(open(R+f'fsd/{s}_clips_info_FSD50K.json'))) for s in('dev','eval')]
def lic(l):
  l=l.lower()
  if '/nc' in l or '-nc' in l or 'nd/' in l: raise SystemExit('LICENCE INTERDITE '+l)
  v=re.search(r'/(\d\.\d)',l); v=v[1] if v else ''
  if 'zero' in l: return 'CC0 1.0'
  if 'publicdomain/mark' in l: return 'Domaine public (PDM 1.0)'
  if 'by-sa' in l: return f'CC BY-SA {v}'
  if '/by/' in l: return f'CC BY {v}'
  raise SystemExit('? '+l)
rows=collections.defaultdict(list); n=collections.Counter()
for s,names in U.items():
  k,i=s.split(':')
  if k=='fsd': m=fsd[i]; g='FSD50K'; r=(m['title'],m['uploader'],lic(m['license']),f'https://freesound.org/s/{i}/')
  elif k=='ia': m=json.load(open(glob.glob(R+f'ia/aporee_{i}_*.json')[0])); g='radio aporee'; r=(m['title'],m['creator'],lic(m['lic']),'https://archive.org/details/'+m['id'])
  else: m=json.load(open(glob.glob(R+f'inat/*/{i}.json')[0])); g='iNaturalist'; r=(f"{m['sp']} ({m['country']}, {m['date']})",m['author'],lic(m['lic']),m['ref'])
  n[r[2]]+=1; rows[g].append((', '.join(names),)+tuple(re.sub(r'[|\n]+',' ',str(x)) for x in r))
o=['# Crédits son','','Toutes les prises sont de vrais enregistrements, sous licence libre vérifiée fichier par fichier (aucune NC ni ND).','Modifications apportées à toutes : extraits, filtrage, réduction de bruit, nivellement, fondus, assemblages, réencodage mp3. Les lits et quelques chutes de branche superposent plusieurs prises.','Les sons dérivés de prises CC BY-SA (voir la colonne licence) restent sous CC BY-SA ; les réverbérations sont synthétisées dans `src/audio.js`.','','Bilan : '+', '.join(f'{v} × {k}' for k,v in n.most_common())+'.','']
for g,h in (('radio aporee','## Paysages sonores : radio aporee ::: maps, via archive.org'),('iNaturalist','## Faune : observations iNaturalist, via GBIF (licence du média)'),('FSD50K','## Bruitages : FSD50K (Fonseca et al., CC BY 4.0), clips issus de Freesound')):
  o+=[h,'','| Son | Titre d’origine | Auteur | Licence | Source |','|---|---|---|---|---|']+['| '+' | '.join(r)+' |' for r in sorted(rows[g])]+['']
o+=['Licences : https://creativecommons.org/publicdomain/zero/1.0/ , https://creativecommons.org/publicdomain/mark/1.0/ , https://creativecommons.org/licenses/by/3.0/ , https://creativecommons.org/licenses/by/4.0/ , https://creativecommons.org/licenses/by-sa/3.0/ , https://creativecommons.org/licenses/by-sa/4.0/']
open('assets/CREDITS_son.md','w').write('\n'.join(o)+'\n')
