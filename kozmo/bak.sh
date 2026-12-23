n=$1; cd /home/claude/evren; S=$(python3 -c "
import json;z=json.load(open('b$n/zaman.json'));print(sum(v['sure'] for v in z.values())+1.5)")
rm -rf b$n/st; (cd ~/lemo-opuscar && timeout 200 node core/render/still.mjs /home/claude/evren --size 1080x1920 --q b=$n --out /home/claude/evren/b$n/st --range 0.9:$S:1.8 2>&1 | grep -iE "error|yok" | head -5; .venv/bin/python core/render/sheet.py /tmp/s$n.jpg $(ls -v /home/claude/evren/b$n/st/*.jpg) --cols 8 --w 280)
