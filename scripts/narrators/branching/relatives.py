"""who «أبيه», «جده»… is: by the line the rijal books (or the chain itself) give the man he belongs to"""
import json,re,urllib.request as q
from collections import Counter,defaultdict
from repairs_state import BASE
S=re.compile("[\u064b-\u0655\u0670\u0640\u06d6-\u06ed]")
def f(t): 
    t=S.sub("",t or ""); t=re.sub("[أإآٱ]","ا",t).replace("ی","ي").replace("ى","ي").replace("ة","ه").replace("ک","ك")
    return " ".join(re.sub(r"[^\w\s]"," ",t).split())
def line(t):
    """«فلان بن فلان بن فلان النسبة» -> its parts"""
    t=f(t); t=re.sub(r"(?<=\s)ابن(?=\s)","بن",t); t=re.sub(r"^(ابو|ابي|ابا)\s+\S+(?:\s+الله|\s+الرحمن)?\s+(?=\S+\s+(?:\S+\s+)?بن\s)","",t)
    return [x.strip() for x in re.split(r"\sبن\s",t)]
P={}
for l in open("people2.jsonl"): d=json.loads(l); P[d["person_id"]]=d
def short(x):   # a last part sheds its nisbas
    w=x.split()
    if w[:1] in(["عبد"],["ابي"],["ابو"]): return " ".join(w[:2])
    return w[0] if w else ""
NAME=defaultdict(set)
for i,d in P.items():
    for n in {d.get("display_ar"),d.get("nasab_ar"),*(d.get("names_ar") or [])}:
        if not n: continue
        L=line(n)
        for k in range(1,len(L)+1): NAME[tuple(short(x) for x in L[:k])].add(i)
def lines(pid,t):
    d=P.get(pid) or {}; o=[]
    for n in [t,d.get("display_ar"),d.get("nasab_ar"),*(d.get("names_ar") or [])]:
        if n:
            L=line(n)
            if len(L)>1 and L[0].split()[:1] not in(["ابن"],) : o.append([short(x) for x in L])
    first=Counter(short(line(d.get("display_ar") or t)[0]) for _ in[0]).most_common(1)[0][0]
    o=[x for x in o if x[0]==first]; o.sort(key=len,reverse=True); return o
SON=defaultdict(set)       # pid -> those the books list among his students / teachers
TEACH=defaultdict(set)
for i,d in P.items():
    for k in("chain_to","narrated_to"):
        for x in d.get(k) or []:
            if x.get("person_id"): SON[i].add(x["person_id"]); TEACH[x["person_id"]].add(i)
    for k in("chain_from","narrated_from"):
        for x in d.get(k) or []:
            if x.get("person_id"): TEACH[i].add(x["person_id"]); SON[x["person_id"]].add(i)
def ancestor(pid,t,up):
    """-> (his name from the line, pages that bear it, pages that also have the man among their students)"""
    L=lines(pid,t)
    if not L or len(L[0])<=up: return None,[],[]
    top=L[0]; agree=[x for x in L if len(x)>up and x[:up+1]!=top[:up+1]]
    if agree: return "CLASH "+" بن ".join(top)+" / "+" بن ".join(agree[0]),[],[]
    a=tuple(top[up:]); c=set()
    for k in range(len(a),0,-1):
        c={x for x in NAME.get(a[:k],()) if x!=pid}
        if c: break
    return " بن ".join(a),sorted(c),[x for x in sorted(c) if pid in SON[x]],k
