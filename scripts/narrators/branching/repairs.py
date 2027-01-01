"""Repairs to live chains, in order, laid over the second chains -> all_final.jsonl. Writes files here, no index."""
import json,re,sys
from collections import Counter,defaultdict
import state
from neighbours import one,two,f,key
T=state.T; BASE={}
for n in("prod.jsonl","final.jsonl"):
    for l in open(n): d=json.loads(l); BASE.setdefault(d["id"],{}).update(d)
SKIP=re.compile("[\u064b-\u0655\u0670\u0640\u06d6-\u06ed]")
def flat(t):
    """text without vowels, and for each letter its place in the text"""
    o=[i for i,c in enumerate(t) if not SKIP.match(c)]; return "".join(t[i] for i in o).replace("ٱ","ا"),o+[len(t)]
b=lambda t:" ".join(flat(t)[0].split())
log=defaultdict(list); why=Counter()
SLUG={}; 
for d in T.values():
    for p in d.get("chain_links") or []:
        if p.get("g"): SLUG.setdefault(p["p"],p["g"])
def chains(d): return [d]+(d.get("chain_more") or [])
KP=lambda c:"chain_people" if "chain_people" in c else "people"; KS=lambda c:"chain_shape" if "chain_people" in c else "shape"
def graph(c):
    P=c[KP(c)]; sh=c.get(KS(c))
    return [list(t) for t in sh["to"]] if sh else [[j+1] if j+1<len(P) else [] for j in range(len(P))]
def store(c,P,to,old,mapping):
    """put the steps and their joins back; the marks of the old shape follow their steps"""
    sh=c.get(KS(c)); c[KP(c)]=P
    line=to==[[j+1] if j+1<len(P) else [] for j in range(len(P))]
    if sh is None and line or not P: c[KS(c)]=None; return
    sh=sh or {"v":1,"alt":[],"same":[],"closed":[],"unclear":[]}
    def mv(v):
        if isinstance(v,list):
            r=[mv(x) for x in v]; return [x for x in r if x is not None]
        return mapping.get(v)
    new={"v":sh["v"],"at":[p["s"] for p in P],"to":to,"alt":[g for g in mv(sh.get("alt") or []) if not isinstance(g,list) or len(g)>1],
         "same":[g for g in mv(sh.get("same") or []) if not isinstance(g,list) or len(g)>1],"closed":mv(sh.get("closed") or []),"unclear":mv(sh.get("unclear") or [])}
    c[KS(c)]=None if line and not new["unclear"] and not new["alt"] else new
def keep(d,c,idx,note):
    P=c[KP(c)]; to=graph(c); idx=sorted(idx); m={o:n for n,o in enumerate(idx)}
    gone={p["s"] for j,p in enumerate(P) if j not in m}
    store(c,[P[j] for j in idx],[[m[y] for y in to[j] if y in m] for j in idx],P,m)
    d["chain_links"]=[l for l in d.get("chain_links") or [] if l["s"] not in gone]
    log[d["id"]].append(note); why[note.split(":")[0]]+=1
def link(d,p,pid,o="chosen"):
    p["p"]=pid; p["g"]=SLUG[pid]; p["o"]=o; p.pop("c",None); p.pop("a",None)
    if pid[:1]=="i" and p["k"] not in("relative",): p["k"]="imam"
    L=[l for l in d.get("chain_links") or [] if l["s"]!=p["s"]]+[{x:p[x] for x in("p","s","t","e","g")}]; d["chain_links"]=sorted(L,key=lambda l:l["s"])
def trim(d,p,words):
    a,o=flat(p["t"]); i=a.find(words); assert i>=0,(d["id"],a,words)
    s=p["s"]+o[i]; e=p["s"]+o[i+len(words)-1]+1
    while e<len(d["arabic"]) and SKIP.match(d["arabic"][e]): e+=1
    was=p["s"]; p.update(s=s,e=e,t=d["arabic"][s:e]); return was
def reshape(c):
    if c.get(KS(c)): c[KS(c)]["at"]=[p["s"] for p in c[KP(c)]]

