"""chain_supplied: al-Saduq's route from his mashyakha to the man each al-Faqih narration opens with"""
import re,json
from collections import Counter,defaultdict
from masha import T,f,P,M,R,to_of
from masha2 import words,same,built,RT
from masha import E
BARE={25,110,297}
V={int(i.split(":")[1]):d for i,d in T.items() if "al-Faqih-Volume-5" in i}
RE={}                                            # our entry -> number in the extraction
for r in R:
    if r.get("entry_doc"): RE.setdefault(int(r["entry_doc"].split(":")[1]),r["entry"])
TOPIC=re.compile(r"جاء نفر|مما كتبه|من حديث سليمان|خبر بلال|وصيه امير|متفرقا من قضايا|خطبه")
# where he stands in his own entry, when his name is written another way there; and whose page is his
STAND={}; PAGE={}
ENT={}; odd=[]
for v,d in sorted(V.items()):
    t=f(d["arabic"]); k=re.search(r"(?:فقد|قد|فاني) رويته|رويته",t)
    if not k or v==1 or v>=394: continue
    name=re.sub(r"^.*?(?:فيه|الكتاب)\s*(?:عن|من)?\s*","",t[:k.start()]).strip()
    for z in ("عليه السلام","رضي الله عنه","رحمه الله"): name=name.replace(z,"").strip()
    Q=d.get("chain_people"); sh=d.get("chain_shape")
    if Q: to=[list(x) for x in to_of(Q,sh)]
    elif v in RE or v in BARE:
        if v not in RE: RT[-v]=E[next(n for n,e in E.items() if f(e["source"]).replace("عن ","") in name)]["routes"]; RE[v]=-v
        Q,to=built(RE[v]); g=[x for x,q in enumerate(Q) if "رويته" in f(q["t"])]
        if g: Q=Q[1:]; to=[[y-1 for y in z] for z in to[1:]]
        for q in Q:
            if f(q["t"])=="ابي": q["p"]="n000710"
    else: odd.append((v,"no steps",name)); continue
    if v==351:                                   # «ورويته أيضا عنهم عن الحميري»: from the same three
        for x in range(3): to[x]=[3,7]
    if TOPIC.search(name): odd.append((v,"topic",name)); continue
    if sh and sh.get("unclear"): odd.append((v,"unclear",name)); continue
    men=[x for x in re.split(r" و (?!يقال|هو|كان)",re.sub(r" (?:في|من|الي|صاحب|صاحبي) .*| و هو .*","",name)) if len(x)>2]
    men+=[m for m in re.findall(r" و ما كان فيه عن (.{4,40}?) فقد رويته",t[k.start():])]   # two entries printed as one
    heads=set(range(len(Q)))-{y for z in to for y in z}
    found={}
    for m in men:
        at=[x for x,q in enumerate(Q) if same(q["t"],m) and (x not in heads or not to[x])]
        if not at:
            ends=[x for x in range(len(Q)) if not to[x]]
            at=[x for x in ends if set(w for w in words(m) if w!="بن")&set(w for w in words(Q[x]["t"]) if w not in("بن","ابو","عبد","الله"))]
        if at: found[m]=at
        else: odd.append((v,"not found",m,[f(q["t"])[:24] for q in Q][-3:]))
    for m,at in found.items():
        at=[x for x in at if x not in heads]
        if not at: odd.append((v,"from him himself",m)); continue
        bare=lambda t:re.sub(r"^(?:ابيه|اخيه|جده|عمه) (?=.)","",f(t))
        own=[x for x in at if words(bare(Q[x]["t"]))[:2]==words(m)[:2] and (len(words(m))<3 or words(bare(Q[x]["t"]))[1:2]!=["بن"] or set(words(bare(Q[x]["t"]))[2:4])&set(words(m)[2:4]))]
        at=own or at
        for g in (sh or {}).get("same") or []:
            if set(g)&set(at): at=sorted(set(at)|set(g))
        lead=[]
        for x in range(len(Q)-1,-1,-1):
            if x not in at and any(y in at or y in lead for y in to[x]): lead.append(x)
        lead.sort(); pid={Q[x].get("p") for x in at}-{None,""}
        ENT.setdefault(v,[]).append(dict(v=v,name=name,man=m,at=at,lead=lead,Q=Q,to=to,sh=sh,pid=pid,only="في" in name.split(),lost=[f(Q[x]["t"]) for x in heads if x not in lead and x not in at]))
if __name__=="__main__":
    print(len(ENT),"entries",sum(len(x) for x in ENT.values()),"men"); [print(*o) for o in odd]
    for L in ENT.values():
        for e in L:
            if len(e["pid"])!=1: print("PAGE",e["v"],e["man"],{p:P[p]["display_ar"] if p in P else p for p in e["pid"]},[f(e["Q"][x]["t"]) for x in e["at"]])
            if e["lost"]: print("LOST",e["v"],e["man"],e["lost"])
