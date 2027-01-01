"""second pass over vague2.json. Adds to K / W:
 G after F belongs to the son. Answers feed the next step (father, then his father).
 C  the line (from the books or as printed) gives the name, two names or more agree with one page's own line, and the man he narrates from here is among that page's teachers
 S  the same words in the same book, followed by the same man, are linked elsewhere one way only"""
from settle_rel import *
NEXT=defaultdict(Counter)     # (book, printed owner, rel, next pid) -> father pid, owner pid
def book(i): return re.split(r"-Volume-|:",i)[0]
for i,d in T.items():
    Q=d.get("chain_people") or []; sh=d.get("chain_shape")
    to=sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))]
    for y in range(len(Q)):
        for x in to[y]:
            w=f(Q[x]["t"]).split()
            if Q[y].get("p") and Q[x].get("p") and len(w)==1 and w[0] in WORD:
                for z in to[x]:
                    if Q[z].get("p"): NEXT[book(i),f(Q[y]["t"]),WORD[w[0]],Q[z]["p"]][Q[y]["p"],Q[x]["p"]]+=1
ANS={}   # (id,c,x) -> (pid, how, note)
AT={(r["id"],r["c"],r["x"]):r for r in R}
def chain(r):
    d=T[r["id"]]; ch=[(d.get("chain_people"),d.get("chain_shape"))]+[(e["people"],e.get("shape")) for e in d.get("chain_more") or []]; Q,sh=ch[r["c"]]
    return Q,(sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))])
def pid_at(r,Q,y): return Q[y].get("p") or (ANS.get((r["id"],r["c"],y)) or ("",))[0]
def back(to,x): 
    z=[k for k in range(len(to)) if x in to[k]]; return z[0] if len(z)==1 else None
def solve2(r):
    Q,to=chain(r); x=r["x"]; y=back(to,x); up=UP.get(r["rel"])
    if y is None: return None
    t=f(Q[y]["t"]); w=t.split()
    if r["rel"]=="G" and w and WORD.get(w[0])=="F" and not (w[0]=="ابي" and len(w)>1):
        son=back(to,y)
        if son is None: return None
        y=son; t=f(Q[y]["t"])
    a=pid_at(r,Q,y)
    if a[:1]=="i" : return None
    nx=[pid_at(r,Q,z) for z in to[x]]; nx=[z for z in nx if z]
    if a:
        k=known(a,r["rel"])
        if k and (not r["named"] or k not in P or same_name(r["named"],k)): return k,"K",""
        if k and r["named"]: return None
    if not up:
        return None
    c,nm,m=byline(a,t,up)
    if r["named"]:
        c2=[i for i in c if same_name(r["named"],i)]
        if len(r["named"].split())>2 and not c2: return None
        c=c2 or c
    wit=[i for i in c if a and a in SON[i]]
    if len(wit)==1 and m>1: return wit[0],"W",nm
    if m>1:
        cc=[i for i in c if any(z in TEACH[i] or z in NX[i] for z in nx)]
        if len(cc)==1: return cc[0],"C",nm
    if up==1 and not r["named"]:
        s=Counter()
        for z in nx: s+=NEXT[book(r["id"]),t,r["rel"],z]
        if s:
            (o,fa),n=s.most_common(1)[0]
            if n>=3 and n>=.97*sum(s.values()) and (not a or a==o): return fa,"S",o
    return None
if __name__=="__main__":
    for _ in range(4):
        b=len(ANS)
        for k,r in AT.items():
            if k not in ANS and (q:=solve2(r)): ANS[k]=q
        if len(ANS)==b: break
    print(len(ANS),"settled",Counter(v[1] for v in ANS.values()),Counter(AT[k]["rel"] for k in ANS))
    json.dump([[*k,*v] for k,v in ANS.items()],open("answers.json","w"),ensure_ascii=False)
    for how in "CS":
        g=defaultdict(list)
        for k,v in ANS.items():
            if v[1]==how: r=AT[k]; Q,to=chain(r); g[r["rel"],tuple(f(q["t"])[:34] for q in Q[max(0,r["x"]-2 if r["rel"]=="G" else r["x"]-1):r["x"]]),r["named"][:25],v[0]].append((r["id"],[f(Q[z]["t"])[:22] for z in to[r["x"]]]))
        print("\n##",how,len(g))
        for k,v in sorted(g.items(),key=lambda x:-len(x[1]))[:80]: print(len(v),k[0],*k[1],"«"+k[2]+"»" if k[2] else "","=>",k[3],P.get(k[3],{}).get("display_ar","Imam")[:38],"| next",v[0][1])
    o=defaultdict(list)
    for k,r in AT.items():
        if k not in ANS: Q,to=chain(r); o[r["rel"],tuple((f(q["t"])[:40],q.get("p","")) for q in Q[max(0,r["x"]-(2 if r["rel"]=="G" else 1)):r["x"]]),r["named"]].append(k)
    json.dump([[k,v] for k,v in sorted(o.items(),key=lambda x:-len(x[1]))],open("open2.json","w"),ensure_ascii=False)
