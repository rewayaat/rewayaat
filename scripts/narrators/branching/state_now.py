"""what is live now: prod + final + release + release2"""
import json
from repairs_state import BASE
from relatives import f,P
T={k:dict(v) for k,v in BASE.items()}
for p in("release.jsonl","release2.jsonl","release3.jsonl"):
    for l in open(p): d=json.loads(l); T[d["id"]].update(d)
def parts(d): return [(0,d.get("chain_people") or [],d.get("chain_shape"))]+[(n+1,e["people"],e.get("shape")) for n,e in enumerate(d.get("chain_more") or [])]
def to_of(Q,sh): return sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))]
