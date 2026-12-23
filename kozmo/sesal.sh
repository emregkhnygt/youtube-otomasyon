#!/bin/bash
# sesal.sh N SHA : bulut seslendirmesini bekle, indir, isle
n=$1; S=$2; cd /home/claude/sesdal; for i in $(seq 30); do R=$(gh run list -b ses/deneme -L6 --json databaseId,headSha -q ".[]|select(.headSha==\"$S\")|.databaseId"); [ -n "$R" ] && break; sleep 4; done
timeout 500 gh run watch $R >/dev/null 2>&1; gh run view $R --log | grep -E "SONUC|b$n gem|Error" | sed 's/.*Z //'; rm -rf /tmp/b$n; gh run download $R -D /tmp/b$n && cp /tmp/b$n/sesler/* /home/claude/evren/b$n/; cd /home/claude/evren && python3 ses_isle.py b$n
