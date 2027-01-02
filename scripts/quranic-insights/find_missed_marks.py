"""verse words and verse numbers printed in a narration that no mark covers, with context to judge them by"""
import json,pickle,re
from collections import defaultdict,Counter
from multiprocessing import Pool
T,Q,V=pickle.load(open("vc.pkl","rb"))
O=json.load(open("/mnt/share/rewayaat-backup/tmp/qlight-v2-tahdhib/link_overrides.json")); blocked=defaultdict(set)
for k,o in O.items():
    if o.get("decision")=="block" or o.get("also_block"): h,v=k.rsplit("|",1); blocked[h].add(v)
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200b-\u200f]")
def norm(s): 
    s=re.sub("[إأآٱ]","ا",M.sub("",s)).translate(str.maketrans("ىیکةؤئ","ييكهوي")).replace("ء",""); return s
def toks(s):
    o=[]
    for m in re.finditer(r"[\u0621-\u065f\u0670-\u06ed]+",s or ""):
        w=norm(m[0])
        if re.fullmatch("[\u0621-\u064a]+",w or "-"): o.append((w[0]+w[1:].replace("ا",""),m.start(),m.end()))
    return o
def keys(q):
    o=set()
    for t in [q.get("target") or q.get("verse_key") or ""]+list(q.get("also") or []):
        m=re.match(r"(\d+):(\d+)(?:-(\d+))?$",t)
        if m: o|={f"{m[1]}:{a}" for a in range(int(m[2]),int(m[3] or m[2])+1)}
    return o
N=5; G=defaultdict(set)
for k,v in V.items():
    w=[t[0] for t in toks(v["text_arabic"])]
    for a in range(len(w)-N+1): G[tuple(w[a:a+N])].add(k)
STOCK=[" ".join(t[0] for t in toks(x)) for x in ["على كل شيء قدير","لا إله إلا هو","لا إله إلا أنت","لا إله إلا أنا","بسم الله الرحمن الرحيم","كان يؤمن بالله واليوم الآخر","يؤمن بالله واليوم الآخر","إنا لله وإنا إليه راجعون","ما شاء الله لا قوة إلا بالله","والملائكة والناس أجمعين"]]
def ar(i):
    d=T[i]; x=d.get("arabic") or ""; t=toks(x); w=[a[0] for a in t]; qs=(Q.get(i) or {}).get("quotes") or []; ak=set().union(*[keys(q) for q in qs]) if qs else set()
    qn=[" ".join(y[0] for y in toks(q["text"])) for q in qs if q["field"]=="arabic"]; a=0; out=[]
    while a<=len(w)-N:
        ks=G.get(tuple(w[a:a+N]))
        if not ks: a+=1; continue
        b=a+N
        while b<len(w) and (n:=ks&G.get(tuple(w[b-N+1:b+1]),set())): ks=n; b+=1
        ws=" ".join(w[a:b]); s,e=t[a][1],t[b-1][2]
        rest=ws
        for f in STOCK: rest=rest.replace(f,"")
        if not(ks&ak) and not any(y and (y in ws or ws in y) for y in qn) and len(rest.split())>=3 and not(ks&blocked[i]):
            out.append(dict(id=i,field="arabic",keys=sorted(ks)[:6],start=s,end=e,text=x[s:e],before=x[max(0,s-90):s],after=x[e:e+60]))
        a=b
    return out
C=re.compile(r"(?<![\d/:.])(\d{1,3}):\s?(\d{1,3})(?:\s?[-–]\s?(\d{1,3}))?(?![\d/:])")
def en(i):
    x=T[i].get("english") or ""; qs=[q for q in (Q.get(i) or {}).get("quotes") or [] if q["field"]=="english"]; out=[]
    for m in C.finditer(x):
        k=f"{m[1]}:{m[2]}"
        if k in V and not any(q["start"]<m.end() and m.start()<q["end"]+0 and q.get("shown") for q in qs):
            if any(k in re.sub(r":\s",":",q["text"]) for q in qs): continue
            out.append(dict(id=i,field="english",keys=[k],start=m.start(),end=m.end(),text=m[0],blocked=k in blocked[i],hid=any(q["start"]<m.end() and m.start()<q["end"] for q in qs),before=x[max(0,m.start()-230):m.start()],after=x[m.end():m.end()+30]))
    return out
if __name__=="__main__":
    ids=sorted(T)
    with Pool(4) as p: A=[y for r in p.imap(ar,ids,500) for y in r]
    E=[y for i in ids for y in en(i)]
    json.dump((A,E),open("miss.json","w"),ensure_ascii=False); print("arabic",len(A),len({x["id"] for x in A}),"english",len(E),len({x["id"] for x in E}),"blocked on purpose",sum(x["blocked"] for x in E),"hidden",sum(x["hid"] for x in E))
    f=open("ar.txt","w")
    for n,x in enumerate(A): print(f"{n}|{x['id'].replace('Volume-','')}|{x['keys'][0]}{'+' if len(x['keys'])>1 else ''}|…{M.sub('',x['before'][-75:])}«{M.sub('',x['text'])}»{M.sub('',x['after'][:25])}".replace("\n"," "),file=f)
    for n,x in enumerate(E): print(n,x["id"],x["keys"][0],"BLOCK" if x["blocked"] else "","HID" if x["hid"] else "","…"+x["before"][-110:].replace("\n"," ")+"["+x["text"]+"]")