# ── 1. words of the report (wordy.json, every one read) ────────────────────────────────────────────
W=json.load(open("wordy.json"))
KEEP={16,17,18,41,76,83,85,88,98,101,122,167,199,200,203,204,206,218,220,234,247,252,268,269,287,288,289,290,292,298}
TRIM={6:"أبو علي بن همام بن سهيل",8:"أبو علي بن همام بن سهيل",9:"أبي عبد الله@i06",13:"أناس من أصحابنا",19:"أبي جعفر@i05",32:"بعض أصحابنا+سعد بن طريف",33:"بعض أصحابنا+سعد بن طريف",34:"بعض أصحابنا+سعد بن طريف",35:"بعض أصحابنا+سعد بن طريف",
 43:"أبان@n000024",80:"أبان@n000024",45:"إسحاق بن راهويه",70:"أحمد بن محمد بن أبي نصر@n000203",82:"الشيخ أيده الله@n001092",118:"بعض أصحابه+زرارة",154:"صفوان بن مهران الجمال@*",207:"بعض أصحابنا+جابر الجعفي",209:"الرضا@i08",
 250:"بعض أصحابه",271:"رسول الله@i00",272:"حضر عبد الملك ابن مروان",284:"علي بن أسباط@*",301:"جماعة من بني هاشم",309:"محمد بن مسعود العياشي@*"}
ONLY={5,7,221}            # that step alone goes, the ones after it are the chain going on
WHOLE={1,55,57,68,72,105,125,153,228,254}
BEFORE={131:1}            # the step before it is the report as well
def sole(words,least=.85):
    C=one[f(words)]; C=Counter({k:v for k,v in C.items() if k not in("-","?","")}); n=sum(C.values())
    return C.most_common(1)[0][0] if n and C.most_common(1)[0][1]/n>=least and C.most_common(1)[0][1]>=3 else None
cuts={}; extra=[]
for n,l in enumerate(W):
    i,ci,x=l[0],l[1],l[2]; d=T[i]; c=chains(d)[ci]; p=c[KP(c)][x]
    if n in KEEP: continue
    if n in TRIM:
        words,_,pid=TRIM[n].partition("@"); words,_,second=words.partition("+"); whole=dict(p); was=trim(d,p,words)
        d["chain_links"]=[q for q in d.get("chain_links") or [] if q["s"]!=was]
        if pid=="*": pid=sole(words); print("sole",words,pid)
        if pid: link(d,p,pid)
        reshape(c); log[i].append("name freed of other words: "+b(p["t"])); why["name freed of other words"]+=1
        if second: extra.append((d,c,p["s"],whole,second))
        if n==209: cuts.setdefault((i,ci),set()).add(x+1)
        continue
    P=c[KP(c)]; cuts.setdefault((i,ci),set()).update([x] if n in ONLY else range(0 if n in WHOLE else x-BEFORE.get(n,0),len(P)))
for (i,ci),gone in cuts.items():
    c=chains(T[i])[ci]; keep(T[i],c,[j for j in range(len(c[KP(c)])) if j not in gone],"words of the report taken out: "+" + ".join(b(c[KP(c)][j]["t"])[:40] for j in sorted(gone)))
def insert(d,c,x,step,only_x=False,tail=False):
    """a step after P[x]: everyone who stood before the same men now stands before it"""
    P=c[KP(c)]; to=graph(c); old=to[x]; up=lambda y:y+1 if y>x else y
    pre=[x] if only_x or tail else [j for j in range(x+1) if to[j]==old]
    new=[[up(y) for y in t] for t in to]
    for j in pre: new[j]=[x+1]
    new.insert(x+1,[] if only_x or tail else [up(y) for y in old])
    store(c,P[:x+1]+[step]+P[x+1:],new,P,{j:up(j) for j in range(len(P))})
for d,c,s,whole,second in extra:
    x=next(j for j,p in enumerate(c[KP(c)]) if p["s"]==s); q=dict(whole,p="",g="",k="name",o="none"); trim(d,q,second); insert(d,c,x,q)
    pid=sole(second); print("second man",second,pid); 
    if pid: link(d,q,pid)

# ── 1b. men printed between two steps with no step of their own ───────────────────────────────────
from between import cut
from neighbours import up as UP,dn as DN
NOTMAN=re.compile(r"^(?:زيارة|القنوت|الصلاة|ذلك|قوله|كليهما|الموت|اسمه|إتيان|الحديث|الغسل|في كتابه|أصحابهم|أهل|عنه|الفقه)|يرويه")
OFF=re.compile(r"[\s،\-–:(\[]*(?<!\S)(?:\(?واسمه|- ?واسمه|من أصل|من كتاب|من كتابه|ورأينا|بأنه|وقسم|الشك|وأنا أسمع|بها|بدمشق|جليس|عند|ابن عم|وكان|أراه|\(كذا\)|\[ا ل|يعني العطار|وعبدالله بن جعفر).*$")
NOT={"Tahdhib-al-Ahkam-Volume-4-Tusi:815","Kitab-al-Ghayba-Tusi:700","Al-Khisal-Saduq:335"}
ours=Counter(); opened=Counter(); unread=[]
def settled(p,before,after,strict):
    """who he is, as the live chains have him beside the same men; a short name needs the man on each side to say so"""
    k=f(p["t"]); short=len([w for w in k.split() if w not in("بن","ابن")])<=3
    def best(C,least,share):
        n=sum(C.values()); C=Counter({a:v for a,v in C.items() if a not in("-","?","")})
        if C and C.most_common(1)[0][1]>=least and C.most_common(1)[0][1]/n>=share: return C.most_common(1)[0][0]
    a=best(two[before,k,after],2,.85); u,w=best(UP[before,k],3,.9),best(DN[k,after],3,.9)
    who=a or (u if u and u==w else None) or (None if short else (u or w) if not(u and w) else None) or (None if short else best(one[k],4,.95))
    # an Imam takes from no one after him in these chains but his own fathers
    return None if who and who[:1]=="i" and after[:1]!="i" else who
