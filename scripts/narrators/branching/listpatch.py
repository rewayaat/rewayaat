import copy,json,pickle,re,urllib.request as u
from collections import Counter,defaultdict
pages=pickle.load(open("pages_live.pkl","rb")); NB=pickle.load(open("nb_live.pkl","rb")); out,grow,new=pickle.load(open("listfix.pkl","rb"))
ids=sorted({p for x in out for p in (NB.get(x[0]) or {}).get("ids",{})}|{x[2] for x in new}|{x[0] for x in new}); NM={}
import os
if os.path.exists("lists_names.pkl"): NM=pickle.load(open("lists_names.pkl","rb"))
ids=[i for i in ids if i not in NM]
for a in range(0,len(ids),300):
    for d in json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_narrators/_mget?_source=names_ar,also_named,display_ar,heading_ar",json.dumps({"ids":ids[a:a+300]}).encode(),{"Content-Type":"application/json"})))["docs"]:
        s=d.get("_source",{}); NM[d["_id"]]=(s.get("names_ar") or [])+[s.get("display_ar") or ""]+[(x.get("ar") or x.get("name_ar") or "") if isinstance(x,dict) else x for x in s.get("also_named") or []]
pickle.dump(NM,open("lists_names.pkl","wb"))
M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
def nz(s): return re.sub("[إأآٱ]","ا",M.sub("",s or "")).replace("ى","ي").replace("ة","ه").replace("أبي ","ابو ").replace("ابي ","ابو ").split()
# Read one by one: the book's name is another man's, whatever the page's collected spellings hold.
NOT={("سيف","التمار"),("الحسن","بن","سيف"),("ابو","يحيي","الصنعاني"),("الحسين","بن","حماد"),("علي","بن","الحسن"),("احمد","بن","ابو","عبد","الله"),("الحسن","بن","عبيد","الله"),("ابو","عبد","الله","البرقي")}
def loose(w): return [("بن" if x=="ابن" else x[2:] if x.startswith("ال") and len(x)>4 else x) for x in w]
def bears(p,name):
    w=nz(name)
    if tuple(w) in NOT: return False
    if not w: return False
    for x in NM.get(p,()):
        y=nz(x)
        if y[:len(w)]==w: return True                                                      # his name as far as the book gives it
        if w[0]=="ابن" and loose(y)[-len(w):]==loose(w): return True                        # by his father's name alone
        if "بن" not in w and w[0]!="عبد" and any(loose(y)[k:k+len(w)]==loose(w) for k in range(len(y))) and (len(w)>1 or "بن" not in y or y[-1]==w[0] or loose(y)[-1]==loose(w)[0]): return True   # kunya, title or nisba
    return False
FW=("narrated_from","chain_from","imams_from"); TO=("narrated_to","chain_to","imams_to"); P={}; log=[]; n=lambda x:pages.get(x,{}).get("slug",x)
def page(i): return P.setdefault(i,copy.deepcopy(pages[i]))
pid=lambda r:r.get("person_id") or r.get("imam_id")
def setids(r,s):
    if s: r["narration_ids"]=sorted(s); r["narrations"]=len(s)
    else: r.pop("narration_ids",None); r.pop("narrations",None)
def link(r,p): 
    q=pages[p]; r.update(person_id=p,slug=q["slug"],display_en=q.get("display_en"),display_ar=q.get("display_ar"))
def relink(i,f,r,p):
    """The printed row is his: one row for him on this side, the book's, with every citation."""
    d=page(i); have=set((NB[i]["ids"]).get(p,())); side=FW if f.endswith("from") else TO
    for g in side:
        for z in list(d.get(g) or []):
            if z is not r and pid(z)==p:
                if z.get("books"): return False
                d[g].remove(z)
    link(r,p); setids(r,have); return True
for i,f,o,c,w,b,st in out:
    d=page(i); r=[r for r in d[f] if pid(r)==o][0]; W={h for h,k in w}; real=Counter({p:len(W&set(v)) for p,v in (NB.get(i) or {}).get("ids",{}).items() if W&set(v)})
    side="after" if f.endswith("from") else "before"; wrongside=NB.get(i,{}).get("before" if side=="after" else "after",{})
    who=[p for p,k in real.items() if k==len(W) and p not in wrongside and p in pages and bears(p,r.get("name_ar"))]
    if len(W)==c and len(who)==1 and relink(i,f,r,who[0]): log.append(("relinked",n(i),f,r.get("name_ar"),n(o),"->",n(who[0]),c)); continue
    if tuple(nz(r.get("name_ar"))) in NOT-{("احمد","بن","ابو","عبد","الله")}: log.append(("LEFT, chain link in doubt",n(i),f,r.get("name_ar"),w[0][0],[n(p) for p in real][:3])); continue
    setids(r,set(r["narration_ids"])-W); log.append(("citations off",n(i),f,r.get("name_ar"),n(o),f"{len(W)} of {c}",[n(p) for p in who]))
