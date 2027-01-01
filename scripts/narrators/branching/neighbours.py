"""every link in settled.json against the live links of the same name beside the same neighbours"""
import json,re
from collections import Counter,defaultdict
V=re.compile("[\u064b-\u0655\u0670\u0640]")
def f(t):
    t=V.sub("",t or ""); t=re.sub("[أإآٱ]","ا",t); t=t.replace("ى","ي").replace("ی","ي").replace("ک","ك").replace("ة","ه")
    t=re.sub(r"[^ء-ي ]"," ",t); w=t.split(); w=[x for x in w if x]
    if w: w[0]={"ابي":"ابو","ابا":"ابو","اخيه":"اخوه"}.get(w[0],w[0])
    return " ".join(w)
D={}
for n in("prod.jsonl","final.jsonl"):
    for l in open(n):
        d=json.loads(l); D.setdefault(d["id"],{}).update({k:d.get(k) for k in("chain_people",)})
two=defaultdict(Counter);up=defaultdict(Counter);dn=defaultdict(Counter);one=defaultdict(Counter)
def key(p): return p.get("p") or f(p["t"])
for i,d in D.items():
    P=d.get("chain_people") or []
    P=json.loads(P) if isinstance(P,str) else P
    for a,p in enumerate(P):
        x=f(p["t"]); q=p.get("p") or ("?" if p.get("c") or p.get("o")=="several" else "-")
        u=key(P[a-1]) if a else "^"; n=key(P[a+1]) if a+1<len(P) else "$"
        two[u,x,n][q]+=1; up[u,x][q]+=1; dn[x,n][q]+=1; one[x][q]+=1
if __name__=="__main__":
    S=json.load(open("settled.json")); S=S if isinstance(S,list) else list(S.values())
    nm={p["p"]:p["n"] for x in S for p in x["steps"] if p["p"]}
    c=Counter()
    for x in S:
        st=x["steps"]
        for a,p in enumerate(st):
            if p["k"] in("relative","backref_man","collective"): c["skip kind"]+=1; continue
            t=f(p["t"]); u=key(st[a-1]) if a else "^"; n=key(st[a+1]) if a+1<len(st) else "$"; me=p["p"] or "-"
            for nme,C in(("both",two[u,t,n]),("down",dn[t,n]),("up",up[u,t])):
                k=Counter({q:m for q,m in C.items()})
                if sum(k.values())>=2 : break
            else: c["no live neighbour evidence"]+=1; continue
            best,m=k.most_common(1)[0]
            if best==me or (me=="-" and best=="?"): c["agrees "+nme]+=1; continue
            c["differs"]+=1
            print(f"{x['id']:45}{nme:5} {st[a-1]['t'] if a else '^'} < [{p['t']}] < {st[a+1]['t'] if a+1<len(st) else '$'} | ours {me} {p['n'] or ''} | live {dict(k.most_common(3))} {nm.get(best,'')}")
    print(c)
