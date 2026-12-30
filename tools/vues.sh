#!/bin/bash
# deux vues empilées, vite : vues.sh nom "vue1@@vue2" [images] ; M=météo
cd "$(dirname "$0")/.."; TO=100000 timeout 118 node tools/shot.js "eau/$1" "q=haute&canopy=1024&canLod=2&texHi=1024&texLo=512&w=${W:-960}&h=${H:-540}&meteo=${M:-eclaircie}" "$2" "${3:-8}" 2>&1 | grep -v 404 | cut -c1-1200
python3 -I - "$1" <<'P'
import sys,glob
from PIL import Image
f=sorted(glob.glob(f'shots/eau/{sys.argv[1]}_[0-9].png')); a=[Image.open(x).convert('RGB') for x in f]; c=Image.new('RGB',(a[0].width,sum(x.height for x in a))); y=0
for x in a: c.paste(x,(0,y)); y+=x.height
c.save(f'shots/eau/{sys.argv[1]}.png')
P