CARD={c["p"]:c for d in BASE.values() for p in d.get("chain_people") or [] for c in p.get("c") or []}
CARD.setdefault("n000923",dict(CARD["n000220"],p="n000923",g=SLUG["n000923"],n="محمد بن الحسين بن أبي الخطاب")); print(CARD["n000220"],CARD["n000205"])
MANY=[CARD[x] for x in("n000220","n000205","n000923")]          # al-Khoei, Mu`jam no. 14045, names these three for the bare kunya
for i,d in T.items():
    a=d.get("arabic") or ""
    if i in NOT: continue
    for c in chains(d):
        x=0
        while x+1<len(c.get(KP(c)) or []):
            P=c[KP(c)]; end=P[x]["e"]; stop=P[x+1]["s"]
            if stop<=end or stop-end>420: x+=1; continue
            g,o=flat(a[end:stop])
            if len(g)>220: x+=1; continue
            new=[]
            for s0,e0,w in cut(g):
                raw=g[s0:e0]; m=OFF.search(raw); raw=raw[:m.start()] if m else raw; raw=re.sub(r"^لنا ","",raw.rstrip(" ،-–:("))
                if NOTMAN.search(raw) or not raw: continue
                s1=g.index(raw,s0); s=end+o[s1]; e=end+o[s1+len(raw)-1]+1
                while e<len(a) and SKIP.match(a[e]): e+=1
                k="relative" if f(raw) in("ابيه","جده","ابي") else "collective" if re.match("الثقة|شيخ من|إمام",raw) else "name"
                new.append({"p":"","s":s,"e":e,"t":a[s:e],"g":"","k":k,"o":"collective" if k=="collective" else "none"})
            new=[n for n in new if not re.search(r"(?<!\S)أو$",b(n["t"]))]
            if not new: x+=1; continue
            if x==0 and f(new[0]["t"])=="ابو" and f(P[0]["t"])=="ابو":      # the step is there, but sits on another «أبي» of the sentence
                was=P[0]["s"]; P[0].update(s=new[0]["s"],e=new[0]["e"],t=new[0]["t"])
                for l in d["chain_links"]:
                    if l["s"]==was: l.update(s=P[0]["s"],e=P[0]["e"],t=P[0]["t"])
                reshape(c); log[i].append("link moved to the man it names"); why["link sat on the wrong word"]+=1; continue
            if x+1 not in graph(c)[x]: unread.append((i,b(P[x]["t"]),[b(n["t"]) for n in new])); x+=1; continue
            for n,step in enumerate(new): insert(d,c,x+n,step)
            P=c[KP(c)]
            for n,step in enumerate(new):
                if step["k"]=="collective": continue
                y=x+1+n; pid=settled(step,key(P[y-1]),key(P[y+1]),True)
                if b(step["t"])=="أبي جعفر محمد بن علي" and P[y-1].get("p")=="n001092": pid="n001075"   # al-Mufid from al-Saduq from Ibn al-Walid
                if b(step["t"])=="زين العابدين على بن الحسين": pid="i04"
                if pid and pid in SLUG: link(d,step,pid)
                elif f(step["t"])==f("أبي جعفر") and P[y-1].get("p") in("n000492","n000966"): step.update(c=MANY,o="several")
                ours[b(step["t"]),key(P[y-1])[:22],key(P[y+1])[:22] if not pid else "",pid]+=1
                log[i].append("a man with no step: "+b(step["t"])+(" = "+pid if pid else "")); why["a man the chain prints but the tree skipped"]+=1; opened[bool(pid)]+=1
            x+=1+len(new)
print("men added: linked",opened[True],"left open",opened[False]); [print("   ",n,*k) for k,n in ours.most_common()]
print("left, a skipped man:",unread)

# ── 1c. men before the first step, or after the last (each read in its text) ──────────────────────
def prepend(d,step):
    P=d["chain_people"]; to=graph(d); first=[0]; n=len(P)
    store(d,[step]+P,[[1]]+[[y+1 for y in t] for t in to],P,{j:j+1 for j in range(n)})
