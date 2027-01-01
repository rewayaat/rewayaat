import json
BASE={}
for n in("prod.jsonl","final.jsonl"):
    for l in open("/mnt/share/rewayaat-backup/tmp/branching_chains_20261231/"+n): d=json.loads(l); BASE.setdefault(d["id"],{}).update(d)
