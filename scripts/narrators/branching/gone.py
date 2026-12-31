import json
R={}
for l in open("repaired.jsonl"):
    r=json.loads(l); R[r["id"]]=r
gone=[];over=0;dup=0
for r in R.values():
    P=r["people"]
    if any(a["e"]>b["s"] for a,b in zip(P,P[1:])): over+=1; print("OVER",r["id"],[(p["t"],p["s"]) for p in P][:9]) if over<5 else 0
for l in open("prod.jsonl"):
    d=json.loads(l)
    if d["id"] not in R: continue
    b={p["p"] for p in R[d["id"]]["people"] if p.get("p")}
    for p in d.get("chain_people") or []:
        if p.get("p") and p["p"] not in b: gone.append((d["id"],p["t"],p["p"],[x["t"]+"="+(x.get("p") or "-") for x in R[d["id"]]["people"] if x["s"]<p["e"] and p["s"]<x["e"]]))
print("overlapping",over,"links gone",len(gone)); [print("  ",*g) for g in gone[:45]]
