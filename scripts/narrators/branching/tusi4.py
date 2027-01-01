"""Openings where a word before or after the name was taken into it: «ذلك محمد بن يعقوب». The name itself is printed in full."""
import json,re
from collections import defaultdict
from tusi3 import B,heads,f,P,TO
seen=defaultdict(set)
for d in B.values():
    for q in d.get("chain_people") or []:
        if q.get("p"): seen[f(q["t"])].add(q["p"])
V="[\u064b-\u0652\u0670]*"
def loose(w): return "".join(re.escape(c)+V for c in w)
PRE=r"^(?:"+"|".join(loose(w) for w in("ذلك","الحديث","الخبر"))+r")\s+"; POST=r"\s+"+loose("مرسلا")+r"[ًاا]*$"
OWN={"الشيخ ايده الله":"n001092","ابو جعفر محمد بن علي بن بابويه":"n001075","محمد بن علي بن بابويه":"n001075"}
BARE={"علي بن الحسن"}        # two men open chains under it
rows=[]
for i,d in B.items():
    Q=d.get("chain_people") or []
    if not Q: continue
    for h in heads(d):
        q=Q[h]
        if q.get("p") or q.get("k")!="name": continue
        t=q["t"]; a=re.match(PRE,t); z=re.search(POST,t); s=a.end() if a else 0; e=z.start() if z else len(t)
        if not(a or z): continue
        w=t[s:e]; n=f(w); ps={OWN[n]} if n in OWN else seen.get(n,set())
        if len(ps)!=1 or n in BARE: print("left",i,t,ps); continue
        p=next(iter(ps)); g=P[p]["slug"]; N=json.loads(json.dumps(d)); x=N["chain_people"][h]; old=x["s"]
        x.update(s=q["s"]+s,e=q["s"]+e,t=w,p=p,g=g,o="one"); x.pop("c",None); assert d["arabic"][x["s"]:x["e"]]==w,(i,w)
        N["chain_links"]=sorted([l for l in N.get("chain_links") or [] if not(l["s"]<x["e"] and l["e"]>x["s"])]+[{"s":x["s"],"e":x["e"],"t":w,"p":p,"g":g}],key=lambda l:l["s"])
        sh=N.get("chain_shape")
        if sh: assert sh["at"][h]==old; sh["at"][h]=x["s"]
        rows.append(N|{"id":i}); print("ok",i[-22:],t,"->",w,"|",P[p]["display_ar"])
open("release5_fixes.jsonl","w").writelines(json.dumps({k:r.get(k) for k in("id","chain_people","chain_links","chain_links_en","chain_shape","chain_more")},ensure_ascii=False)+"\n" for r in rows); print(len(rows),len({r["id"] for r in rows}))
