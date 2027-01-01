import json,urllib.request as u
def call(p,b): return json.load(u.urlopen(u.Request("http://localhost:9202/"+p,data=json.dumps(b).encode(),headers={"Content-Type":"application/json"})))
S={};r=call("rewayaat_narrators_20261229/_search?scroll=2m",{"size":3000,"_source":["names_ar","search_ar","display_ar","headings_ar","also_named","kunyahs_ar","titles"]})
while r["hits"]["hits"]:
    for h in r["hits"]["hits"]:
        d=h["_source"]; S[h["_id"]]=sorted({x for k in("names_ar","search_ar","headings_ar","kunyahs_ar","titles") for x in d.get(k) or []}|{d.get("display_ar") or ""}|{x["ar"] for x in (d.get("also_named") or {}).get("names",[]) if x.get("ar")})
    r=call("_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
json.dump(S,open("spellings.json","w"),ensure_ascii=False); print(len(S))
