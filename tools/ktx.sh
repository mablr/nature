#!/bin/bash
# usage: tools/ktx.sh color|colorhq|data in.png out.ktx2   (color = sRGB ETC1S petit, colorhq = sRGB UASTC, data = lineaire UASTC : normales/rough/height)
B=node_modules/basisu/bin/linux/x64_sse/basisu
case $1 in
 color) O="-comp_level 2 -q 220";;
 colorhq) O="-uastc -uastc_level 1 -uastc_rdo_l 1.5 -ktx2_zstandard_level 12";;
 data) O="-linear -uastc -uastc_level 1 -uastc_rdo_l 0.6 -ktx2_zstandard_level 12";;
esac
exec $B -ktx2 -mipmap -mip_fast $O -max_threads 2 -file "$2" -output_file "$3" >/dev/null
