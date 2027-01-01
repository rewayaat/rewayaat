"""al-Tusi's routes and the openings put right, as whole chain records over what is live"""
import json
from state_now import T
NEW=("chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied")
R={}
for p in("release5_fixes.jsonl","supplied_t.jsonl"):
    for l in open(p): d=json.loads(l); R.setdefault(d["id"],{k:T[d["id"]].get(k) for k in NEW}).update({k:v for k,v in d.items() if k in NEW})
open("release5.jsonl","w").writelines(json.dumps({"id":i,**r},ensure_ascii=False)+"\n" for i,r in R.items()); print(len(R),sum(bool(r["chain_supplied"]) for r in R.values()))