MAJ="محمد بن علي ما جيلويه"
HAND_="""KH:402 ^ MAJ @m
KH:1079 ^ MAJ @m
A:565 ^ MAJ @m
KH:1091 ^ MAJ @m
KH:1094 ^ MAJ @m
KH:1083 ^ MAJ @m
KH:1098 ^ MAJ @m
KH:380 ^ MAJ @m
A:430 ^ MAJ @m
KH:398 ^ MAJ @m
A:727 ^ MAJ @m
A:20 ^ MAJ @m
KH:1105 ^ محمد بن علي ماجيلويه @m
AM:290 ^ الشريف الصالح أبو محمد الحسن بن حمزة العلوي الحسيني الطبري -
AM:4 ^ الشريف الزاهد أبو محمد الحسن بن حمزة العلوي الحسيني الطبري -
AM:255 ^ أبو جعفر محمد بن علي بن الحسين n001075
AM:253 ^ أبو نصر محمد بن الحسين المقري -
AM:254 ^ أبو الحسن علي بن خالد المراغي -
AM:122 ^ أبو بكر محمد بن عمر الجعابي n001081
MA:402 ^ أبو نصر محمد بن أحمد بن تميم السرخسي -
MA:348 ^ أبو عبد الله الحسين بن أحمد بن محمد بن أحمد الأشناني الدارمي -
KH:749 ^ أبوعبد الله الحسين بن أحمد الاستر آبادي -
KH:1106 ^ أبو الحسن علي بن أحمد الاسواري -
KH:768 ^ أبوالعباس الفضل بن الفضل الكندي -
A:561 ^ أبو عبد الله الحسين بن أحمد العلوي -
T3:12 ^ أبو بصير -
T4:479 ^ محمد بن سنان n000914
T1:762 ^ أبي جعفر محمد بن علي n001075
T1:762 ^ الشيخ n001092
T1:295 ^ الشيخ n001092
I1:846 ^ الشيح n001092
KZ:26 ^ محمد بن الحسن -
KZ:26 ^ عنه -
T2:596 ^ أبي جعفر ?
T2:596 ^ عنه -
T5:911 ^ أبي جعفر ?
T5:911 ^ عنه -
T2:918 ^ أبي جعفر ?
T2:918 ^ عنه -
T2:843 ^ أبي جعفر ?
T2:843 ^ عنه -
T5:700 ^ أبي جعفر ?
T5:700 ^ عنه -
GN:169 ^ بإسناد له gap
GN:169 ^ محمد بن همام n001058
Z:112 $ رواة collective
Z:157 $ أخ له collective
KZ:11 $ أبي بكر الحضرمي -
T4:711 $ أ يوب ب ن نوح n000276
K7:164 $ ابن أبي نصر n000203
K7:164 $ بإسناد له gap
I4:436 $ ابن أبي نصر n000203
I4:436 $ باسناد له gap
I3:815 $ أسامة بن حفص -
I4:74 $ كبيرة -
MA:127 $ أبو عبد الله الكوفي العلوي الفقيه -
MA:127 $ بإسناد متصل gap
KH:159 $ محمد بن سنان n000914
KH:159 $ مسندا gap
K5:2009 $ أبي عبد الله i06
GT:413 $ حكيمة -
KH:237 $ أمها relative
U2:474 $ عمه relative
K1:1129 $ من رفعه collective"""
PRE={"KH":"Al-Khisal-Saduq:","A":"Al-Amali-Saduq:","AM":"Al-Amali-Mufid:","MA":"Maani-al-Akhbar-Saduq:","KZ":"Kamil-al-Ziyarat-Qummi:","GN":"Kitab-al-Ghayba-Numani:","GT":"Kitab-al-Ghayba-Tusi:","Z":"Kitab-al-Zuhd-Ahwazi:"}
def full(a):
    q,n=a.split(":"); v=q[1:]
    return PRE[q]+n if q in PRE else {"T":"Tahdhib-al-Ahkam-Volume-","I":"Al-Istibsar-Volume-","K":"Al-Kafi-Volume-","U":"Uyun-akhbar-al-Rida-Volume-"}[q[0]]+v+{"T":"-Tusi:","I":"-Tusi:","K":"-Kulayni:","U":"-Saduq:"}[q[0]]+n
