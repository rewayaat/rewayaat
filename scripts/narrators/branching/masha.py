import json,re
from collections import Counter,defaultdict
from state_now import T,f,P,parts,to_of
MD="/mnt/share/rewayaat-backup/mashyakha/"
R=[json.loads(l) for l in open(MD+"saduq_routes_as_chains.jsonl")]; E={e["n"]:e for e in json.load(open(MD+"saduq_faqih.json"))}
M={m["id"]:m for m in map(json.loads,open(MD+"faqih_match.jsonl"))}
if __name__=="__main__":
    V5={i:d for i,d in T.items() if i.startswith("Man-La-Yahduruh-al-Faqih-Volume-5")}
    print("vol5",len(V5),"with chain",sum(bool(d.get("chain_people")) for d in V5.values()),"entries",len(E),"with doc",len({r["entry"] for r in R if r.get("entry_doc")}))
    for r in R[:3]+R[200:203]:
        d=T.get(r["entry_doc"] or "") 
        if d: print(r["entry"],r["for"],"|",[(f(p["t"])[:20],p.get("p"),p.get("o"),p.get("g")) for p in d["chain_people"]],bool(d.get("chain_shape")),len(d.get("chain_more") or []))
    F={i:d for i,d in T.items() if i in M and "Volume-5" not in i}
    print("faqih",len(F),"with chain",sum(bool(d.get("chain_people")) for d in F.values()))
    c=Counter((M[i]["kind"],"chain,1st known" if (q:=d.get("chain_people")) and q[0].get("p") else "chain,1st unknown" if q else "no chain") for i,d in F.items()); print(*c.items(),sep="\n")
    import random; random.seed(1)
    for k in("unmatched","mursal","ambiguous","matched"):
        for st in(1,0):
            L=[i for i,d in F.items() if M[i]["kind"]==k and bool(d.get("chain_people"))==bool(st)]
            print("==",k,"chain" if st else "no chain",len(L))
            for i in random.sample(L,min(8,len(L))): d=F[i]; print("  ",i[-14:],"|",f(d["arabic"])[:80],"|",[(f(p["t"])[:22],p.get("p")) for p in (d.get("chain_people") or [])[:3]])
