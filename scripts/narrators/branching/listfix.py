"""The exact change to each served page: citations the chains do not bear taken off, those they bear put in."""
import json,pickle,re,sys
from collections import Counter,defaultdict
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/narrators"); import isnad_neighbours as IN
from lists3 import scan,bk
live=pickle.load(open("live_all.pkl","rb")); NB=pickle.load(open("nb_live.pkl","rb"))
E=defaultdict(set); B={}; men={}; open_=set()
for i,d in live.items():
    b=set(); m=set()
    for P,sh in [(d["chain_people"],d.get("chain_shape"))]+[(x["people"],x.get("shape")) for x in d.get("chain_more") or []]:
        m|={p.get("p") for p in P}
        if sh and sh.get("unclear"): open_.add(i); continue
        to=sh["to"] if sh else [[k+1] if k+1<len(P) else [] for k in range(len(P))]; up={y for z in to for y in z}
        for a,z in enumerate(to):
            if a not in up: b.add(P[a].get("p"))
            for y in z: E[i].add((P[a].get("p"),P[y].get("p")))
    B[i]=b; men[i]=m
comp=set(IN.COMPILERS.values()); F=("narrated_from","narrated_to","chain_from","chain_to"); S="/mnt/share/rewayaat-backup/tmp/branching_chains_20261231/"
pages=dict(scan("http://localhost:9301","rewayaat_narrators",["slug","display_en","display_ar","imams_from","imams_to","chain_only_count","death_year","kind"]+list(F),500)); pickle.dump(pages,open("pages_live.pkl","wb"))
why=Counter(); out=[]; grow=[]
for i,d in pages.items():
    for f in F:
        for r in d.get(f) or []:
            o=r.get("person_id") or r.get("imam_id"); ids=r.get("narration_ids") or []
            if not o or not ids: continue
            s,t=(i,o) if f.endswith("from") else (o,i); nb=set((NB.get(i) or {}).get("ids",{}).get(o,())); w=[]
            for h in ids:
                if h in nb or h in open_ or (s,t) in E.get(h,()) or (t,s) in E.get(h,()): continue
                if h not in men: k="chain gone"
                elif {s,t}&comp: 
                    c,x=(s,t) if s in comp else (t,s)
                    if c not in men[h] and x in B[h]: continue
                    k="compiler"
                else: k="not in chain" if s not in men[h] or t not in men[h] else "not joined"
                w.append((h,k)); why[k]+=1
            if w: out.append((i,f,o,len(ids),w,bool(r.get("books")),r.get("stated")))
            more=sorted(nb-set(ids))
            if more: grow.append((i,f,o,len(ids),more))
print("wrong",dict(why),"rows",len(out),"pages",len({x[0] for x in out}),"rows left empty",sum(len(x[4])==x[3] for x in out),"| of them in a book",sum(len(x[4])==x[3] and x[5] for x in out))
print("rows that should list more",len(grow),"citations",sum(len(g[4]) for g in grow))
on=defaultdict(set)
for i,d in pages.items():
    for f in F+("imams_from","imams_to"):
        for r in d.get(f) or []: on[i].add(r.get("person_id") or r.get("imam_id"))
new=[(i,side,o,n) for i,v in NB.items() if i in pages for side in("after","before") for o,n in v[side].items() if o in pages and o not in on[i]]
print("pairs with no row, allowed by count",len(new),"| both sides",len({frozenset((a,c)) for a,b,c,d in new}))
pickle.dump((out,grow,new),open("listfix.pkl","wb")); n=lambda x:pages.get(x,{}).get("slug",x)
print("\nWRONG, biggest"); 
for i,f,o,c,w,b,st in sorted(out,key=lambda x:-len(x[4]))[:28]: print(f"{len(w)}/{c}",n(i),f,n(o),"book" if b else "chains",Counter(k for h,k in w).most_common(1)[0][0],w[0][0])
print("\nMORE, biggest")
for i,f,o,c,m in sorted(grow,key=lambda x:-len(x[4]))[:22]: print(f"{c}+{len(m)}",n(i),f,n(o),m[0])
print("\nNEW, biggest")
for i,s,o,c in sorted(new,key=lambda x:-x[3])[:50]: print(c,n(i),"took from" if s=="after" else "taught",n(o),NB[i]["ids"][o][0])
