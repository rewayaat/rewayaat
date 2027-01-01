import json,pickle,re,urllib.request as u
K=pickle.load(open("kafi_full.pkl","rb")); L=[json.loads(l) for l in open("before.jsonl")]
ids=sorted({d["id"] for d in L}|{r["entry"] for d in L for r in d["chain_supplied"]}); ch={}
for a in range(0,len(ids),800):
    r=json.loads(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes=chapter,part,section",json.dumps({"ids":ids[a:a+800]}).encode(),{"Content-Type":"application/json"})).read())
    for d in r["docs"]: ch[d["_id"]]=(d["_source"].get("part"),d["_source"].get("chapter"))
x=[]; miss=[]
for d in L:
    for r in d["chain_supplied"]:
        if ch[d["id"]]!=ch[r["entry"]]: x.append((d["id"],r["number"]," > ".join(p["t"] for p in r["people"]),K[d["id"]]["chain_people"][r["at"]]["t"]))
        have={p.get("p") or p["t"] for p in K[r["entry"]]["chain_people"]}
        if any((p.get("p") or p["t"]) not in have for p in r["people"]): miss.append((d["id"],r["number"]))
print("another chapter",len(x)); [print("  ",z) for z in x[:60]]
print("steps not all printed by the one named",len(miss),miss[:12])
import collections; print("distance",collections.Counter(min(9,int(d["id"].rsplit(":",1)[1])-int(r["number"])) for d in L for r in d["chain_supplied"]))
for i in ("Al-Kafi-Volume-1-Kulayni:1446","Al-Kafi-Volume-8-Kulayni:342"):
    r=[d for d in L if d["id"]==i][0]["chain_supplied"][0]; print(i,r["number"],r["to"],r.get("same"),r.get("alt")); e=K[r["entry"]]; print("   ",[p["t"] for p in e["chain_people"]],(e.get("chain_shape") or {}).get("to"))
drop={z[0] for z in x if "Volume-8" not in z[0]}; keep=[d for d in L if d["id"] not in drop]
with open("before.jsonl","w") as f: [f.write(json.dumps(d,ensure_ascii=False)+"\n") for d in keep]
print("left out",len(drop),"kept",len(keep))
