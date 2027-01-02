"""the same audit on the pages as they would be"""
import json,pickle
pages=pickle.load(open("pages_live.pkl","rb")); C=json.load(open("lists_change.json")); NB=pickle.load(open("nb_live.pkl","rb"))
for i,c in C.items(): pages[i]=dict(pages[i],**c["after"])
n=lambda x:pages.get(x,{}).get("slug",x); pid=lambda r:r.get("person_id") or r.get("imam_id")
R={}
for i,d in pages.items():
    for f in("narrated_from","narrated_to","chain_from","chain_to"):
        for r in d.get(f) or []:
            if pid(r) and r.get("narration_ids"): R.setdefault((i,pid(r),f.endswith("from")),set()).update(r["narration_ids"])
un=[(n(i),n(o),len(s-R.get((o,i,not t),set()))) for (i,o,t),s in R.items() if o in pages and R.get((o,i,not t)) is not None and s-R[(o,i,not t)]]
none=[(n(i),"from" if t else "to",n(o),len(s)) for (i,o,t),s in R.items() if o in pages and (o,i,not t) not in R]
print("pairs whose two pages cite different hadith",len(un),sorted(un,key=lambda x:-x[2])[:12]); print("pairs cited on one page only",len(none),sorted(none,key=lambda x:-x[3])[:25])
im=lambda x:x.startswith("i") and x[1:].isdigit()
m=[(i,o,t,len(s)) for (i,o,t),s in R.items() if o in pages and (o,i,not t) not in R and not im(i) and not im(o)]
print("\nMEN ONLY",len(m))
from collections import Counter
k=Counter(); ex={}
for i,o,t,c in sorted(m,key=lambda x:-x[3]):
    there=[(f,r.get("name_ar"),r.get("narrations")) for f in("narrated_from","narrated_to","chain_from","chain_to","imams_from","imams_to") for r in pages[o].get(f) or [] if pid(r)==i]
    opp=any(f.endswith("from")==t for f,_,_ in there)
    a="no row" if not there else "row on the opposite side" if opp else "row without citations"; k[a]+=1; ex.setdefault(a,[]).append((n(i),"from" if t else "to",n(o),c,there))
print(k); [print(a,*v[:12],sep="\n   ") for a,v in ex.items()]
