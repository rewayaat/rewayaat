"""al-Kafi's chains that lean on the one before (ta'liq): the steps above the man they open with -> before.jsonl"""
import pickle,re,json,sys
from collections import Counter,defaultdict
from lists3 import scan
live=pickle.load(open("kafi_full.pkl","rb")); _,_,own=pickle.load(open("kafi2.pkl","rb"))
nz=lambda t:re.sub(r"\s+"," ",re.sub("[ً-ْٰـ]","",t)).replace("أ","ا").replace("إ","ا").strip()
S={i:s for i,s in scan("http://localhost:9301","rewayaat_hadith",["chapter","part","arabic","chain_people"],2000,{"bool":{"filter":[{"exists":{"field":"chain_people"}},{"prefix":{"_id":"Al-Kafi"}}]}})} if 0 else {}
K=sorted((i for i in live if i.startswith("Al-Kafi")),key=lambda i:(int(re.search(r"Volume-(\d+)",i)[1]),int(i.rsplit(":",1)[1])))
num=lambda i:i.rsplit(":",1)[1]; vol=lambda i:i.rsplit(":",1)[0]
def shape(i):
    d=live[i]; P=d["chain_people"]; sh=d.get("chain_shape")
    if sh and sh.get("unclear"): return P,None,{}
    return P,(sh["to"] if sh else [[a+1] if a+1<len(P) else [] for a in range(len(P))]),sh or {}
def whole(i):
    """the chain with what was already supplied to it put in front: steps, to, same, alt"""
    P,to,sh=shape(i)
    if not to: return None
    R=OUT.get(i,[]); n=sum(len(r["people"]) for r in R); Q=[]; T=[]
    for r in R:
        s=len(Q); m=len(r["people"]); Q+=r["people"]; T+=[[n+r["at"] if y==m else s+y for y in z] for z in r["to"]]
    return Q+P,T+[[n+y for y in z] for z in to],[[n+y for y in g] for g in sh.get("same") or []],[[n+y for y in g] for g in sh.get("alt") or []],[n+r["at"] for r in R]
pair=Counter()
for i in K:
    P,to,_=shape(i)
    for a,z in enumerate(to or []):
        for b in z: pair[("idda" if P[a].get("k")=="collective" else P[a].get("p"),P[b].get("p"))]+=1
OUT={}; why=Counter(); rare=[]; ex=defaultdict(list)
for n,i in enumerate(K):
    P,to,_=shape(i)
    if not to: continue
    up={y for z in to for y in z}; R=[]
    for a in [a for a in range(len(P)) if a not in up]:
        p=P[a]; an=bool(re.match(r"(و ?)?عنه",nz(p["t"])))
        if not p.get("p") or p["p"] in own or p["p"][0]=="i" or p.get("k")=="collective": continue
        got=None
        for back in range(1,9):
            if n-back<0 or vol(K[n-back])!=vol(i): break
            W=whole(K[n-back])
            if not W: continue
            Q,tq,same,alt,_=W; at=[b for b,q in enumerate(Q) if q.get("p")==p["p"]]
            if not at: continue
            anc=set(); st=list(at)
            while st:
                y=st.pop()
                for x in range(len(Q)):
                    if y in tq[x] and x not in anc and x not in at: anc.add(x); st.append(x)
            # where the men he reached the book through there are his own heads, they must be al-Kulayni's sources
            heads=[x for x in anc if not any(x in z for z in tq)]
            ok=anc and all(Q[x].get("k")=="collective" or Q[x].get("p") in own or not Q[x].get("p") for x in heads)
            got=(back,K[n-back],Q,tq,same,alt,at,sorted(anc),ok); break
        if not got: why["not in the 8 before"]+=1; ex["none"].append(i); continue
        back,src,Q,tq,same,alt,at,anc,ok=got
        if not anc: why["opens the earlier one too, unsettled"]+=1; ex["open"].append((i,src)); continue
        if not ok: why["earlier head is no source of his"]+=1; ex["head"].append((i,src,[Q[x]["t"] for x in anc])); continue
        ix={x:k for k,x in enumerate(anc)}; m=len(anc)
        # where the earlier chain was itself completed, the one that prints these steps is the one to name
        root=src; c0=sum(len(q["people"]) for q in OUT.get(src,[]))
        if anc and max(anc)<c0:
            z=0
            for q in OUT[src]:
                if min(anc)<z+len(q["people"]): root=q["entry"]; break
                z+=len(q["people"])
        if root!=src: why["named by the one that prints it"]+=1
        if i=="Al-Kafi-Volume-4-Kulayni:2119": why["weak match, left out"]+=1; continue
        def keep(q):
            q={k:v for k,v in q.items() if k in("p","t","g","k","c","rf")}
            if re.match(r"(و ?)?عنه",nz(q["t"])) and q.get("p"):      # «عنه» says nothing away from its place: his name as the nearest chain writes it
                for b in range(back,back+30):
                    w=[x["t"] for x in live[K[n-b]]["chain_people"] if x.get("p")==q["p"] and not re.match(r"(و ?)?عنه|أ?ا?بيه|ابي$",nz(x["t"]))] if n-b>=0 else []
                    if w: q["t"]=w[0]; q["k"]="name"; break
            return q
        r={"list":"before","entry":root,"number":num(root),"at":a,"people":[keep(Q[x]) for x in anc],"to":[sorted({m if y in at else ix[y] for y in tq[x] if y in at or y in ix}) for x in anc]}
        for nm,G in (("same",same),("alt",alt)):
            g=[[ix[y] for y in h if y in ix] for h in G]; g=[h for h in g if len(h)>1]
            if g: r[nm]=g
        last=[pair[("idda" if Q[x].get("k")=="collective" else Q[x].get("p"),p["p"])] for x in anc if any(y in at for y in tq[x])]
        why["settled, %s"%("one before" if back==1 else "2-3 before" if back<4 else "4-8 before")]+=1
        if max(last)<4: rare.append((i,src,back,[Q[x]["t"] for x in anc],p["t"],p.get("g"),last))
        if any(str(q.get("k","")).startswith("backref") or re.match(r"(و ?)?عنه",nz(q["t"])) for q in r["people"]): why["the earlier chain says only «عنه»"]+=1; continue
        R.append(r)
    if R: OUT[i]=R
print(why.most_common(),"| narrations",len(OUT)); print("branching heads",sum(1 for R in OUT.values() for r in R if any(len(z)>1 for z in r["to"]) or len([1 for k in range(len(r["people"])) if not any(k in z for z in r["to"])])>1))
print("join seldom seen elsewhere",len(rare)); [print("  ",r) for r in rare[:22]]
for k in ex: print(k,ex[k][:6])
print("heads:",Counter(" < ".join(nz(q["t"]) for q in r["people"]) for R in OUT.values() for r in R).most_common(8)); print("longest",max((len(r["people"]),i) for i,R in OUT.items() for r in R))
with open("before.jsonl","w") as f:
    for i,R in OUT.items(): f.write(json.dumps({"id":i,"chain_supplied":R},ensure_ascii=False)+"\n")
