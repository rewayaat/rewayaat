import json,re
from between import TOK,HON,STOP
T={}
for n in("prod.jsonl","final.jsonl","all_final.jsonl"):
    for l in open(n): d=json.loads(l); T.setdefault(d["id"],{}).update(d)
S=re.compile("[\u064b-\u0655\u0670\u0640\u06d6-\u06ed]"); u=lambda t:S.sub("",t).replace("ٱ","ا")
A=[];Z=[]
END=re.compile(r"(?<!\S)(?:قال|قالا|قالت|أنه|أن|يقول|في|انه|ان|سئل|كان|عن|حدثنا|حدثني|أخبرنا|أخبرني|رفعه|بإسناد|باسناد|فقال|قلت|سألت|سألته)(?!\S)|[:.]")
for i,d in T.items():
    for c,P in enumerate([d.get("chain_people") or []]+[e["people"] for e in d.get("chain_more") or []]):
        if not P: continue
        g=u(d["arabic"][P[-1]["e"]:P[-1]["e"]+190]); h=HON.sub(lambda m:" "*len(m.group()),g)
        m=re.match(r"[\s،,\-–:]*(?:قال:?\s+)?(عن|حدثني|حدثنا|أخبرني|أخبرنا|عنأبي)\s+",h)
        if m and P[-1]["k"]!="gap":
            r=h[m.end():]; e=END.search(r); w=" ".join(r[:e.start() if e else 60].split())
            if w and len(w.split())<9: Z.append((i,c,u(P[-1]["t"])[:30],P[-1]["k"],m.group(1),w,r[len(w):len(w)+30]))
        if c==0:
            g=u(d["arabic"][:P[0]["s"]]); h=HON.sub(" ",g)[-170:]
            m=re.search(r"(?:^|(?<=\s))(حدثنا|حدثني|أخبرنا|أخبرني|أخبرنى|روى|عن|سأل|كتب)\s+([^:.]{4,90}?)[\s،,:]*(?:قال:?\s*|أنه\s+)?(?:حدثنا|حدثني|أخبرنا|أخبرني|عن|أنبأنا)\s*$",h)
            if m: A.append((i,m.group(1)," ".join(m.group(2).split()),u(P[0]["t"])[:40]))
SH=lambda i:i.replace("-Volume-",":").replace("Man-La-Yahduruh-al-Faqih","F").replace("Tahdhib-al-Ahkam","T").replace("Al-Istibsar","I").replace("Al-Kafi","K").replace("-Saduq","").replace("-Kulayni","").replace("-Tusi","")
json.dump([Z,A],open("ends.json","w"),ensure_ascii=False)
from collections import Counter
print("after the last:",len(Z),"before the first:",len(A)); print(Counter(SH(z[0]).split(":")[0] for z in Z).most_common(14),Counter(SH(z[0]).split(":")[0] for z in A).most_common(14))
import random; random.seed(3)
for z in random.sample(Z,min(70,len(Z))): print(SH(z[0]),"|",z[2],z[3][0],"‹"+z[4],z[5][:70]+"›",z[6].strip()[:22])
print(); [print(SH(z[0]),"|",*z[1:3],"››",z[3]) for z in random.sample(A,min(50,len(A)))]
