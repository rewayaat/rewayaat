"""«وعنه» in al-Ṭūsī's books: the step for the man meant, with al-Ṭūsī's own routes to him -> release_anhu.jsonl, was_anhu.jsonl"""
import json,pickle,re,sys,urllib.request as u
from collections import Counter,defaultdict
OUT=pickle.load(open("anhu_back.pkl","rb")); SET,W,SEEN=pickle.load(open("anhu_guard.pkl","rb")); L=pickle.load(open("live_all.pkl","rb"))
N=("chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied")
TEACH={"n001092","n000233"}          # al-Ṭūsī's own teachers open full chains: «عنه» after those may mean a man further in
want={i:h for i,h in OUT.items() if SEEN.get(i) and h[0] not in TEACH}; fix={i:(h,o) for i,o,h in W}
MK="[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]*"; PR=re.compile("(?:و"+MK+r"\s*)?(ع"+MK+"ن"+MK+"ه"+MK+")(?=\\s)")
def get(ids,f):
    for a in range(0,len(ids),300):
        yield from (d for d in json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes="+f,json.dumps({"ids":ids[a:a+300]}).encode(),{"Content-Type":"application/json"}),timeout=60))["docs"] if d.get("found"))
# al-Ṭūsī's routes to each author, as the narrations that open with him already have them
men={h[0] for h in want.values()}|{h[0] for h,_ in fix.values()}
sample=defaultdict(list)
for i,d in L.items():
    P=d.get("chain_people") or []
    if i.startswith(("Tahdhib","Al-Istibsar")) and P and P[0].get("p") in men and len(sample[P[0]["p"]])<60: sample[P[0]["p"]].append(i)
R=defaultdict(Counter)
for d in get(sorted({i for v in sample.values() for i in v}),"chain_people,chain_supplied"):
    s=d["_source"]; r=s.get("chain_supplied") or []
    if all(x.get("list")=="tusi" and x.get("at")==0 for x in r): R[s["chain_people"][0]["p"]][json.dumps(r)]+=1
routes={p:json.loads(c.most_common(1)[0][0]) for p,c in R.items()}
c=Counter()
with open("release_anhu.jsonl","w") as f, open("was_anhu.jsonl","w") as w:
    for d in get(sorted(set(want)|set(fix)),"arabic,english,"+",".join(N)):
        i=d["_id"]; s=d["_source"]; h=want.get(i) or fix[i][0]; n=json.loads(json.dumps({k:s.get(k) for k in N})); P=n["chain_people"] or []
        m=PR.search(s["arabic"][:60])
        if not m: c["pronoun not found"]+=1; continue
        p,g,_,src=h; step={"p":p,"r":src,"s":m.start(1),"t":m[1],"e":m.end(1),"g":g,"k":"backref_man","rn":src.rsplit(":",1)[1],"o":"convention"}
        first=bool(P) and abs(P[0]["s"]-m.start(1))<=4 and re.match("^(?:و ?)?عنه$",re.sub(MK[:-1]+"+","",P[0]["t"]))
        if i in want and first and P[0].get("p"): c["settled since"]+=1; continue
        others=[x for x in n["chain_supplied"] or [] if not(i in fix and x.get("list")=="tusi" and x.get("at")==0)]
        if others: c["has other supplied steps"]+=1; continue
        if first: P[0]={**step,"s":P[0]["s"],"t":P[0]["t"],"e":P[0]["e"]}
        else:
            P.insert(0,step); sh=n["chain_shape"]
            if sh:
                sh["at"].insert(0,step["s"]); sh["to"]=[[1]]+[[x+1 for x in z] for z in sh["to"]]
                for k in("same","alt"):
                    if sh.get(k): sh[k]=[[x+1 for x in z] for z in sh[k]]
                if sh.get("unclear") or sh.get("closed"): c["shape left alone"]+=1; continue
                c["shape moved"]+=1
        q=P[0]; n["chain_people"]=P
        n["chain_links"]=sorted([x for x in n["chain_links"] or [] if abs(x["s"]-q["s"])>4]+[{"p":p,"s":q["s"],"t":q["t"],"e":q["e"],"g":g}],key=lambda x:x["s"])
        if i in fix:
            for x in n["chain_links_en"] or []:
                if x["p"]==fix[i][1]: x.update(p=p,g=g); c["English link moved"]+=1; break
        r=routes.get(p) or []; n["chain_supplied"]=r or None; c["with al-Ṭūsī's routes" if r else "author, no route listed"]+=1
        c["relinked" if i in fix else "filled"]+=1
        w.write(json.dumps({"id":i,**s},ensure_ascii=False)+"\n"); f.write(json.dumps({"id":i,**n},ensure_ascii=False)+"\n")
print(dict(c)); print("no route:",Counter(h[2] for h in want.values() if not routes.get(h[0])).most_common(12))
