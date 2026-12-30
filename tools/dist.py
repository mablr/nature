# Prépare dist/ : copie publiable, textures ramenées à la taille utile. python3 -I tools/dist.py
import os,shutil,json,glob
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
R='.'; D=R+'/dist'; os.makedirs(D+'/src',exist_ok=True)
SM=['prop_debris','prop_mousse','prop_champi','prop_tronc_couche_a','prop_tronc_couche_b','prop_souche_a','prop_souche_b','prop_branche_a','prop_branche_b','prop_branche_c','prop_rocher_a','prop_rocher_b','prop_rocher_c','prop_rocher_d']
HALF=['leaf_hetre','leaf_chene','leaf_sapin','prop_litiere','prop_fougere','prop_herbe','prop_plantes']
def cp(a,b): os.makedirs(os.path.dirname(b),exist_ok=True); (not os.path.exists(b) or os.path.getmtime(b)<os.path.getmtime(a)) and shutil.copy2(a,b)
for f in glob.glob(R+'/src/*.js'): cp(f,D+'/src/'+os.path.basename(f))
cp(R+'/index.html',D+'/index.html'); cp(R+'/assets/credits.txt',D+'/assets/credits.txt'); cp(R+'/assets/accueil.webp',D+'/assets/accueil.webp')
for d in ['world','sky','trees','props','audio']:
    for f in glob.glob(f'{R}/assets/{d}/*'):
        n=os.path.basename(f)
        if n.endswith('_bg.webp') or n in('atlas_feuillus.json',): continue
        cp(f,f'{D}/assets/{d}/{n}')
def tex(f):
    n=os.path.basename(f); o=f'{D}/assets/tex/{n}'
    if os.path.exists(o) and os.path.getmtime(o)>os.path.getmtime(f): return
    if n in('droplet_n.webp','noise.json'): return
    b,_,k=n.rpartition('_'); k=k.split('.')[0]
    size=1024 if b in SM or (b in HALF and k=='n') else 2048
    if not(b.startswith(('ground_','bark_')) or b in SM or b in HALF): cp(f,o); return
    im=Image.open(f); os.makedirs(os.path.dirname(o),exist_ok=True)
    if im.size!=(size,size): # rééchantillonnage canal par canal (pas de prémultiplication)
        im=Image.merge(im.mode,[c.resize((size,size),Image.LANCZOS) for c in im.split()])
    im.save(o,'WEBP',quality=84 if k=='c' else 80,alpha_quality=88 if k=='c' else 72,method=5,exact=True)
with ThreadPoolExecutor(2) as e: list(e.map(tex,glob.glob(R+'/assets/tex/*')))
t=0;n=0
for p,_,fs in os.walk(D):
    for f in fs: t+=os.path.getsize(p+'/'+f); n+=1
print(n,'fichiers',round(t/1e6,1),'Mo')
