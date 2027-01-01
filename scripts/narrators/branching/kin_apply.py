"""answers.json + owners.json + readings of wrong live links -> kin_final.jsonl (every hadith that differs from what is live now)"""
import json,re,copy
from collections import Counter,defaultdict
from repairs_state import BASE
from relatives import f,P
T={k:dict(v) for k,v in BASE.items()}
for l in open("release.jsonl"): d=json.loads(l); T[d["id"]].update(d)
LIVE={}; n=Counter(); LOG=defaultdict(list)
IMSLUG={}
for d in T.values():
    for l in d.get("chain_links") or []:
        if l["p"][0]=="i": IMSLUG[l["p"]]=l["g"]
def get(i):
    if i not in LIVE: LIVE[i]=copy.deepcopy(T[i]); T[i]=copy.deepcopy(T[i])
    return T[i]
def steps(d,c): return d["chain_people"] if c==0 else d["chain_more"][c-1]["people"]
def put(i,c,x,pid,why,basis="chosen"):
    d=get(i); p=steps(d,c)[x]; old=p.get("p") or ""
    if old==pid: return
    g=IMSLUG[pid] if pid[0]=="i" else P[pid]["slug"]
    if pid[0]=="n": assert P[pid].get("names_ar") or P[pid].get("display_ar"),pid
    p["p"]=pid; p["g"]=g; p["o"]=basis; p.pop("c",None); p.pop("a",None)
    if p.get("k")!="relative": p["k"]="imam" if pid[0]=="i" else ("name" if p.get("k")=="imam" else p.get("k"))
    L=[l for l in d.get("chain_links") or [] if not(l["s"]==p["s"])]; assert not any(l["s"]<p["e"] and p["s"]<l["e"] for l in L),(i,p)
    L.append({"p":pid,"s":p["s"],"t":p["t"],"e":p["e"],"g":g}); d["chain_links"]=sorted(L,key=lambda l:l["s"])
    n[why+(" (was another)" if old else "")]+=1; LOG[i].append([p["t"],old,pid,why])
def drop(i,c,x,why):
    d=get(i); p=steps(d,c)[x]; d["chain_links"]=[l for l in d["chain_links"] if l["s"]!=p["s"]]; p["p"]="";p["g"]="";p["o"]="none"; n[why]+=1; LOG[i].append([p["t"],"x","",why])
REL={"F":"father","G":"grandfather","B":"brother","U":"uncle","MU":"uncle","M":"mother","AU":"aunt","GM":"grandmother"}
import vague2; R={(r["id"],r["c"],r["x"]):r for r in json.load(open("vague2.json"))}
for i,c,x,pid,how,note in json.load(open("owners4.json")): put(i,c,x,pid,"the man he belongs to")
for i,c,x,pid,how,note in json.load(open("answers4.json")): put(i,c,x,pid,REL[R[i,c,x]["rel"]])
# al-Khoei, «أبو جعفر» (Mu`jam, the kunyas): in this layer he is Ahmad b. Muhammad b. `Isa, as al-Hurr says
G=json.load(open("repairs_log.json"))
for i,w in G.items():
    if any("may be, from al-Khoei" in z for z in w):
        for c in range(1+len(T[i].get("chain_more") or [])):
            for x,p in enumerate(steps(T[i],c)):
                if p.get("o")=="several" and re.match(r"ابي? جعفر$|ابي جعفر$",f(p["t"])) and p.get("c"): put(i,c,x,"n000220","Abu Jafar, by al-Khoei's ruling")
# readings of links already live
def to_of(Q,sh): return sh["to"] if sh else [[x+1] if x+1<len(Q) else [] for x in range(len(Q))]
for i in list(T):
    d=T[i]
    for c,(Q,sh) in enumerate([(d.get("chain_people") or [],d.get("chain_shape"))]+[(e["people"],e.get("shape")) for e in d.get("chain_more") or []]):
        to=to_of(Q,sh)
        for y,p in enumerate(Q):
            if p.get("p") in("n032040","n009258"):          # Bunan, brother of Ahmad b. M. b. Isa al-Ashari
                for x in to[y]:
                    if f(Q[x]["t"]) in("ابيه","ابي") and Q[x].get("p")!="n035674": put(i,c,x,"n035674","father")
            a=f(p["t"])
            nx=lambda y:to[y][0] if len(to[y])==1 else None
            if p.get("p")=="n001101" and a=="موسي بن جعفر" and nx(y) is not None and re.match("ابيه",f(Q[nx(y)]["t"])):
                x=nx(y); z=nx(x)
                if z is not None and re.match("ابائه|جده|ابيه",f(Q[z]["t"])):
                    put(i,c,y,"i07","the Imam, linked as another man"); put(i,c,x,"i06","father")
                    if f(Q[z]["t"]).startswith("جده"): put(i,c,z,"i05","grandfather")
                    elif f(Q[z]["t"])=="ابيه": put(i,c,z,"i05","father")
            if p.get("p")=="n000923" and a=="محمد بن الحسين" and nx(y) is not None and f(Q[nx(y)]["t"])=="ابيه" and nx(nx(y)) is not None and f(Q[nx(nx(y))]["t"])=="جده":
                x=nx(y); z=nx(x); put(i,c,y,"n012477","a grandson of Imam al-Sajjad, linked as Ibn Abi al-Khattab"); put(i,c,x,"n006857","father"); put(i,c,z,"i04","grandfather")
                if nx(z) is not None and f(Q[nx(z)]["t"])=="ابيه": put(i,c,nx(z),"i03","father")
