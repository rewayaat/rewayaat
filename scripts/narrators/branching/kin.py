"""third pass: answers read one by one against the rijal books, the Imams' own line, and the book author's father.
Every hand row: (relative, owner's printed words, owner page or *, who stands before, who comes next) -> page, and the words it rests on."""
from settle2 import *
AMR="n000220"; AMRF="n035674"
HAND=[  # rel, owner regex, owner pid ("" = open, "*" = any), before regex, next regex, answer, owner becomes, evidence
("F",r"ابي? جعفر$|ابي جعفر$","*",r"سعد|محمد بن احمد|^عنه$|^$|احمد بن محمد بن يحيي",r"(?!الحسين بن علي)","n035674","n000220","khoei «أبو جعفر»: هو أحمد بن محمد بن عيسى"),
("F",r"(علي)$","",r"^$|ابن المتوكل|^ابيه$|^ابي$|العده","@n000034","n000034","n000706","Kulayni and Saduq's route: Ali b. Ibrahim from his father"),
("F",r"علي بن هاشم$","",r"احمد بن زياد|حمزه بن محمد","","n000034","","Ali b. [Ibrahim b.] Hashim, al-Saduq's route"),
("F",r"محمد بن سهل( الاشعري| بن اليسع.*)?$","*",r"احمد بن محمد.*|^$|^عنه$",r"(?!.*الهمداني)","n000519","","najashi: أحمد بن محمد بن عيسى عن محمد بن سهل عن أبيه بكتابه"),
("F",r"تميم (بن|ابن) بهلول","*","","","n019357","","khoei «بهلول»: روى عنه ابنه تميم"),
("F",r"(احمد بن الحسن|اخيه احمد بن الحسن|اخويه|احمد ابني الحسن|محمد بن الحسن|اخيه)( .*)?$","*",r"علي بن الحسن.*|^عنه$|محمد وا?|^$","@n000085","n000085","","khoei «والد محمد وأحمد»: al-Hasan b. Ali b. Faddal"),
("F",r"بنان بن محمد$","*","","","n035674","","khoei «بنان»: أخو أحمد بن محمد بن عيسى، روى عن أبيه"),
("F",r"(ابي? )?عبد الله بن محمد$","n009258","","","n035674","","the same man: brother of Ahmad b. M. b. Isa"),
("F",r"ابراهيم بن ابي البلاد$|ا?بن ابي البلاد$","n000048","","","n014644","","khoei «أبو البلاد»: روى عنه إبراهيم ابنه"),
("G",r"يحيي بن ابراهيم.*","n000943","","","n014644","","his line: b. Ibrahim b. Abi al-Bilad"),
("F",r"علي بن عقبه.*","*","","","n000841","","najashi: علي بن عقبة عن أبيه عقبة بن خالد"),
("F",r"ابراهيم بن مهزم.*","*","","","n029066","","khoei «مهزم»: ابنه إبراهيم"),
("F",r"محمد بن يوسف$","n000982","","","n014912","","ardabili: حماد بن عيسى عن محمد بن يوسف عن أبيه"),
("F",r"محمد بن ادم.*","n011883","","","n003572","","khoei «آدم والد محمد بن آدم»"),
("F",r"محمد بن منصور( الصيقل)?$","n025370","","","n003951","","khoei: محمد بن منصور عن أبيه منصور الصيقل"),
("F",r"محمد بن ابي حمزه$","n000987","","","n000317","","najashi: محمد بن أبي حمزة ثابت بن أبي صفية"),
("F",r"البرقي$","*","","@n000924","n000924","","Ahmad b. M. b. Khalid al-Barqi from his father"),
("F",r"ابن ادريس$","",r"^$","","n000250","","al-Saduq's teacher al-Husayn b. Ahmad b. Idris"),
("F",r"محمد الحميري$|محمد (بن|ابن) عبد ?الله( بن)? جعفر.*","*","","","n000597","","his line: b. Abd Allah b. Jafar al-Himyari"),
("F",r"(ابو الحسن )?احمد بن محمد (بن الوليد|الحسن|بن الحسن( بن الوليد)?)$","*","","","n001068","","al-Mufid's teacher, from his father Ibn al-Walid"),
("F",r"يحيي بن سلمه بن كهيل.*","","","","n002536","","the line printed"),
("F",r"يوسف بن محمد بن المنكدر.*","","","","n003215","","the line printed"),
("F",r"صهيب بن عباد.*","","","","n000818","","the line printed"),
("F",r"ابو ?القاسم عبد ?الله بن احمد الطائي|عبد ?الله بن احمد بن عامر.*","*","",r".*الرضا.*","n000272","","najashi: عبد الله بن أحمد بن عامر عن أبيه عن الرضا"),
("F",r"محمد بن الحسن بن( علي بن)? مهزيار$","*","","","n066498","","the line printed"),
("F",r"الحسن$","",r"بهذا الاسناد|وبه|^$|اسماعيل بن مهران.*",r"ابي بصير|الحسين بن ابي العلاء.*","n015164","","al-Hasan b. Ali b. Abi Hamza, named in the chain before"),
("F",r"النهدي$|ال?هيثم بن ابي مسروق.*","*","","","n009793","","kashshi: لأبي مسروق ابن يقال له الهيثم"),
("F",r"ابي$|ابيه$|الحسين بن علي بن الحسين.*","n006857","",r"الحسين بن علي.*|جده|علي بن ابي طالب|امير المؤمنين","i04","","tusi: al-Husayn b. Ali b. al-Husayn, from his father"),
("U",r"محمد بن علي ماجيلويه.*","*","","","n000973","","khoei «محمد بن أبي القاسم» his uncle"),
("B",r"ابي$","n001996",r"^$","","n010734","","khoei: أخو جعفر بن محمد بن قولويه ومن مشايخه، روى عنه في كامل الزيارات"),
]
IM={"الحسن بن علي":("i02","i11"),"الحسين":("i03",),"الحسين بن علي":("i03",),"علي بن الحسين":("i04",),"محمد بن علي":("i05","i09"),"جعفر بن محمد":("i06",),"موسي بن جعفر":("i07",),"علي بن موسي":("i08",),"علي بن محمد":("i10",),"علي بن ابي طالب":("i01",),"جعفر":("i06",),"الصادق":("i06",),"الباقر":("i05",),"الرضا":("i08",),"موسي":("i07",),"علي":("i01","i04","i08","i10"),"محمد":("i05","i09"),"الحسن":("i11",),"امير المؤمنين":("i01",),"زين العابدين":("i04",),"الكاظم":("i07",)}
ORD=["i12","i11","i10","i09","i08","i07","i06","i05","i04","i03","i01"]
DROP=set("الامام سيد سيدي العابدين الزكي الشهيد امير المؤمنين ابو ابي جعفر الحسن عبد الله الباقر الصادق الرضا الكاظم السجاد بن ابن".split())
def imams_of(t):
    """the Imams these words can name; empty if they name someone else; None if they say nothing («أبيه»)"""
    t=f(t); w=t.split()
    if w and w[0] in WORD and not (w[0]=="ابي" and len(w)>1 and w[1] in("جعفر","الحسن","عبد")): t=" ".join(w[1:])
    if not t: return None
    t=re.sub(r"^(الامام|سيدي|ل)\s+","",t); t=t.replace(" ابن "," بن ").replace("لرضا علي","الرضا علي").replace("االرضا","الرضا")
    for k in("علي بن ابي طالب","موسي بن جعفر","جعفر بن محمد","علي بن موسي","علي بن الحسين","الحسين بن علي","علي بن محمد","محمد بن علي","الحسن بن علي"):
        if re.search(r"(^|\s)"+k+r"(\s|$)",t):
            a=t.split(k)[0].split(); z=t.split(k,1)[1]
            if "بن" in a or "بن" in z.split()[:1] and not re.match(r"\s*بن (ابي طالب|علي|محمد|موسي|جعفر|الحسين)",z): return set()
            if k=="محمد بن علي" and re.match(r"\s*بن الحسين(?! بن موسي)",z): return {"i05"}
            if k=="محمد بن علي" and re.match(r"\s*بن موسي",z): return {"i09"}
            return set(IM[k])
    return set(IM.get(t,()))
