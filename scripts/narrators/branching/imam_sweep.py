import json,re,html,urllib.request as u
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
W={json.loads(l)["id"]:json.loads(l) for l in open("imam_want.jsonl")}; c=Counter(); bad=[]; TAG=re.compile(r"<[^>]+>")
def one(a):
    i,ar=a; h=u.urlopen("http://localhost:8092"+("/ar" if ar else "")+"/hadith/"+i,timeout=40).read().decode(); main=h.split("Similar narrations")[0]; out=[]
    nodes=re.findall(r'class="rijal-node ([^"]*)"[^>]*>(.*?)</',main,re.S); im=[n for n in re.findall(r'<li[^>]*class="[^"]*"[^>]*data-rijal-id="(i\d\d)"[^>]*>(.*?)</a>',main,re.S)]
    for p,b in im:
        if "rijal-node--imam" not in b: out.append("Imam drawn as a narrator "+p)
    w=W[i]; need={q["p"] for q in w["chain_people"] if re.match(r"i\d",q["p"])}; got={p for p,_ in im}
    if "rijal-tree" in main and need-got: out.append("missing "+str(need-got))
    for r in w.get("chain_supplied") or []:
        if r.get("list")=="before" and ("/hadith/"+r["entry"]) not in main: out.append("source not cited")
    if 'data-aid="slip"' in (w.get("notes") or "") and 'data-aid="slip"' not in main and "lips in this chain" not in main and "سهو في هذا" not in main and "A slip in" not in main: out.append("note absent")
    return i,ar,len(im),out
with ThreadPoolExecutor(6) as ex:
    for i,ar,n,o in ex.map(one,[(i,k%2) for k,i in enumerate(W)]): c["pages"]+=1; c["Imam boxes"]+=n; c["no tree"]+=n==0; bad+=[(i,ar,o)] if o else []
print(dict(c),len(bad),bad[:12])
