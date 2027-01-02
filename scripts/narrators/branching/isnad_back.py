"""«وبهذا الإسناد عن X»: the steps of the nearest earlier chain that stand above X -> isnad_back.jsonl"""
import json,pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); live=pickle.load(open("live_all.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); nz=lambda s:re.sub(r"\s+"," ",re.sub("[إأآٱ]","ا",M.sub("",s or "")).replace("ى","ي").replace("ی","ي").replace("ک","ك")).strip(" ،,:.")
OP=re.compile(r"^(و ?)?(بهذا ?الاسناد|بالاسناد( الاول| المتقدم| السابق)?|بهذا ?السند|باسناده|بذلك الاسناد)")
def opens(i): 
    t=re.sub(r"^[\W\d_]+","",nz(T[i]["arabic"])[:160]); m=OP.match(re.sub(r"^قال ","",t)); return m and m[2]
vol=lambda i:i.rsplit(":",1)[0]
def num(i):
    m=re.match(r"\d+",i.rsplit(":",1)[1]); return int(m[0]) if m else 0
by=defaultdict(list)
for i in T: by[vol(i)].append(i)
def shape(i):
    d=live.get(i)
    if not d: return [],[]
    P=d["chain_people"]; sh=d.get("chain_shape")
    if sh and sh.get("unclear"): return P,None
    return P,(sh["to"] if sh else [[a+1] if a+1<len(P) else [] for a in range(len(P))])
nm=lambda t:re.sub(r"[^\w ]","",re.sub(r"\bابن\b","بن",nz(t)))
imam=lambda p:int(p["p"][1:]) if re.match(r"i\d",p.get("p") or "") else None
OUT={}; why=Counter(); ex=defaultdict(list)
isop=lambda p:bool(OP.match(nz(p["t"])))
def whole(i):
    P,to=shape(i)
    if not P or not to: return None
    Q=list(P); S=[list(z) for z in to]; drop=0
    R=OUT.get(i) or next((x for x in (live.get(i) or {}).get("chain_supplied") or [] if x.get("list")=="before" and len(live[i]["chain_supplied"])==1),None)
    if R and not all(y<R["at"] for z in to[:R["at"]] for y in z if R["at"]) and R["at"]: pass
    if R:
        k=R["at"]; n=len(R["people"]); 
        if R.get("end") and len(P)<=k+1 and not (P and imam(P[-1]) is not None): return R["people"],[[y for y in z if y<n] for z in R["to"]]
        return R["people"]+P[k:],[[y for y in z] for z in R["to"]]+[[y-k+n for y in z if y>=k] for z in to[k:]]
    if opens(i): return None                     # leans back itself and was not settled: nothing to lend
    return Q,S
for v,ids in by.items():
    ids.sort(key=num)
    for n,i in enumerate(ids):
        o=opens(i)
        if not o: continue
        P,to=shape(i); b=re.sub(r"-Volume.*","",v); k0=1 if P and isop(P[0]) else 0
        if (live.get(i) or {}).get("chain_supplied"): why["already supplied"]+=1; continue
        if to is None: why["unclear shape"]+=1; continue
        X=P[k0] if len(P)>k0 else None; got=first=None
        for back in range(1,7):
            if n-back<0: break
            j=ids[n-back]
            if back>1 and T[j]["chapter"]!=T[i]["chapter"]: break
            W=whole(j)
            if not W: 
                if back==1 and X is None: break
                continue
            Q,tq=W
            if X is None: break
            at=[a for a,q in enumerate(Q) if (X.get("p") and q.get("p")==X["p"]) or (not X.get("p") and nm(q["t"])==nm(X["t"])) or (not q.get("p") and nm(q["t"])==nm(X["t"]))]
            # «وبهذا الإسناد عن محمد بن يعقوب» after a chain that opens with him means the one before that.
            if at and any(a in z and b not in at for a in at for b,z in enumerate(tq)): got=(back,j,Q,tq,at); break
            first=first or (at and (back,j,Q,tq,at))
        got=got or first
        if b.startswith("Thawab") and 380<=num(i)<=520 and X is not None and nm(X["t"]) in("الحسن","الحسن بن علي"):
            # the surah series: each surah is a chapter, and all of it comes from al-Ḥasan b. ʿAlī by way of Ismāʿīl b. Mihrān
            for j in reversed(ids[:n]):
                if opens(j) or not live.get(j): continue
                Q,tq=shape(j); h=[a for a in range(1,len(Q)) if nm(Q[a]["t"]) in("الحسن","الحسن بن علي") and Q[a-1].get("p")=="n000065"] if tq else []
                if h: got=(1,j,Q,tq,h); ex["surah"].append(i); break
        if not got and (X is None or imam(X) is not None or re.search("رسول الله|النبي",nz(X["t"]))):
            # only the Imam is named, or nobody: the phrase stands for the whole of the chain before
            W=None
            for back in range(1,60):
                if n-back<0: break
                j=ids[n-back]
                if back>1 and T[j]["chapter"]!=T[i]["chapter"]: W=None; break
                W=whole(j)
                up=OUT.get(j)             # a run of «وبهذا الإسناد» hangs on the chain that is printed, not on the link before
                if W and up and up["entry"] in T:
                    Z=whole(up["entry"])
                    if Z and all(imam(Z[0][a]) is not None for a in range(len(Z[0])) if not Z[1][a]): W=Z; j=up["entry"]
                if W and opens(j) and not all(imam(W[0][a]) is not None for a in range(len(W[0])) if not W[1][a]): W=None; continue
                if W: break
                if live.get(j) and not opens(j): W=None; break
            if W:
                Q,tq=W; ends=[a for a in range(len(Q)) if not tq[a]]; E=[imam(Q[a]) for a in ends]; x=imam(X) if X else None
                if X is not None and not all(e is not None for e in E) and not all(e is None for e in E): why["whole: the chain before does not end at an Imam"]+=1; ex["noimam"].append((i,j)); continue
                if x is not None and not all(e is None or x<e for e in E): why["whole: names a later Imam"]+=1; ex["later"].append((i,j)); continue
                m=len(Q); OUT[i]={"list":"before","entry":j,"number":j.rsplit(":",1)[1],"at":k0 if X else 0,"end":X is None,"people":[{k:z for k,z in q.items() if k in("p","t","g","k","c","rf")} for q in Q],"to":[list(z) or [m] for z in tq]}
                up=OUT.get(j)
                if up and [q["t"] for q in Q][:len(up["people"])]==[q["t"] for q in up["people"]]: OUT[i].update(entry=up["entry"],number=up["number"])
                why[(b,"settled",0)]+=1; ex["wholeok"].append(i); continue
        if not got: why[(b,"the man named next is not in the chains before")]+=1; ex["absent"].append(i); continue
        back,j,Q,tq,at=got
        if at is None: why[(b,"no man named next: the whole chain")]+=1; ex["whole"].append((i,j,len(Q))); continue
        if T[j]["chapter"]!=T[i]["chapter"] and not b.startswith("Thawab"): why["other chapter"]+=1; ex["chap"].append((i,j)); 
        anc=set(); st=list(at)
        while st:
            y=st.pop()
            for x in range(len(Q)):
                if y in tq[x] and x not in anc and x not in at: anc.add(x); st.append(x)
        if not anc: why[(b,"he opens the earlier chain too")]+=1; ex["opens"].append((i,j)); continue
        if any(re.match("(و ?)?عنه",nz(Q[x]["t"])) for x in anc): why[(b,"the earlier chain opens with «عنه»")]+=1; continue
        A=sorted(anc); ix={x:k for k,x in enumerate(A)}; m=len(A)
        OUT[i]={"list":"before","entry":j,"number":j.rsplit(":",1)[1],"at":k0,"people":[{k:z for k,z in Q[x].items() if k in("p","t","g","k","c","rf")} for x in A],"to":[sorted({m if y in at else ix[y] for y in tq[x] if y in at or y in ix}) for x in A]}
        up=OUT.get(j)                     # cite the narration that prints the steps, not one that leans on it itself
        if up and m<=len(up["people"]) and [q["t"] for q in OUT[i]["people"]]==[q["t"] for q in up["people"][:m]]: OUT[i].update(entry=up["entry"],number=up["number"])
        why[(b,"settled",min(back,3))]+=1; ex["ok"].append(i)
t=Counter(); 
for k,v in why.items(): t[k[1] if isinstance(k,tuple) else k]+=v
print(t.most_common()); print(*sorted(((k,v) for k,v in why.items() if isinstance(k,tuple) and k[1]!="settled"),key=lambda z:-z[1])[:22],sep="\n")
pickle.dump({i:[i]+([ids[0]] if 0 else []) for i,ids in ((i,by[vol(i)]) for i in OUT)},open("isnad_from.pkl","wb"))
pickle.dump((OUT,dict(ex),opens and None),open("isnad_back.pkl","wb")); sh=lambda i:M.sub("",T[i]["arabic"])[:170].replace("\n"," ")
import random; random.seed(2)
for k in("wholeok","noimam","later","absent"):
    print("\n==",k,len(ex[k]))
    for z in random.sample(ex[k],min(7,len(ex[k]))):
        i=z if isinstance(z,str) else z[0]; print(" ",i,"|",sh(i)); R=OUT.get(i); prev=by[vol(i)][by[vol(i)].index(i)-1]
        print("     ", "+ "+" < ".join(M.sub("",p["t"]) for p in R["people"])+f"  [{R['number']}] then "+str([M.sub("",q["t"]) for q in shape(i)[0]]) if R else "before: "+sh(prev))
