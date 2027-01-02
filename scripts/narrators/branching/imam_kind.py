import json,re,pickle,urllib.request as u
from collections import Counter,defaultdict
ask=lambda p,b:json.load(u.urlopen(u.Request("http://localhost:9301/"+p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=40))
c=Counter(); H=defaultdict(set); D={}; r=ask("rewayaat_hadith/_search?scroll=2m",{"size":4000,"sort":["_doc"],"_source":["chain_people","chain_supplied","chain_more"],"query":{"exists":{"field":"chain_people"}}})
while r["hits"]["hits"]:
    for h in r["hits"]["hits"]:
        s=h["_source"]; D[h["_id"]]=s
        for w,L in [("chain",s.get("chain_people") or [])]+[("supplied",q.get("people") or []) for q in s.get("chain_supplied") or []]+[("more",q.get("people") or []) for q in s.get("chain_more") or []]:
            for p in L:
                if re.match(r"i\d\d$",p.get("p") or ""): k=(w,p.get("k")); c[k]+=1; H[k].add(h["_id"])
    r=ask("_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
print(len(D),{k:(v,len(H[k])) for k,v in c.most_common()}); bad=set().union(*[v for k,v in H.items() if k[1]!="imam"]); print("hadith where an Imam is drawn as an ordinary man:",len(bad),Counter(re.sub(r"(-Volume.*)?:.*","",i) for i in bad).most_common(25))
e=Counter((p["p"],p.get("k")) for s in D.values() for p in s.get("chain_people") or [] if re.match(r"i\d\d$",p.get("p") or "") and p.get("k")!="imam"); print(e.most_common(20)); pickle.dump(D,open("live_k.pkl","wb"))
