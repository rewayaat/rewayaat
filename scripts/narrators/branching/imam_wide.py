import pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); live=pickle.load(open("live_all.pkl","rb")); C=pickle.load(open("imam_runs.pkl","rb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); nz=lambda s:re.sub(r"\s+"," ",re.sub("[إأآٱ]","ا",M.sub("",s or "")).replace("ى","ي").replace("ی","ي").replace("ک","ك")).strip(" ،,:.")
key=lambda t:re.sub(r"^(ابا|ابو) ","ابي ",re.sub(r"\bابن\b","بن",re.sub(r"\W+"," ",nz(t)))).strip(); bk=lambda i:re.sub(r"(-Volume.*)?:.*","",i); isim=lambda p:bool(re.match(r"i\d",p.get("p") or ""))
F=defaultdict(Counter)
for d in live.values():
    for p in d.get("chain_people") or []: F[key(p["t"])][p["p"] if isim(p) else ("other" if p.get("p") else "—")]+=1
W=[]
for i,d in live.items():
    P=d.get("chain_people") or []
    for a,p in enumerate(P):
        f=F[key(p["t"])]; im=sum(v for k,v in f.items() if k[0]=="i")
        if not p.get("p") and im>=5 and im>=.6*(im+f["other"]) and key(p["t"]) not in("ابيه","ابي","جده","ابايه"): W.append((i,a))
print("unlinked though the same words are an Imam elsewhere:",len(W),"in",len({x[0] for x in W}),Counter(bk(x[0]) for x in W).most_common(12)); print(Counter(key(live[i]["chain_people"][a]["t"]) for i,a in W).most_common(45))
show=lambda i,a,w=2:" < ".join((p.get("p") or "—")+" "+M.sub("",p["t"])[:34] for p in live[i]["chain_people"][max(0,a-w):a+w+1])
import random; random.seed(4)
for i,a in random.sample(W,min(25,len(W))): print("  ",i,a,show(i,a))
pickle.dump(W,open("imam_wide.pkl","wb"))
for k in("father skipped or wrong","the Imam's father, unlinked","Imam-like name before an Imam, unlinked","an Imam-like name, unlinked"):
    print("\n##",k)
    for i,a,b in C[k]: print(" ",i.replace("-Volume-"," ").replace("-Saduq","").replace("-Tusi",""),a,show(i,a,2))
