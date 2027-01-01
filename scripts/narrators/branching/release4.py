"""The mashyakha routes as whole chain records, over what is live."""
import json
from state_now import T
NEW=("chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied")
n=0
with open("release4.jsonl","w") as o:
    for l in open("supplied.jsonl"):
        r=json.loads(l); d=dict(T[r["id"]]); d.update(r); o.write(json.dumps({"id":r["id"],**{k:d.get(k) for k in NEW}},ensure_ascii=False)+"\n"); n+=1
print(n)
