"""«وعنه» in al-Ṭūsī's two books: the man who opens the chain before -> anhu_back.pkl; measured on those already settled"""
import pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); L=pickle.load(open("live_all.pkl","rb")); ob=pickle.load(open("open_back.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); pl=lambda s:re.sub(r"\s+"," ",M.sub("",s)).strip()
PTR=re.compile(r"^(و ?)?عنه( |$)"); OPEN=re.compile(r"^[\W\d_]*(و ?)?عنه عن ")
by=defaultdict(list)
for i in T:
    if i.startswith(("Tahdhib","Al-Istibsar")): by[i.rsplit(":",1)[0]].append(i)
num=lambda i:int(re.match(r"\d+",i.rsplit(":",1)[1])[0])
head={}; OUT={}; val=Counter(); diff=[]; why=Counter()
ptr=lambda i:bool(OPEN.match(pl(T[i]["arabic"])[:60]))
for v,ids in by.items():
    ids.sort(key=num); H=None
    for n,i in enumerate(ids):
        P=(L.get(i) or {}).get("chain_people") or []; f=P[0] if P else None
        if ptr(i):
            own=f if f and PTR.match(pl(f["t"])) and f.get("p") else None
            if H:
                if own: val["agree" if own["p"]==H[0] else "differ"]+=1; 
                if own and own["p"]!=H[0]: diff.append((i,own["p"],H))
                if not own: OUT[i]=H; why["rule gives a man"]+=1
            elif not own: why["the chain before has no clear opener"]+=1
            if own: H=(own["p"],own["g"],H[2] if H and H[0]==own["p"] else pl(f["t"]),H[3] if H and H[0]==own["p"] else i)
            continue                                   # a run of «وعنه» keeps its man
        t=pl(T[i]["arabic"])
        if not f: 
            if re.search("بهذا الاسناد|بهذا الإسناد",t[:30]): H=None
            continue
        if re.match(r"^[\W\d_]*(و ?)?(بهذا|بالإسناد|بالاسناد|أخبرني|أخبرنا|ما أخبرني)",t): H=("full",None,None,i); H=None; continue
        H=(f["p"],f["g"],pl(f["t"]),i) if f.get("p") else None
print("already settled:",val,"| open:",why)
c=Counter((o,h[0]) for _,o,h in diff); print(c.most_common(8))
for i,o,h in diff[:12]: print(i,"stored",o,"rule",h[0],h[2],h[3].rsplit(":",1)[1],"|",pl(T[i]["arabic"])[:80])
print(Counter(h[2] for h in OUT.values()).most_common(25)); print(Counter(i.split("-Volume")[0] for i in OUT))
pickle.dump(OUT,open("anhu_back.pkl","wb"))
