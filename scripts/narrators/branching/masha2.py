"""each mashyakha entry: whose route it is (his page), and the steps and joints below him"""
from masha import *
F={i:d for i,d in T.items() if i in M and "Volume-5" not in i}
STOP={"بن","ابن","ابي","ابو","عبد","الله"}
def words(s):
    w=re.sub(r"\bابي\b|\bابا\b","ابو",f(s)).split()
    return [("بن" if x=="ابن" and n else x) for n,x in enumerate(w)]
def same(a,b):
    a,b=words(a),words(b); a,b=sorted((a,b),key=len)
    if not a or a==["ابو"]: return False
    core=lambda w:[x for x in w if x not in("بن","ابن")]
    return b[:len(a)]==a and len(a)>1 or (set(core(a))<=set(core(b)) and (len(core(a))>1 or b[-1]==a[0] or a[0].startswith("ال")))
known=defaultdict(Counter)
for i,d in T.items():
    if "al-Faqih-Volume-5" in i:
        for p in d.get("chain_people") or []:
            if p.get("p"): known[f(p["t"])][p["p"]]+=1
RT=defaultdict(list)
for r in R: RT[r["entry"]].append(r)
def built(n):
    """an entry whose chain the site does not hold: its steps as they were taken out of the book"""
    Q=[];to=[]
    for r in RT[n]:
        last=[]
        for level in r["steps"]:
            new=[]
            for t in level:
                k=known.get(f(t)); Q.append(dict(t=t,p=k.most_common(1)[0][0] if k and len(k)==1 else "",k="name")); to.append([]); new.append(len(Q)-1)
            for x in last: to[x]=list(new)
            last=new
    return Q,to
ENT={}; why=Counter(); odd=[]
for r in R:
    n=r["entry"]
    if n in ENT: continue
    d=T.get(r["entry_doc"] or "")
    made=not d or not d.get("chain_people")
    if made:
        (Q,to),sh=built(n),None; odd.append((n,"built",r["for"],r["entry_doc"],[[f(Q[x]["t"])[:22]+"="+Q[x]["p"],to[x]] for x in range(len(Q))]))
    else: Q,sh=d["chain_people"],d.get("chain_shape")
    if sh and sh.get("unclear"): why["unclear"]+=1; odd.append((n,"unclear",r["for"])); continue
    if not made: to=[list(x) for x in to_of(Q,sh)]
    who=re.sub(r" (في|من) .*","",f(r["for"]))
    at=[x for x,p in enumerate(Q) if same(p["t"],who)]
    if not at: why["man not in chain"]+=1; odd.append((n,"man not in chain",r["for"],[f(p["t"])[:25] for p in Q][-3:])); continue
    if at[0]==0: why["he is first"]+=1; odd.append((n,"first",r["for"],[f(p["t"])[:25] for p in Q][:4])); continue
    # steps that lead to him
    lead=set(); 
    for x in range(len(Q)-1,-1,-1):
        if x not in at and any(y in at or y in lead for y in to[x]): lead.add(x)
    heads={x for x in range(len(Q))}-{y for v in to for y in v}
    lost=[x for x in heads if x not in lead and x not in at]
    pid={Q[x].get("p") for x in at}-{None,""}
    if len(pid)>1: odd.append((n,"two men",r["for"],pid))
    ENT[n]=dict(n=n,doc=r["entry_doc"],who=r["for"],pid=next(iter(pid)) if len(pid)==1 else "",at=at,lead=sorted(lead),Q=Q,to=to,sh=sh,lost=lost,more=(d or {}).get("chain_more"),qual=f(r["for"])!=who)
    why["ok"]+=1
if __name__=="__main__":
    print(why,"no page",sum(not e["pid"] for e in ENT.values()),"heads lost",[(e["n"],e["who"],[f(e["Q"][x]["t"]) for x in e["lost"]]) for e in ENT.values() if e["lost"]][:12])
    for o in odd: print(*o)
    by=defaultdict(list)
    for e in ENT.values():
        if e["pid"]: by[e["pid"]].append(e["n"])
    print("one man, several entries:"); [print("  ",v,[ENT[n]["who"] for n in v]) for v in by.values() if len(v)>1]
