"""every filled «by this chain» where a narration with its own opening stands between it and the one it cites"""
import json,pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); live=pickle.load(open("live_all.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); nz=lambda s:re.sub(r"\s+"," ",re.sub("[إأآٱ]","ا",M.sub("",s or "")).replace("ى","ي").replace("ی","ي").replace("ک","ك")).strip(" ،,:.")
OP=re.compile(r"^(قال )?(و ?)?(عنه |اخبرني الشيخ ايده الله تعالي )?(بهذا ?الاسناد|بالاسناد|بهذا ?السند|باسناده|بذلك الاسناد)")
op=lambda i:OP.match(re.sub(r"^[\W\d_]+","",nz(T[i]["arabic"])[:200]))
by=defaultdict(list); num=lambda i:(lambda m:int(m[0]) if m else 0)(re.match(r"\d+",i.rsplit(":",1)[1])); [by[i.rsplit(":",1)[0]].append(i) for i in T]; [v.sort(key=num) for v in by.values()]
im=lambda p:re.match(r"i\d",p.get("p") or "") or re.search("رسول الله|النبي|^ابي عبد الله$|^ابي جعفر$|^ابي الحسن$",nz(p["t"])); W=lambda t:[w for w in re.sub(r"\bابن\b","بن",nz(t)).split() if w not in("بن","و")]
A=[];B=[];tot=Counter()
for l in open("release_isnad.jsonl"):
    r=json.loads(l); i=r["id"]; q=next((x for x in r.get("chain_supplied") or [] if x["list"]=="before"),None)
    if not q: continue
    P=r["chain_people"]; X=P[q["at"]] if len(P)>q["at"] else None; v=by[i.rsplit(":",1)[0]]; a,b=v.index(q["entry"]),v.index(i); tot["all"]+=1
    mid=[j for j in v[a+1:b] if not op(j) and len((live.get(j) or {}).get("chain_people") or [])>1]
    whole=X is None or im(X) or op(i) is None
    if whole and mid: A.append((i,q["entry"],mid))
    elif mid:
        hit=[j for j in mid if any(len(w:=W(p["t"]))>1 and (set(w)>=set(W(X["t"])) or set(W(X["t"]))>=set(w)) for p in live[j]["chain_people"])]
        if hit: B.append((i,q["entry"],hit,X["t"]))
print(tot,"| Imam or nobody named, a chain skipped:",len(A),"| a man named who may stand in a nearer chain:",len(B)); pickle.dump((A,B),open("isnad_skip.pkl","wb"))
G=defaultdict(list); [G[(e,m[-1])].append(i) for i,e,m in A]; s=lambda i,n=330:M.sub("",T[i]["arabic"])[:n].replace("\n"," ")
for (e,m),ii in G.items(): print("\n##",len(ii),[num(i) for i in ii][:40],"cites",e,"skipped",m,"\n  NEAR",s(m),"\n  ITEM",s(ii[0],130),"\n  near chain",[(p.get("p"),M.sub("",p["t"])[:22]) for p in live[m]["chain_people"]])
print("\n=== named")
for i,e,h,x in B: print("\n",i,"cites",num(e),"nearer",[num(j) for j in h],M.sub("",x),"\n  NEAR",s(h[-1],190),"\n  ITEM",s(i,130),"\n  CITED",s(e,170))
