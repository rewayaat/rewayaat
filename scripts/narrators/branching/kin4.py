"""fourth pass over the relatives: (1) the places al-Khoei himself cites, (2) his «X, the father of Y» read one by one,
(3) brothers sharing a father, the Imams known by who hears from them, and the compilers' own families"""
import kin
from settle2 import *
from cites import places,owner
IDS={p for p in P if p[0]=="n" and "names_ar" in P[p]}
for a in json.load(open("answers.json")): ANS[a[0],a[1],a[2]]=(a[3],a[4],a[5])
OWN={(a[0],a[1],a[2]):(a[3],a[4],a[5]) for a in json.load(open("owners.json"))}
N0=len(ANS)
def put(k,p,how,ev):
    assert p[0]=="i" or p in IDS,p
    if k not in ANS: ANS[k]=(p,how,ev); return 1
    return 0
NOT={("Al-Kafi-Volume-7-Kulayni:89",0),("Al-Kafi-Volume-6-Kulayni:215",0),("Tahdhib-al-Ahkam-Volume-2-Tusi:456",0)}
H,_=places()
for k,v in H.items():
    if len(v)==1 and k[:2] not in NOT:
        p,w=next(iter(v.items()))
        if AT[k]["named"] and not same_name(AT[k]["named"],p) and P[p]["display_ar"].split()[0] not in("أخو","عم","جد","والد","خال"): continue
        put(k,p,"R","al-Khoei at this very place: "+w)
