"""al-Khoei says of a man «وروى عنه ابنه فلان» and gives the place: volume, chapter, number.
Every such place is found in our text, and the relative standing there gets the page al-Khoei was writing."""
import json,re,os,sys
from collections import defaultdict,Counter
import urllib.request as u
from settle2 import *
S3=re.compile("[\u064b-\u0655\u0670\u0640]")
def q(ix,b): return json.load(u.urlopen(u.Request(f"http://localhost:9202/{ix}/_search",json.dumps(b).encode(),{"Content-Type":"application/json"})))["hits"]["hits"]
def scan(ix,sort,src,query):
    after=None
    while True:
        b={"size":2000,"sort":[{sort:"asc"}],"_source":src,"query":query}
        if after: b["search_after"]=after
        H=q(ix,b)
        if not H: return
        after=H[-1]["sort"]; yield from H
if not os.path.exists("places.json"):
    pl={}; n=0
    from concurrent.futures import ThreadPoolExecutor
    ids=[i for i in T if re.match(r"(Al-Kafi|Kamil)",i)]
    def get(part): return q("rewayaat_hadith_branching_preview",{"size":1000,"_source":["section","related","volume"],"query":{"ids":{"values":part}}})
    with ThreadPoolExecutor(4) as ex:
        for H in ex.map(get,[ids[k:k+1000] for k in range(0,len(ids),1000)]):
            for h in H:
                s=h["_source"]; url=" ".join(r.get("url","") for r in s.get("related") or []); m=re.search(r"/hadith/(\d+)/(\d+)/(\d+)/(\d+)",url)
                pl[h["_id"]]=[s.get("volume"),s.get("section"),m[4] if m else None,m[3] if m else None,m[2] if m else None]
    json.dump(pl,open("places.json","w"))
PL=json.load(open("places.json")); WH=defaultdict(set)
for i,(v,s,n,s2,part) in PL.items():
    if n: WH["kafi" if i.startswith("Al-Kafi") else "kamil",str(v) if i.startswith("Al-Kafi") else "",str(s2),n].add(i)
if not os.path.exists("cites.json"):
    W=r"(?:ابنه|ابنها|ابناه|ابن ابنه|حفيده|اخوه|ابن اخيه|ابن اخته|سبطه)"; R=[]
    for h in scan("rewayaat_narrators_20261230b","person_id",["person_id","entries.book","entries.text_ar"],{"bool":{"should":[{"match_phrase":{"entries.text_ar":w}} for w in("ابنه","ابنها","ابناه","أخوه","ابن أخيه","حفيده","ابن أخته","سبطه")]}}):
        for e in h["_source"].get("entries") or []:
            if e["book"]!="khoei": continue
            t=S3.sub("",e.get("text_ar") or "").replace("\n"," ")
            for m in re.finditer(r"روى عنه(ا?)[:،]? ([^.:]{0,90}?)[.]? ?(?=الكافي|التهذيب|الفقيه|الاستبصار|كامل الزيارات|الروضة|الباب)(.*?)(?=روى عن|وروى|روت|أقول|قال |$)",t):
                who=f(m[2])
                if not re.search(r"(?<!\S)"+W+r"(?!\S)",who): continue
                rel=re.search(r"(?<!\S)"+W+r"(?!\S)",who)[0]
                refs=[]; bk=vol=bab=None
                for z in re.finditer(r"(الكافي|الروضة|التهذيب|الاستبصار|الفقيه|كامل الزيارات)|الجزء (\d+)|الباب (\d+)|(باب|كتاب) [^،.]*?(\d+)?(?=[،.])|الحديث (\d+)((?: ?[و،] ?(?:الحديث )?\d+)*)",m[3]):
                    if z[1]: bk=z[1]; vol=bab=None
                    elif z[2]: vol=z[2]
                    elif z[3]: bab=z[3]
                    elif z[4]:
                        if z[4]=="باب": bab=z[5]
                    elif z[6]:
                        for n in [z[6]]+re.findall(r"\d+",z[7] or ""): refs.append([bk,vol,bab,n])
                for r in refs: R.append([h["_source"]["person_id"],rel,who,*r])
    json.dump(R,open("cites.json","w"),ensure_ascii=False)
