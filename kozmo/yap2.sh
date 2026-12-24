#!/bin/bash
# kullanim: yap.sh 1 "Dosya adi"
set -e; cd /home/claude/evren; n=$1; python3 muzik2.py b$n
(cd ~/lemo-opuscar && node core/render/video.mjs /home/claude/evren --size 1080x1920 --q b=$n --fps 30 --workers 4 --out /home/claude/evren/b$n/v.mp4 2>&1 | grep -E "done|rror")
ffmpeg -nostdin -v error -y -i b$n/v.mp4 -i b$n/mix.wav -map 0:v -map 1:a -vf "eq=gamma=1.08:saturation=1.05" -af "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
ffprobe -v error -show_entries stream=codec_type,duration -of csv=p=0 "$2"; ls -lh "$2"