for i,c,x,pid,how,note in json.load(open("answers4.json")):        # «`Isa b. `Abd Allah, from his father, from his grandfather» is al-`Umari, not al-Ash`ari
    if pid=="n009718":
        Q=steps(T[i],c)
        if x and Q[x-1].get("p")=="n000832": put(i,c,x-1,"n000826","Isa al-Umari, linked as al-Ashari")
for i in("Al-Khisal-Saduq:157","Maani-al-Akhbar-Saduq:604"):       # Zayn al-`Abidin's father, linked as Ibn Abi al-Khattab's
    Q=steps(T[i],0)
    for x in range(1,len(Q)):
        if Q[x].get("p")=="n002396" and "الحسين" in f(Q[x]["t"]) and "علي" in f(Q[x-1]["t"]): put(i,0,x,"i03","father"); put(i,0,x-1,"i04","father")
def find(i,w): return next(x for x,p in enumerate(T[i]["chain_people"]) if f(p["t"]).startswith(w))
i="Tahdhib-al-Ahkam-Volume-1-Tusi:476"; x=find(i,"احمد"); assert T[i]["chain_people"][x]["p"]=="n000220"; put(i,0,x,"n000216","Ahmad b. al-Hasan b. Faddal, linked as Ahmad b. M. b. Isa"); put(i,0,next(k for k,p in enumerate(T[i]["chain_people"]) if f(p["t"]).startswith("ابيهما")),"n000085","father")
i="Tahdhib-al-Ahkam-Volume-1-Tusi:374"; x=find(i,"احمد بن محمد"); print(i,[(f(p["t"]),p["p"]) for p in T[i]["chain_people"]][:6]); put(i,0,x,"n031678","Ibn al-Walid's son, linked as Ahmad b. M. b. Isa"); put(i,0,find(i,"ابيه محمد"),"n001068","father")
# live_kin.py: every relative already linked, tried against the man's line and dates; each of these read
for a,rel,b,v in json.load(open("live_kin.json")):
    for i,c,x in v:
        if (a,rel,b)==("n000706","B","n004812"): put(i,c,x,"n077555","Ali b. Ibrahim's brother, linked as a companion of al-Sadiq")
        if b=="n027489" and i=="Al-Kafi-Volume-5-Kulayni:334": put(i,c,x,"n066694","father")
        if (a,rel,b)==("n000653","F","n034702"): drop(i,c,x,"al-Arzami's father linked as a man of al-Hadi's time, now unlinked")
        if (a,rel,b)==("n007005","G","n011067"): drop(i,c,x,"a grandfather linked as a companion of al-Sadiq, now unlinked")
        if (a,rel,b)==("n011576","B","n009356"): drop(i,c,x-1,"al-Qasim b. Muslim linked as an earlier man, now unlinked")
        if (a,rel,b)==("n000130","F","n000741"): put(i,c,x-1,"n006680","al-Husayn b. Ali b. Yaqtin, linked as Ibn Ulwan")
for i,c,x,pid,how,note in json.load(open("answers4.json")):
    if pid=="n004812": put(i,c,x,"n077555","Ali b. Ibrahim's brother, linked as a companion of al-Sadiq")
i="Uyun-akhbar-al-Rida-Volume-2-Saduq:234"          # the Prophet speaks to `Ali: al-Hasan b. `Ali, from his father `Ali b. Abi Talib
for x,p in enumerate(steps(get(i),0)):
    if p.get("p")=="i11": put(i,0,x,"i02","reading")
    elif p.get("p")=="i10": put(i,0,x,"i01","reading")
for i in("Al-Kafi-Volume-1-Kulayni:888","Thawab-al-Amal-wa-iqab-al-Amal-Saduq:484"):
  d=get(i); by=next(k for k in(1,-1) if d["arabic"][d["chain_people"][0]["s"]+k:d["chain_people"][0]["e"]+k]==d["chain_people"][0]["t"])
  for p in d["chain_people"]+d["chain_links"]:
    if d["arabic"][p["s"]:p["e"]]!=p["t"]: p["s"]+=by; p["e"]+=by
  if d.get("chain_shape"): d["chain_shape"]["at"]=[p["s"] for p in d["chain_people"]]
  LOG[i].append(["positions off by one","","",""])
out=0; F=Counter()
KEYS=("chain_people","chain_links","chain_shape","chain_more")
with open("all_final.kin.jsonl","w") as w:
    for i in LIVE:
        d=T[i]
        if all(d.get(k)==LIVE[i].get(k) for k in KEYS): continue
        out+=1; L={l["s"]:l["p"] for l in d["chain_links"]}
        for c in range(1+len(d.get("chain_more") or [])):
            for p in steps(d,c):
                if d["arabic"][p["s"]:p["e"]]!=p["t"]: F["text"]+=1
                if p.get("p") and L.get(p["s"])!=p["p"]: F["step without its link"]+=1; print("step without link",i,p["t"])
        w.write(json.dumps({"id":i,**{k:d.get(k) for k in KEYS}},ensure_ascii=False)+"\n")
json.dump(LOG,open("kin_log.json","w"),ensure_ascii=False)
print(out,"hadith"); [print("  ",v,k) for k,v in n.most_common()]; print("faults",F)
