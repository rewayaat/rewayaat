"""opens every entry of more_final.jsonl on the preview, English and Arabic, and sets page beside data"""
import sys,json,re,html,urllib.request as u,urllib.parse as q
from concurrent.futures import ThreadPoolExecutor as T
from collections import Counter
F=[json.loads(l) for l in open("/mnt/share/rewayaat-backup/tmp/branching_chains_20261231/"+(sys.argv[2] if len(sys.argv)>2 else "release.jsonl"))][int(sys.argv[1])::4]
def look(a):
    d,pre=a; out=[]
    try: s=u.urlopen("http://localhost:8092"+pre+"/hadith/"+q.quote(d["id"],safe=":"),timeout=40).read().decode()
    except Exception as e: return [("page failed",d["id"],pre,str(e))]
    if not s.rstrip().endswith("</html>"): return [("page cut short",d["id"],pre)]
    want=[d["chain_people"]]+[e["people"] for e in d["chain_more"] or []]
    a=s.find('data-hub-panel-body="rijal"'); panel=s[a:]
    trees=re.split(r'class="rijal-tree"',panel)[1:]
    want=[w for w in want if w]
    if len(trees)!=len(want): out.append(("trees",d["id"],pre,len(trees),len(want)))
    for t,w,sh in zip(trees,want,[d["chain_shape"]]+[e.get("shape") for e in d["chain_more"] or []]):
        t=t.split("rijal-node--book")[0]
        box=Counter(html.unescape(x).strip() for x in re.findall(r'rijal-node__ar[^>]*>([^<]*)',t)); need=Counter(p["t"].strip() for p in w)
        dup=len(sh["same"]) if sh else 0
        if sum((need-box).values())>dup or box-need: out.append(("boxes",d["id"],pre,list((need-box))[:3],list((box-need))[:3]))
    body="".join(m.group() for m in re.finditer(r'(?:hadith-chain--arabic|class="hadith-arabic ).*?</div>',s,re.S))
    L=Counter((i,html.unescape(x).strip()) for i,x in re.findall(r'narrator/([ni]\d+)[^>]*>([^<]*)</a>',body))
    miss=[p["t"] for p in d["chain_links"] if not L[p["p"],p["t"].strip()]]
    en_=s
    if pre=="":
        for p in d.get("chain_links_en") or []:
            if html.escape(p["t"],quote=False).split()[0] not in s or "narrator/"+p["p"] not in s: out.append(("no English link",d["id"],p["t"])); break
    if miss: out.append(("no link in the text",d["id"],pre,miss[:3]))
    return out
with T(3) as t: X=[y for x in t.map(look,[(d,p) for d in F for p in("","/ar")]) for y in x]
print(len(F)*2,"pages",Counter(x[0] for x in X)); [print(*x,sep=" | ") for x in X[:45]]
