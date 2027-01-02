import json,sys,time,re,urllib.request as u
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
B="http://localhost:8092"; R=[json.loads(l) for l in open("release_anhu.jsonl")]; t0=time.time()
def one(r):
    if time.time()-t0>75: return r["id"],"not reached"
    try: h=u.urlopen(B+"/hadith/"+r["id"],timeout=20).read().decode().split("Similar narrations")[0]
    except Exception as e: return r["id"],"error "+str(e)[:40]
    man='data-rijal-id="'+r["chain_people"][0]["p"]+'"' in h; fr='class="rijal-supplied"' in h
    return r["id"],"ok" if man and fr==bool(r["chain_supplied"]) else f"man {man} frame {fr}"
g=defaultdict(list)
with ThreadPoolExecutor(6) as ex:
    for i,x in ex.map(one,R): g[x].append(i)
for k,v in g.items(): print(k,len(v),v[:8] if k!="ok" else "")
