import copy,sys
from supplied2 import *
from supplied2 import entries as ent0
SL={q["p"]:q["g"] for d in T.values() for q in d.get("chain_people") or [] if q.get("p","")[:1]=="i" and q.get("g")}
HAL=[e for L in ENT.values() for e in L if e["man"]=="عبيد الله بن علي الحلبي"]; assert len(HAL)==1
ZUR=ENT[20]
def entries(Q,h,to,text):
    q=Q[h]; t=f(q["t"])
    if t=="الحلبي" and not q.get("p"): return HAL
    L=[e for e in ent0(q,text) if e["v"]!=20]
    if q.get("p") in {p for e in ZUR for p in e["pid"]} or t.startswith("زرعه"):
        nx=[f(Q[x]["t"]) for x in to[h]]
        if t.startswith("زرعه") and any(n.startswith("سماعه") for n in nx): return [dict(ZUR[0],**zur())]
    if not L and byn.get(" ".join(words(q["t"]))) and all(e["only"] for e in byn[" ".join(words(q["t"]))]) and re.search("مناهي|وصيه|اوصي",text): L=byn[" ".join(words(q["t"]))]
    seen=set(); return [e for e in L if not(e["v"] in seen or seen.add(e["v"]))]
def zur():
    e=ZUR[0]; Q,to=e["Q"],e["to"]; at=[x for x,q in enumerate(Q) if f(q["t"]).startswith("زرعه")]; lead=[]
    for x in range(len(Q)-1,-1,-1):
        if x not in at and any(y in at or y in lead for y in to[x]): lead.append(x)
    return dict(at=at,lead=sorted(lead))
def step(q):
    r={k:q[k] for k in("t","p","k","o","a","c") if q.get(k) not in(None,"")}; p=q.get("p")
    if p: r["g"]=P[p]["slug"] if p in P else SL[p]; r.setdefault("o","one")
    r.setdefault("k","name"); return r
def route(e,h):
    lead,n=e["lead"],len(e["lead"]); ix={x:y for y,x in enumerate(lead)}; at=set(e["at"])
    to=[sorted({ix[y] for y in e["to"][x] if y in ix}|({n} if set(e["to"][x])&at else set())) for x in lead]
    same=[[ix[y] for y in g if y in ix] for g in (e["sh"] or {}).get("same") or []]; same=[g for g in same if len(g)>1]
    alt=[[ix[y] for y in g if y in ix] for g in (e["sh"] or {}).get("alt") or []]; alt=[g for g in alt if len(g)>1]
    r={"entry":f"Man-La-Yahduruh-al-Faqih-Volume-5-Saduq:{e['v']}","number":str(e["v"]),"at":h,"for":e["man"],"people":[step(e["Q"][x]) for x in lead],"to":to}
    if same: r["same"]=same
    if alt: r["alt"]=alt
    assert all(to) and all(y>x for x,z in enumerate(to) for y in z); return r
LEAD=re.compile(r"^(?:[\d\- ]+)?(?:و ?)?(?:قد |اما )?(?:ساله|سال|روي عن|روي|في روايه|قال له|قال|كتب اليه|كتب|في خبر|في حديث|دخل)? ?")
SHORT={"زراره","سماعه","السكوني","الحلبي","البزنطي","حريز","جميل","رفاعه"}
names={"الحسن بن زياد الصيقل"}|{w for w in body if len(w.split())>=2 and not re.match("رجل|بعض|موسي بن جعفر|جعفر بن محمد|محمد بن علي$|علي بن موسي",w)}|SHORT|{" ".join(f(e["man"]).split()) for L in ENT.values() for e in L if len(e["man"].split())>1}
IM=[(r"اب[اوي] عبد الله","i06"),(r"(?:الصادق|جعفر بن محمد)","i06"),(r"(?:اب[اوي] الحسن |اخاه )?موسي بن جعفر","i07"),(r"(?:اب[اوي] الحسن )?الرضا","i08"),(r"اب[اوي] جعفر الثاني","i09"),(r"اب[اوي] الحسن الثالث","i10"),(r"اب[اوي] محمد الحسن بن علي","i11"),(r"اب[اوي] جعفر","i05"),(r"علي بن الحسين","i04")]
BAQIR={q0["p"] for d in F.values() for Q in [d.get("chain_people") or []] for q0,q1 in zip(Q,Q[1:]) if q0.get("p") and q1.get("p")=="i05"}
def raw(text,norm_from,norm_to):
    """the printed words behind a stretch of the folded text, as (s,e)"""
    W=[(m.start(),m.end(),f(m.group())) for m in re.finditer(r"\S+",text)]; pos=0; out=[]
    for s,e,w in W:
        if not w: continue
        out.append((pos,pos+len(w),s,e)); pos+=len(w)+1
    g=[x for x in out if x[0]<norm_to and x[1]>norm_from]
    return g[0][2],g[-1][3]
