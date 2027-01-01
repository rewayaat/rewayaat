"""al-Tusi's routes, written out entry by entry from his mashyakha (the numbers are those of Wasa'il 30:129-142)"""
import re,json
from tusi1 import text
from relatives import P,f
# key: words as his mashyakha prints them, page, how the page was settled
MEN={"mufid":("الشيخ أبو عبد الله محمد بن محمد بن النعمان","n001092"),"ghad":("الحسين بن عبيد الله","n032442"),"abdun":("أحمد بن عبدون","n000233"),
"ibnq":("أبي القاسم جعفر بن محمد بن قولويه","n000339"),"zurari":("أبي غالب أحمد بن محمد الزراري","n000223"),"zurari2":("أحمد بن محمد الزراري","n000223"),"tal":("أبي محمد هارون بن موسى التلعكبري","n001209"),
"rafi":("أبي عبد الله أحمد بن أبي رافع الصيمري","n000225"),"mufaddal":("أبي المفضل الشيباني","n001085"),"karim":("أبي الحسين عبد الكريم بن عبد الله بن نصر البزاز","n009393"),"kul":("محمد بن يعقوب","n001052"),
"hamza":("أبي محمد الحسن بن حمزة العلوي","n000164"),"jid":("أبو الحسين بن أبي جيد القمي","n002761"),"ahmadMY":("أحمد بن محمد بن يحيى","n016517"),"bazM":("أبي جعفر محمد بن الحسين البزوفري","n012383"),
"anbari":("أبي طالب الأنباري","n000642"),"idda":("عدة من أصحابنا",""),"aliibr":("علي بن إبراهيم","n000706"),"ibrhash":("أبيه","n000034"),"mism":("محمد بن إسماعيل","n038633"),
"zubayr":("علي بن محمد بن الزبير","n015843"),"azdi":("أحمد بن الحسين بن عبد الملك الأزدي","n000215"),"ahmadW":("أحمد بن محمد بن الحسن بن الوليد","n031678"),"walid":("محمد بن الحسن بن الوليد","n001068"),
"saffar":("محمد بن الحسن الصفار","n000974"),"ami":("أحمد بن محمد","n000220","convention"),"muawiya":("معاوية بن حكيم","n029606"),"haytham":("الهيثم بن أبي مسروق","n003441"),"aban":("الحسين بن الحسن بن أبان","n067964"),
"idris":("أحمد بن إدريس","n000250"),"myahya":("محمد بن يحيى","n034836"),"mamahbub":("محمد بن علي بن محبوب","n000967"),"qulf":("أبيه","n001996"),"saduq":("أبي جعفر محمد بن علي بن الحسين","n001075"),"babawayh":("أبيه","n000710"),
"sad":("سعد بن عبد الله","n000492"),"bazH":("أبي عبد الله الحسين بن سفيان البزوفري","n015384"),"humayd":("حميد بن زياد","n000360"),"kaysaba":("أبي الملك أحمد بن عمر بن كيسبة","n004286"),"ahwazi":("أحمد بن محمد بن موسى","n039621"),
"mdawud":("أبي الحسن محمد بن أحمد بن داود","n001071"),"alawi":("أبي القاسم جعفر بن محمد العلوي الموسوي","n029699"),"nahik":("عبيد الله بن أحمد بن نهيك","n000640"),"hudha":("محمد بن هوذة",""),
"shayban":("أبي عبد الله الحسين بن علي بن شيبان القزويني","n058299"),"ghanim":("الفضل بن غانم","n011409"),"himyari":("الحميري","n000597"),"mirar":("إسماعيل بن مرار","n003817"),"sindi":("صالح بن السندي","n001546"),
"misa":("محمد بن عيسى بن عبيد","n000922"),"razzaz":("أبي العباس محمد بن جعفر الرزاز","n012256"),"abbas":("العباس بن معروف","n000770"),"saadabadi":("علي بن الحسين السعد آبادي","n002800"),"amraki":("العمركي النيسابوري البوفكي","n000854"),
"qutayba":("علي بن محمد بن قتيبة النيسابوري","n000704"),"sharif":("الشريف أبو محمد الحسن بن أحمد بن القاسم العلوي المحمدي","n000166"),"safwani":("أبي عبد الله محمد بن أحمد الصفواني","n001076")}
K="(mufid>ibnq|ghad>(zurari|tal|ibnq|rafi|mufaddal)|abdun>(rafi|karim))>kul"; M3="(mufid|ghad|abdun)"
W=f"({M3}>ahmadW|jid)>walid"; Q18="ghad>ahmadMY>myahya"; S="mufid>(ibnq>qulf|saduq>babawayh)"; N=f"({M3}>(hamza|bazM)>idris|(ghad|jid)>ahmadMY>myahya)"
# entry: (whose, route, what it covers): all he quotes from him / what he took from his own book / some of it
ALL,BOOK,SOME="all","book","some"
ROUTES=[(1,["n001052"],K[:-4],ALL),(2,["n000706"],f"({K}|{M3}>hamza)",ALL),(3,["n034836"],f"({K}|(ghad|jid)>ahmadMY)",ALL),(4,["n000250"],f"({K}|(mufid|ghad)>bazM)",ALL),
(5,["n000170"],K,ALL),(6,["n038633"],K,ALL),(7,["n000360"],f"({K}|abdun>anbari)",ALL),(8,["n000220"],K+">idda",SOME),(9,["n000205"],K+">idda",SOME),(10,["n000866"],K+">(aliibr>ibrhash|mism)",SOME),
(11,["n001405"],K+">aliibr>ibrhash",SOME),(12,["n000515"],K+">idda",ALL),(13,["n000702"],"abdun>zubayr",ALL),(14,["n001405"],f"(abdun>zubayr>azdi|{W}>saffar>(ami|muawiya|haytham))",BOOK),
(15,["n067140"],W+">(aban|saffar>ami)",ALL),(17,["n000966"],f"({M3}>(hamza|bazM)>idris|jid>walid>(myahya|idris)|ghad>ahmadMY>myahya)",ALL),(18,["n000967"],Q18,ALL),(19,["n000220"],Q18+">mamahbub",SOME),
(20,["n067140","n001405"],Q18+">mamahbub>ami",SOME),(21,["n000974"],W,ALL),(22,["n000220"],W+">saffar",SOME),(23,["n067140","n001405"],W+">saffar>ami",SOME),(24,["n000492"],S,ALL),(25,["n000220"],S+">sad",SOME),
(26,["n067140","n001405"],S+">sad>ami",SOME),(27,["n000220"],N,BOOK),(28,["n001405"],N+">ami",SOME),(29,["n001068","n000710"],"mufid>saduq",ALL),(30,["n000097"],f"(abdun>anbari|{M3}>bazH)>humayd",ALL),
(31,["n000693"],"abdun>zubayr>kaysaba",ALL),(32,["n000010"],"ahwazi",ALL),(33,["n001075"],"mufid",ALL),(34,["n000257"],"(mufid|ghad)>mdawud",ALL),(35,["n000339"],"(mufid|ghad)",ALL),(36,["n000912"],"(mufid|ghad)>ibnq>alawi>nahik",ALL),
(37,["n001331"],"(mufid|ghad)>tal>hudha",ALL),(38,["n000714"],"(mufid|abdun)>shayban",ALL),(39,["n001098"],"mufid>saduq>walid>(saffar|sad)>(ghanim|ami)",ALL),
(40,["n001232"],f"(mufid>saduq>(babawayh|walid)>(sad|himyari|aliibr)>(mirar|sindi)|{M3}>hamza>aliibr>misa|ghad>mufaddal>razzaz>misa)",ALL),(41,["n000690"],"mufid>saduq>(babawayh|walid)>(sad|himyari|myahya|idris)>ami>abbas",ALL),
(42,["n000205"],"(mufid>ahmadW>walid>sad|mufid>saduq>(babawayh|walid)>(sad|himyari)|ghad>zurari2>saadabadi)",ALL),(43,["n000688"],"ghad>ahmadMY>myahya>amraki",ALL),
(44,["n000866"],f"({M3}>hamza>(qutayba|aliibr>ibrhash)|sharif>safwani>aliibr>ibrhash)",ALL),(45,["n015384"],"(abdun|ghad)",ALL),(46,["n000642"],"abdun",ALL)]
PAGE={1:130,**{n:131 for n in(2,3,4)},**{n:132 for n in(5,6,7,8,9,10)},**{n:133 for n in(11,12,13,14)},15:134,16:134,17:135,18:135,19:135,**{n:136 for n in(20,21,22,23,24)},**{n:137 for n in(25,26,27,28,29)},**{n:138 for n in range(30,35)},**{n:139 for n in range(35,40)},40:140,41:140,42:141,43:141,44:141,45:142,46:142}
def graph(e):
    """steps and joints of a route: '>' is one from another, '|' side by side. A joint to len(steps) is the man himself."""
    T=re.findall(r"\w+|[()|>]",e); at=0; out=[]; to=[]
    def unit():
        nonlocal at
        if T[at]=="(":
            at+=1; r=side(); assert T[at]==")"; at+=1; return r
        out.append(T[at]); to.append([]); at+=1; return [len(out)-1],[len(out)-1]
    def line():
        nonlocal at
        a,z=unit()
        while at<len(T) and T[at]==">":
            at+=1; b,y=unit()
            for x in z: to[x]+=b
            z=y
        return a,z
    def side():
        nonlocal at
        a,z=line()
        while at<len(T) and T[at]=="|":
            at+=1; b,y=line(); a,z=a+b,z+y
        return a,z
    a,z=side(); assert at==len(T)
    for x in z: to[x].append(len(out))
    return out,to
