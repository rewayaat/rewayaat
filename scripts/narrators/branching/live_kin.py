from settle2 import *
S3=re.compile("[\u064b-\u0655\u0670\u0640]")
g=defaultdict(list); tot=0
for i,d in T.items():
    for c,(Q,sh) in enumerate([(d.get("chain_people") or [],d.get("chain_shape"))]+[(e["people"],e.get("shape")) for e in d.get("chain_more") or []]):
        to=sh["to"] if sh else [[k+1] if k+1<len(Q) else [] for k in range(len(Q))]
        for x,p in enumerate(Q):
            w=f(p["t"]).split()
            if not p.get("p") or not w or w[0] not in WORD or (w[0]=="ابي" and len(w)>1): continue
            y=back(to,x)
            if y is None: continue
            rel=WORD[w[0]]; y0=y
            if rel=="G" and f(Q[y]["t"]).split()[0] in WORD and WORD[f(Q[y]["t"]).split()[0]]=="F": y=back(to,y)
            if y is None or not Q[y].get("p"): continue
            tot+=1; g[Q[y]["p"],rel,p["p"]].append((i,c,x))
bad=[]
for (a,rel,b),v in g.items():
    A,B=P.get(a),P.get(b); why=[]
    if a==b: why.append("himself")
    elif a[0]=="n" and b[0]=="n" and A and B:
        if A.get("span_from") and B.get("span_from"):
            d=B["span_from"]-A["span_to"]
            if d>0: why.append(f"relative is later {A['span_from']}-{A['span_to']} / {B['span_from']}-{B['span_to']}")
            if rel in"BU" and A["span_from"]-B["span_to"]>45: why.append("far earlier")
            if rel in "FG" and A["span_from"]-B["span_to"]>110: why.append("far earlier")
        if rel in UP:
            isms=set()
            for n in [A.get("display_ar"),A.get("nasab_ar")]+(A.get("names_ar") or []):
                if n:
                    L=[short(z) for z in line(n)]
                    if len(L)>UP[rel] : isms.add(L[UP[rel]])
            own_=({short(line(n)[0]) for n in [B.get("display_ar")]+(B.get("names_ar") or []) if n})
            if isms and not isms&own_: why.append("the books' line says "+"/".join(list(isms)[:3]))
        if rel=="B":
            fa={short(line(n)[1]) for n in [A.get("display_ar")]+(A.get("names_ar") or []) if n and len(line(n))>1}; fb={short(line(n)[1]) for n in [B.get("display_ar")]+(B.get("names_ar") or []) if n and len(line(n))>1}
            if fa and fb and not fa&fb: why.append("fathers differ")
    elif a[0]=="i" and b[0]=="n" and rel in "FG": why.append("an Imam's "+rel+" is not an Imam")
    elif a[0]=="i" and b[0]=="i" and rel=="F" and not({"i03":"i01","i02":"i01","i04":"i03","i05":"i04","i06":"i05","i07":"i06","i08":"i07","i09":"i08","i10":"i09","i11":"i10","i12":"i11"}.get(a)==b): why.append("not his father")
    elif a[0]=="n" and b[0]=="i" and A and A.get("span_from") and rel in "FG" and A["span_from"]>260: why.append("late")
    if why: bad.append((len(v),a,(A or {}).get("display_ar","")[:34],rel,b,(B or {}).get("display_ar","")[:34],"; ".join(why),v[0][0]))
print(tot,"relatives linked;",len(g),"pairs; suspicious",len(bad),sum(x[0] for x in bad))
for x in sorted(bad,key=lambda x:-x[0]): print(*x,sep=" | ")
json.dump([[*k,v] for k,v in g.items()],open("live_kin.json","w"))
