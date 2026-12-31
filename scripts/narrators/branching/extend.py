"""Chains that stop before the text does: «قال حدثني X عن Y» after the last box. merged.jsonl -> merged.jsonl"""
import json,re,shutil,sys,io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    sys.argv=["tails"]; import tails
from settle import N
want={x[1] for x in tails.out}-{"Kitab-al-Ghayba-Tusi:228","Al-Kafi-Volume-6-Kulayni:849","Al-Kafi-Volume-3-Kulayni:122","Tahdhib-al-Ahkam-Volume-3-Tusi:40","Al-Istibsar-Volume-1-Tusi:1574"}
TX={d["id"]:d["arabic"] for d in map(json.loads,open("prod.jsonl")) if d["id"] in want}
SEP={"عن","حدثنا","حدثني","اخبرنا","اخبرني","انباني","انبانا"}; FILL={"قال","قالا","قالوا","و","رحمهم","رحمه","الله","رضي","عنه","اظنه","في","حديث","له"}
STOP={"قال","قالت","قالا","قالوا","رفع","رفعه","يرفع","يرفعه","رفعاه","رفعا","انه","ان","انها","انهم","يقول","سمع","سمعت","سال","سالت","سالته","سالنا","وكان","وكانت","وهو","وهي","وامه","في","ع","ص","جاء","لما","باسناد","باسناده","الي","اظنه","كان","كتبت","كتب","كنت","ارسل","خرجت","قلت","قد","ممن","يقال","قـالـلما","قـــال","دخلت","صلوات","عليه","عليهم","عليهما","رحمه","رضي","رحمهم","وقد","رات","يذكر","ذكره","مرفوعا","راي"}
def more(a,pos):
    out=[];T=[(m.group(),m.start(),m.end()) for m in re.finditer(r"[^\s،,.:؛()\[\]\-–«»\"]+|[،,.:؛()\[\]\-–«»\"]",a[pos:pos+900])]
    i=0
    while i<len(T) and len(out)<14:
        # to the next «from»
        j=i;paren=0
        while j<len(T):
            w=N(T[j][0]) if not re.match(r"[،,.:؛()\[\]\-–«»\"]",T[j][0]) else T[j][0]
            if w=="(": paren=1
            elif w==")": paren=0
            elif paren or w in FILL or w in "،,.:؛-–" or re.fullmatch(r"[ًٌٍَُِّْ]+",T[j][0]) or w=="": pass
            elif w in SEP: break
            else: return out
            j+=1
        else: return out
        i=j+1
        if i>=len(T): return out
        s=i; first=N(T[i][0])
        if first=="من" and i+1<len(T) and N(T[i+1][0]) in("سمع","ساله","سال","راي","حدثه","اخبره","سمعه","ذكره"):
            out.append((pos+T[i][1],pos+T[i+1][2],"collective")); i+=2
            if i+1<len(T) and N(T[i][0]) in("ابي","ابا","الرضا"):
                e=i+(0 if N(T[i][0])=="الرضا" else 2 if N(T[i+1][0])=="عبد" else 1); 
                if N(a[pos+T[i][1]:pos+T[e][2]]) in("ابي عبد الله","ابي جعفر","ابي الحسن","الرضا"): out.append((pos+T[i][1],pos+T[e][2],"imam"))
            elif i<len(T):
                s=i
                while i<len(T) and not re.match(r"[،,.:؛()\[\]\-–«»\"]",T[i][0]) and N(T[i][0]) not in SEP|STOP|{"ثم","من"} and i-s<9: i+=1
                if i>s and N(T[s-1][0])=="سمع" and N(T[s][0])!="كعبا": out.append((pos+T[s][1],pos+T[i-1][2],"name"))
            return out
        open_=first in("شيخ","رجل","بعض","عده","جماعه","غير")
        while i<len(T) and not re.match(r"[،,.:؛()\[\]\-–«»\"]",T[i][0]) and N(T[i][0]) not in SEP and not(N(T[i][0]) in STOP) and i-s<14:
            if N(T[i][0])=="من" and not open_: break
            i+=1
        if i==s: return out
        out.append((pos+T[s][1],pos+T[i-1][2],"collective" if first in("عده","جماعه","بعض","غير","رجل","شيخ") else "relative" if i-s==1 and first in("ابيه","عمه","جده","اخيه") else "name"))
        if i<len(T) and N(T[i][0])=="من" : return out
    return out