def fresh(d):
    text=d["arabic"]; t=f(text); m=LEAD.match(t)
    if not m or not m.group().strip(" 0123456789-"): return None
    rest=t[m.end():].split(); hit=None
    for n in range(min(8,len(rest)),0,-1):
        if " ".join(rest[:n]) in names: hit=" ".join(rest[:n]); break
    if not hit: return None
    a=m.end(); b=a+len(hit); nxt=t[b:b+60].strip()
    if re.match(r"^و (?!ساله|سال|قال|هو|انا)",nxt) or re.match(r"(?:بن|ابن) ",nxt): return None        # more men with him, or a longer name: read by hand
    s,e=raw(text,a,b); s+=re.match(r"^[^\w]*",text[s:e]).end()
    w=text[s:e]; w=re.sub(r"[^\w\u064b-\u0652\u0670]+$","",w); e=s+len(w)
    if f(w)!=hit: return None
    c=body.get(hit); pid=c.most_common(1)[0][0] if c and len(c)==1 else ""
    if not pid:
        L=byn.get(" ".join(words(hit))) or []; ps={p for z in L for p in z["pid"]}; pid=next(iter(ps)) if len(ps)==1 else ""
    Q=[dict(t=w,s=s,e=e,k="name",p=pid,g=P[pid]["slug"] if pid else "",o="chosen" if pid else "none")]
    z=t[b:b+75]; 
    for pat,i in IM:
        k=re.match(r"(?: [^ ]+){0,3}? (?:لا?|الي |عن |علي )?("+pat+r")(?= )",z)
        if k and not re.search(r" (?:قال|فقال|يقول|ان|رجل) ",z[:k.start(1)]+" "):
            if i=="i05" and pid not in BAQIR: break
            s2,e2=raw(text,b+k.start(1),b+k.end(1)); w2=text[s2:e2]
            if f(w2)!=k.group(1): break
            Q.append(dict(t=w2,s=s2,e=e2,k="imam",p=i,g=SL[i],o="chosen")); break
    return Q
if __name__=="__main__":
    c=Counter(); out=[]; new=[]
    for i,d in F.items():
        r={"id":i}; Q=d.get("chain_people"); sh=d.get("chain_shape"); made=False
        if not Q:
            Q=fresh(d); made=bool(Q)
            if not Q: c["no man named"]+=1; continue
            for q in Q: assert d["arabic"][q["s"]:q["e"]]==q["t"]
            r["chain_people"]=Q; r["chain_links"]=[{k:q[k] for k in("s","e","t","p","g")} for q in Q if q["p"]]; new.append(i)
        to=to_of(Q,sh); text=f(d["arabic"])+" "+f(d.get("chapter_ar") or "")
        S=[]
        for h in [x for x in range(len(Q)) if not any(x in v for v in to)]:
            S+=[route(e,h) for e in entries(Q,h,to,text)]
        if S: r["chain_supplied"]=S
        c["new chain" if made else "chain","route" if S else "no route"]+=1
        if S or made: out.append(r)
    print(c,"written",len(out)); open("supplied.jsonl","w").writelines(json.dumps(r,ensure_ascii=False)+"\n" for r in out)
    import random; random.seed(2)
    for i in random.sample(new,40): r=next(x for x in out if x["id"]==i); print(i[-14:],"|",f(F[i]["arabic"])[:75],"|",[(f(q["t"]),P[q["p"]]["display_ar"] if q["p"] in P else q["p"]) for q in r["chain_people"]],[x["number"] for x in r.get("chain_supplied",[])])
