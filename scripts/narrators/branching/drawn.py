"""Reads each tree back out of the page and compares every line in it with the stored chain. drawn.py SHARD OF"""
import json,sys,random,urllib.request as u,urllib.parse as q
from collections import Counter
from concurrent.futures import ThreadPoolExecutor as TP
from lxml import html
ES="http://localhost:9202/rewayaat_hadith_branching_preview"; K,N=int(sys.argv[1]),int(sys.argv[2])
def post(p,b): return json.loads(u.urlopen(u.Request(p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=60).read())
def docs():
    r=post(ES+"/_search?scroll=2m",{"size":2000,"slice":{"id":K,"max":N},"_source":["chain_people","chain_shape","chain_more","chain_supplied"]})
    while r["hits"]["hits"]:
        for h in r["hits"]["hits"]: yield h["_id"],h["_source"]
        r=post("http://localhost:9202/_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
def cls(e): return (e.get("class") or "").split()
def node(li):
    a=[x for x in li.iter() if isinstance(x.tag,str) and "rijal-node__ar" in cls(x)]
    return a[0].text_content().strip() if a else None
def line(ol,E,V,over=False):
    """draws the edges of one line of the page, top first; gives its tops and bottoms"""
    top=None; low=set(); above=over
    for li in ol:
        if li.tag!="li": continue
        fr=[x for x in li if "rijal-supplied" in cls(x)]
        if "rijal-fork" in cls(li):
            arms=[a for o in li if "rijal-fork__arms" in cls(o) for a in o]; t=set(); b=set(); meets="is-meeting" in cls(li)
            if len(arms)<2: E.add(("!","one arm"))
            for a in arms:
                x,y=line(a[0],E,V,meets); t|=x; b|=y
            if above and not meets: E.add(("!","not joined above"))
            if meets and not above: E.add(("!","joined to nothing"))
        elif fr:
            t,b=line([o for o in fr[0] if o.tag=="ol"][0],E,V,above)
        else:
            n=node(li)
            if n is None: above=True; continue
            V[n]+=1; t=b={n}
        E|={(x,y) for x in low for y in t}
        if top is None: top=t
        low=b; above=True
    return top or set(),low
def graph(P,to,same):
    """(lower man, the man he took from) as the page words them, turned to (upper, lower)"""
    w=lambda i:" ".join(P[i]["t"].split())
    raw={(w(y),w(x)) for x,z in enumerate(to) for y in z}; keep=list(range(len(P)))
    for g in same:
        for y in g: keep[y]=min(g)
    one={(w(keep[y]),w(keep[x])) for x,z in enumerate(to) for y in z if keep[x]!=keep[y]}
    return (raw,{w(i) for i in range(len(P))}),(one,{w(keep[i]) for i in range(len(P))})
def own(P,sh): return (sh["to"],sh.get("same") or []) if sh else ([[i+1] if i+1<len(P) else [] for i in range(len(P))],[])
def want(d):
    out=[]; P=d["chain_people"]; sh=d.get("chain_shape")
    if sh and sh.get("unclear"): out.append(None)
    else:
        to,same=own(P,sh); A=[]; T=[]; S=[]; before=sum(len(r["people"]) for r in d.get("chain_supplied") or [])
        for r in d.get("chain_supplied") or []:
            s=len(A); n=len(r["people"]); A+=r["people"]; T+=[[before+r["at"] if y==n else s+y for y in z] for z in r["to"]]; S+=[[s+y for y in g] for g in r.get("same") or []]
        out.append(graph(A+P,T+[[before+y for y in z] for z in to],S+[[before+y for y in g] for g in same]))
    for m in d.get("chain_more") or []:
        s=m.get("shape"); out.append(None if s and s.get("unclear") else graph(m["people"],*own(m["people"],s)))
    return out
def look(x):
    i,d=x
    try: t=html.fromstring(u.urlopen("http://localhost:8092/hadith/"+q.quote(i,safe=":")+"/rijal",timeout=40).read().decode())
    except Exception as e: return "failed "+str(e)[:30],i,""
    W=want(d); D=[ol for ol in t.iter("ol") if "rijal-tree__line" in cls(ol) and not any("rijal-tree__line" in cls(a) for a in ol.iterancestors())]
    W1=[w for w in W if w]
    if len(W1)!=len(D): return "trees %d of %d"%(len(D),len(W1)),i,""
    for w,ol in zip(W1,D):
        E=set(); V=Counter(); line(ol,E,V); got=({(" ".join(a.split())," ".join(b.split())) for a,b in E},{" ".join(v.split()) for v in V})
        if got not in w:
            g=min(w,key=lambda z:len(z[0]^got[0])); return "differs",i,(sorted(g[0]-got[0])[:3],sorted(got[0]-g[0])[:3],sorted(g[1]^got[1])[:3])
    fr=sum("rijal-supplied" in cls(x) for x in t.iter("div"))
    if bool(fr)!=bool(d.get("chain_supplied")): return "frame",i,fr
    return "ok",i,""
random.seed(K); L=[x for x in docs() if x[1].get("chain_people")]
A=[x for x in L if x[1].get("chain_shape") or x[1].get("chain_more") or x[1].get("chain_supplied")]; B=[x for x in L if x not in A] if len(L)<1 else [x for x in L if not(x[1].get("chain_shape") or x[1].get("chain_more") or x[1].get("chain_supplied"))]
A+=random.sample(B,min(150,len(B)))
with TP(3) as t: R=list(t.map(look,A))
print(len(L),"with a chain,",sum(1 for x in L if x[1].get("chain_shape")),"split,",len(A),"read",Counter(r[0] for r in R))
for r in [r for r in R if r[0]!="ok"][:6]: print("  ",r)
