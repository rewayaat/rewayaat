"""every live link against the repaired one at the same place"""
import json
from collections import Counter
R={}
for l in open("repaired.jsonl"):
    r=json.loads(l); R[r["id"]]=r["people"]
n=Counter(); moved=[]
for l in open("prod.jsonl"):
    d=json.loads(l); P=R.get(d["id"])
    if P is None: continue
    live=[p for p in d.get("chain_people") or [] if p.get("p")]
    for p in live:
        o=[q for q in P if q["s"]<p["e"] and p["s"]<q["e"]]
        if any(q.get("p")==p["p"] for q in o): n["same"]+=1
        elif any(q.get("p") for q in o): n["another man now"]+=1; moved.append((d["id"],p["t"],p["p"],[(q["t"],q.get("p")) for q in o]))
        else: n["no link there now"]+=1
    old=[(p["s"],p["e"]) for p in live]
    n["new links"]+=sum(1 for q in P if q.get("p") and not any(q["s"]<e and s<q["e"] for s,e in old))
print(n); 
for m in moved: print(*m,sep=" | ")
