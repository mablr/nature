"""Téléchargements CC0 (Poly Haven, ambientCG) pour le lot conifères / bois mort / rochers -> raw/conif/<id>/"""
import json,os,sys,urllib.request,subprocess,zipfile
from concurrent.futures import ThreadPoolExecutor
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'raw','conif')
J=[]
def add(u,p):
    if not os.path.exists(p): J.append((u,p))
def api(i): return json.loads(subprocess.check_output(['curl','-s','https://api.polyhaven.com/files/'+i]))
def gltf(i,r,skipbin=False):
    g=api(i)['gltf'][r]['gltf']; b=f'{R}/{i}'; add(g['url'],f'{b}/{i}.gltf')
    for k,v in g['include'].items():
        if skipbin and k.endswith('.bin'): continue
        add(v['url'],f'{b}/{k}')
def maps(i,r,names,fmt='png'):
    d=api(i)
    for n in names:
        e=d[n][r]; f=fmt if fmt in e else list(e)[0]
        add(e[f]['url'],f'{R}/{i}/maps/{n}_{r}.{f}')
for i in ('dead_tree_trunk','dead_tree_trunk_02','tree_stump_01','tree_stump_02','dry_branches_medium_01','rock_moss_set_01','rock_moss_set_02','boulder_01','rock_07','rock_09'): gltf(i,'4k' if 'set' in i or 'branches' in i else '2k')
gltf('fir_sapling','2k'); gltf('fir_sapling_medium','2k')
maps('fir_sapling','4k',['twigs_diff','twigs_alpha','twigs_nor_gl','twigs_rough'],'png')
maps('fir_sapling_medium','4k',['twigs_diff','twigs_alpha','twigs_nor_gl','twigs_rough'],'png')
maps('fir_tree_01','4k',['twig_diff','twig_alpha','twig_nor_gl'],'png')
maps('fir_tree_01','2k',['bark_diff','bark_disp','trunk_a_diff','trunk_a_nor_gl','trunk_b_diff','trunk_c_diff'],'jpg')
maps('pine_bark','2k',['Diffuse','nor_gl','Rough','Displacement'],'jpg'); maps('bark_brown_02','2k',['Diffuse','nor_gl','Rough','Displacement'],'jpg')
for a in ('Bark014','Bark016','LeafSet019','Moss002','Moss004'): add(f'https://ambientcg.com/get?file={a}_2K-PNG.zip',f'{R}/{a}/{a}.zip')
def go(x):
    u,p=x; os.makedirs(os.path.dirname(p),exist_ok=True)
    r=subprocess.run(['curl','-sSfL','--retry','3','-o',p+'.part',u],capture_output=True,text=True)
    if r.returncode: return p,r.stderr
    os.rename(p+'.part',p)
    if p.endswith('.zip'): zipfile.ZipFile(p).extractall(os.path.dirname(p))
    return p,'ok'
with ThreadPoolExecutor(8) as e:
    for p,s in e.map(go,J): print(p[len(R):],s,flush=True)
print('FIN')
