"""the rijal books say of a father «وروى عنه ابنه فلان»: every such sentence, tried against the relatives still open"""
import json,re,sys,os
import urllib.request as u
from settle2 import *
S3=re.compile("[\u064b-\u0655\u0670\u0640]")
def q(b): return json.load(u.urlopen(u.Request("http://localhost:9202/rewayaat_narrators_20261230b/_search",json.dumps(b).encode(),{"Content-Type":"application/json"})))["hits"]["hits"]
if not os.path.exists("sons.json"):
    R=[];after=None
    while True:
        b={"size":1000,"sort":[{"person_id":"asc"}],"_source":["person_id","entries.book","entries.text_ar"],"query":{"bool":{"should":[{"match_phrase":{"entries.text_ar":w}} for w in("ابنه","والد","أخوه","أخيه","ابن أخيه","حفيده","ابن ابنه","جد")]}}}
        if after: b["search_after"]=after
        H=q(b)
        if not H: break
        after=H[-1]["sort"]
        for h in H:
            s=h["_source"]
            for e in s.get("entries") or []:
                t=f(S3.sub("",e.get("text_ar") or ""))
                for m in re.finditer(r"روي عنه ((?:ابن )?)(ابنه|اخوه|اخيه|حفيده) ?((?:\S+ ?){1,5})|روي عنه ((?:\S+ ){1,5}?)(ابنه|اخوه|حفيده|ابن اخيه)(?= |$)|(?<!\S)(والد|ابو|جد|اخو) ((?:\S+ ?){2,5})",t):
                    g=m.groups()
                    if g[1]: R.append([s["person_id"],{"ابنه":"son","حفيده":"grandson"}.get(g[1],"brother") if not g[0] else ("grandson" if g[1]=="ابنه" else "nephew"),g[2],e["book"],t[max(0,m.start()-60):m.end()+60]])
                    elif g[4]: R.append([s["person_id"],{"ابنه":"son","حفيده":"grandson","ابن اخيه":"nephew"}.get(g[4],"brother"),g[3],e["book"],t[max(0,m.start()-60):m.end()+60]])
                    elif g[5]=="والد": R.append([s["person_id"],"son",g[6],e["book"],t[max(0,m.start()-60):m.end()+60]])
    json.dump(R,open("sons.json","w"),ensure_ascii=False)
R=json.load(open("sons.json")); print(len(R),Counter(r[1] for r in R))
LN={p:{tuple(short(z) for z in line(n)) for n in [d.get("display_ar"),d.get("nasab_ar")]+(d.get("names_ar") or []) if n} for p,d in P.items() if p[0]=="n" and "names_ar" in d}
STOP=re.compile(r"\s*(الكافي|التهذيب|الفقيه|الاستبصار|كامل|الروضه|تفسير|ذكره|رجال|في|من|عن|و|وروي|قال|اقول|وتقدم|كتاب|وذكره|طريق|رحمه|جميعا|الجزء|الحديث|ايضا)(\s.*|$)")
IDX=defaultdict(list)
for p,rel,nm,b,t in R:
    if p not in LN: continue
    nm=STOP.sub("",nm.strip()); nm=re.sub(r"^(وهو|هو) ","",nm)
    if nm: w=tuple(short(z) for z in line(nm)); IDX[rel,w[0]].append((p,w,b,t))
A={(a[0],a[1],a[2]) for a in json.load(open("answers.json"))}
g=defaultdict(list)
for k,r in AT.items():
    if k in A: continue
    Q,to=chain(r); y=back(to,r["x"])
    if y is None: continue
    if r["rel"]=="G" and len(r["path"])>1 and back(to,y) is not None: y=back(to,y)
    g[r["rel"],f(Q[y]["t"])[:50],pid_at(r,Q,y) or "",r["named"] or ""].append((pid_at(r,Q,to[r["x"]][0]) if to[r["x"]] else "",f(Q[to[r["x"]][0]]["t"])[:20] if to[r["x"]] else "$",k))
K={"F":"son","G":"grandson","B":"brother","U":"nephew"}; out=[]
for (rel,own,a,named),v in sorted(g.items(),key=lambda kv:-len(kv[1])):
    if rel not in K: continue
    src=LN.get(a) or {tuple(short(z) for z in line(own))}; c={}
    for s in src:
        if not s: continue
        for p,w,b,t in IDX[K[rel],s[0]]:
            up={"F":1,"G":2}.get(rel)
            m=min(len(w),len(s))
            if w[:m]!=s[:m]: continue
            if up:
                if len(s)<=up and len(w)<=up and len(w[0].split())<1: continue
                if len(s)>up and not any(l and l[0]==s[up] for l in LN[p]): continue
                if len(s)<=up and len(w)<=up and not(w[0] not in("محمد","علي","احمد","الحسن","الحسين","عبد الله","ابراهيم","اسماعيل","جعفر","يحيي")): continue
            sa,sb=P.get(a,{}),P[p]
            if sa.get("span_from") and sb.get("span_from") and sb["span_from"]>sa["span_to"]: continue
            c.setdefault(p,(b,t))
    if c: out.append((len(v),rel,own,a,named,Counter(q[1] for q in v).most_common(2),v[0][2][0],c))
print(len(out),sum(o[0] for o in out))
for n,rel,own,a,named,nx,i,c in out:
    print(n,rel,own,a,named,[x for x,_ in nx],i)
    for p,(b,t) in list(c.items())[:3]: print("     ",p,P[p]["display_ar"][:36],b,"…"+t[30:170])