ROOT={}            # owners given a page here
def imam_runs():
    n=0; seen=set()
    for (i,c,x),r in AT.items():
        Q,to=chain(r); y=x
        while True:     # up to the first man of the run
            z=back(to,y)
            if z is None: break
            y=z
            if f(Q[y]["t"]).split()[:1] and f(Q[y]["t"]).split()[0] in WORD and not(f(Q[y]["t"]).split()[0]=="ابي" and len(f(Q[y]["t"]).split())>1): continue
            break
        if (i,c,y) in seen: continue
        seen.add((i,c,y)); run=[y]
        while len(to[run[-1]])==1 and (lambda w:w and w[0] in WORD and WORD[w[0]] in "FG" and not(w[0]=="ابي" and len(w)>1))(f(Q[to[run[-1]][0]]["t"]).split()): run.append(to[run[-1]][0])
        if len(run)<2: continue
        rel=[None]+[WORD[f(Q[k]["t"]).split()[0]] for k in run[1:]]
        # a grandfather after a father belongs to the son: one step on from the father, so the run still goes man by man
        if any(a=="G" and b!="F" for a,b in zip(rel[1:],rel)): continue
        if "G" in rel[1:] and rel.index("G")!=2 and len([1 for k in rel if k=="G"])>0 and rel.index("G")>2: continue
        names=[imams_of(Q[k]["t"]) for k in run]; have=[Q[k].get("p","") for k in run]
        best=[]
        for s in range(len(ORD)):
            if s+len(run)>len(ORD)+1: break
            seq=ORD[s:s+len(run)]
            if len(seq)<len(run): break
            ok=all((h in("",q) or h[:1]!="i") and (nm is None or q in nm) for q,h,nm in zip(seq,have,names))
            sure=sum(h==q for q,h in zip(seq,have))+sum(1 for nm in names if nm)
            if ok and not any(h[:1]=="n" for h in have[1:]): best.append((sure,seq))
        best.sort(key=lambda b:-b[0])
        # two named men of the run must fit, or the first is already an Imam; and only one place in the line may fit
        if len(best)!=1 or best[0][0]<2: continue
        named0=names[0] is not None and len(names[0])>0
        if not(have[0][:1]=="i" or named0): continue
        for k,q in zip(run,best[0][1]):
            if not Q[k].get("p"):
                if (i,c,k) in AT: ANS[i,c,k]=(q,"I","the Imams' line")
                else: ROOT[i,c,k]=(q,"I","his son and father are named beside him")
                n+=1
            elif Q[k]["p"]!=q: ROOT[i,c,k]=(q,"I!","was "+Q[k]["p"]); n+=1
    return n
