from settle2 import *
R2={(d:=json.loads(l))["id"]:d for l in open("release2.jsonl")}; A={(a[0],a[1],a[2]) for a in json.load(open("answers.json"))}
out=defaultdict(list); tot=0
for i,c,x in A:
    d=R2[i]; Q,sh=(d["chain_people"],d.get("chain_shape")) if c==0 else (d["chain_more"][c-1]["people"],d["chain_more"][c-1].get("shape"))
    to=sh["to"] if sh else [[k+1] if k+1<len(Q) else [] for k in range(len(Q))]; a=Q[x]["p"]
    for z in to[x]:
        b=Q[z].get("p")
        if not b or a[0]=="i": continue
        tot+=1
        if b in TEACH[a] or b in NX[a]: continue
        sa,sb=P[a],P.get(b,{}); gap=""
        if b[0]=="n" and sa.get("span_to") and sb.get("span_from") and sb["span_from"]>sa["span_to"]: gap="LATER"
        if b[0]=="n" and sa.get("span_from") and sb.get("span_to") and sb["span_to"]<sa["span_from"]-60: gap="FAR EARLIER"
        y=back(to,x); out[f(Q[y]["t"])[:30] if y is not None else "^",f(Q[x]["t"])[:20],a,sa["display_ar"][:30],gap].append((f(Q[z]["t"])[:24],b,i))
print(tot,"pairs; never seen elsewhere:",sum(map(len,out.values())))
for k,v in sorted(out.items(),key=lambda kv:(not kv[0][4],-len(kv[1]))): print(len(v),*k,"<",*{q[0] for q in v[:4]},"|",v[0][2])