DK="khoei: «وروى عنه ابنه/أخوه» "
# rel, owner page or "", owner words, printed name, next, answer
TAB=[("F","n000610","","","","n011400"),("F","n000616","","","","n037156"),("F","n013479","","","","n007636"),("B","n035968","","","","n016032"),
("F","n001157","","","","n010151"),("F","n014709","","","","n000574"),("F","n002625","","","","n036767"),
("U","*","عمر بن علي( بن عمر( بن يزيد)?)?$","محمد بن عمر.*|^$","","n001007"),("U","n000222","","محمد بن عمر","","n001007"),
("B","n006680","","الحسن.*","","n000105"),("B","n066775","","الحسن.*","","n031034"),("F","n013246","","","","n001129"),
("F","","سليمان بن عيسي$","","","n011291"),("F","n025308","","","","n011587"),("F","n008654","","","","n008653"),("F","n011896","","","","n067268"),
("F","n002112","","","","n039016"),("U","","موسي بن عمران$","الحسين بن عيسي بن عبد الله","","n006897"),("F","n008827","","","","n008359"),
("F","n000604","","","","n014777"),("F","n011419","","","","n014780"),("U","","احمد بن مصقله$","","","n015103"),("F","*","الربيع (بن|ابن) ال?منذر$","","","n003319"),
("F","n002912","","","","n002252"),("B","n000349","","نوح.*","","n003382"),("U","","علي بن حسان.*","عبد ?الرحم[اٰ]?ن.*","","n000646"),("F","n002864","","","","n010151"),
("F","n038722","","","ابي بصير","n000507"),("F","n036860","","","","n000250"),("F","n002398","","","","n000250"),("G","","جعفر بن علي بن الحس(ن|ين) بن علي.*","الحس(ن|ين) بن علي.*","","n002358"),
("F","","الحسن بن علي بن مهزيار$","","","n000690"),("F","","ابو القاسم جعفر بن قولويه$","","","n001996"),("F","n000155","","","","n010289"),
("F","","موسي بن اسماعيل بن موسي بن جعفر.*","","","n000064"),("F","","علي بن شهاب بن عبد ربه$","","","n000548"),("F","","علي بن الحارث بن المغيره$","","","n000385"),
("F","","محمد بن احمد بن صالح بن سعد التميمي$","","","n004181"),("F","","محمد بن الحسين بن زيد بن علي.*","","","n000129"),("F","","عبد الله بن الحسين بن زيد بن علي.*","","","n000129"),
("F","","خارجه بن زيد بن ثابت$","","","n007886"),("F","*","عبد الله (بن|ابن) الحسن بن الحسن( بن علي.*)?$","","","n036884"),("G","*","عبد الله (بن|ابن) الحسن بن الحسن( بن علي.*)?$","","","i02"),
("F","","محمد بن عبد الله بن زراره$","","","n000608"),("F","","عبد الله بن عمرو بن ابي المقدام$","","","n000804"),("U","","علي بن محمد بن متيل$","جعفر.*","","n005686"),
("F","n001405","","","","n060710"),("B","n027612","","زراره","","n000488"),("F","n000219","","رحيم|^$","","n007621"),("F","*","ابن القداح$","ميمون|^$","","n003352"),
("F","","جعفر بن مسعود$","","","n000971"),("F","n000587","","","","n000352"),("F","","سالم بن عبد الله بن عمر$","","","n026282"),
("U","","الحس(ن|ين) بن محمد بن عامر$","عبد الله بن عامر.*","","n000594"),("MU","n000223","","ابو العباس محمد بن جعفر.*","","n012256"),("B","n006622","","ادريس.*","","n000281"),
("F","n000663","","","","n014445"),("F","","علي بن الحس(ن|ين) الكوفي$","","","n002358"),("M","","عبد الله بن (ال)?حسن( بن (ال)?حسن)?( بن علي)?.*","فاطمه بنت الحسين.*","","n077493"),
("F","*","امه فاطمه بنت الحسين.*","","","i03"),("F","","الحسن بن عبد الله( بن محمد( بن عيسي)?)?$","","الحسن بن محبوب.*|جده|محمد بن عيسي.*","n009258"),("G","","الحسن بن عبد الله( بن محمد( بن عيسي)?)?$","","","n035674"),
("F","","(سليمان )?(بن|ابن) بريده$","","النبي.*|رسول الله.*","n027029"),("U","n067072","","محمد ?بن ابي ?الق.*","","n000973"),("F","n067072","","","احمد بن (ابي عبد|محمد).*","n000709"),
("F","","محمد بن سليمان$","","","n000507@عباد بن سليمان"),("F","","يحيي بن ابراهيم.*","","","n000048"),("G","","يحيي بن ابراهيم.*","","","n014644"),
("F","","(ابي? )?محمد بن عبد الله( بن جعفر)?$|محمد بن عبد الله بن الحميري$","","","n000597@^|جعفر بن محمد بن مسرور|علي بن الحسين بن شاذو.*"),("F","","علي بن ابراهيم بن$","","","n000034"),
("F","n000826|n000832","","","جده.*|^$","n009718"),("F","","عيسي بن عبد الله.*","","جده","n009718"),("F","n000624","","","","i04"),("G","n000624","","","","i03"),("F","n002516","","","","i04"),("G","n002516","","","","i03"),
("F","n000688","","","","i06"),("G","n000688","","","","i05"),("F","n000064","","","","i07"),("G","n000064","","","","i06"),("F","n034481","","","","i06")]
def hand4():
    n=0
    for k,r in AT.items():
        if k in ANS or r["owners"]!=1: continue
        Q,to=chain(r); y,own,a=owner(r)
        if y is None: continue
        a=a or OWN.get((k[0],k[1],y),("",))[0]; z=back(to,y); bf=f(Q[z]["t"]) if z is not None else "^"; nx=f(Q[to[r["x"]][0]]["t"]) if to[r["x"]] else ""
        for rel,pid,o,nm,nn,ans in TAB:
            ans,_,bb=ans.partition("@")
            if rel!=r["rel"] or (pid=="" and a) or (pid not in("","*") and a not in pid.split("|")) or (o and not re.match(o,own)) or (pid=="*" and not o): continue
            if nm and not re.match("(?:"+nm+")$",f(r["named"] or "")): continue
            if not nm and r["named"] and ans[0]!="i" and not same_name(r["named"],ans): continue
            if nn and not re.match("(?:"+nn+")$",nx): continue
            if bb and not re.match("(?:"+re.sub(r"\^\|","[\\^]|",bb)+")$",bf): continue
            if ans=="n000597" and bf=="^" and not k[0].startswith("Kamil"): continue
            n+=put(k,ans,"T",DK+P[ans]["display_ar"] if ans[0]=="n" else "the Imam's own son"); break
    return n
def father_of(k):
    """the man standing just before a grandfather, if he is his son's father"""
    Q,to=chain(AT[k]); z=back(to,k[2]); return (ANS.get((k[0],k[1],z)) or (Q[z].get("p"),))[0] if z is not None else None
