import pickle,re
from collections import Counter,defaultdict
T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb")); M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
F=Counter(); where=defaultdict(set)
for i,d in T.items():
    for w in re.findall(r"[ء-ي]+",M.sub("",d["arabic"])): F[w]+=1; where[w].add(i)
# a letter that only ends a word, standing inside one; or a word that closes a phrase, run into the next
L1="الله عليه عليهم عليهما السلام النبي قال الرضا وآله آله بن محمد علي علي صلى رسول أبيه حدثني حدثنا جعفر أبو أبي أبا صلوات رضي سمعت كان هو وهو فهو الذي التي على إلى عن من".split()
E={}
def split(w):
    best=None
    for k in range(2,len(w)-1):
        a,b=w[:k],w[k:]
        fa,fb=F[a],F[b]
        if b in("الله",) and a in("ب","ل"): continue
        end=a[-1] in "ةىء" or a in L1
        if fa>=100 and fb>=25 and end and len(a)>1 and len(b)>2 and fa>20*F[w] and fb>3*F[w]:
            s=min(fa,fb)
            if not best or s>best[0]: best=(s,a,b)
    return best
for w,n in F.items():
    if n<=140 and len(w)>=6 and not w.startswith(("ولا","عبدال","بالا")):
        s=split(w)
        if s: E[w]=s[1:]
skip=re.compile(r"^(من|عن|كان|هو|بن|علي|علي|على|إلى|أبي|أبا|أبو|صلى)$")
A={w:v for w,v in E.items() if not skip.match(v[0])}; B={w:v for w,v in E.items() if skip.match(v[0])}
for n,X in(("A",A),("B",B)):
    print(n,len(X),"kinds,",sum(F[w] for w in X),"places"); print(" ".join(f"{v[0]}|{v[1]}" + (f"×{F[w]}" if F[w]>1 else "") for w,v in sorted(X.items(),key=lambda z:(z[1][0],-F[z[0]]))))
pickle.dump((A,B),open("glue.pkl","wb"))
