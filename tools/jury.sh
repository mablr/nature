#!/bin/bash
# planche pleine qualité pour le jury : jury.sh préfixe "vues" [n]
cd "$(dirname "$0")/.."; TO=150000 timeout 2400 node tools/shot.js "jury/$1" "q=haute&canopy=2048&canLod=1&w=1280&h=720&meteo=${M:-brume}" "$2" "${3:-7}" 2>&1 | grep --line-buffered -v 404 | cut -c1-1500
