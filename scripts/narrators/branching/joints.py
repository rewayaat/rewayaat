import json,re,random
from settle import N
from collections import defaultdict,Counter
F={}
for l in open("final.jsonl"):
    d=json.loads(l)
    if d.get("chain_shape") and not d["chain_shape"]["unclear"]: F[d["id"]]=d
A={}
for l in open("prod.jsonl"):
    d=json.loads(l)
    if d["id"] in F: A[d["id"]]=d["arabic"]
B=defaultdict(list);n=Counter()
for i,d in F.items():
    P=d["chain_people"];to=d["chain_shape"]["to"];a=A[i]
    sep=[None]+[N(re.sub(r"\([^)]*\)|[^\u0621-\u0655\s]"," ",a[P[j-1]["e"]:P[j]["s"]])).strip() for j in range(1,len(P))]
    into=defaultdict(set)
    for x,t in enumerate(to):
        for y in t: into[y].add(x)
    n["chains"]+=1
    for j in range(1,len(P)):
        s=sep[j]; k=P[j-1].get("k")
        if re.fullmatch(r"(?:جميعا |كلاهما |كلهم )?(?:عن|قال حدثنا|حدثنا|حدثني|قال حدثني|اخبرنا|قال اخبرنا)",s):
            n["«from»"]+=1
            if j-1 not in into[j]: B["«from», but not from the man before"].append((i,j))
        elif s=="و":
            n["«and»"]+=1
            if j-1 in into[j]: B["«and», but drawn as from the man before"].append((i,j))
            elif into[j]!=into[j-1] and into[j]: B["«and», with other givers than the man before"].append((i,j))
        if not into[j] and s not in("و",) and not re.search(r"و",s): B["starts a route with no «and»"].append((i,j))
print(n); random.seed(3)
def show(i,j):
    P=F[i]["chain_people"]; to=F[i]["chain_shape"]["to"]
    print("  ",i,"#%d"%j,"«"+P[j]["t"]+"»",to); print("      ",A[i][:P[-1]["e"]+3].replace("\n"," ")[:420])
for k,v in B.items(): print("==",k,len(v),"in",len({x[0] for x in v})); [show(*x) for x in random.sample(v,min(6,len(v)))]
json.dump(B,open("joints.json","w"))
