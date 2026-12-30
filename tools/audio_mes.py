# Mesures d'une capture (echelle x0,5) : LUFS par tranche + planche
import sys,subprocess,re
f=sys.argv[1]; cuts=[float(x) for x in sys.argv[2].split(',')]
for a,b in zip(cuts,cuts[1:]):
  r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-ss',str(a),'-t',str(b-a),'-i',f,'-af','volume=6.02dB:precision=float,ebur128=peak=sample','-f','null','-'],capture_output=True,text=True).stderr
  s=r[r.rindex('Summary'):]; ms=[float(x) for x in re.findall(r' M:\s*(-?[\d.]+)',r)][5:]
  print(f'{a:.0f}-{b:.0f}s I={re.search(r"I:\s+(\S+)",s)[1]} LUFS  M min/max={min(ms)}/{max(ms)}  crete={re.search(r"Peak:\s+(\S+)",s)[1]} dBFS')