UPI={"i12":"i11","i11":"i10","i10":"i09","i09":"i08","i08":"i07","i07":"i06","i06":"i05","i05":"i04","i04":"i03","i03":"i01","i02":"i01"}
def rules():
    n=Counter()
    for k,r in AT.items():
        if k in ANS: continue
        i,c,x=k; Q,to=chain(r); y=back(to,x); w=f(Q[x]["t"]); b=book(i); nx=f(Q[to[x][0]]["t"]) if to[x] else ""; np=pid_at(r,Q,to[x][0]) if to[x] else ""
        prev=[f(Q[j]["t"]) for j in range(max(0,x-4),x)]; lk=lambda j:(pid_at(r,Q,j) or OWN.get((i,c,j),("",))[0] or ANS.get((i,c,j),("",))[0]) if j is not None else ""
        # two brothers, one father
        if w.startswith("ابيهما") and not(r["named"] and not same_name(r["named"],"n000085")):
            if any(re.search("ابني الحسن|ابنا الحسن",t) for t in prev) or (prev[-1:]==["احمد"] and any(t.startswith("اخويه") for t in prev)) : n["pair"]+=put(k,"n000085","T","احمد ومحمد ابنا الحسن بن علي بن فضال"); continue
            if any("ابني محمد بن عيسي" in t for t in prev): n["pair"]+=put(k,"n035674","T","احمد وعبد الله ابنا محمد بن عيسى"); continue
        if r["rel"]=="F" and y is not None and not r["named"]:
            o=f(Q[y]["t"]); z=back(to,y); bf=f(Q[z]["t"]) if z is not None else ""
            if re.match(r"(اخيه )?احمد بن الحسن$|اخويه$|محمد اخيه$|اخيه احمد.*",o) and lk(y) in("","n000216") and (re.match(r"علي بن الحس(ن|ين)( بن فضال| التيمي|$)",bf) or lk(z)=="n000702"):
                n["Ibn Faddal"]+=put(k,"n000085","T","علي بن الحسن بن فضال عن أخيه أحمد عن أبيهما")
                if "احمد" in o and not lk(y): OWN[i,c,y]=("n000216","T","brother of Ali b. al-Hasan b. Faddal")
                continue
            if re.match(r"ابي? جعفر$|ابي جعفر$",o) and re.match(r"سعد.*|محمد بن احمد.*",bf) and not lk(y): n["Abu Jafar"]+=put(k,"n035674","H","khoei «أبو جعفر»"); OWN[i,c,y]=("n000220","H","khoei «أبو جعفر»"); continue
            if re.match(r"محمد بن سهل( الاشعري)?$",o) and re.match(r"احمد بن محمد.*",bf): n["Ibn Sahl"]+=put(k,"n000519","T",DK+"سهل بن اليسع"); continue
            if re.match(r"علي بن هاشم$",o) and re.match(r"احمد بن زياد.*|حمزه بن محمد.*",bf): n["Ali b. Ibrahim"]+=put(k,"n000034","H","al-Saduq's route"); continue
            if o=="علي" and not lk(y) and (bf in("ابي","ابيه","الهمداني") or lk(z) in("n000710","n001052")) and (not np or np in NX["n000034"] or np in TEACH["n000034"]): n["Ali b. Ibrahim"]+=put(k,"n000034","H","al-Saduq's route"); OWN[i,c,y]=("n000706","H","al-Saduq's route"); continue
            if o=="احمد بن محمد" and not lk(y) and not c:
                if b=="Thawab-al-Amal-wa-iqab-al-Amal-Saduq" and z is None and (np in NX["n034836"] or nx.startswith("محمد بن احمد")): n["al-Attar"]+=put(k,"n034836","T","al-Saduq's teacher Ahmad b. M. b. Yahya al-Attar, from his father"); OWN[i,c,y]=("n016517","T","al-Saduq's teacher, from his father"); continue
            if re.match(r"ابو? ?(الحسن|الحسين)? ?احمد بن محمد$",o) and b=="Al-Amali-Mufid" and np in NX["n001068"]: n["Ibn al-Walid"]+=put(k,"n001068","T","al-Mufid's teacher, from his father"); OWN[i,c,y]=("n031678","T","al-Mufid's teacher"); continue
            if re.match(r"(الشيخ.* )?ابي? جعفر محمد بن علي.*|(الشيخ.* )?ابو جعفر محمد بن علي.*",o) and not lk(y) and b in("Al-Amali-Mufid","Al-Istibsar","Tahdhib-al-Ahkam","Al-Amali-Saduq") and z is None or (re.match(r"ابي? جعفر محمد بن علي.*",o) and lk(z)=="n001092"):
                if np and np in (set(NX["n000710"])|TEACH["n000710"]): n["al-Saduq"]+=put(k,"n000710","T","al-Saduq from his father"); OWN[i,c,y]=("n001075","T","al-Saduq, from his father"); continue
        # the compilers' brothers and fathers
        if b=="Kamil-al-Ziyarat-Qummi" and not c:
            if r["rel"]=="B" and w in("اخي",) and x<=2 and (y is None or Q[y].get("p")=="n001996" or x==0 or "جماعه" in prev[-1]): n["Ibn Qulawayh"]+=put(k,"n010734","T","khoei: أخو جعفر بن محمد بن قولويه ومن مشايخه"); continue
            if r["rel"]=="F" and x==0 and nx.startswith("الحسن بن محبوب"): n["Kamil"]+=put(k,"n009258","T","«الحسن بن عبد الله عن أبيه عن الحسن بن محبوب», carried on from the hadith before"); continue
            if r["rel"]=="F" and w=="ابي" and y is None and np in NX["n001996"]: n["Kamil"]+=put(k,"n001996","B","the compiler's own father"); continue
        if b=="Mujam-al-Ahadith-al-Mutabara-Muhsini" and r["rel"]=="F" and x==0 and not c and re.match(r"(سعد|علي|الحميري|محمد بن يحيي).*",nx):
            t=f(T[i]["arabic"][:r["s"]])
            if re.search(kin.SAD.replace("أ","ا")+r"[^ ]*( [^ ]+){0,4}$",t): n["Mujam"]+=put(k,"n000710","B","al-Saduq's own father: the book quoted is his"); continue
        if r["rel"]=="G" and father_of(k)=="n009718": n["al-Umari"]+=put(k,"n013095","T","khoei: جد عيسى بن عبد الله العلوي، روى عنه حفيده عيسى"); continue
        if r["rel"]=="G" and father_of(k)=="n017847" and (np=="n000924" or np in TEACH["n000205"]): n["al-Barqi's line"]+=put(k,"n000205","T","his line: b. Abd Allah b. Ahmad al-Barqi"); continue
    return n
