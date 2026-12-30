import sys,re,json,subprocess
f=sys.argv[1]; r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',f,'-af','volume=6.02dB:precision=float,ebur128','-f','null','-'],capture_output=True,text=True).stderr
M=[(float(a),float(b)) for a,b in re.findall(r't:\s*([\d.]+).*?M:\s*(-?[\d.]+)',r)]
print(' '.join(f'{t:.0f}:{m:.0f}' for t,m in M[::10])); j=json.loads([l for l in open(f[:-4]+'.log') if l.startswith('{')][-1]); print(j['journal'],j['maxV'],round(j['updateMs'],3))
