"""what changed live since prod.jsonl was taken, for the records drift.py names"""
import json,sys,subprocess,urllib.request as u
H,I=sys.argv[1:3]; ids=open("drift.txt").read().split()
r=json.load(u.urlopen(u.Request(f"{H}/{I}/_mget",json.dumps({"ids":ids}).encode(),{"content-type":"application/json"}),timeout=60))
now={d["_id"]:d for d in r["docs"]}
was={(d:=json.loads(l))["id"]:d for l in open("prod.jsonl") if any(i in l[:80] for i in ids)}
fin={(d:=json.loads(l))["id"] for l in open("final.jsonl")}
json.dump({i:now[i]["_source"] for i in ids},open("moved.json","w"),ensure_ascii=False)
from collections import Counter; c=Counter()
for i in ids:
    a,b=was[i],now[i]["_source"]; out=[]
    for k in("arabic","english","chain_people","chain_links","chain_links_en"):
        if a.get(k)==b.get(k): continue
        c[k]+=1
        if isinstance(a.get(k),str):
            x,y=a[k],b[k]; n=0
            while n<min(len(x),len(y)) and x[n]==y[n]: n+=1
            out.append(f"{k}@{n} «{x[n:n+45]}» -> «{y[n:n+45]}»")
        else:
            f=lambda L:{(p.get("s"),p.get("t"),p.get("p")) for p in L or []}
            out.append(f"{k} -{sorted(f(a.get(k))-f(b.get(k)),key=str)[:2]} +{sorted(f(b.get(k))-f(a.get(k)),key=str)[:2]}")
    print(i,"v",now[i]["_version"],"IN FINAL" if i in fin else "","edits" if b.get("publisher_edits") else "","|"," ; ".join(out)[:330])
print(c)
