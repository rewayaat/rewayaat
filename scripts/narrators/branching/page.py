"""review.html: what would change on the live site"""
import json,html,re
from collections import defaultdict,Counter
from settle import N
SP=json.load(open("spellings.json")); H=html.escape
import urllib.request as u
C=[json.loads(l) for l in open("changes.jsonl")]
ids=sorted({c["to"] for c in C if c["what"]=="named" and c["to"][0]=="n"}); D={}
for i in range(0,len(ids),400):
    x=json.load(u.urlopen(u.Request("http://localhost:9202/rewayaat_narrators_20261229/_mget",data=json.dumps({"ids":ids[i:i+400]}).encode(),headers={"Content-Type":"application/json"})))
    for d in x["docs"]:
        if d.get("found"): D[d["_id"]]=(d["_source"].get("display_ar"),d["_source"].get("display_en"),d["_source"].get("slug"))
IM=["The Prophet","Imam Ali","Imam al-Hasan","Imam al-Husayn","Imam al-Sajjad","Imam al-Baqir","Imam al-Sadiq","Imam al-Kazim","Imam al-Rida","Imam al-Jawad","Imam al-Hadi","Imam al-Askari","Imam al-Mahdi"]
G=defaultdict(list); 
for c in C:
    if c["what"]=="named": G[c["to"],N(c["t"]),c["rule"]].append(c)
WHY={"his student":"The man who reports from him always means this person by this name","his teacher":"The man he reports from is always met by this person under this name","both sides":"The same name between the same two men is this person everywhere else","each side apart":"Both neighbours, each on its own, point to this person","full name":"The full name belongs to only one person","book":"The rule of this book, or a scholar's own words","line of Imams":"«His father», told by an Imam from his forefathers","kept":"The link the shared box already had"}
rows=[]
for (to,t,r),v in sorted(G.items(),key=lambda x:(-len(x[1]),x[0])):
    ar,en,sl=D.get(to,("",IM[int(to[1:])] if to[0]=="i" and int(to[1:])<13 else to,None))
    ex=" ".join(f'<a href="http://localhost:8092/hadith/{c["id"].replace(":","%3A")}">{H(re.sub("-(Kulayni|Tusi|Saduq|Mufid|Numani|Radi|Qummi|Ahwazi|Muhsini)","",c["id"]).replace("-"," "))}</a>' for c in v[:3])
    why=v[0]["why"] if r=="book" else WHY.get(r,r)
    rows.append(f'<tr><td class=a>{H(t)}</td><td>{f"<a href=http://localhost:8092/narrator/{sl}>" if sl else ""}{H(en or "")}{"</a>" if sl else ""}<div class=a>{H(ar or "")}</div></td><td>{len(v)}</td><td>{H(why)}</td><td>{ex}</td></tr>')
n=Counter(c["what"] for c in C)
R={}
for l in open("repaired.jsonl"):
    r=json.loads(l); R[r["id"]]=r["people"]
LOST=[]
for l in open("prod.jsonl"):
    d=json.loads(l); P=R.get(d["id"])
    if P is None: continue
    for p in d.get("chain_people") or []:
        if p.get("p") and not any(q["s"]<p["e"] and p["s"]<q["e"] and q.get("p") for q in P):
            if N(p["t"])=="ابي" and any(q.get("p")==p["p"] for q in P): continue
            a=d["arabic"]; LOST.append(f'<tr><td><a href="http://localhost:8092/hadith/{d["id"].replace(":","%3A")}">{H(d["id"])}</a></td><td class=a>{H(a[max(0,p["s"]-110):p["s"]])}<b>{H(p["t"])}</b>{H(a[p["e"]:p["e"]+70])}</td></tr>')
non=Counter(c["t"] and N(c["t"]) for c in C if c["what"] not in("named","list"))
open("review.html","w").write(f'''<!doctype html><meta charset=utf-8><title>Chain links to review</title><style>body{{font:15px/1.5 system-ui;margin:2rem auto;max-width:1150px;padding:0 1rem;color:#222}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:.45rem;text-align:left;vertical-align:top}}.a{{font-size:1.1rem;direction:rtl}}input{{padding:.5rem;width:22rem;margin:1rem 0}}th{{position:sticky;top:0;background:#fff}}</style>
<h1>Chain links to review</h1><p>Nothing here is live. {n["named"]:,} names in the chains would get a link of their own, in {len(rows):,} groups below. Examples open the local preview.</p><h2>Live links that would go ({len(LOST)})</h2><p>The name is part of the report, repeats a man already named beside it, or is a misprint, so it is not another man in this chain.</p><table>{"".join(LOST)}</table><h2>Links that would be added</h2>
<input placeholder="Find a name" oninput="for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())">
<table><thead><tr><th>Printed name<th>Would link to<th>Times<th>Why<th>Examples</thead><tbody>{"".join(rows)}</tbody></table>
<h2>Words taken out of the chains because they are nobody ({sum(non.values()):,})</h2><p class=a>{" · ".join(H(k)+(f" ({v})" if v>1 else "") for k,v in non.most_common())}</p>''')
print(n,len(rows),non.most_common(12))

for x in LOST: print(re.sub("<[^>]+>"," ",re.sub("[\u064b-\u0655\u0670\u0640]","",x)))
