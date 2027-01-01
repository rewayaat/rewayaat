import json,re,html,sys,urllib.request as u,urllib.parse as q
from concurrent.futures import ThreadPoolExecutor as T
from collections import Counter,defaultdict
k,m=int(sys.argv[1]),int(sys.argv[2])
F=[json.loads(l) for l in open("final.jsonl")]; F=F[k::m]
V=re.compile("[\u064b-\u0655\u0670\u0640]")
def f(d):
    try: s=u.urlopen("http://localhost:8092/hadith/"+q.quote(d["id"],safe=":"),timeout=30).read().decode()
    except Exception as e: return [("page failed",d["id"],str(e))]
    out=[]
    if not s.rstrip().endswith("</html>"): return [("page cut short",d["id"],"")]
    P=d["chain_people"]; sh=d.get("chain_shape"); unclear=sh and sh["unclear"]; tree='class="rijal-tree"' in s
    if not P: return [("no chain left",d["id"],"")]
    if unclear and tree: out.append(("unclear but drawn",d["id"],""))
    if not unclear and not tree: out.append(("not drawn",d["id"],str(sh)[:150]))
    if tree:
        box=[html.unescape(x).strip() for x in re.findall(r'rijal-node__ar[^>]*>([^<]*)',s)]
        want=[p["t"].strip() for p in P]; dup=len(sh["same"]) if sh else 0
        a,b=Counter(box),Counter(want)
        if sum((b-a).values())>dup or (set(a)-set(b)): out.append(("box missing or extra",d["id"],str([list((b-a).elements())[:3],list((a-b).elements())[:3],dup])))
    t=re.search(r'hadith-chain--arabic.*?</div>',s,re.S)
    if t:
        body=re.search(r'class="hadith-arabic .*?</div>',s,re.S)
        L=re.findall(r'narrator/([ni]\d+)[^>]*>([^<]*)</a>',t.group()+(body.group() if body else ""))
        for pid,w in L:
            if not any(p["p"]==pid and p["t"].strip()==html.unescape(w).strip() for p in P): out.append(("text link differs from the tree",d["id"],pid+" "+w))
        missing=[p["t"] for p in P if p["p"] and not any(pid==p["p"] for pid,_ in L)]
        if missing: out.append(("in the tree, no link in the chain text",d["id"],str(missing[:2])))
    return out
X=[];w=open(f"every{k}.jsonl","w");done=0
with T(5) as t:
    for x in t.map(f,F):
        done+=1; X+=x
        for y in x: w.write(json.dumps(y,ensure_ascii=False)+"\n")
        if done%200==0: w.flush(); open(f"every{k}.n","w").write(str(done))
w.close(); open(f"every{k}.n","w").write(str(done))
print("pages",len(F),Counter(x[0] for x in X))
