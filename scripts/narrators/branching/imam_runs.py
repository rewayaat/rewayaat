"""every chain that passes through the Imams: a father-to-son step that is unlinked, skipped or out of order"""
import pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); live=pickle.load(open("live_all.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); nz=lambda s:re.sub(r"\s+"," ",re.sub("[إأآٱ]","ا",M.sub("",s or "")).replace("ى","ي").replace("ی","ي").replace("ک","ك")).strip(" ،,:.")
FA={12:11,11:10,10:9,9:8,8:7,7:6,6:5,5:4,4:3,3:1,2:1,1:0}
IM=re.compile(r"^(ابي|ابيه|ابي عبد الله|ابي جعفر|ابي الحسن|جده|جدي|سيدي|الامام|السجاد|الباقر|الصادق)?( ?(علي|الحسين|الحسن|محمد|جعفر|موسي)( بن)? ?(علي|الحسين|محمد|جعفر|موسي|ابي طالب)?( بن (علي|الحسين|محمد|ابي طالب))?)?$")
num=lambda p:int(p["p"][1:]) if re.match(r"i\d",p.get("p") or "") else None
bk=lambda i:re.sub(r"(-Volume.*)?:.*","",i); C=defaultdict(list); tot=0
for i,d in live.items():
    P=d.get("chain_people") or []; N=[num(p) for p in P]; sh=d.get("chain_shape"); to=sh["to"] if sh and not sh.get("unclear") else [[a+1] if a+1<len(P) else [] for a in range(len(P))]
    if not any(n is not None for n in N): continue
    tot+=1
    for a,z in enumerate(to):
        for b in z:
            if b>=len(P): continue
            if N[a] is not None and N[b] is not None:
                if N[b]==N[a]: C["same Imam twice"].append((i,a,b))
                elif N[b]>N[a] : C["out of order"].append((i,a,b))
                elif N[a]>=3 and N[b] not in (FA[N[a]],0) and re.search(r"(^| )(ابي|ابيه)( |$)",nz(P[b]["t"])) : C["father skipped or wrong"].append((i,a,b))
            elif N[a] is not None and N[a]>=3 and not P[b].get("p"):
                t=nz(P[b]["t"])
                if re.match(r"(ابيه|ابي|والده)( |$)",t) and not re.search("ابائ",t): C["the Imam's father, unlinked"].append((i,a,b))
                elif re.match(r"(جده|جدي)( |$)",t): C["the Imam's grandfather, unlinked"].append((i,a,b))
                elif IM.match(t) and t not in("","محمد","علي"): C["an Imam-like name, unlinked"].append((i,a,b))
            elif N[a] is None and not P[a].get("p") and N[b] is not None and IM.match(nz(P[a]["t"])) and re.match("ابيه|ابي$|ابي ",nz(P[b]["t"])) and re.search("علي|الحسين|جعفر|موسي|محمد",nz(P[a]["t"])): C["Imam-like name before an Imam, unlinked"].append((i,a,b))
pickle.dump(dict(C),open("imam_runs.pkl","wb")); print("chains with an Imam",tot)
import random; random.seed(3)
for k,v in C.items():
    print("\n##",k,len(v),"steps in",len({x[0] for x in v}),"hadith",Counter(bk(x[0]) for x in v).most_common(7))
    for i,a,b in random.sample(v,min(9,len(v))): P=live[i]["chain_people"]; print("  ",i,a," < ".join((p.get("p") or "—")+" "+M.sub("",p["t"])[:30] for p in P[max(0,a-1):b+3]))
