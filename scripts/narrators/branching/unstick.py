"""merged.jsonl -> merged.jsonl: boxes that hold a man and his source, because the print left no space"""
import json,re,shutil
from collections import Counter
M="[\u064b-\u0655\u0670\u0640]*"
from settle import N
R=[json.loads(l) for l in open("merged.jsonl")]
names=Counter(N(p["t"]) for r in R for p in r["people"] if p.get("p"))
first=Counter()
for t,c in names.items(): first[t.split()[0]]+=c
REL={"ابيه","جده","اخيه","عمه"}
AN=f"ع{M}ن{M}"
CUT=re.compile(rf"\s*[،,؛]\s*(?:(?:{AN}|غ{M}ن{M}|و{M})(?=\s|[\u0621-\u064a])\s*)?|\s+ي?{AN}\s+|(?<=[\u0621-\u0655]){AN}\s+")
TAIL=re.compile(rf"(?:\s*(?:ق{M}ا{M}ل{M}|و{M}ي{M}ق{M}ا{M}ل{M})|\s+ر{M}ض{M}[يى]{M}(?:\s.*)?|\s+ر{M}ح{M}م{M}[ةه]{M}\s+ا.*)$")
HEAD=re.compile(rf"^ح{M}د{M}ث{M}ن{M}ا{M}\s*")
def good(t):
    w=N(t).split()
    return bool(w) and (names[N(t)]>0 or w[0] in REL or first[w[0]]>=12 and not (w[0].startswith("ال") and len(w)==1 and names[N(t)]==0))
n=Counter();ex=[]
def V(w): return M.join(w)+M
KUN=rf"[أا]{M}ب{M}ا{M}\s+(?:{V('عبد')}\s*[ٱا]{V('لله')}|{V('عبد')}\s*{V('الله')}|{V('جعفر')}|{V('ٱلحسن')}|{V('الحسن')}|{V('إبراهيم')}|{V('محمد')})(?=\s|$)"
ASK=re.compile(rf"\s*(?:[،,:]\s*)?(?P<verb>(?:\S+\s+){{0,2}}?)(?P<im>{KUN}.*)$")
VERB={"انهما","انهم","انه","سالا","سالوا","سال","سمعا","سمع","راي","اتي","اتيت","اتينا","بلغ","به","ذكره","سمعوا","دخلا","ازر","تسال","جاءت","الشيعه","سالت","سمعت"}
def asked(t):
    """«الفضيل بن يسار أبا عبد الله»: the one who asked, and the Imam he asked, the verb having come first"""
    if "يعني" in N(t): return None
    for m in re.finditer(KUN,t):
        a=t[:m.start()]; w=[x for x in re.split(r"\s+",a.strip()) if x]
        if not w: return None
        if N(w[-1]) in("بن","ابن","ان","عن","يا"): continue
        while w and N(re.sub("[،,:]","",w[-1])) in VERB|{""}: w.pop()
        out=[(m.start(),len(t))]
        if w:
            e=len(a)
            head=re.match(r"\s*"+r"\s+".join(re.escape(x) for x in w),a); 
            x=re.sub(r"[،,:\s]+$","",a[:head.end()]); s0=len(x)-len(x.lstrip()); out.insert(0,(s0,len(x)))
        return out
    return None
def pieces(t):
    out=[];at=0
    for m in CUT.finditer(t):
        out.append((at,m.start())); at=m.end()
    out.append((at,len(t))); return [(a,b) for a,b in out if t[a:b].strip()]
for r in R:
    P=r["people"]; new=[];grew=[]
    for i,p in enumerate(P):
        t=p["t"]; grew.append(len(new))
        if p.get("k") in("backref_chain","backref_man") or p.get("k")=="collective" and not asked(t) or N(t) in names and p.get("p") and not re.search("[،,؛]",t) and not asked(t): new.append(p); continue
        c=[(0,len(t))]
        if len(t.split())>1:
            c=pieces(t)
            # a comma alone also stands inside one man's name: «ضريس، الكناسي», «أبي، يزيد بن الحسن»
            bare=[k for k in range(1,len(c)) if not re.search(AN,t[c[k-1][1]:c[k][0]]) and not re.search(rf"غ{M}ن",t[c[k-1][1]:c[k][0]])]
            if any(p.get("p") or N(t[c[k][0]:c[k][1]]).split()[0] in("ابي","ابو","ابن") or N(t[c[k][0]:c[k][1]]).startswith("ال") and len(N(t[c[k][0]:c[k][1]]).split())==1 or N(t[c[k-1][0]:c[k-1][1]]) in REL|{"ابي"} for k in bare): c=[(0,len(t))]
            if len(c)>1 and not all(good(TAIL.sub("",t[a:b])) for a,b in c): c=[(0,len(t))]
        q2=asked(t)
        if q2: c=q2
        parts=[]
        for a,b in c:
            x=t[a:b]; y=TAIL.sub("",x)
            if y!=x and good(y) and N(y) not in("ابن",): b=a+len(y.rstrip())
            h=HEAD.match(t[a:b])
            if h and good(t[a+h.end():b]): a+=h.end()
            parts.append((a,b))
        if parts==[(0,len(t))]: new.append(p); continue
        n["cut into %d"%len(parts)]+=1; ex.append((r["id"],t,[t[a:b] for a,b in parts],p.get("p")))
        for a,b in parts:
            q={"k":"relative" if N(t[a:b]) in REL else "name","s":p["s"]+a,"e":p["s"]+b,"t":t[a:b],"from":[{"t":t,"p":p.get("p",""),"g":p.get("g","")}]}
            if len(parts)==1:
                for k in("p","g","o","c","k","rf"):
                    if k in p: q[k]=p[k]
            new.append(q)
    if len(new)!=len(P) or any(a is not b for a,b in zip(new,P)):
        end=[(grew[i+1] if i+1<len(P) else len(new))-1 for i in range(len(P))]
        to=[[] for _ in new]
        for i in range(len(P)):
            for j in range(grew[i],end[i]): to[j]=[j+1]
            to[end[i]]=[grew[x] for x in (r["to"] or [[]]*len(P))[i]]
        for k in("alt","same"):
            if r.get(k): r[k]=[[grew[y] for y in x] for x in r[k]]
        if r.get("unclear"): r["unclear"]=[grew[y] if not isinstance(y,list) else [grew[z] for z in y] for y in r["unclear"]]
        r["people"],r["to"]=new,to
