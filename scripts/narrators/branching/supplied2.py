from supplied import *
F={i:d for i,d in T.items() if i in M and "Volume-5" not in i}
IMAM_TEXT=re.compile(r"ابي? عبد الله$|ابي? جعفر$")
byp=defaultdict(list); byn=defaultdict(list)
body=defaultdict(Counter)
for d in F.values():
    for q in d.get("chain_people") or []:
        if (q.get("p") or "")[:1]=="n": body[f(q["t"])][q["p"]]+=1
for L in ENT.values():
    for e in L:
        if not e["pid"]:                          # his own entry did not say whose page: what the same words are in the body
            c=body.get(e["man"])
            if c and len(c)==1: e["pid"]=set(c)
        byn[" ".join(words(e["man"]))].append(e)
        for p in e["pid"]: byp[p].append(e)
def entries(q,text):
    L=byp.get(q.get("p")) if q.get("p") else None
    if not L and not (q.get("p") or "").startswith("i"):
        L=byn.get(" ".join(words(q["t"])))
        if L and q.get("p") and any(e["pid"] for e in L): L=None     # the same words, another man
    return [e for e in L or [] if not e["only"] or re.search("زكاه|مناهي|وصيه|اوصي",text)]
if __name__=="__main__":
    c=Counter(); none=Counter(); unk=Counter(); many=Counter(); out={}
    for i,d in F.items():
        Q=d.get("chain_people")
        if not Q: c["no chain"]+=1; continue
        to=to_of(Q,d.get("chain_shape")); heads=[x for x in range(len(Q)) if not any(x in v for v in to)]
        g=[entries(Q[h],f(d["arabic"])+f(d.get("chapter_ar") or "")) for h in heads]
        k="all" if all(g) else "some" if any(g) else "none"; c[k,len(heads)]+=1
        for h,x in zip(heads,g):
            if not x and (Q[h].get("p") or "")[:1]!="i": (none if Q[h].get("p") else unk)[f(Q[h]["t"])]+=1
            if len(x)>1: many[tuple((e["v"],e["man"]) for e in x)]+=1
        if k=="some": print("SOME",i[-14:],[(f(Q[h]["t"])[:26],bool(x)) for h,x in zip(heads,g)])
    print(c); print("none",sum(none.values()),none.most_common(45)); print("unk",sum(unk.values()),unk.most_common(40)); print(*many.most_common(),sep="\n")
    print("no page",[(e["v"],e["man"]) for L in ENT.values() for e in L if not e["pid"]])