for row in HAND_.split("\n"):
    q=row.split(); d=T[full(q[0])]; words=" ".join(q[2:-1]).replace("MAJ",MAJ); tag=q[-1]; P=d["chain_people"]; front=q[1]=="^"
    at=0 if front else P[-1]["e"]; g,o=flat(d["arabic"][at:P[0]["s"] if front else at+220]); k=g.rfind(words) if front else g.find(words); assert k>=0,(row,g[:120])
    s0=at+o[k]; e0=at+o[k+len(words)-1]+1
    while e0<len(d["arabic"]) and SKIP.match(d["arabic"][e0]): e0+=1
    step={"p":"","s":s0,"e":e0,"t":d["arabic"][s0:e0],"g":"","k":tag if tag in("gap","collective","relative") else "backref_man" if words=="عنه" else "name","o":tag if tag in("gap","collective") else "none"}
    if words=="أبي عبد الله": step["k"]="imam"; d["chain_links"]=[l for l in d["chain_links"] if l["s"]!=s0]
    prepend(d,step) if front else insert(d,d,len(P)-1,step,tail=True)
    pid=sole("محمد بن علي ماجيلويه") if tag=="@m" else tag if re.match(r"[ni]\d+$",tag) else None
    if pid: link(d,step,pid)
    elif tag=="?": step.update(c=MANY,o="several")
    log[d["id"]].append("a man with no step: "+words+(" = "+pid if pid else "")); why["a man before the first step or after the last"]+=1

# ── 2. the Imams' fathers and grandfathers ────────────────────────────────────────────────────────
DAD={"i12":"i11","i11":"i10","i10":"i09","i09":"i08","i08":"i07","i07":"i06","i06":"i05","i05":"i04","i04":"i03","i03":"i01","i02":"i01"}
NAME={"i01":"علي","i03":"الحسين","i04":"علي","i05":"محمد","i06":"جعفر","i07":"موسي","i08":"علي","i09":"محمد","i10":"علي","i11":"الحسن"}
SAY=re.compile(r"(?<!\S)(?:و?قال|فقال|سئل|إن|أن|أنه|وعن|يقول|فقلت|كان)(?!\S)"); held=[]
def relatives():
    for i,d in T.items():
        for c in chains(d):
            P=c.get(KP(c)) or []
            if len(P)<2: continue
            to=graph(c)
            for x,t in enumerate(to):
                for y in t:
                    g=P[x].get("p") or ""; k=f(P[y]["t"]).split()
                    if g not in DAD or not k: continue
                    want=DAD[g]; now=P[y].get("p") or ""
                    if k[0]=="ابيه" or k==["ابو"] or k[0]=="ابو" and len(k)>1 and k[1]==NAME[want]:
                        if now==want or k==["ابو"] and b(P[y]["t"]).startswith("أبو"): continue
                        gap=b(d["arabic"][P[x]["e"]:P[y]["s"]]) if y==x+1 else ""
                        rest=[w for w in k[1:] if w not in("الامام","سيد","الشهداء")]
                        if SAY.search(gap) and k[0]!="ابيه" and len(gap)>45 or rest and not re.match(NAME[want]+"$",rest[0]) or k[0]=="ابيه" and re.search("اباءه|ابائه|،",P[y]["t"]): held.append((i,g,b(P[x]["t"]),gap[-60:],b(P[y]["t"]),now,want)); continue
                        link(d,P[y],want); log[i].append(f"father of {g}: {now or 'open'} -> {want}"); why["father of an Imam, "+("was open" if not now else "was another")]+=1
                    elif k==["جده"] and f(P[x]["t"])=="ابيه" and want in DAD:
                        # x is the father (g); his own father is the grandfather of the one speaking, if the text goes on to name the next man
                        son=[a for a,tt in enumerate(to) if x in tt and DAD.get(P[a].get("p") or "")==g]
                        nxt=[P[z] for z in to[y] if z<len(P)]
                        if not son or now==want: continue
                        named=any(DAD.get(want)==(z.get("p") or "") and now!=DAD.get(want) or "الحسين" in b(z["t"]) and want=="i04" and now!=want or f(z["t"])=="ابيه" and now==DAD.get(want) or want=="i03" and now=="i01" and z.get("p")=="i01" for z in nxt)
                        if not now or named and now==DAD.get(want):
                            link(d,P[y],want); log[i].append(f"grandfather: {now or 'open'} -> {want}"); why["grandfather of an Imam, "+("was open" if not now else "the next name shows it")]+=1