def imams4():
    """an Imam not linked because his name alone is common: settled by the man who hears from him"""
    n=Counter()
    for k,r in AT.items():
        if r["rel"] not in"FG": continue
        i,c,x=k; Q,to=chain(r); y=back(to,x)
        if y is None: continue
        if r["rel"]=="G" and WORD.get((f(Q[y]["t"]).split() or [""])[0])=="F":
            y2=back(to,y); mid=y
        else: y2,mid=y,None
        if y2 is None: continue
        lk=lambda j:Q[j].get("p") or OWN.get((i,c,j),("",))[0] or ANS.get((i,c,j),("",))[0]
        a=lk(y2); o=f(Q[y2]["t"])
        if not a:
            z=back(to,y2); b=lk(z) if z is not None else ""
            q=imams(o)
            if b=="n000688" and re.match("اخ(ي|يه) ",o): q={"i07"} if "موسي" in o else set()
            elif b and b[0]=="n": q={m for m in q if m in (set(TEACH[b])|set(NX[b]))}
            else: q=set()
            if len(q)!=1: continue
            a=next(iter(q)); sp=P.get(b,{})
            if a=="i06" and sp.get("span_from") and sp["span_from"]>150: continue
            nx=f(Q[to[x][0]]["t"]) if to[x] else ""
            if re.match("وهب|حفص|جعفر",nx): continue
            OWN[i,c,y2]=(a,"I","the man before him hears from this Imam"); n["owner"]+=1
        if a[0]!="i" or a not in UPI: continue
        want=UPI[a] if r["rel"]=="F" else UPI.get(UPI[a])
        if not want or k in ANS: continue
        nm=kin.imams_of(Q[x]["t"])
        if nm is not None and want not in nm and Q[x]["t"] and len(f(Q[x]["t"]).split())>1: continue
        if mid is not None and lk(mid) and lk(mid)!=UPI[a]: continue
        n["relative"]+=put(k,want,"I","the Imams' line")
    return n