R=json.load(open("cites.json"))
def ids(bk,vol,bab,n):
    if bk=="الكافي": return WH.get(("kafi",vol,bab,n),())
    if bk=="الروضة": return [i for i in("Al-Kafi-Volume-8-Kulayni:%s"%n,) if i in T]
    if bk=="كامل الزيارات": return WH.get(("kamil","",bab,n),())
    p={"التهذيب":"Tahdhib-al-Ahkam-Volume-%s-Tusi:%s","الاستبصار":"Al-Istibsar-Volume-%s-Tusi:%s","الفقيه":"Man-La-Yahduruh-al-Faqih-Volume-%s-Saduq:%s"}.get(bk)
    i=p%(vol,n) if p else ""; return [i] if i in T else []
RL={"ابنه":"F","ابناه":"F","ابنها":"M","ابن ابنه":"G","حفيده":"G","سبطه":"G","اخوه":"B","ابن اخيه":"U","ابن اخته":"MU"}
BY=defaultdict(list)
for k,r in AT.items(): BY[k[0]].append(k)
def owner(r):
    Q,to=chain(r); y=back(to,r["x"])
    if y is None: return None,"",""
    if r["rel"]=="G" and len(r["path"])>1 and back(to,y) is not None: y=back(to,y)
    return y,f(Q[y]["t"]),pid_at(r,Q,y) or ""
def places():
    """(hadith, chain, step) -> {page: words}"""
    H=defaultdict(dict); miss=0
    for p,rel,who,bk,vol,bab,n in R:
        if p not in P or "names_ar" not in P[p]: continue
        w=ids(bk,vol,bab,n)
        if not w: miss+=1
        for i in w:
            for k in BY.get(i,()):
                r=AT[k]
                if r["rel"]!=RL[rel]: continue
                y,own,a=owner(r)
                nm=re.sub(r"(?<!\S)(ابنه|ابناه|ابنها|ابن ابنه|حفيده|اخوه|ابن اخيه|ابن اخته|سبطه)(?!\S)"," ",who).split()
                if nm and y is not None:
                    son=short(line(" ".join(nm))[0]); mine={short(line(own)[0])}|{short(line(z)[0]) for z in [P.get(a,{}).get("display_ar")]+(P.get(a,{}).get("names_ar") or []) if z}
                    if son not in mine and not any(son==m.split()[0] or m==son.split()[0] for m in mine if m and son): continue
                H[k][p]=" ".join([who,bk,str(vol),str(bab),n])
    # the grandfather: al-Khoei writes him as the father of the man between
    for p,rel,who,bk,vol,bab,n in R:
        if rel!="ابنه" or p not in P or "names_ar" not in P[p]: continue
        for i in ids(bk,vol,bab,n):
            for k in BY.get(i,()):
                r=AT[k]
                if r["rel"]!="G" or k in H: continue
                Q,to=chain(r); z=back(to,r["x"]); F=(i,k[1],z)
                fa=set(H.get(F,())) | ({Q[z]["p"]} if z is not None and Q[z].get("p") else set())
                nm=[w for w in who.split() if w!="ابنه"]
                if not nm or p in fa: continue
                son=short(line(" ".join(nm))[0])
                if any(son==short(line(w)[0]) for a in fa if a in P for w in [P[a]["display_ar"]]+(P[a].get("names_ar") or []) if w): H[k][p]=" ".join([who,bk,str(vol),str(bab),n])
    return H,miss
if __name__=="__main__":
    H,miss=places(); A={(a[0],a[1],a[2]):a for a in json.load(open("answers.json"))}
    print(len(R),"places cited; not found in our books",miss,"| fall on a vague relative:",len(H),"| two pages",sum(len(v)>1 for v in H.values()))
    same=[k for k in H if k in A and A[k][3] in H[k]]; diff=[k for k in H if k in A and A[k][3] not in H[k]]; new=[k for k in H if k not in A]
    print("agree with my answer",len(same),"differ",len(diff),"new",len(new))
    for k in diff: print("DIFF",k[0],AT[k]["rel"],owner(AT[k])[1:],"mine",A[k][3:5],P[A[k][3]]["display_ar"],"| khoei",[(p,P[p]["display_ar"][:34],w) for p,w in H[k].items()])
    for k in new: print("NEW",k[0],AT[k]["rel"],owner(AT[k])[1:],"|",[(p,P[p]["display_ar"][:34],w) for p,w in H[k].items()])