# the words name him outright, or the Imam himself is speaking («ولقد حدثني أبي»); each read in its text
for row in """Al-Amali-Saduq:517 أبي i07
Al-Tawhid-Saduq:291 أبي i07
Uyun-akhbar-al-Rida-Volume-1-Saduq:134 أبي i07
Maani-al-Akhbar-Saduq:328 أبي i05
Uyun-akhbar-al-Rida-Volume-2-Saduq:159 أبي i05
Al-Khisal-Saduq:223 أبي i05
Kamil-al-Ziyarat-Qummi:379 أبي i05
Kamil-al-Ziyarat-Qummi:416 أبي i05
Kitab-al-Ghayba-Tusi:287 أبيه ذي الثفنات سيد العابدين i04
Al-Amali-Saduq:169 أبيه سيد الوصيين أمير المؤمنين علي بن أبي طالب i01
Al-Khisal-Saduq:976 أبيه أميرالمؤمنين علي بن أبي طالب i01
Al-Khisal-Saduq:895 أبيه محمدبن علي i05
Uyun-akhbar-al-Rida-Volume-1-Saduq:203 أبيه على بن أبي طالب i01
Uyun-akhbar-al-Rida-Volume-1-Saduq:224 أبيه جعفر بن محمد i06
Uyun-akhbar-al-Rida-Volume-2-Saduq:208 أبيه جعفر بن محمد i06
Uyun-akhbar-al-Rida-Volume-1-Saduq:290 أبيه جعفر i06
Uyun-akhbar-al-Rida-Volume-1-Saduq:265 أبيه الحسين بن على i03
Uyun-akhbar-al-Rida-Volume-1-Saduq:257 أبيه الحسين بن على i03""".split("\n"):
    q=row.split(); i,w,pid=q[0]," ".join(q[1:-1]),q[-1]; hit=[p for c in chains(T[i]) for p in c[KP(c)] if b(p["t"])==w and not p.get("p") and p is not c[KP(c)][0]]
    if len(hit)!=1: print("by hand, not one:",row,len(hit)); continue
    link(T[i],hit[0],pid); log[i].append("named outright: "+w+" = "+pid); why["father of an Imam, named outright"]+=1
d=T["Al-Amali-Saduq:593"]; p=next(p for p in d["chain_people"] if p.get("p")=="i12"); p.update(p="",g="",o="none",k="name"); d["chain_links"]=[l for l in d["chain_links"] if l["s"]!=p["s"]]; log[d["id"]].append("the caliph al-Mahdi was linked as the Imam"); why["another man linked as an Imam"]+=1
for _ in range(4): relatives()          # a father settled lets his own father be settled

# ── 3. a second chain's man named in full by the first ────────────────────────────────────────────
for r in """K1:1001 محمد بن سليمان n001013
K1:576 إبراهيم بن أيوب n003664
K1:689 أبي إسحاق n000323
K1:379 محمد بن عمارة n038796
K2:144 علي بن حسان n000686
K2:1568 أبي النعمان n040338
K2:1799 مخلد أبي الشكر n057625
K2:695 محمد بن زياد n000912
K3:1026 القاسم n000885
K6:2295 مولى لبني هاشم n016208
K6:2295 محمد بن جعفر n001019
K6:2282 علي بن حسان n067143
KZ:247 أبي عبد الله الجاموراني n001262
KZ:551 أبي عبد الله الرازي الجاموراني n001262
KZ:90 أبي الحسن الثالث i10
MA:110 الحسن بن علي i02""".split("\n"):
    a=r.split(); i=re.sub(r"^K(\d):",r"Al-Kafi-Volume-\1-Kulayni:",a[0]).replace("KZ:","Kamil-al-Ziyarat-Qummi:").replace("MA:","Maani-al-Akhbar-Saduq:"); w=" ".join(a[1:-1]); hit=0; SLUG.setdefault(a[-1],"")
    for c in chains(T[i]):
        for p in c[KP(c)]:
            if b(p["t"])==w and p.get("p")!=a[-1]: assert SLUG[a[-1]],a; link(T[i],p,a[-1]); hit+=1
    assert hit,(r); log[i].append("the same man in both chains: "+w); why["second chain agrees with the first"]+=1
d=T["Al-Kafi-Volume-5-Kulayni:37"]; p=next(p for p in d["chain_people"] if "كلاهما" in b(p["t"])); trim(d,p,"جميل بن دراج"); link(d,p,"n000349"); reshape(d); log[d["id"]].append("name freed of other words: جميل"); why["name freed of other words"]+=1

# ── 4. people the chain does not name, and names it says it left out ───────────────────────────────
VB=r"(?:حدثه|حدثهم|حدثهما|أخبره|اخبره|أخبرهم|رواه|روى|روي|يرويه|سمعه|سمع|سأل|سأله|رأى|حدث|ذكر|ذكره|ذکره|رفعه|أخبرني|حدثني)"
WHO=re.compile(r"(?<!\S)و?(عمن(?:\s+"+VB+r")?)(?!\S)")
RAISE=r"(?:[وي]?رفعه|یرفعه|رفع الحديث|يرفع الحديث|ب[اإ]سناده?(?: له)?)"
GAP=re.compile(r"(?<!\S)("+RAISE+r"(?:\W+"+RAISE+r")*)(?=\s|$|[^\w])")
HON=r"[\s،,:\-]*(?:\([^)]*\)|\[[^\]]*\]|رحمه الله|رضي الله عنه|عليه السلام|عليهما السلام|وذكر أنه لا بأس به من أصحابنا)?[\s،,:\-]*"
read=[]
def span(d,start,o,m,g=1): s=start+o[m.start(g)]; e=start+o[m.end(g)-1]+1; a=d["arabic"]; \
    e=next((z for z in range(e,len(a)+1) if z==len(a) or not SKIP.match(a[z])),e); return {"p":"","s":s,"e":e,"t":a[s:e],"g":""}
