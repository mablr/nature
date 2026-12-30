#!/bin/bash
# lot de vues : lot.sh nom "query" 'code' [n]  (réglages rapides)
cd "$(dirname "$0")/.."; nice -n -5 timeout 580 node tools/shot.js "$1" "q=basse&scale=0.8&texHi=512&texLo=256&w=${W:-640}&h=${H:-360}&canopy=${CAN:-1024}&canLod=2&$2" "$3" "${4:-4}" 2>&1 | grep --line-buffered -v 404 | stdbuf -oL cut -c1-1800
