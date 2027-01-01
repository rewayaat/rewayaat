"""live chains and texts against prod.jsonl (what the repair started from). Reads only."""
import json,sys,gzip,hashlib,time,urllib.request as u
H,I,K,N=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
F=["arabic","english","chain_people","chain_links","chain_links_en"]
dig=lambda d:hashlib.md5(json.dumps([d.get(k) for k in F],ensure_ascii=False,sort_keys=True).encode()).digest()
was={(d:=json.loads(l))["id"]:dig(d) for l in open("prod.jsonl")}
def post(p,b):
    r=u.urlopen(u.Request(H+p,json.dumps(b).encode(),{"content-type":"application/json","accept-encoding":"gzip"}),timeout=60).read()
    return json.loads(gzip.decompress(r) if r[:2]==b"\x1f\x8b" else r)
r=post(f"/{I}/_search?scroll=2m",{"size":1000,"_source":F,"sort":["_doc"],"slice":{"id":K,"max":N},"query":{"match_all":{}}})
want=r["hits"]["total"]["value"]; n=0; bad=[]
while r["hits"]["hits"]:
    for h in r["hits"]["hits"]:
        n+=1
        if was.get(h["_id"])!=dig(h["_source"]): bad.append(h["_id"])
    r=post("/_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
open(f"drift.{K}.txt","w").write("\n".join(bad))
print(f"part {K}: read {n} of {want}; differ from the starting copy: {len(bad)}",bad[:10])