for i,d in T.items():
    a=d.get("arabic") or ""
    for c in chains(d):
        x=0
        while x<len(c.get(KP(c)) or []):
            P=c[KP(c)]; end=P[x]["e"]; last=x==len(P)-1
            stop=P[x+1]["s"] if not last else min(len(a),end+110)
            g,o=flat(a[end:stop]); to=graph(c)
            if stop<end or (not last and len(g)>170): x+=1; continue
            if last:
                # only what stands straight after him
                m=re.match(HON+r"و?(عمن(?:\s+"+VB+r")?)(?!\S)",g); r=re.match(HON+"("+RAISE+r"(?:\W+"+RAISE+r")*)(?=\s|$|[^\w])",g)
            else: m=WHO.search(g); r=GAP.search(g)
            # «عمن ذكره» whose second word already is a step: the step takes both words
            if not last and m and m.group(1)=="عمن" and m.end()>=len(g.rstrip()) and P[x+1]["k"]=="collective":
                q=P[x+1]; s=end+o[m.start(1)]
                q.update(s=s,t=a[s:q["e"]]); reshape(c); log[i].append("unnamed man's words in full"); why["«عمن ذكره» shown in full"]+=1; m=None
            todo=[]
            if r: todo.append((r.start(1),dict(span(d,end,o,r),k="gap",o="gap")))
            if m and m.group(1)!="عمن" and not(r and r.start(1)<m.end(1) and r.end(1)>m.start(1) and "رفعه" not in m.group(1)):
                if "رفعه" in m.group(1): todo=[]
                todo.append((m.start(1),dict(span(d,end,o,m),k="collective",o="collective")))
            todo.sort(key=lambda t:t[0])
            if last and todo:
                ends=[j for j,t in enumerate(to) if not t]
                if P[x]["k"]=="imam" or (P[x].get("p") or "")[:1]=="i" or len(ends)>1 and not (ends==list(range(ends[0],x+1)) or all(P[j]["k"]=="gap" for j in ends if j!=x)): read.append((i,"end",b(P[x]["t"]),g[:60],ends)); x+=1; continue
                if re.match(r"\s*(?:وهب|أبا الحسن|رجل)",g[m.end(1):] if m else "") and "وهب" in g[:40]: read.append((i,"end",g[:60])); x+=1; continue
            if not last and todo and (P[x].get("p") or "")[:1]=="i" and not m: read.append((i,"after an Imam",b(P[x]["t"]),g[:80])); x+=1; continue
            restart=not last and r and re.search(r"رفعه\s+و\s*$",g)
            if not last and todo and not restart and x+1 not in to[x]: read.append((i,"another join",g[:60],to)); x+=1; continue
            for n,(at,step) in enumerate(todo): insert(d,c,x+n,step,only_x=bool(restart),tail=last and not(len(ends)>1 and ends==list(range(ends[0],x+1))))
            for _,step in todo: log[i].append(("names left out: " if step["k"]=="gap" else "unnamed man: ")+b(step["t"])); why["names left out, now shown" if step["k"]=="gap" else "unnamed man, now shown"]+=1
            x+=1+len(todo)

# the site listed Imam al-Baqir among those Sa`d b. `Abd Allah may have meant by «أبي جعفر»
for i,d in T.items():
    for c in chains(d):
        P=c.get(KP(c)) or []
        for x,p in enumerate(P):
            if x and x+1<len(P) and p.get("c") and p["c"]!=MANY and f(p["t"])==f("أبي جعفر") and P[x-1].get("p") in("n000492","n000966") and (P[x+1].get("p") or "")[:1]=="n":
                p["c"]=MANY; p["o"]="several"; log[i].append("who «أبي جعفر» may be, from al-Khoei"); why["who «أبي جعفر» may be, from al-Khoei"]+=1
