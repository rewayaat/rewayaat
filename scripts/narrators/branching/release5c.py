"""Corrects al-Saduq's mashyakha: «رويته عن أبي» is his own father, never the father of the man the entry is about; and five other faults.
Adds the entries and every narration that uses them to release5b.jsonl -> release5c.jsonl. --load puts them on the preview."""
import json,sys,re,urllib.request as u,urllib.parse as q
ES="http://localhost:9202/rewayaat_hadith_branching_preview/"; V5="Man-La-Yahduruh-al-Faqih-Volume-5-Saduq:"
F=["chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied"]
def post(p,b): return json.loads(u.urlopen(u.Request(ES+p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=60).read())
L=[json.loads(l) for l in open("release5b.jsonl")]; by={d["id"]:d for d in L}
SAD=("n000710","ali-ibn-al-husayn-ibn-musa-ibn-babawayh"); WALID=("n001068","muhammad-ibn-al-hasan-ibn-ahmad-ibn-al-walid"); ATTAR=("n034836","muhammad-ibn-yahya-al-attar")
ONE={("271","محمّد بن يحيى","n000990"):ATTAR,("312","محمّد ابن الحسن",None):WALID,("76","محمّد بن الحسين","n000923"):None}
OWN={"30","239","270","95","131"}
ABI=("أبي","أبى")
def mend(num,P):
    k=0
    for p in P:
        new="no"
        if num in OWN and p["t"] in ABI and p.get("p")!=SAD[0]: new=SAD
        elif (num,p["t"],p.get("p")) in ONE: new=ONE[(num,p["t"],p.get("p"))]
        if new=="no": continue
        k+=1
        if new is None: p.pop("p",None); p.pop("g",None)
        else: p["p"],p["g"]=new
    return k
TO={"215":[(0,[1,2,3])],"271":[(0,[2,3,4]),(1,[2,3,4])]}
r=post("_search",{"size":10000,"_source":F,"query":{"bool":{"filter":[{"prefix":{"_id":"x"}}]}}}) if 0 else None
def docs(query):
    R=json.loads(u.urlopen(u.Request(ES+"_search?scroll=2m",json.dumps({"size":2000,"_source":F+["arabic"],"query":query}).encode(),{"Content-Type":"application/json"})).read())
    while R["hits"]["hits"]:
        for h in R["hits"]["hits"]: yield h["_id"],h["_source"]
        R=json.loads(u.urlopen(u.Request("http://localhost:9202/_search/scroll",json.dumps({"scroll":"2m","scroll_id":R["_scroll_id"]}).encode(),{"Content-Type":"application/json"})).read())
new=[]; c={"entries":0,"narrations":0,"names":0,"splits":0}; other=[]
for i,s in docs({"exists":{"field":"chain_people"}}):
    if not i.startswith("Man-La-Yahduruh-al-Faqih"): continue
    d={"id":i,**{f:s.get(f) for f in F}}; k=0; z=0
    num=None
    if i.startswith(V5):
        num=i[len(V5):]
        for p in s["chain_people"]:
            if p["t"] in ABI and p.get("p") not in (SAD[0],None) and num not in OWN and "رويته" in s["arabic"][:p["s"]]: other.append((num,p["p"],s["arabic"][max(0,p["s"]-40):p["e"]+20]))
        k+=mend(num,d["chain_people"])
        mend(num,d["chain_links"] or [])
        if num in OWN|{"76","271"}:
            wrong={p0["p"] for p0 in s["chain_links_en"] or []}-{p.get("p") for p in d["chain_people"]}
            d["chain_links_en"]=[x for x in d["chain_links_en"] or [] if x["p"] not in wrong] or None
        d["chain_links"]=[x for x in d["chain_links"] or [] if x.get("p")]
        for x in d["chain_people"]:
            if x.get("p") and not any(y["s"]==x["s"] for y in d["chain_links"]): d["chain_links"].append({a:x[a] for a in ("p","s","t","e","g")})
        d["chain_links"].sort(key=lambda x:x["s"])
        if num=="76": d["chain_links_en"]=[x for x in d["chain_links_en"] if x["t"]!="Muhammad ibn Al"]   # was linked to Hammad
        if num in TO and d["chain_shape"]:
            for a,b in TO[num]: z+=d["chain_shape"]["to"][a]!=b; d["chain_shape"]["to"][a]=b
        elif not k: continue
        c["entries"]+=1
    else:
        for x in s.get("chain_supplied") or []:
            if x.get("list"): continue
            k+=mend(x["number"],x["people"])
            for a,b in TO.get(x["number"],[]): z+=x["to"][a]!=b; x["to"][a]=b
        if not k and not z: continue
        c["narrations"]+=1
    c["names"]+=k; c["splits"]+=z; new.append(d)
print(c,"| other «أبي» to look at:",other)
for d in new:
    if d["id"] in by: by[d["id"]].update(d)
    else: L.append(d)
    if "--load" in sys.argv:
        b={"doc":{f:v for f,v in d.items() if f!="id" and v is not None}}
        u.urlopen(u.Request(ES+"_update/"+q.quote(d["id"],safe=""),json.dumps(b).encode(),{"Content-Type":"application/json"}))
open("release5c.jsonl","w").writelines(json.dumps(d,ensure_ascii=False)+"\n" for d in L); print(len(L),"records to ship")
for n in ("215","271","76","270"):
    d=next(x for x in new if x["id"]==V5+n); print(n,d["chain_shape"]["to"] if d["chain_shape"] else None,[(p["t"],p.get("g")) for p in d["chain_people"]][:8]); print("   en",[(x["t"],x["g"]) for x in d["chain_links_en"] or []])