# «عبد السلام» cut at «السلام», which was read as the blessing
TX={}
need={r["id"] for r in R if any(N(p["t"])=="عبد" for p in r["people"])}
for l in open("prod.jsonl"):
    d=json.loads(l)
    if d["id"] in need: TX[d["id"]]=d["arabic"]
GO=re.compile(rf"\s+[ٱا]{M}ل?{M}س{M}ل{M}ا?{M}م{M}(?:\s+(?:{V('بن')}|{V('ابن')})\s+(?:[أا]{M}ب{M}ي{M}\s+|{V('عبد')}\s+)?[^\s،,.:؛]+)*(?:\s+[ٱا]{M}ل[^\s،,.:؛]+[ييِّ]{M}(?=[\s،,.:]))?")
for r in R:
    for i,p in enumerate(r["people"]):
        if N(p["t"])=="عبد" and r["id"] in TX:
            m=GO.match(TX[r["id"]],p["e"])
            if m and (i+1==len(r["people"]) or m.end()<=r["people"][i+1]["s"]):
                p.update(e=m.end(),t=TX[r["id"]][p["s"]:m.end()],k="name",p="",g=""); p["from"]=[{"t":"عبد","p":"","g":""}]; p.pop("c",None); n["Abd al-Salam made whole"]+=1; ex.append((r["id"],"عبد",[p["t"]],""))
            else: n["Abd left"]+=1; print("ABD",r["id"],TX[r["id"]][p["s"]:p["e"]+40])
# what the text says plainly and the reading had wrong; names are checked so that a later change cannot slip
FIX={"Al-Kafi-Volume-4-Kulayni:1474":(8,[[1],[4,5],[3],[4,5],[7],[7],[7],[]]),
 "Al-Kafi-Volume-3-Kulayni:382":(8,[[1],[4],[3],[4,6],[5],[],[7],[]]),
 "Man-La-Yahduruh-al-Faqih-Volume-2-Saduq:394":(5,[[3,4],[3,4],[3,4],[],[]]),
 "Uyun-akhbar-al-Rida-Volume-1-Saduq:44":(21,None)}
for r in R:
    if r["id"]=="Uyun-akhbar-al-Rida-Volume-1-Saduq:260":   # «قال علي بن الحسن بن فضال عن أبيه عن الرضا» goes on from Ibn Uqda
        live=next(d for d in map(json.loads,open("prod.jsonl")) if d["id"]==r["id"])["chain_people"]
        more=[p for p in live if p["p"] in("n000702","n000085","i08")][:3]; k=len(r["people"]); assert k==5,k
        r["people"]=[p for p in r["people"] if N(p["t"]) not in("مسجد الكوفه","بالري")]; assert len(r["people"])==3,[p["t"] for p in r["people"]]
        r["people"]+=more; r["to"]=[[2],[2],[3],[4],[5],[]]; r["dropped"]=[]
    if r["id"] in FIX:
        k,to=FIX[r["id"]]; assert len(r["people"])==k,(r["id"],len(r["people"]))
        if to is None: r["to"][11]=[13]
        else: r["to"]=to
    for p in r["people"]:
        m=re.match(r"[.،,:؛«\"\-—\s]+",p["t"]); e=re.search(r"[،,:\s]+$",p["t"])
        if m and m.end()<len(p["t"]): p["s"]+=m.end(); p["t"]=p["t"][m.end():]; n["stray mark in front"]+=1
        if e and re.search(r"[،,:\s]+$",p["t"]): k=len(p["t"])-len(re.sub(r"[،,:\s]+$","",p["t"])); p["t"]=p["t"][:-k]; p["e"]-=k; n["stray mark behind"]+=1
with open("merged2.jsonl","w") as o:
    for r in R: o.write(json.dumps(r,ensure_ascii=False)+"\n")
shutil.move("merged2.jsonl","merged.jsonl")
print(n); import random; random.seed(1); [print("  ",*e) for e in random.sample(ex,min(26,len(ex)))]
