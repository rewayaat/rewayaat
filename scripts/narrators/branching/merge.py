"""Every chain as it will be stored: the ledger's steps and joins with the live links on them -> merged.jsonl"""
import json,re
from collections import Counter
V=re.compile("[\u064b-\u0655\u0670\u0640\u06d6-\u06ed]")
c=Counter();bad=[]
L={}
for l in open("ledger12.jsonl"):
    d=json.loads(l)
    if d.get("shape"): L[d["id"]]=(d["outcome"],d["shape"])
o=open("merged.jsonl","w")
for l in open("prod.jsonl"):
    d=json.loads(l);P=d.get("chain_people") or []
    out,sh=L.get(d["id"],(None,None))
    if not P and not sh: continue
    a=d["arabic"]; rec={"id":d["id"],"outcome":out,"body":"","people":P,"to":None}
    if sh and out in("branched","unclear"):
        pos=0;steps=[]
        for x in sh["steps"]:
            best=None
            for m in range(max(0,x["s"]-12),x["s"]+13):
                if m>=pos and a.startswith(x["t"],m) and (best is None or abs(m-x["s"])<abs(best-x["s"])): best=m
            if best is None:   # the appendix of al-Faqih: read in a chain text cut elsewhere, so by order
                m=a.find(x["t"],pos)
                if m>=0: best=m; c["placed by order"]+=1
            if best is None: c["text not found"]+=1; bad.append((d["id"],x["t"],a[max(0,x["s"]-8):x["e"]+8])); best=x["s"]
            else:
                # «محمد بن الحسن» read short where the page has «محمد بن الحسن الصفار»: the page's whole name
                whole=[p for p in P if p["s"]==best and p["e"]>best+len(x["t"])+1 and not re.search(r"\sو|[،,]|\sعن\s",V.sub("",p["t"][len(x["t"]):]))]
                if whole and d["id"].startswith("Man-La-Yahduruh-al-Faqih-Volume-5"): x=dict(x,t=whole[0]["t"]); c["whole name taken"]+=1
            s,e=best,best+len(x["t"]); pos=e
            hit=[p for p in P if p["s"]<e and s<p["e"]]
            same=[p for p in hit if abs(p["s"]-s)<=4 and abs(p["e"]-e)<=4]
            if same: q=dict(same[0]); c["as live"]+=1
            else:
                q={"k":x.get("k") or "name"}
                if hit: q["from"]=[{k:p.get(k) for k in("t","p","g")} for p in hit]; c["cut from a wider step"]+=1
                else: c["not on the site"]+=1
            q.update(s=s,e=e,t=x["t"]);steps.append(q)
        used={id(p) for x in steps for p in P if p["s"]<x["e"] and x["s"]<p["e"]}
        gone=[p for p in P if id(p) not in used]
        if gone: rec["dropped"]=[{k:p.get(k) for k in("t","p")} for p in gone]; c["live steps dropped"]+=len(gone); c["dropped that had a link"]+=sum(bool(p.get("p")) for p in gone)
        rec.update(people=steps,to=sh["to"],unclear=sh["unclear"],alt=sh["alt"],same=sh["same"])
    else: rec["to"]=[[i+1] if i+1<len(P) else [] for i in range(len(P))]
    end=max([p["e"] for p in rec["people"]] or [0]); rec["body"]=a[end:end+260]
    rec["sim"]=[x["id"] for x in d.get("llm_similar") or [] if x["id"]!=d["id"]]
    c["docs"]+=1; o.write(json.dumps(rec,ensure_ascii=False)+"\n")
print(c); [print(*b,sep=" | ") for b in bad[:12]]
