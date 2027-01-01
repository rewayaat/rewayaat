import json,re
from collections import Counter,defaultdict
V=re.compile("[\u064b-\u0655\u0670\u0640\u06d6-\u06ed]")
def N(s):
    s=re.sub(r"\s+"," ",re.sub("[أإآٱ]","ا",V.sub("",s)).replace("ى","ي").replace("ی","ي").replace("ک","ك").replace("ة","ه")).strip(" ،,.:؛()[]-")
    s=re.sub(r"عبدالله","عبد الله",s); s=re.sub(r"عبدالرحمن","عبد الرحمن",s)
    return re.sub(r"(^| )اب[او](?= )",r"\1ابي",s)
R=[json.loads(l) for l in open("merged.jsonl")]
def ends(r):
    P=r["people"];up=defaultdict(set);dn=defaultdict(set)
    for i,t in enumerate(r["to"] or []):
        for j in t:
            if i<len(P) and j<len(P): up[i].add(P[j].get("p") or "~"+N(P[j]["t"])); dn[j].add(P[i].get("p") or "~"+N(P[i]["t"]))
    return up,dn
both=defaultdict(Counter);U=defaultdict(Counter);D=defaultdict(Counter);bk=defaultdict(set)
rows=[]
for r in R:
    up,dn=ends(r); B=r["id"].split(":")[0].split("-Volume")[0]
    for i,p in enumerate(r["people"]):
        t=N(p["t"])
        if p.get("k") not in("name","relative",None,"imam") or t in("ابيه","عنه","وعنه","جده","اخيه","ابي","عمه","احدهما","غيره"): continue
        rows.append((r,i,p,t,up[i],dn[i]))
        if p.get("p"):
            for u in up[i]:
                U[t,u][p["p"]]+=1
                for d in dn[i]: both[t,u,d][p["p"]]+=1
            for d in dn[i]: D[t,d][p["p"]]+=1
def say(t,up,dn,mine=None):
    """the one man this name is, between these two, wherever else it is settled"""
    def one(C):
        C=Counter(C)
        if mine: C[mine]-=1; C+=Counter()
        return C
    a=Counter();b=Counter();c=Counter()
    for u in up:
        b+=one(U.get((t,u),{}))
        for d in dn: a+=one(both.get((t,u,d),{}))
    for d in dn: c+=one(D.get((t,d),{}))
    top=lambda C:(C.most_common(1)[0][0],C.most_common(1)[0][1],sum(C.values())) if C else (None,0,0)
    return top(a),top(b),top(c)
def rule(t,up,dn,mine=None):
    a,b,c=say(t,up,dn,mine)
    if a[1]>=2 and a[1]==a[2]: return "both sides",a[0],a[1]
    if b[0] and b[0]==c[0] and b[1]==b[2] and c[1]==c[2] and b[1]>=2 and c[1]>=2: return "each side apart",b[0],min(b[1],c[1])
    if b[1]==b[2]>=8: return "his teacher",b[0],b[1]
    if c[1]==c[2]>=8: return "his student",c[0],c[1]
    return None
if __name__=="__main__":
    import random; random.seed(3)
    known=[x for x in rows if x[2].get("p") and not x[2]["p"].startswith("i")]
    ok=Counter();no=Counter();wrong=[]
    for r,i,p,t,up,dn in random.sample(known,40000):
        g=rule(t,up,dn,p["p"])
        if g: (ok if g[1]==p["p"] else no)[g[0]]+=1
        if g and g[1]!=p["p"]: wrong.append((r["id"],p["t"],p["p"],g))
    for k in ok: print(k,"right",ok[k],"wrong",no[k],"%.2f%%"%(100*ok[k]/(ok[k]+no[k])))
    print("sample wrong",*random.sample(wrong,min(12,len(wrong))),sep="\n  ")
    got=defaultdict(list);n=Counter()
    for r,i,p,t,up,dn in rows:
        if p.get("p"): continue
        k="several" if p.get("c") else "cut" if p.get("from") else "new" if "o" not in p else "none"; n[k]+=1
        g=rule(t,up,dn)
        if g: got[k,g[0], (not p.get("c")) or g[1] in {x["p"] for x in p["c"]}].append((r["id"],p["t"],g[1],g[2]))
    print("open",n)
    for k in sorted(got,key=str): print(k,len(got[k]),"names",len({N(x[1]) for x in got[k]}),Counter(N(x[1]) for x in got[k]).most_common(9))
