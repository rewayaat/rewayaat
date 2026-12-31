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
# the last boxes that held two, read one by one: (words of the box, the names in it, how they stand)
HAND={"Al-Khisal-Saduq:750":("محمد بن الحسن الصفار",["محمد بن الحسن الصفار","إبراهيم بن هاشم"],"from"),
 "Uyun-akhbar-al-Rida-Volume-2-Saduq:499":("محمد بن جعفر بن بطه",["مُحَمَّدِ بْنِ جَعْفَرِ بْنِ بطة","مُحَمَّدِ بْنِ الحَسَن الصَفَّار"],"from"),
 "Kitab-al-Ghayba-Tusi:317":("الناجي",["الناجي","أبي سعيد"],"from"),
 "Al-Khisal-Saduq:1249":("مولاه حمزه",["مولاة حمزة بن رافع","ام سلمة زوجة النبي"],"from"),
 "Al-Khisal-Saduq:357":("الحسن بن علي الوشا",["الحسن بن علي الوشاء","أحمد بن عائذ"],"from"),
 "Uyun-akhbar-al-Rida-Volume-2-Saduq:447":("اسمه",["أَبي الحَسَن الرِّضا"],"from"),
 "Kitab-al-Ghayba-Tusi:398":("محمد بن ابراهيم العمري",["محمد بن إبراهيم العمري","غيرهم"],"and"),
 "Al-Amali-Saduq:163":("ابان بن ارقم",["أبان بن أرقم","غيرهم"],"and"),
 "Al-Kafi-Volume-7-Kulayni:109":("ابن بكير",["ابْنِ بُكَيْرٍ","غَيْرِهِمْ"],"and"),
 "Al-Kafi-Volume-4-Kulayni:940":("معاويه بن عمار",["مُعَاوِيَةَ بْنِ عَمَّارٍ","غَيْرِهِمْ"],"and"),
 "Al-Istibsar-Volume-1-Tusi:735":("النوفلي",["النوفلي","السكوني"],"and"),
 "Uyun-akhbar-al-Rida-Volume-1-Saduq:176":("عبد العزيز",["عَبْد العَزِيز","مَعاذَ بْنِ المُثَنّى"],"and")}
CUTOFF={"Al-Kafi-Volume-7-Kulayni:359":"عمه","Uyun-akhbar-al-Rida-Volume-2-Saduq:447":"المامون"}   # words of the report, not of its chain
done=set()
def lett(x): return re.compile(r"\s*".join(M.join({"ا":"[اأإٱآ]","أ":"[اأإٱآ]","إ":"[اأإٱآ]"}.get(c,re.escape(c)) for c in w)+M for w in re.sub("[\u064b-\u0655\u0670\u0640]","",x).split()))
for r in R:
    P=r["people"]; to=r["to"]
    if r["id"]=="Uyun-akhbar-al-Rida-Volume-2-Saduq:437": r["people"]=[];r["to"]=[];r["alt"]=[];r["same"]=[];r["unclear"]=[];r["outcome"]="straight"; continue   # a letter, not a chain
    if r["id"] in CUTOFF:
        assert N(P[-1]["t"]).startswith(CUTOFF[r["id"]]),P[-1]["t"]; P.pop(); to.pop(); to[:]=[[y for y in x if y<len(P)] for x in to]
    if r["id"] in HAND:
        w,parts,how=HAND[r["id"]]; I=[i for i,p in enumerate(P) if N(p["t"]).startswith(w) and lett(parts[-1]).search(p["t"]) and N(p["t"]) not in [N(x) for x in parts]]; assert len(I)==1,(r["id"],[p["t"] for p in P])
        i=I[0]; p=P[i]; Q=[]; at=0
        for k,x in enumerate(parts):
            m=lett(x).search(p["t"],at); assert m,(r["id"],x,p["t"]); at=m.start(); x=m.group(); q={"k":"collective" if N(x)=="غيرهم" else "name","s":p["s"]+at,"e":p["s"]+at+len(x),"t":x,"from":[{"t":p["t"],"p":p.get("p",""),"g":p.get("g","")}]}; at+=len(x)
            if k==0 and p.get("p"): q.update({f:p[f] for f in("p","g","o") if f in p})
            Q.append(q)
        d=len(Q)-1; sh=lambda y:y+d if y>i else y
        new=[[sh(y) for y in x] for x in to]
        if how=="and": new=[x+[i+1] if i in x else x for x in new]; mine=[list(new[i]),list(new[i])]; r["outcome"]="branched" if r["outcome"]=="straight" else r["outcome"]
        else: mine=[[i+1],new[i]] if d else [new[i]]
        for x in new: x.sort()
        r["to"]=new[:i]+mine+new[i+1:]; r["people"]=P[:i]+Q+P[i+1:]
        for k in("alt","same"): r[k]=[[sh(y) for y in x] for x in r.get(k) or []]
        r["unclear"]=[sh(y) if not isinstance(y,list) else [sh(z) for z in y] for y in r.get("unclear") or []]
        done.add(r["id"]); n["read one by one"]+=1