def imams(o):
    o=re.sub(r"^(الامام|سيدي|مولاي|ابي عبد الله|ابي جعفر الباقر|ابي جعفر|ابي الحسن|ابو جعفر|ابو عبد الله|خير الجعافر|اخي|اخيه|اخيه ابي الحسن) (?=\S+ )","",o); o=o.replace(" ابن "," بن ")
    return {"جعفر بن محمد":{"i06"},"جعفر بن محمد بن علي":{"i06"},"جعفر بن محمد الصادق":{"i06"},"الصادق جعفر بن محمد":{"i06"},"جعفر":{"i06"},"موسي بن جعفر":{"i07"},"علي بن موسي الرضا":{"i08"},"علي بن موسي":{"i08"},"محمد بن علي":{"i05","i09"},"محمد بن علي بن الحسين":{"i05"},"علي بن الحسين":{"i04"},"الحسن بن علي":{"i11"},"علي بن محمد":{"i10"}}.get(o,set())
if __name__=="__main__":
    print("cited places",len(ANS)-N0)
    while True:
        b=len(ANS),len(OWN); print("table",hand4(),dict(rules()),"imams",dict(imams4()))
        for k,r in AT.items():
            if k not in ANS and (q:=solve2(r)): ANS[k]=q
        if (len(ANS),len(OWN))==b: break
    for k,v in list(OWN.items()):       # a man placed as an owner must not be one already linked
        if chain(dict(id=k[0],c=k[1]))[0][k[2]].get("p") and v[1]!="I!": OWN.pop(k)
    G_=["i01","i02","i03","i04","i05","i06","i07","i08","i09","i10","i11","i12"]; off=[]
    for k,v in list(ANS.items()):       # an Imam does not hear from a later one; a man does not hear from one born after him
        Q,to=chain(AT[k])
        if v[1]=="R" or v[0] in("n000034","n007636"): continue      # al-Khoei at this place; and two men whose dates are only a guess
        for z in to[k[2]]:
            b=Q[z].get("p") or ANS.get((k[0],k[1],z),("",))[0]
            if not b: continue
            A_,B_=P.get(v[0],{}),P.get(b,{})
            if (v[0] in G_ and b in G_ and G_.index(b)>=G_.index(v[0])) or (v[0][0]=="n" and b[0]=="n" and A_.get("span_to") and B_.get("span_from") and B_["span_from"]>A_["span_to"]) or (v[0] in G_ and b[0]=="n" and B_.get("span_from") and B_["span_from"]>{"i01":40,"i02":50,"i03":61,"i04":95,"i05":114,"i06":148,"i07":183,"i08":203}.get(v[0],999)): off.append((k[0],v[:2],b)); ANS.pop(k); break
    print("out of order, left open",len(off),off[:40])
    print(len(ANS),"of",len(AT),Counter(v[1] for v in ANS.values()),"owners",len(OWN)); print("settled",Counter(AT[k]["rel"] for k in ANS),"open",Counter(AT[k]["rel"] for k in AT if k not in ANS))
    json.dump([[*k,*v] for k,v in ANS.items()],open("answers4.json","w"),ensure_ascii=False); json.dump([[*k,*v] for k,v in OWN.items()],open("owners4.json","w"),ensure_ascii=False)
    import random; random.seed(8); old={(a[0],a[1],a[2]) for a in json.load(open("answers.json"))}
    for how in("T","I","H","B","S","C","W","K"):
        ks=[k for k in ANS if k not in old and ANS[k][1]==how]; print("\n##",how,len(ks))
        for k in random.sample(ks,min({"T":60,"I":34}.get(how,12),len(ks))):
            r=AT[k]; Q,to=chain(r); a=max(0,r["x"]-3); pp=ANS[k][0]; print(k[0],"|"," < ".join(("["+f(q["t"])[:26]+"]=>"+pp+" "+(P[pp]["display_ar"][:30] if pp[0]=="n" else "")) if j+a==r["x"] else f(q["t"])[:24]+("="+(q.get("p") or "*"+OWN[k[0],k[1],j+a][0]) if q.get("p") or (k[0],k[1],j+a) in OWN else "") for j,q in enumerate(Q[a:r["x"]+3])))
