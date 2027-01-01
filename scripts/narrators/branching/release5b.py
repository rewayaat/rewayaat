"""Adds to release5.jsonl three chains with a line the text does not have, and ten where one man is linked only once of twice."""
import json,sys,urllib.request as u,urllib.parse as q
ES="http://localhost:9202/rewayaat_hadith_branching_preview/"
L=[json.loads(l) for l in open("release5.jsonl")]; by={d["id"]:d for d in L}; F=[k for k in L[0] if k!="id"]
CUT={"Man-La-Yahduruh-al-Faqih-Volume-4-Saduq:462":(2,[3]),"Al-Amali-Mufid:24":(1,[2,3]),"Al-Amali-Mufid:222":(4,[5,6])}
HALF=[l.split(" ")[1] for l in open("cut.txt") if l.startswith("HALF")]
for i in list(CUT)+HALF:
    d=by.get(i)
    if d is None:
        s=json.loads(u.urlopen(ES+"_doc/"+q.quote(i,safe="")).read())["_source"]; d={"id":i,**{k:s.get(k) for k in F}}; L.append(d); by[i]=d
    sh=d["chain_shape"]; P=d["chain_people"]
    if i in CUT: x,z=CUT[i]; print(i,P[x]["t"],sh["to"][x],"->",z); sh["to"][x]=z
    for M,S in [(P,sh)]+[(m["people"],m.get("shape")) for m in d.get("chain_more") or []]:
        for g in (S or {}).get("same") or []:
            k=[x for x in g if M[x].get("p")]
            if k and len({M[x]["p"] for x in k})==1:
                for x in g:
                    if not M[x].get("p"): M[x].update({f:M[k[0]][f] for f in ("p","k","g") if f in M[k[0]]}); print(i,M[x]["t"],"=",M[x]["p"])
    if "--load" in sys.argv:
        u.urlopen(u.Request(ES+"_update/"+q.quote(i,safe=""),json.dumps({"doc":{k:d[k] for k in F if d[k] is not None}}).encode(),{"Content-Type":"application/json"}))
open("release5b.jsonl","w").writelines(json.dumps(d,ensure_ascii=False)+"\n" for d in L); print(len(L),"records")
