"""what is still open after kin.py, grouped by the relative, the man he belongs to, and who comes next"""
import sys
from settle2 import *
A={(a[0],a[1],a[2]) for a in json.load(open("answers.json"))}
g=defaultdict(list)
for k,r in AT.items():
    if k in A: continue
    Q,to=chain(r); x=r["x"]; y=back(to,x)
    if y is None: key=(r["rel"],"^ "+book(r["id"]),"","")
    else: key=(r["rel"],f(Q[y]["t"])[:40],pid_at(r,Q,y) or "",r["named"] or "")
    z=back(to,y) if y is not None else None
    g[key].append(((f(Q[z]["t"])[:22] if z is not None else "^"),(f(Q[to[x][0]]["t"])[:24] if to[x] else "$"),r["id"]))
L=sorted(g.items(),key=lambda kv:-len(kv[1])); lo,hi=int(sys.argv[1]),int(sys.argv[2])
print(len(L),"groups",sum(map(len,g.values())),"open; sizes>=5:",sum(len(v)>=5 for _,v in L),"=",sum(len(v) for _,v in L if len(v)>=5))
for k,v in L[lo:hi]: print(len(v),"|".join(k),"<<",",".join(x for x,_ in Counter(q[0] for q in v).most_common(2)),">>",",".join(x for x,_ in Counter(q[1] for q in v).most_common(3)),"|",v[0][2])
