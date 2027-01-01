"""which of al-Tusi's routes each narration of the Tahdhib and the Istibsar opens with"""
import json
from collections import Counter,defaultdict
from state_now import T,f,P,to_of
from tusi2 import ROUTES,graph,ALL,BOOK
TO=defaultdict(list)
for n,who,e,c in ROUTES:
    for p in who: TO[p].append((0 if c==ALL else 1 if c==BOOK else 2,n))
TO={p:[n for _,n in sorted(v)] for p,v in TO.items()}
BOOKS=("Tahdhib-al-Ahkam","Al-Istibsar")
OWN={"n001092","n032442","n000233","n002761","n039621","n000166"}     # his own teachers: the chain is whole as printed
B={i:d for i,d in T.items() if i.startswith(BOOKS)}
import os
def fixed():
    """the openings tusi4.py put right"""
    for l in open("release5_fixes.jsonl"): d=json.loads(l); B[d["id"]]={**B[d["id"]],**d}
def heads(d):
    Q=d["chain_people"]; to=to_of(Q,d.get("chain_shape")); return [x for x in range(len(Q)) if not any(x in v for v in to)]
if __name__=="__main__":
    fixed()
    c=Counter(); none=Counter(); unk=Counter(); per=Counter(); W=Counter(); basis=Counter(); out=[]; ex=defaultdict(list)
    for i,d in B.items():
        Q=d.get("chain_people")
        if not Q: c["no chain"]+=1; continue
        if (d.get("chain_shape") or {}).get("unclear"): c["unclear"]+=1; continue
        S=[]; st=set()
        for h in heads(d):
            q=Q[h]; p=q.get("p") or ""
            if p in OWN: st.add("whole as printed")
            elif p in TO: st.add("route"); S+=[{"list":"tusi","number":str(n),"at":h} for n in TO[p]]; per[P[p]["display_ar"]]+=1; basis[q.get("o")]+=1
            elif not p: st.add("man not settled"); unk[(f(q["t"]),q.get("k"))]+=1; ex[f(q["t"])].append(i)
            else: st.add("no entry"); none[(f(q["t"]),P[p]["display_ar"] if p in P else p)]+=1
        c[" + ".join(sorted(st))]+=1
        if S: out.append({"id":i,"chain_supplied":S}); W[max(Counter(s["at"] for s in S).values())]+=1
    open("supplied_t.jsonl","w").writelines(json.dumps(r,ensure_ascii=False)+"\n" for r in out)
    print(len(B),*c.most_common(),sep="\n  "); print("routes to choose from",W); print("basis",basis); print(per.most_common(50)); print("UNSETTLED",sum(unk.values()),unk.most_common(45)); print("NO ENTRY",sum(none.values()),none.most_common(60))
    json.dump(ex,open("tusi_unsettled.json","w"),ensure_ascii=False)
