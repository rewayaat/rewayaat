"""what each al-Kafi narration should hold: its served fields as they are, and the steps from the chain before"""
import json,urllib.request as u
N=("chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied"); B={d["id"]:d["chain_supplied"] for d in map(json.loads,open("before.jsonl"))}
ids=sorted(B); n=had=0
with open("release6.jsonl","w") as f, open("was6.jsonl","w") as w:
    for a in range(0,len(ids),400):
        r=json.loads(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes=arabic,english,"+",".join(N),json.dumps({"ids":ids[a:a+400]}).encode(),{"Content-Type":"application/json"})).read())
        for d in r["docs"]:
            s=d["_source"]; had+=bool(s.get("chain_supplied")); P=s["chain_people"]
            for q in B[d["_id"]]: assert q["at"]<len(P) and len(q["to"])==len(q["people"])
            w.write(json.dumps({"id":d["_id"],**s},ensure_ascii=False)+"\n"); f.write(json.dumps({"id":d["_id"],**{k:s.get(k) for k in N},"chain_supplied":B[d["_id"]]},ensure_ascii=False)+"\n"); n+=1
print(n,"already supplied",had)
