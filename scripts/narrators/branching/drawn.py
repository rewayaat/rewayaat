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
    """one box: itself, the man's page, his name as written"""
    a=[x for x in li.iter() if isinstance(x.tag,str) and "rijal-node__ar" in cls(x)]
    if not a: return None
    p=[x.get("data-rijal-id") for x in li.iter() if isinstance(x.tag,str) and x.get("data-rijal-id")]
    return (id(li),p[0] if p else None," ".join(a[0].text_content().split()),KEEP.append(li))[:3]
KEEP=[]; WOVEN=[0]
def line(ol,E,V,over=False):
    """the lines of one drawing, top first, box to box; gives its tops and bottoms"""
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
        elif "rijal-weave" in cls(li):
            WOVEN[0]+=1; who={}
            for c in li.iter("li"):
                if "rijal-weave-man" in cls(c): who[c.get("data-step")]=node(c)
            V|=set(who.values()); up=str(len(who)); t=set(); b=set(); inner=set()
            for g in li.iter("path"):
                lo,hi=g.get("data-low"),g.get("data-high")
                if lo=="-1":
                    if hi in who: b.add(who[hi])
                elif hi==up: t.add(who[lo])
                else: inner.add((who[hi],who[lo]))
            E|=inner
            if above and not t: E.add(("!","not joined above"))
            if t and not above: E.add(("!","joined to nothing"))
            if not above: t=set(who.values())-{y for x,y in inner}
        elif fr:
            t,b=line([o for o in fr[0].iter("ol") if o.get("data-route")=="0"][0],E,V,above)
        else:
            n=node(li)
            if n is None: above=True; continue
            V.add(n); t=b={n}
        E|={(x,y) for x in low for y in t}
        if top is None: top=t
        low=b; above=True
    return top or set(),low
def ways(V,E):
    """every whole route, top to bottom"""
    dn={v:[] for v in V}
    for x,y in E: dn[x].append(y)
    tops=set(V)-{y for x,y in E}; out=set(); st=[(v,) for v in tops]
    while st:
        r=st.pop()
        if dn[r[-1]]: st+=[r+(y,) for y in dn[r[-1]]]
        else: out.add(r)
        if len(out)>20000: raise Exception("too many routes")
    return out
def graph(P,to,same):
    """the stored routes two ways: as printed, and with the men the text says are one joined"""
    w=lambda i:" ".join(P[i]["t"].split()); res=[]
    keep=list(range(len(P)))
    for g in same:
        for y in g: keep[y]=min(g)
    for k in (list(range(len(P))),keep):
        V={k[i] for i in range(len(P))}; E={(k[y],k[x]) for x,z in enumerate(to) for y in z if k[x]!=k[y]}
        res.append(({tuple(P[i].get("p") or w(i) for i in r) for r in ways(V,E)},{w(i) for i in range(len(P))}))
    return res
def compare(E,V,want):
    """None where the page shows the stored routes, no more and no fewer"""
    bad=[e for e in E if e[0]=="!"]
    if bad: return bad
    R=ways(V,E); got={tuple(b[1] or b[2] for b in r) for r in R}; ids={w for g in want for r in g[0] for w in r}
    # an undecided step has no page id where the stored chain keeps several men for it, and the other way about
    got2={tuple(b[1] if b[1] in ids else b[2] for b in r) for r in R}
    for w,names in want:
        if (got==w or got2==w) and {b[2] for b in V}<=names: return None
    w=want[0][0]; return sorted(w-got2)[:1],sorted(got2-w)[:1],len(w),len(got2)
def own(P,sh): return (sh["to"],sh.get("same") or []) if sh else ([[i+1] if i+1<len(P) else [] for i in range(len(P))],[])
LIST=json.load(open('/mnt/share/git/rewayaat-branching/src/main/resources/data/mashyakha-tusi.json')); PICK=0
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
    R=d.get("chain_supplied") or []; n=1
    if R and R[0].get("list"):
        by={}
        for r in R: by.setdefault(r["at"],[]).append({**LIST[r["number"]],**r})
        d["chain_supplied"]=[v[0] for v in by.values()]; n=max(map(len,by.values())); picks=[len([b for b in x.iter("button") if b.get("data-route-pick")]) for x in t.iter("div") if "rijal-supplied" in cls(x)]
        if not picks: return "no frame",i,[(r["number"],r["at"]) for r in R]
        if max(picks)!=(n if n>1 else 0): return "buttons",i,(picks,n)
        shown=[o.get("data-route") for o in t.iter("ol") if o.get("data-route") and o.get("hidden") is None]
        if set(shown)!={"0"}: return "shown",i,shown
        if len(by)==1 and n>1:      # every further route, drawn and compared on its own
            v=next(iter(by.values())); P=d["chain_people"]; at=v[0]["at"]
            for k in range(1,n):
                r=v[k]; g=graph(r["people"]+[P[at]],r["to"]+[[]],[])
                ol=[o for o in t.iter("ol") if o.get("data-route")==str(k)][0]; E=set(); V=set(); x,y=line(ol,E,V,True); man=(0,P[at].get("p")," ".join(P[at]["t"].split())); V.add(man); E|={(man,z) for z in x}
                bad=compare(E,V,g)
                if bad: return "route differs",i,(k,bad)
    W=want(d); D=[ol for ol in t.iter("ol") if "rijal-tree__line" in cls(ol) and not any("rijal-tree__line" in cls(a) for a in ol.iterancestors())]
    W1=[w for w in W if w]
    if len(W1)!=len(D): return "trees %d of %d"%(len(D),len(W1)),i,""
    for w,ol in zip(W1,D):
        E=set(); V=set(); line(ol,E,V); bad=compare(E,V,w)
        if bad: return "differs",i,bad
    fr=sum("rijal-supplied" in cls(x) for x in t.iter("div"))
    if bool(fr)!=bool(d.get("chain_supplied")): return "frame",i,fr
    return "ok",i,""
random.seed(K); L=[x for x in docs() if x[1].get("chain_people")]
A=[x for x in L if x[1].get("chain_shape") or x[1].get("chain_more") or x[1].get("chain_supplied")]; B=[x for x in L if x not in A] if len(L)<1 else [x for x in L if not(x[1].get("chain_shape") or x[1].get("chain_more") or x[1].get("chain_supplied"))]
A+=random.sample(B,min(150,len(B)))
with TP(4) as t: R=list(t.map(look,A))
print("woven drawings",WOVEN[0],"|",len(L),"with a chain,",sum(1 for x in L if x[1].get("chain_shape")),"split,",len(A),"read",Counter(r[0] for r in R))
for r in [r for r in R if r[0]!="ok"][:6]: print("  ",r)
