"""the page fields (Arabic names, part, section...) the preview's records lack, from the local site index"""
import json,urllib.request as u
H="http://localhost:9202/";PV="rewayaat_hadith_branching_preview";src="rewayaat_hadith_20260909"
def call(p,b,ct="application/json"): return json.load(u.urlopen(u.Request(H+p,data=b.encode(),headers={"Content-Type":ct}),timeout=60))
KEEP={"chain_people","chain_links","chain_links_en","chain_shape","arabic","english"}; n=miss=0
r=call(PV+"/_search?scroll=2m",json.dumps({"size":2000,"_source":False,"query":{"bool":{"must_not":{"exists":{"field":"source"}}}}}))
while r["hits"]["hits"]:
    B=[]
    for d in call(src+"/_mget",json.dumps({"ids":[h["_id"] for h in r["hits"]["hits"]]}))["docs"]:
        if not d.get("found"): miss+=1; continue
        B+=[json.dumps({"update":{"_id":d["_id"]}}),json.dumps({"doc":{k:v for k,v in d["_source"].items() if k not in KEEP}},ensure_ascii=False)];n+=1
    if B: assert not call(PV+"/_bulk","\n".join(B)+"\n","application/x-ndjson")["errors"]
    r=call("_search/scroll",json.dumps({"scroll":"2m","scroll_id":r["_scroll_id"]}))
call(PV+"/_refresh",""); print("page fields filled",n,"| not in the local site index",miss)
