"""the preview index against what it should hold, record by record"""
import json,urllib.request as u
def call(p,b): return json.load(u.urlopen(u.Request("http://localhost:9202/"+p,data=json.dumps(b).encode(),headers={"Content-Type":"application/json"}),timeout=60))
F={}
for l in open("final.jsonl"): d=json.loads(l); F[d["id"]]=(d["chain_people"],d.get("chain_shape"),d["chain_links"])
W={}
for l in open("prod.jsonl"):
    d=json.loads(l)
    if d["id"] not in F: W[d["id"]]=(d.get("chain_people") or [],None,d.get("chain_links") or [])
bad=[];n=0;r=call("rewayaat_hadith_branching_preview/_search?scroll=2m",{"size":4000,"_source":["chain_people","chain_shape","chain_links"]})
while r["hits"]["hits"]:
    for h in r["hits"]["hits"]:
        w=F.get(h["_id"]) or W.get(h["_id"]); s=h["_source"]
        if w is None: continue
        n+=1
        if ((s.get("chain_people") or []),s.get("chain_shape"),(s.get("chain_links") or []))!=(w[0],w[1],w[2]): bad.append(h["_id"])
    r=call("_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
print("compared",n,"differ",len(bad),bad[:5]); open("stale.txt","w").write("\n".join(bad))
