"""every relative still without a page: bare («أبيه») or with his name printed («جده الحسن بن راشد»); joined to the man he belongs to by the tree, not by print order"""
import json,re
from collections import Counter,defaultdict
from relatives import f,line,short,P
from repairs_state import BASE
T={k:dict(v) for k,v in BASE.items()}
for l in open("release.jsonl"): d=json.loads(l); T[d["id"]].update(d)
W={"ابيه":"F","ابي":"F","ابوه":"F","اباه":"F","والده":"F","ابيها":"F","جده":"G","جدي":"G","جدها":"G","عمه":"U","عمي":"U","خاله":"MU","خالي":"MU","اخيه":"B","اخي":"B","اخوه":"B","امه":"M","امي":"M","امها":"M","جدته":"GM","عمته":"AU","ابيهما":"F","ابيهم":"F","ابويه":"F"}
if __name__=='__main__':
    R=[]
    for i,d in T.items():
        for c,(Q,sh) in enumerate([(d.get("chain_people") or [],d.get("chain_shape"))]+[(e["people"],e.get("shape")) for e in d.get("chain_more") or []]):
            to=sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))]
            for x,p in enumerate(Q):
                if p.get("p"): continue
                w=f(p["t"]).split()
                if not w or w[0] not in W: continue
                if w[0] in("ابي","اخي","عمي","جدي","خالي") and len(w)>1 and w[0]=="ابي" : continue   # a kunya
                own=[y for y in range(len(Q)) if x in to[y]]
                path=[]; y=x
                while True:
                    z=[k for k in range(len(Q)) if y in to[k]]
                    if len(z)!=1: break
                    y=z[0]; path.append((f(Q[y]["t"]),Q[y].get("p","")))
                    if f(Q[y]["t"]).split()[0] not in W or len(f(Q[y]["t"]).split())>1: break
                nx=[(f(Q[k]["t"]),Q[k].get("p","")) for k in to[x]]
                R.append(dict(id=i,c=c,x=x,s=p["s"],rel=W[w[0]],word=w[0],named=" ".join(w[1:]),owners=len(own),path=path,next=nx,o=p.get("o"),first=x==0))
    if __name__=="__main__": json.dump(R,open("vague2.json","w"),ensure_ascii=False)
    print(len(R),Counter((r["rel"],"named" if r["named"] else "bare") for r in R)); print("owners",Counter(r["owners"] for r in R))
    g=defaultdict(list)
    for r in R:
        if r["named"]: g[r["rel"],r["named"],r["path"][0][1] if r["path"] else ""].append(r)
    print(len(g)); 
    for k,v in sorted(g.items(),key=lambda x:-len(x[1]))[:45]: print(len(v),*k,"| of",v[0]["path"][:1],v[0]["id"])
