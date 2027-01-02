import json,urllib.request as u
H="http://localhost:9202/rewayaat_hadith_branching_preview"
def ask(url,b=None,k="application/json"): return json.load(u.urlopen(u.Request(url,b.encode() if b else None,{"Content-Type":k}),timeout=60))
R=[json.loads(l) for l in open("release_isnad.jsonl")]; ids=[r["id"] for r in R]; E=sorted({q["entry"] for r in R for q in r.get("chain_supplied") or []}); have=set()
for a in range(0,len(ids+E),500): have|={d["_id"] for d in ask(H+"/_mget?_source=false",json.dumps({"ids":(ids+E)[a:a+500]}))["docs"] if d.get("found")}
need=[i for i in set(ids+E) if i not in have]; print("preview lacks",len(need))
for a in range(0,len(need),200):
    D=ask("http://localhost:9301/rewayaat_hadith/_mget",json.dumps({"ids":need[a:a+200]}))["docs"]
    x=ask(H+"/_bulk","".join(json.dumps({"index":{"_id":d["_id"]}})+"\n"+json.dumps(d["_source"],ensure_ascii=False)+"\n" for d in D if d.get("found")),"application/x-ndjson"); print("copied",x["errors"])
for a in range(0,len(R),300):
    x=ask(H+"/_bulk","".join(json.dumps({"update":{"_id":r["id"]}})+"\n"+json.dumps({"doc":{k:v for k,v in r.items() if k!="id" and v is not None}},ensure_ascii=False)+"\n" for r in R[a:a+300]),"application/x-ndjson"); print(x["errors"],[i["update"].get("error") for i in x["items"] if i["update"].get("error")][:2])