BOOKF={"Kamil-al-Ziyarat-Qummi":"n001996"}
SAD=r"(الخصال|التوحيد|العلل|علل الشرائع|معاني الاخبار|معاني الأخبار|الفقيه|الامالي|امالي الصدوق|ثواب الاعمال|عيون الاخبار|العيون|اكمال الدين|كمال الدين|عقاب الاعمال)"
def starts():
    n=0
    for (i,c,x),r in AT.items():
        if (i,c,x) in ANS or r["rel"]!="F" or x!=0 or r["named"] or c: continue
        t=f(T[i]["arabic"][:r["s"]])
        b=book(i); nx=[pid_at(r,chain(r)[0],z) for z in chain(r)[1][0]]
        if b=="Mujam-al-Ahadith-al-Mutabara-Muhsini" and re.search(SAD.replace("أ","ا")+r"( عن)?$",t) and nx and nx[0] in NX["n000710"]: ANS[i,c,x]=("n000710","B","al-Saduq's own father: the book quoted is his"); n+=1
        elif b in BOOKF and r["word"]=="ابي" and nx and nx[0] in NX[BOOKF[b]]: ANS[i,c,x]=(BOOKF[b],"B","the compiler's own father"); n+=1
    return n
def hand():
    n=0
    for k,r in AT.items():
        if k in ANS or r["owners"]!=1: continue
        Q,to=chain(r); y=back(to,r["x"])
        if y is None: continue
        if r["rel"]=="G" and len(r["path"])>1: y=back(to,y)
        if y is None: continue
        t,a=f(Q[y]["t"]),pid_at(r,Q,y); z=back(to,y); bf=f(Q[z]["t"]) if z is not None else ""; nx=[(f(Q[j]["t"]),pid_at(r,Q,j)) for j in to[r["x"]]]
        for rel,o,pid,b,nn,ans,own_,ev in HAND:
            if rel!=r["rel"] or not re.match(o,t) or (pid=="" and a) or (pid not in("","*") and a!=pid) or (b and not re.match("(?:"+b+")$",bf)): continue
            if nn[:1]=="@":
                if not nx or not all(p and (p in TEACH[nn[1:]] or p in NX[nn[1:]]) for _,p in nx): continue
            elif nn and not (nx and re.match(nn,nx[0][0])): continue
            if r["named"] and (ans[0]=="i" or not same_name(r["named"],ans)): continue
            ANS[k]=(ans,"H",ev); n+=1
            if own_ and not a: ROOT[r["id"],r["c"],y]=(own_,"H",ev)
            break
    return n
