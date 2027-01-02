import json,re,sys,urllib.request as u,time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter,defaultdict
B=sys.argv[1] if len(sys.argv)>1 else "http://localhost:8092"; ids=[json.loads(l)["id"] for l in open("release_isnad.jsonl") if "Saduq:4\"" not in l[:60] or "Uyun" not in l[:40]]; t0=time.time()
def one(i):
    if time.time()-t0>75: return i,"not reached"
    try: h=u.urlopen(u.Request(B+"/hadith/"+i,headers={"User-Agent":"Mozilla/5.0 Chrome/130"}),timeout=20).read().decode()
    except Exception as e: return i,"error "+str(e)[:40]
    main=h.split("Similar narrations")[0]; f=main.count('class="rijal-supplied"'); p="rijal-node--backref" in main; n='data-aid="before"' in main
    return i,("ok" if f and not p and n else f"frames {min(f,1)} pointer {p} note {n}")
g=defaultdict(list)
with ThreadPoolExecutor(6) as ex:
    for i,r in ex.map(one,ids): g[r].append(i)
for k,v in g.items(): print(k,len(v),v[:6] if k!="ok" else "")