for i,s,o,c in new:
    d=page(i); W=set(NB[i]["ids"][o]); side=FW if s=="after" else TO
    if any(pid(r)==o for g in side for r in d.get(g) or []): continue
    hit=[(g,r) for g in side[:2] for r in d.get(g) or [] if not pid(r) and bears(o,r.get("name_ar")) and (W&set(r.get("narration_ids") or []) or not r.get("narration_ids"))]
    full=[x for x in hit if W&set(x[1].get("narration_ids") or [])] or hit
    if len(full)>1 and not W&set(full[0][1].get("narration_ids") or []):
        same=[x for x in full if nz(x[1].get("name_ar")) in [nz(y) for y in NM[o]]]; full=sorted(same or full,key=lambda x:-len(nz(x[1].get("name_ar"))))[:1]
    if len(full)==1:
        g,r=full[0]; was=len(r.get("narration_ids") or []); foreign=set(r.get("narration_ids") or [])-W
        twin={h for z in(TO if s=="after" else FW) for q in pages[o].get(z) or [] if pid(q)==i for h in q.get("narration_ids") or []}
        if foreign and foreign<=twin: link(r,o); log.append(("linked",n(i),g,r.get("name_ar"),"(no link)","->",n(o),f"{was}->{was}")); continue
        if not foreign: relink(i,g,r,o); log.append(("linked",n(i),g,r.get("name_ar"),"(no link)","->",n(o),f"{was}->{len(W)}")); continue
        log.append(("LEFT foreign",n(i),g,r.get("name_ar"),n(o),len(foreign))); continue
    back=[(g,r.get("name_ar"),r.get("narrations"),[k for k in("books","place_doubt","unconfirmed","stated") if r.get(k)]) for g in ((TO if s=="after" else FW)) for r in pages[o].get(g) or [] if pid(r)==i]
    near=[(g,r.get("name_ar"),len(W&set(r.get("narration_ids") or [])),sorted(k for k in r if k not in("name","name_ar","narration_ids","narrations","books","books_ar","kind","stated","unsaid","names_en"))) for g in side for r in d.get(g) or [] if not pid(r) and W&set(r.get("narration_ids") or [])]
    if near or not back or o=="n000205": log.append(("LOOK",n(i),s,n(o),c,"his page:",back,"here:",near)); continue
    q=pages[o]; g="chain_from" if s=="after" else "chain_to"
    d.setdefault(g,[]).append({"name":q.get("display_en"),"name_ar":q.get("display_ar"),"display_en":q.get("display_en"),"display_ar":q.get("display_ar"),"person_id":o,"slug":q["slug"],"books":[],"books_ar":[],"narrations":len(W),"narration_ids":sorted(W),"kind":"chain","stated":False,"unsaid":False})
    log.append(("row added",n(i),g,n(o),len(W),back[0][1]))
for i,f,o,c,more in grow:
    for a,b,fs in ((i,o,f),(o,i,None)):
        if a not in pages: continue
        d=page(a)
        for g in ((f,) if fs else (TO if f.endswith("from") else FW)):
            for r in d.get(g) or []:
                if pid(r)==b and r.get("narration_ids"): setids(r,set(r["narration_ids"])|set(more))
# A row with the right man and no hadith beside him, where his own page cites them for this same pair.
now=lambda i:P.get(i) or pages[i]
cite={}
for i in pages:
    for f in FW[:2]+TO[:2]:
        for r in now(i).get(f) or []:
            if pid(r) and r.get("narration_ids"): cite.setdefault((i,pid(r),f.endswith("from")),set()).update(r["narration_ids"])
filled=[]
for (o,i,t),got in list(cite.items()):
    if i not in pages or (i,o,not t) in cite or (i,o,t) in cite: continue
    same=[f for f in((TO if t else FW)[:2]) for r in now(i).get(f) or [] if pid(r)==o]; other=[1 for f in((FW if t else TO)[:2]) for r in now(i).get(f) or [] if pid(r)==o]
    if len(same)!=1 or other: continue
    r=[r for r in page(i)[same[0]] if pid(r)==o][0]
    if any(r.get(k) for k in("place_doubt","unconfirmed","unsaid")): log.append(("not filled, in doubt",n(i),same[0],r.get("name_ar"),len(got))); continue
    setids(r,got); filled.append((n(i),same[0],r.get("name_ar"),n(o),len(got)))
# al-Ṣadūq's page lists fifty-one from this shaykh of his, and his own only one of them.
for r in page("n010253")["narrated_to"]:
    if pid(r)=="n001075": setids(r,set(NB["n010253"]["compiled_by"]["n001075"])|{h for q in page("n001075")["chain_from"] if pid(q)=="n010253" for h in q["narration_ids"]})
print("filled",len(filled),"rows, citations",sum(x[4] for x in filled)); print(Counter(x[0] for x in log if x[0].startswith("not f")),[x for x in log if x[0].startswith("not f")][:3])
C={}
for i,d in P.items():
    for g in ("chain_from","chain_to"): pass
    if d.get("chain_only_count") is not None: d["chain_only_count"]=pages[i]["chain_only_count"]+sum(len(d.get(g) or [])-len(pages[i].get(g) or []) for g in("chain_from","chain_to"))
    ch=[k for k in d if d[k]!=pages[i].get(k)]
    if ch: C[i]={"before":{k:pages[i].get(k) for k in ch},"after":{k:d[k] for k in ch}}
json.dump(C,open("lists_change.json","w"),ensure_ascii=False); print(len(C),"pages",Counter(x[0] for x in log))
for x in sorted(log,key=lambda x:x[0]): print(*x)
u_=Counter(); 
for i,d in pages.items():
    for g in FW+TO:
        for r in d.get(g) or []:
            if not pid(r) and r.get("narration_ids"): u_["rows with no link that cite chains"]+=1
print(u_)

pickle.dump(log,open("lists_log.pkl","wb"))
