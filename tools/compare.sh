#!/bin/bash
# scintillement : version de référence contre version courante, même vue, en parallèle. compare.sh vue [images]
cd "$(dirname "$0")/.."; for v in ref neuf; do [ $v = ref ] && P=dev_ref.html || P=dev.html; timeout 400 node tools/scintille.js $v "" ${2:-5} $1 $P & done; wait