if __name__=="__main__":
    R=[json.loads(l) for l in open("merged.jsonl")]; n=0
    TH="Thawab-al-Amal-wa-iqab-al-Amal-Saduq:"; U1="Uyun-akhbar-al-Rida-Volume-1-Saduq:"
    # not names, read by eye
    want-={"Kitab-al-Zuhd-Ahwazi:91","Al-Kafi-Volume-3-Kulayni:885","Al-Istibsar-Volume-3-Tusi:1318","Al-Kafi-Volume-5-Kulayni:8","Tahdhib-al-Ahkam-Volume-4-Tusi:116","Man-La-Yahduruh-al-Faqih-Volume-4-Saduq:84","Al-Istibsar-Volume-1-Tusi:1584"}
    JUMP={TH+"746",TH+"2",TH+"771",TH+"786","Kitab-al-Ghayba-Numani:428"}   # an aside about the man, then the chain goes on
    BY={U1+"32":(["محمد بن الحسن الصفار","أحمد بن محمد بن عيسى","عبد الله بن محمد الحجال","أحمد بن محمد بن أبي نصر البزنطي","محمد بن سنان","على بن الحكم","الحسين بن المختار"],[[1],[2,3,4,5],[6],[6],[6],[6],[]],False),
        U1+"323":(["محمد بن الحسن الصفار","محمد بن الحسين بن أبي الخطاب","أحمد بن محمد","أبيه","على بن أسباط","الحجال"],[[1,2],[3],[3],[4,5],[],[]],True),
        TH+"705":(["أبو محمد الواشی","عبد الله بن بکیر","غیره","أبی عبد الله"],[[3],[3],[3],[]],False),
        U1+"10":(["أحمد بن الحسن الميثمي","محمد بن إسماعيل بن الفضل الهاشمي"],[[1],[]],False),
        TH+"176":(["محمد بن أحمد","محمد بن عبد الله","أحمد بن الحسن بن علی بن عثمان","محمد بن أبی حمزه الثمالی","معاویه بن عمار الدهنی","أبی عبد الله"],[[1],[2],[3],[4],[5],[]],False)}
    MM="[\u064b-\u0655\u0670\u0640]*"
    AL={"ا":"[اأإآٱ]","أ":"[اأإآٱ]","إ":"[اأإآٱ]","ي":"[يیى]","ی":"[يیى]","ى":"[يیى]","ك":"[كک]","ک":"[كک]","ه":"[هةۀ]","ة":"[هةۀ]"}
    def let(w): return MM.join(AL.get(c,re.escape(c)) for c in w)+MM
    def spot(a,t,pos):
        m=re.compile(r"\s+".join(let(w) for w in t.split())).search(a,pos); return m.span() if m else None
    TRIM=re.compile(rf"\s+(?:{let('وأظن')}\S*|{let('وأراني')}|{let('أو')}|{let('و')}|{let('الذي')}|{let('بنحو')}|{let('ابي')}\s+{let('جعفر')}|{let('شيخ')}|{let('قال')}\S+\s.*)$")
    log=open("extended.txt","w")
    for r in R:
        if r["id"] not in want or r["id"]=="Uyun-akhbar-al-Rida-Volume-1-Saduq:260": continue
        a=TX[r["id"]];P=r["people"]; new=more(a,P[-1]["e"]); edges=None; unsure=False
        if r["id"] in JUMP and new:
            at=new[-1][1]
            for m in re.finditer(r"[^\s،,.:؛()\[\]\-–«»\"]+",a[at:at+160]):
                if N(m.group()) in SEP: new+=more(a,at+m.start()); break
        if r["id"] in BY:
            names,edges,unsure=BY[r["id"]]; new=[];at=P[-1]["e"]
            for t in names: q=spot(a,t,at); assert q,(r["id"],t); new.append((*q,"collective" if N(t)=="غيره" else "relative" if N(t)=="ابيه" else "name")); at=q[1]
        def cut(x):
            m=TRIM.search(a[x[0]:x[1]]) if x[2]=="name" and len(a[x[0]:x[1]].split())>2 else None
            return (x[0],x[0]+m.start(),x[2]) if m else x
        new=[cut(cut(x)) for x in new]
        if r["id"]=="Al-Khisal-Saduq:1110": new=[(new[0][0],a.index("رفع",new[0][0]),"name")]
        if not new: log.write(f"NONE | {r['id']} | {r['body'][:80]!r}\n"); continue
        k=len(P); 
        for s,e,kind in new: P.append({"k":kind,"s":s,"e":e,"t":a[s:e],"from":[{"t":a[s:e],"p":"","g":""}]})
        to=r["to"]; last=k-1
        givers={i for i,x in enumerate(to) if last in x}
        for i in range(k):
            if r["id"]==TH+"705": to[last]=[k,k+1,k+2]
            elif not to[i] and (i==last or givers and {j for j,x in enumerate(to) if i in x}==givers): to[i]=[k]
        to+=[[k+y for y in x] for x in edges] if edges else [[k+q+1] if q+1<len(new) else [] for q in range(len(new))]
        if edges and r["outcome"]=="straight" and any(len(x)>1 for x in edges) or r["id"]==TH+"705": r["outcome"]="branched"
        if unsure: r["outcome"]="unclear"; r["unclear"]=[k,k+1,k+2]
        r["body"]=a[P[-1]["e"]:P[-1]["e"]+260]; r["grown"]=len(new); n+=len(new)
        log.write(f"{r['id']} | {P[k-1]['t']} || "+" ← ".join(p["t"] for p in P[k:])+f" || {r['body'][:42]!r}\n")
    with open("m3.jsonl","w") as o:
        for r in R: o.write(json.dumps(r,ensure_ascii=False)+"\n")
    shutil.move("m3.jsonl","merged.jsonl"); print("men added",n)
