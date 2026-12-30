#!/bin/bash
# vue pleine qualité : haute.sh nom "query" 'code' [n]
cd "$(dirname "$0")/.."; TO=150000 nice -n -5 timeout 1500 node tools/shot.js "$1" "q=haute&canopy=${CAN:-2048}&canLod=1&w=${W:-1280}&h=${H:-720}&$2" "$3" "${4:-6}" 2>&1 | grep --line-buffered -v 404 | stdbuf -oL cut -c1-1800
