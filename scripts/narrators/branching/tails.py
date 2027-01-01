import json,re,sys
from settle import N
from collections import Counter
f=sys.argv[1] if len(sys.argv)>1 else "merged.jsonl"
word=Counter();R=[json.loads(l) for l in open(f)]
for r in R:
    for p in r["people"]:
        if p.get("p"): word[N(p["t"]).split()[0]]+=1
out=[]
for r in R:
    P=r["people"]
    if not P: continue
    b=re.sub(r"\([^)]*\)"," ",r["body"][:110]); b=N(re.sub(r"[،,.:؛\-–]"," ",b)).strip()
    b=re.sub(r"^(?:(?:رضي الله عنه\S*|رحمه الله|رحمهم الله|رحمهما الله|جميعا|كلهم)\s*)+","",b).strip()
    m=re.match(r"(?:(?:قال|قالا|قالوا) )?(عن|حدثنا|حدثني|اخبرنا|اخبرني|انباني)\s+(\S+)(.*)",b)
    last=N(P[-1]["t"]); im=(P[-1].get("p") or "").startswith("i") or P[-1].get("k")=="imam" or re.match(r"(?:ابي عبد الله|ابي جعفر|ابي الحسن|النبي|رسول الله|احدهما|ابي ابراهيم)",last)
    if m and not im and (word[m[2]]>=5 or m[2] in("ابيه","عمه","جده","اخيه","شيخ","رجل") or m[1]!="عن"): out.append((r["outcome"],r["id"],P[-1]["t"],r["body"][:70].replace("\n"," ")))
print(Counter(x[0] for x in out)); 
if __name__=="__main__":
    import random; random.seed(4)
    S=[x for x in out if x[0]=="straight"]
    for x in random.sample(S,min(45,len(S))): print("  ",*x[1:],sep=" | ")