FIX={}            # links already live that the same reading shows to be another man
if __name__=="__main__":
    def rounds():
        while True:
            b=len(ANS)
            for k,r in AT.items():
                if k not in ANS and (q:=solve2(r)): ANS[k]=q
            if len(ANS)==b: break
    print("hand",hand()); rounds(); print("imams",imam_runs()); print("book's father",starts()); print("hand again",hand()); rounds()
    for k,v in list(ANS.items()):      # two answers of the rules that the reading overturns
        r=AT[k]; Q,to=chain(r); y=back(to,r["x"]); t=f(Q[y]["t"]) if y is not None else ""
        if v[0]=="n010333": ANS[k]=("n000710",)+v[1:]
        if v[0]=="n000922" and y is not None and pid_at(r,Q,y)=="n009258": ANS[k]=(AMRF,"H","khoei «بنان»: أخو أحمد بن محمد بن عيسى")
    # a man and relative answered one way everywhere else: the rest of his follow, if nothing printed speaks against it
    g=defaultdict(Counter)
    for k,v in ANS.items():
        r=AT[k]; Q,to=chain(r); y=back(to,r["x"])
        if y is not None and Q[y].get("p") and r["rel"] in "FBU": g[Q[y]["p"],r["rel"]][v[0]]+=1
    for k,r in AT.items():
        if k in ANS or r["named"]: continue
        Q,to=chain(r); y=back(to,r["x"])
        if y is None: continue
        c=g.get((Q[y].get("p"),r["rel"]))
        if Q[y].get("p") and c and len(c)==1 and sum(c.values())>=2: ANS[k]=(next(iter(c)),"P","the same man's "+r["rel"]+" elsewhere")
    print(len(ANS),"of",len(AT),Counter(v[1] for v in ANS.values()),"| owners given a page",len(ROOT),Counter(v[1] for v in ROOT.values()))
    print(Counter(AT[k]["rel"] for k in AT),"settled",Counter(AT[k]["rel"] for k in ANS))
    json.dump([[*k,*v] for k,v in ANS.items()],open("answers.json","w"),ensure_ascii=False); json.dump([[*k,*v] for k,v in ROOT.items()],open("owners.json","w"),ensure_ascii=False)
    import random; random.seed(5)
    S3=re.compile("[\u064b-\u0655\u0670\u0640]")
    for how in("H","I","B","P"):
        ks=[k for k,v in ANS.items() if v[1]==how]; print("\n##",how,len(ks))
        for k in random.sample(ks,min(16 if how!="I" else 26,len(ks))):
            r=AT[k]; Q,to=chain(r); a=max(0,r["x"]-3); print(k[0],"|"," < ".join(("["+f(q["t"])[:26]+"]=>"+ANS[k][0]) if j+a==r["x"] else f(q["t"])[:26]+("="+pid_at(r,Q,j+a) if pid_at(r,Q,j+a) else "") for j,q in enumerate(Q[a:r["x"]+3])),"|",ANS[k][2][:30])
    print("\n## owners changed from another page"); [print(k[0],v,f(chain(dict(id=k[0],c=k[1]))[0][k[2]]["t"])) for k,v in ROOT.items() if v[1]=="I!"]
