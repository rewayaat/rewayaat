cd /mnt/share/rewayaat-backup/tmp/branching_chains_20261231
python3 - <<'P'
import json
I={(lambda x:x[1] if isinstance(x,list) else x["id"])(json.loads(l)) for f in("every0.jsonl","changes.jsonl","/mnt/share/git/rewayaat-branching/scripts/data/narrators/branching/changes.jsonl") for l in open(f)}
import os
if os.path.exists("ever.txt"): I|=set(open("ever.txt").read().split())
open("ever.txt","w").write("\n".join(sorted(I))); print("written before",len(I))
P
for k in 0 1 2; do python3 load.py $k 3 > load.$k.log 2>&1 & done; wait
cat final.?.jsonl > final.jsonl; tail -n 3 load.?.log; if grep -l Traceback load.?.log; then exit 1; fi
python3 fill.py; python3 same.py
kill $(pgrep -f "server.port=809[24]"); sleep 3; (setsid ./run.sh > app.log 2>&1 &)
for i in $(seq 90); do curl -s -o /dev/null localhost:8092/hadith/Al-Kafi-Volume-2-Kulayni:13 && break; sleep 1; done
cat load.log; echo restarted

