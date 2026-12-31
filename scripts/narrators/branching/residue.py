import json,re
from collections import Counter,defaultdict
from settle import N
import random; random.seed(8)
R=[json.loads(l) for l in open("repaired.jsonl")]
names=Counter(N(p["t"]) for r in R for p in r["people"] if p.get("p"))
first=Counter(t.split()[0] for t in names for _ in range(names[t]) if t.split())
B=defaultdict(list);n=Counter()
REL={"ابيه","جده","اخيه","عمه","ابنه","غيره","غيرهما","غيرهم","ابيها","خاله"}
for r in R:
    for p in r["people"]:
        t=N(p["t"]); w=t.split(); n["boxes"]+=1
        if p.get("k") in("backref_chain","backref_man") or t in("وعنه",): continue
        n["linked" if p.get("p") else "several" if p.get("c") else "unnamed" if p.get("k")=="collective" else "no page"]+=1
        # a second man after «و»: what follows it is, on its own, a man the books know or a common first name
        for i in range(1,len(w)):
            if w[i][0]=="و" and len(w[i])>2:
                rest=" ".join([w[i][1:]]+w[i+1:]); f=w[i][1:]
                if f in REL or names[rest]>=1 or first[f]>=40 and w[i] not in("وهب","وهيب","وليد","واصل","وكيع"):
                    if names[t]<3 or f in REL: B["two men joined by and"].append((r["id"],p["t"],p.get("p",""),p.get("k"))); break
            if w[i]=="و" and i+1<len(w): B["two men joined by and"].append((r["id"],p["t"],p.get("p",""),p.get("k"))); break
        if re.search(r"(?:^| )(?:عن|حدثنا|حدثني|اخبرنا|اخبرني|سمعت|قالا|جميعا)(?: |$)",t) or re.search(r"\S(?:عن) ",t) and names[t]<2 and any(first[x]>50 for x in w[1:]): B["two men joined by from"].append((r["id"],p["t"],p.get("p",""),p.get("k")))
        if re.search(r"[،,؛]",p["t"]): B["comma inside"].append((r["id"],p["t"],p.get("p",""),p.get("k")))
        if re.search(r"قال$",t) or re.search(r" (?:رضي|رحمه|عليه)( |$)",t): B["words stuck to the name"].append((r["id"],p["t"],p.get("p",""),p.get("k")))
    L=[p for p in r["people"] if p.get("p")]
print(n)
for k,v in B.items(): print("==",k,len(v),"linked",sum(bool(x[2]) for x in v)); [print("   ",*x) for x in random.sample(v,min(22,len(v)))]
json.dump(B,open("residue.json","w"),ensure_ascii=False)
