#!/bin/bash
cd /home/claude/evren
AD=(x "Dalis" "Buyuk Goc" "Isil Isil" "Dev Kalamar" "Batik" "Kara Bacalar" "Dev Kablolar" "Sakli Daglar" "Buyuk Final")
for n in 1 2 3 4 5 6 7 8 9; do bash yap2.sh o$n "/home/claude/kaptan/Okyanus $n - ${AD[$n]}.mp4" > /tmp/yap$n.log 2>&1; ffmpeg -nostdin -v error -y -i /tmp/g/k$n/t_1.jpg -vf "eq=gamma=1.08:saturation=1.05" -q:v 2 "/home/claude/kaptan/Okyanus $n kapak.jpg"; echo $n >> /tmp/bitti; done; echo TAMAM >> /tmp/bitti