assert len(done)==len(HAND),set(HAND)-done
# «أبي» put on «درست بن أبي منصور» where it is al-Saduq's father a few words on (al-Faqih vol. 5; so on the live site too),
# and names cut to their first word where the live box holds the whole
FATHER=re.compile(rf"(?<=[\s.])[أا]{M}ب{M}[يى]{M}(?=\s*[-–؛،,;]|\s+و{M}\s|\s+ر{M}[ضح]{M}|\s+ع{M}ن{M}\s)")
WHOLE={"Al-Khisal-Saduq:943","Mujam-al-Ahadith-al-Mutabara-Muhsini:349","Mujam-al-Ahadith-al-Mutabara-Muhsini:350","Mujam-al-Ahadith-al-Mutabara-Muhsini:75","Mujam-al-Ahadith-al-Mutabara-Muhsini:76"}
V5={r["id"] for r in R if r["id"].startswith("Man-La-Yahduruh-al-Faqih-Volume-5") and any(N(p["t"])=="ابي" for p in r["people"])}
LV={}
for l in open("prod.jsonl"):
    d=json.loads(l)
    if d["id"] in V5|WHOLE: LV[d["id"]]=d
for r in R:
    P=r["people"]
    if r["id"]=="Al-Kafi-Volume-1-Kulayni:438": assert N(P[3]["t"])=="النبي"; r["people"]=P[:3]; r["to"]=[[1],[2],[]]; r["outcome"]="straight"; r["alt"]=r["same"]=r["unclear"]=[]
    if r["id"] in WHOLE:
        for p in P:
            q=next((q for q in LV[r["id"]]["chain_people"] if q["s"]==p["s"] and q["e"]>p["e"]),None)
            if q: p.update({k:q[k] for k in("t","e","p","g","k") if k in q}); n["name made whole"]+=1
    if r["id"] in V5:
        a=LV[r["id"]]["arabic"]
        for i,p in enumerate(P):
            if N(p["t"])!="ابي" or FATHER.match(a,p["s"]): continue
            lim=P[i+1]["s"] if i+1<len(P) else len(a); m=FATHER.search(a,p["e"],lim+30)
            if m and m.end()<=lim: p.update(s=m.start(),e=m.end(),t=m.group()); n["al-Saduq's father moved to his place"]+=1
            else: n["father not placed"]+=1; print("FATHER",r["id"],a[:200])
with open("merged2.jsonl","w") as o:
    for r in R: o.write(json.dumps(r,ensure_ascii=False)+"\n")
shutil.move("merged2.jsonl","merged.jsonl")
print(n); import random; random.seed(1); [print("  ",*e) for e in random.sample(ex,min(26,len(ex)))]