def words():
    """his own words for each entry"""
    A=text("tusi_albayt.txt",r"\(1\) فما ذكرناه|فما ذكرناه في هذا الكتاب","ثم قال الشيخ"); A=re.sub(r"---|#|PageV\d+P\d+|\[ \d+ \]","",A); A=re.sub(r"\s+"," ",A)
    A=A.replace("ومن جملة ما ذكرته عن الحسن بن محبوب: ما رويته - بهذه الأسانيد - عن علي","(11) ومن جملة ما ذكرته عن الحسن بن محبوب: ما رويته - بهذه الأسانيد - عن علي",1).replace("(14) وما ذكرته في هذا الكتاب عن علي بن مهزيار","(41) وما ذكرته في هذا الكتاب عن علي بن مهزيار")
    out={}; n=1; A=re.sub(r"^\(1\) ","",A)
    while n<=46:
        k=f"({n+1}) "; i=A.find(k); out[n]=A[:i if i>=0 else None].strip(); A=A[i+len(k):] if i>=0 else ""; n+=1
    return {n:re.sub(r" \((?:1|2)\)","",w).rstrip(" (") for n,w in out.items()}
def step(k):
    t,p,*o=MEN[k]
    if not p: return {"t":t,"k":"collective","o":"collective","p":"","g":""} if k=="idda" else {"t":t,"k":"name","o":"none"}
    return {"t":t,"p":p,"k":"relative" if t=="أبيه" else "name","o":o[0] if o else "chosen","g":P[p]["slug"]}
if __name__=="__main__":
    w=words(); print(len(w),[n for n in w if len(w[n])<40])
    for n,who,e,c in ROUTES:
        o,to=graph(e); ex=f(w[n])
        # every man of a route not reached by «these isnads» must be named in the entry, and nobody in the entry left out
        lack=[k for k in dict.fromkeys(o) if k!="ibrhash" and not any(x in ex for x in [f(MEN[k][0])," ".join(f(MEN[k][0]).split()[-3:])," ".join(f(MEN[k][0]).split()[:3])])]
        print(n,c,[P[p]["display_ar"] for p in who],len(o),"steps | not in its words:",lack if "بهذ" not in w[n] else "(by reference)")
    json.dump(w,open("tusi_words.json","w"),ensure_ascii=False,indent=0)
