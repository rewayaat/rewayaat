"""repaired.jsonl -> the local preview index only (ES :9202, rewayaat_hadith_branching_preview)"""
import json,sys,re,urllib.request as u
from collections import Counter
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/narrators")
import chain_links_en as en
IX="rewayaat_hadith_branching_preview"
R={}
for l in open("repaired.jsonl"):
    r=json.loads(l); R[r["id"]]=r
C={json.loads(l)["id"] for l in open("changes.jsonl")}
E={}
for l in open("/home/zir0/git/rewayaat/tmp/narrators_chains/chains_served_prod.jsonl"):
    d=json.loads(l)
    if d.get("chain_en"): E[d["id"]]=d["chain_en"]
slug={p["p"]:p["g"] for r in R.values() for p in r["people"] if p.get("p") and p.get("g")}
n=Counter();B=[];full=[]
def send():
    global B
    if B:
        x=json.load(u.urlopen(u.Request("http://localhost:9202/"+IX+"/_bulk",data=("\n".join(B)+"\n").encode(),headers={"Content-Type":"application/x-ndjson"}),timeout=60))
        bad=[i for i in x["items"] if list(i.values())[0].get("error")]; assert not bad,str(bad[0])[:400]
    B=[]
K,OF=(int(sys.argv[1]),int(sys.argv[2])) if len(sys.argv)>2 else (0,1)
WAS=set(open("ever.txt").read().split())   # written to the preview before; put back as live when no longer changed
out=open(f"final.{K}.jsonl","w"); cnt=Counter()
for at,l in enumerate(open("prod.jsonl")):
    if at%OF!=K: continue
    d=json.loads(l); r=R.get(d["id"])
    if not r or not(d["id"] in C or r.get("cut") or r["outcome"] in("branched","unclear")):
        if d["id"] in WAS:
            i=d.pop("id"); d.pop("idx",None); d.setdefault("chain_shape",None); n["put back as live"]+=1
            B+=[json.dumps({"update":{"_id":i}}),json.dumps({"doc":d,"doc_as_upsert":True},ensure_ascii=False)]
        continue
    P=[{k:v for k,v in p.items()} for p in r["people"]]
    for p in P: p.setdefault("p",""); p.setdefault("g","")
    new={"chain_people":P,"chain_links":sorted([{k:p[k] for k in("p","s","t","e","g")} for p in P if p["p"]],key=lambda x:x["s"])}
    old=d.get("chain_links_en") or []; have={p["p"] for p in P if p["p"]}
    keep=[x for x in old if x["p"] in have]; n["english links dropped: he is no longer in the chain"]+=len(old)-len(keep)
    ch=E.get(d["id"])
    if ch and d["english"].startswith(ch[:25]):
        M=[{"text":p["t"],"kind":p.get("k") or "name","person_id":p["p"] if p["p"][:1]=="n" else "","imam_id":p["p"] if p["p"][:1]=="i" else "","start":p["s"],"end":p["e"],"outcome":p.get("o","one")} for p in P if p.get("k")!="collective" and not en.not_a_man(p["t"])]
        try: add=en.link_chain(ch,en.slots(ch),M,en.AGREE,slug,cnt)
        except Exception as x: n["english aligner failed: "+repr(x)[:60]]+=1; add=[]
        for x in add:
            if x["p"] in have and not any(x["s"]<k["e"] and k["s"]<x["e"] for k in keep) and d["english"][x["s"]:x["e"]]==x["t"]: keep.append({k:x[k] for k in("p","s","t","e","g")}); n["english links added"]+=1
    new["chain_links_en"]=sorted(keep,key=lambda x:x["s"])
    to=r["to"]; straight=all(x==([i+1] if i+1<len(P) else []) for i,x in enumerate(to))
    if r["outcome"] in("branched","unclear") and not straight:
        same=list(r.get("same") or [])
        w=lambda t:re.sub("[\u064b-\u0652\u0670\u0640]","",t).split()
        got={y for t in to for y in t}
        for j in range(1,len(to)):
            if j in got or not to[j] or any(j in p for p in same): continue
            for k in range(j):
                if set(to[j])<=set(to[k]) and len(to[k])>len(to[j]) and set(w(P[j]["t"]))&set(w(P[k]["t"]))-{"بن","عن"}: same.append([k,j]); break
        new["chain_shape"]={"v":1,"at":[p["s"] for p in P],"to":to,"alt":r.get("alt") or [],"same":same,"closed":[],"unclear":r.get("unclear") or []}
        n["split"]+=1
    i=d["id"]; d.pop("id"); d.pop("idx",None); d.pop("chain_shape",None); d.update(new)
    out.write(json.dumps({"id":i,**new},ensure_ascii=False)+"\n"); n["hadith written"]+=1
    d.setdefault("chain_shape",None)
    B+=[json.dumps({"update":{"_id":i}}),json.dumps({"doc":d,"doc_as_upsert":True},ensure_ascii=False)]
    if len(B)>=2000: send()
send(); u.urlopen("http://localhost:9202/"+IX+"/_refresh")
for k,v in n.most_common(): print(v,k)
