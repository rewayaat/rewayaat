"""moved.json (the live records that changed since) into prod.jsonl, the copy the repair starts from"""
import json,os
M=json.load(open("moved.json")); n=0
with open("prod.new","w") as f:
    for l in open("prod.jsonl"):
        d=json.loads(l)
        if d["id"] in M:
            for k in("arabic","english","chain_people","chain_links","chain_links_en"):
                if k in M[d["id"]]: d[k]=M[d["id"]][k]
                else: d.pop(k,None)
            l=json.dumps(d,ensure_ascii=False)+"\n"; n+=1
        f.write(l)
assert n==len(M); os.replace("prod.new","prod.jsonl"); print("taken in",n)
