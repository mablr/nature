"""Telechargement Poly Haven (CC0) : python3 tools/under_fetch.py id res"""
import json,sys,os,urllib.request,subprocess
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'raw/under')
def get(u,p):
    os.makedirs(os.path.dirname(p),exist_ok=True)
    if not os.path.exists(p): subprocess.run(['curl','-sfL','-o',p,u],check=True)
def main(i,res):
    d=json.loads(subprocess.check_output(['curl','-s','https://api.polyhaven.com/files/'+i]))
    g=d['gltf'][res]['gltf']; b=os.path.join(R,i)
    get(g['url'],os.path.join(b,i+'.gltf'))
    for k,v in g['include'].items(): get(v['url'],os.path.join(b,k))
    print(i,'ok',os.popen('du -sh '+b).read())
main(sys.argv[1],sys.argv[2])