# «عمن سمع وهب بن منبه يقول»: the man heard is named too
for i,w in(("Kitab-al-Ghayba-Tusi:327","وهب بن منبه"),("Al-Khisal-Saduq:1068","وهب بن منبه"),("Al-Amali-Saduq:101","محمد بن مسلم الثقفي")):
    d=T[i]; P=d["chain_people"]; end=P[-1]["e"]; g,o=flat(d["arabic"][end:end+160]); new=[]
    for words,k in(("عمن سمع","collective"),(w,"name")):
        if words=="عمن سمع" and b(P[-1]["t"])==words: continue
        m=re.search(re.escape(words),g); new.append(dict(span(d,end,o,m,0),k=k,o="collective" if k=="collective" else "none"))
    for step in new: insert(d,d,len(d["chain_people"])-1,step,tail=True)
    pid=sole(w); print("heard from",w,pid); pid and link(d,new[-1],pid); log[i].append("the man heard: "+w); why["a man the chain prints but the tree skipped"]+=1

# ── 4b. men beside or before an unnamed man or a gap ──
MID="""K3:1313 محمد بن جعفر - then
KH:671 أبي علي بن راشد - then
KH:237 شيخ من الانصار collective then
I3:289 سليم الطربال - or
I1:425 حريز n000399 or
T1:389 حريز n000399 or
T1:400 حريز n000399 or"""
for row in MID.split("\n"):
    q=row.split(); d=T[full(q[0])]; words=" ".join(q[1:-2]); tag,how=q[-2:]; P=d["chain_people"]; hit=None
    for x in range(len(P)):
        end=P[x+1]["s"] if x+1<len(P) else P[x]["e"]+200
        g,o=flat(d["arabic"][P[x]["e"]:end]); k=g.find(words)
        if k>=0: hit=(x,P[x]["e"]+o[k],P[x]["e"]+o[k+len(words)-1]+1); break
    assert hit,row
    x,s0,e0=hit
    while e0<len(d["arabic"]) and SKIP.match(d["arabic"][e0]): e0+=1
    step={"p":"","s":s0,"e":e0,"t":d["arabic"][s0:e0],"g":"","k":"collective" if tag=="collective" else "name","o":"collective" if tag=="collective" else "none"}
    insert(d,d,x,step)
    if how=="or":      #«حريز أو عمن رواه»: two he may have heard it from, side by side
        sh=d["chain_shape"]; P=d["chain_people"]; to=graph(d); nxt=to[x+2]
        if full(q[0])==full('I3:289'): nxt=to[x+3]   # «سليم الطربال أو عمن رواه عن سليم عن حريز»
        to[x]=[x+1,x+2]; to[x+1]=list(nxt); store(d,P,to,P,{j:j for j in range(len(P))}); d["chain_shape"]["alt"].append([x+1,x+2])
    if tag[0]=="n": link(d,step,tag)
    log[d["id"]].append("a man with no step: "+words); why["a man the chain prints but the tree skipped"]+=1


# ── out ───────────────────────────────────────────────────────────────────────────────────────────
FIELDS=("chain_people","chain_links","chain_shape","chain_more"); out=[]; faults=[]
for i,d in T.items():
    B=BASE[i]
    if all((d.get(k) or None)==(B.get(k) or None) for k in FIELDS): continue
    for c in chains(d):
        P=c[KP(c)]; sh=c.get(KS(c))
        if sh and (sh["at"]!=[p["s"] for p in P] or len(sh["to"])!=len(P) or any(y<=j or y>=len(P) for j,t in enumerate(sh["to"]) for y in t)): faults.append((i,"shape",sh))
        if [p["s"] for p in P]!=sorted({p["s"] for p in P}): faults.append((i,"order"))
        for p in P:
            if d["arabic"][p["s"]:p["e"]]!=p["t"] and B and p not in (B.get("chain_people") or []): faults.append((i,"words",p))
            if p.get("p") and p["s"] not in {l["s"] for l in d["chain_links"]}: faults.append((i,"no link",p["t"]))
    at={p["s"] for c in chains(d) for p in c[KP(c)]}
    if any(l["s"] not in at for l in d.get("chain_links") or []): faults.append((i,"link with no step"))
    out.append({"id":i,**{k:d.get(k) for k in FIELDS}})
with open("all_final.jsonl","w") as w: [w.write(json.dumps(x,ensure_ascii=False)+"\n") for x in out]
json.dump(log,open("repairs_log.json","w"),ensure_ascii=False)
print(len(out),"hadith changed in all;",len(log),"by these repairs"); [print(f"{n:6}",k) for k,n in why.most_common()]
print("faults",Counter(x[1] for x in faults)); [print("  ",*x,sep=" | ") for x in faults[:12]]
H={h[0]+h[4]:h for h in held}.values(); print("left, a relative:",len(H)); [print("  ",*x,sep=" | ") for x in H]
print("left, a gap:",len(read)); [print("  ",*x,sep=" | ") for x in read]
