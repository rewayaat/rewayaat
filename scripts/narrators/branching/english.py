"""all_final.jsonl -> release.jsonl: the English links beside each repaired chain (kept where the man is still in it, aligned where he is new)"""
import json,sys,repairs_state as rs
from collections import Counter
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/narrators")
import chain_links_en as en
T=rs.BASE
SRC,OUT=(sys.argv[1:3] if len(sys.argv)>2 else ("all_final.jsonl","release.jsonl"))
if OUT!="release.jsonl":
    for l in open("release.jsonl"): d=json.loads(l); T[d["id"]].update(d)      # what is live since the first release
rows=[json.loads(l) for l in open(SRC)]; ids={r["id"] for r in rows}; E={}
for l in open("/home/zir0/git/rewayaat/tmp/narrators_chains/chains_served_prod.jsonl"):
    d=json.loads(l)
    if d["id"] in ids and d.get("chain_en"): E[d["id"]]=d["chain_en"]
slug={p["p"]:p["g"] for r in rows for p in r["chain_links"] or [] if p.get("g")}; n=Counter(); cnt=Counter(); smp=[]
with open(OUT,"w") as w:
    for r in rows:
        d=T[r["id"]]; P=r["chain_people"] or []; have={l["p"] for l in r["chain_links"] or []}; old=d.get("chain_links_en") or []
        was={p.get("p") for p in d.get("chain_people") or []}; keep=[x for x in old if x["p"] in have]; n["kept"]+=len(keep); n["dropped"]+=len(old)-len(keep)
        ch=E.get(r["id"]); fresh=have-was
        if ch and fresh and (d.get("english") or "").startswith(ch[:25]):
            M=[{"text":p["t"],"kind":p.get("k") or "name","person_id":p["p"] if p["p"][:1]=="n" else "","imam_id":p["p"] if p["p"][:1]=="i" else "","start":p["s"],"end":p["e"],"outcome":p.get("o","one")} for p in P if p.get("k") not in("collective","gap") and not en.not_a_man(p["t"])]
            try: add=en.link_chain(ch,en.slots(ch),M,en.AGREE,slug,cnt)
            except Exception as x: n["aligner failed "+repr(x)[:50]]+=1; add=[]
            for x in add:
                if x["p"] in fresh and not any(x["s"]<k["e"] and k["s"]<x["e"] for k in keep) and d["english"][x["s"]:x["e"]]==x["t"]:
                    keep.append({k:x[k] for k in("p","s","t","e","g")}); n["added"]+=1; smp.append((r["id"],x["t"],x.get("a"),x["p"]))
        new=sorted(keep,key=lambda x:x["s"]); r["chain_links_en"]=new if new or d.get("chain_links_en") is not None else None
        w.write(json.dumps(r,ensure_ascii=False)+"\n")
print(n); import random; random.seed(1); [print(*s,sep=" | ") for s in random.sample(smp,min(24,len(smp)))]
