"""open relatives whose own name is known (printed, or the second name of the man's line): which pages could he be"""
from settle2 import *
A={(a[0],a[1],a[2]) for a in json.load(open("answers.json"))}
LN={}
for p,d in P.items():
    if p[0]!="n" or "names_ar" not in d: continue
    LN[p]={tuple(short(z) for z in line(n)) for n in [d.get("display_ar"),d.get("nasab_ar")]+(d.get("names_ar") or []) if n}
IDX=defaultdict(set)
for p,S_ in LN.items():
    for t in S_:
        if t: IDX[t[0]].add(p)
g=defaultdict(list)
for k,r in AT.items():
    if k in A: continue
    Q,to=chain(r); y=back(to,r["x"])
    if y is None: continue
    a=pid_at(r,Q,y) or ""; own=f(Q[y]["t"])
    nx=pid_at(r,Q,to[r["x"]][0]) if to[r["x"]] else ""
    g[r["rel"],own[:44],a,r["named"] or ""].append((nx,k[0]))
n=0
for (rel,own,a,named),v in sorted(g.items(),key=lambda kv:-len(kv[1])):
    want=set()
    if named: want={tuple(short(z) for z in line(named))}
    elif rel in "FG":
        up=1 if rel=="F" else 2
        src=LN[a] if a in LN else {tuple(short(z) for z in line(own))}
        want={t[up:] for t in src if len(t)>up}
    want={w for w in want if w and w[0]}
    if not want: continue
    c=Counter()
    for w in want:
        for p in IDX[w[0]]:
            for t in LN[p]:
                m=min(len(t),len(w))
                if t[:m]==w[:m] and m>=min(2,len(w)): c[p]=max(c[p],m)
    if not c: continue
    nxs={q for q,_ in v if q}
    c2=sorted(c,key=lambda p:(-(len(nxs&(set(TEACH[p])|set(NX[p])))),-c[p],-(P[p].get("chain_count") or 0)))[:4]
    if len(c)>12 and not any(nxs&(set(TEACH[p])|set(NX[p])) for p in c2): continue
    n+=1
    print(len(v),rel,own,a,P.get(a,{}).get("nasab_ar") or P.get(a,{}).get("display_ar",""),"| named",named,"|",v[0][1],"||"," ; ".join(f"{p} {P[p]['display_ar'][:34]} m{c[p]} t{len(nxs&(set(TEACH[p])|set(NX[p])))}" for p in c2),len(c))
print(n)
