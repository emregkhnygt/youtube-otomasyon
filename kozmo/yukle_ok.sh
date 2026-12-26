#!/bin/bash
# yukle_ok.sh 1 2 3 : bolumleri yayin/dizi uzerinden zamanli yukler
cd /home/claude/dizidal; git rm -q --cached -r . >/dev/null; rm -f *.mp4* *.jpg *.sha; for n in "$@"; do cp /home/claude/kaptan/Okyanus\ $n\ -*.mp4 ok$n.mp4; cp "/home/claude/kaptan/Okyanus $n kapak.jpg" ok$n.jpg; done
python3 -c "
import json,sys;L=json.load(open('/home/claude/evren/okyanus_liste.json'));json.dump([x for x in L if x['no'][2:] in sys.argv[1:]],open('liste.json','w'),ensure_ascii=False,indent=1)" "$@"
git add -A -f; git commit -qm "Okyanus $*: zamanlı yayın"; git push -q 2>&1 | grep -iE "error|reject"; H=$(git rev-parse HEAD); sleep 15; R=$(gh run list -b yayin/dizi -L5 --json databaseId,headSha -q ".[]|select(.headSha==\"$H\")|.databaseId"); timeout 500 gh run watch $R >/dev/null 2>&1; gh run view $R --log | grep -oE "(VIDEO_ID|kapak|DURDU|Error|bozuk).*"; echo '[]' > liste.json; git add liste.json; git commit -qm "Liste boşaltıldı [skip ci]"; git push -q 2>&1 | grep -iE "error|reject"; ls | tr '\n' ' '
