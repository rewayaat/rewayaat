import json,pickle,re
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); L=pickle.load(open("live_all.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); pl=lambda s:re.sub(r"\s+"," ",M.sub("",s)).strip(); n=0; seen={}
for l in open("release_anhu.jsonl"):
    r=json.loads(l); v,a=r["id"].rsplit(":",1); b=r["chain_people"][0]["rn"]
    for k in range(int(re.match(r"\d+",b)[0])+1,int(re.match(r"\d+",a)[0])):
        j=f"{v}:{k}"
        if j in T and not (L.get(j) or {}).get("chain_people"): seen.setdefault(j,[]).append(r["id"])
print(len(seen),"chainless narrations in between, before",sum(map(len,seen.values())))
for j,x in seen.items(): print(j.split("Volume-")[1],"->",[y.rsplit(":",1)[1] for y in x][:6],pl(T[j]["arabic"])[:105])
