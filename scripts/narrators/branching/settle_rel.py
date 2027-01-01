"""answers for vague2.json. Evidence, strongest first:
 K  the same man's relative is linked elsewhere (at least 3 times, 97% one answer)
 W  the man's line in the rijal books names him, one page's own line runs the same way for two names or more, and the books put the two together in a chain
 N  his name is printed here, and it is the name K/W gives, or the line gives"""
from relatives import *
from vague2 import T,W as WORD
import sys
R=json.load(open("vague2.json"))
def own(i): return [short(x) for x in line(P[i].get("display_ar"))]
KN=defaultdict(Counter); NX=defaultdict(set)
for i,d in T.items():
    for Q,sh in [(d.get("chain_people") or [],d.get("chain_shape"))]+[(e["people"],e.get("shape")) for e in d.get("chain_more") or []]:
        to=sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))]
        for y in range(len(Q)):
            for x in to[y]:
                a,b=Q[y].get("p"),Q[x].get("p")
                if a and b:
                    NX[a].add(b); w=f(Q[x]["t"]).split()
                    if w and w[0] in WORD and not (w[0]=="ابي" and len(w)>1): KN[a,WORD[w[0]]][b]+=1
def known(a,rel):
    c=KN.get((a,rel)); 
    if not c: return None
    b,n=c.most_common(1)[0]; return b if n>=3 and n>=.97*sum(c.values()) else None
BY=defaultdict(list)
for i in P: 
    if own(i): BY[own(i)[0]].append(i)
def byline(pid,printed,up):
    c=[own(pid)] if pid in P else []; c+=[[short(x) for x in line(printed)]]; c=[x for x in c if x and x[0]==c[0][0]]; a=max(c,key=len)[up:]
    if len(a)<1: return [],"",0
    o=[]
    for i in BY[a[0]]:
        b=own(i); n=min(len(a),len(b))
        if i!=pid and a[:n]==b[:n]: o.append((n,i))
    m=max([x[0] for x in o],default=0); return [i for n,i in o if n==m]," بن ".join(a),m
def same_name(n,i):
    a=[short(x) for x in line(n)]
    return any((lambda b:a[:min(len(a),len(b))]==b[:min(len(a),len(b))])([short(x) for x in line(z)]) for z in [P[i].get("display_ar")]+(P[i].get("names_ar") or []) if z)
UP={"F":1,"G":2}
def solve(r):
    if r["owners"]!=1 or not r["path"]: return None,"?tree",""
    (t,a)=r["path"][0]; rel=r["rel"]
    if a[:1]=="i": return None,"?imam",""
    if a:
        k=known(a,rel)
        if k: return (k,"K","") if not r["named"] or k not in P or same_name(r["named"],k) else (None,"?K but another name is printed",k)
        if rel in UP:
            c,nm,m=byline(a,t,UP[rel]); w=[i for i in c if a in SON[i]]
            if r["named"]: c=[i for i in c if same_name(r["named"],i)]; w=[i for i in w if i in c]
            if len(w)==1 and m>1: return w[0],"W",nm
            return None,"?line "+str(len(c))+("w" if w else ""),nm
    return None,"?owner" if not a else "?rel",""
if __name__=="__main__":
    n=Counter(); open_=defaultdict(list); got=defaultdict(list)
    for r in R:
        p,how,nm=solve(r); n[r["rel"],how[:6]]+=1
        (got if p else open_)[(r["rel"],tuple(r["path"][0]) if r["path"] else ("",""),r["named"],how,nm,p)].append(r)
    print(sum(len(v) for v in got.values()),"settled"); [print(*k,v) for k,v in sorted(n.items())]
    for how in "KW":
        print("\n##",how,sum(len(v) for k,v in got.items() if k[3]==how))
        for k,v in sorted([x for x in got.items() if x[0][3]==how],key=lambda x:-len(x[1]))[:75]: print(len(v),k[0],k[1][1],k[1][0][:36],("«"+k[2]+"»") if k[2] else "","=>",k[5],(P.get(k[5]) or {}).get("display_ar","Imam")[:34])
    json.dump([[*map(str,k),[x["id"] for x in v]] for k,v in open_.items()],open("rel_open.json","w"),ensure_ascii=False)
