import pickle,re,json,urllib.request as u
from collections import Counter,defaultdict
src=open("anhu_back.py").read().replace('val["agree" if own["p"]==H[0] else "differ"]+=1;','val["agree" if own["p"]==H[0] else "differ"]+=1; SET.append((i,own["p"],H));').replace("head={};","SET=[]; head={};")
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(src)
nm=lambda t:re.sub(r"[^\w ]","",re.sub(r"\bابن\b","بن",pl(t)))
A=Counter()   # who takes directly from whom, in chains that do not open with a pronoun
for i,d in L.items():
    P=d.get("chain_people") or []; sh=d.get("chain_shape"); to=sh["to"] if sh and sh.get("to") else [[k+1] if k+1<len(P) else [] for k in range(len(P))]
    for a,z in enumerate(to):
        if a>=len(P) or not P[a].get("p") or PTR.match(pl(P[a]["t"])): continue
        for b in z:
            if b<len(P):
                q=P[b]; A[(P[a]["p"],q.get("p") or nm(q["t"]))]+=1; A[(P[a]["p"],nm(q["t"]))]+=1
def nxt(i):
    P=L[i]["chain_people"]; k=1 if P and PTR.match(pl(P[0]["t"])) else 0
    return P[k] if len(P)>k else None
def seen(p,i):
    q=nxt(i); 
    return 0 if q is None else max(A[(p,q.get("p") or "-")],A[(p,nm(q["t"]))])
t=Counter()
for i,o,h in SET: t[("agree" if o==h[0] else "differ",min(seen(h[0],i),3))]+=1
print("settled, by times the rule's man takes from the next",sorted(t.items()))
g=Counter(); 
for i,h in OUT.items():
    if i in L: g[min(seen(h[0],i),3)]+=1
    else: g["no chain"]+=1
print("open",g)
print("differ, where the stored man never takes from the next but the rule's does:")
W=[(i,o,h) for i,o,h in SET if o!=h[0] and not seen(o,i) and seen(h[0],i)]
for i,o,h in W: print(" ",i,o,seen(o,i),"->",h[0],h[2],seen(h[0],i),"|",pl(T[i]["arabic"])[:90])
print(len(W)); pickle.dump((SET,W,{i:seen(h[0],i) for i,h in OUT.items() if i in L}),open("anhu_guard.pkl","wb"))
ask=lambda b:json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes=chain_people,chain_supplied,chain_shape,chain_links,notes",json.dumps({"ids":b}).encode(),{"Content-Type":"application/json"}),timeout=60))["docs"]
F=[i for i in ob[("Tahdhib-al-Ahkam","وعنه","filled: supplied steps")]][:400:100]
for d in ask(F): s=d["_source"]; print(d["_id"],json.dumps(s["chain_people"][:2],ensure_ascii=False),json.dumps(s["chain_supplied"],ensure_ascii=False)[:400],s.get("chain_links",[])[:1],(s.get("notes") or "")[:300])
