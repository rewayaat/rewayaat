"""Imams left unlinked, and «by this chain» sent past the nearest chain -> imam_want.jsonl / imam_was.jsonl"""
import json,re,sys,pickle,urllib.request as u
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/notes"); from reading_aids import wrap
SL={"i00":"the-prophet-muhammad","i01":"ali-ibn-abi-talib","i02":"al-hasan-ibn-ali","i03":"al-husayn-ibn-ali","i04":"ali-ibn-al-husayn-al-sajjad","i05":"muhammad-al-baqir","i06":"jafar-al-sadiq","i07":"musa-al-kazim","i08":"ali-al-rida","i09":"muhammad-al-jawad","i10":"ali-al-hadi","i11":"al-hasan-al-askari","i13":"fatima-al-zahra"}
NM={"i03":("Imam al-Ḥusayn ibn ʿAlī","الإمام الحسين بن علي"),"i04":("Imam ʿAlī ibn al-Ḥusayn","الإمام علي بن الحسين"),"i05":("Imam Muḥammad al-Bāqir","الإمام محمد بن علي الباقر"),"i07":("Imam Mūsā al-Kāẓim","الإمام موسى بن جعفر الكاظم")}
u1="Uyun-akhbar-al-Rida-Volume-1-Saduq:";u2="Uyun-akhbar-al-Rida-Volume-2-Saduq:"; M=re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]"); pl=lambda s:M.sub("",s)
# (narration, step, Imam, does the print need explaining)
H=[(u2+"214",5,"i04",0),(u1+"71",4,"i09",0),(u1+"150",9,"i03",0),(u1+"180",8,"i04",1),(u1+"224",10,"i04",1),(u1+"230",8,"i01",0),(u1+"264",9,"i03",1),(u2+"331",4,"i07",1),(u2+"343",8,"i05",1),(u2+"392",6,"i07",1),(u2+"401",5,"i08",0),(u2+"409",8,"i03",1),(u2+"452",7,"i04",1),(u2+"452",8,"i03",0),
 ("Al-Amali-Saduq:456",6,"i05",0),("Al-Amali-Saduq:669",4,"i10",0),("Al-Khisal-Saduq:1246",6,"i05",0),("Al-Khisal-Saduq:821",7,"i05",0),("Al-Khisal-Saduq:821",8,"i04",0),("Al-Khisal-Saduq:1204",9,"i01",0),("Kamil-al-Ziyarat-Qummi:88",2,"i08",0),("Tahdhib-al-Ahkam-Volume-5-Tusi:1315",4,"i06",0),("Tahdhib-al-Ahkam-Volume-1-Tusi:1376",5,"i06",0),("Tahdhib-al-Ahkam-Volume-5-Tusi:1316",3,"i06",0),("Kitab-al-Ghayba-Numani:33",5,"i01",0),(u2+"352",1,"i01",0),(u2+"151",1,"i04",0),("Man-La-Yahduruh-al-Faqih-Volume-2-Saduq:1018",4,"i11",0),("Man-La-Yahduruh-al-Faqih-Volume-3-Saduq:869",2,"i07",0),("Mishkat-al-Anwar-Tabrisi:1384",0,"i05",0),("Mishkat-al-Anwar-Tabrisi:1431",0,"i05",0),
 ("Man-La-Yahduruh-al-Faqih-Volume-5-Saduq:375",9,"i13",0),("Maani-al-Akhbar-Saduq:782",8,"i13",0),(u2+"279",9,"i13",0),("Al-Amali-Saduq:289",11,"i13",0)]
D=pickle.load(open("live_k.pkl","rb")); W=pickle.load(open("imam_wide.pkl","rb")); nz=lambda s:re.sub(r"^(أبا|أبو|ابا|ابو|ابي) ","أبي ",pl(s)).strip()
F=defaultdict(Counter)
for d in D.values():
    P=d.get("chain_people") or []
    for a in range(1,len(P)):
        if P[a-1].get("p") and P[a].get("p"): F[(P[a-1]["p"],nz(P[a]["t"]))][P[a]["p"]]+=1
done={(h[0],h[1]) for h in H}; auto=[]
for i,a in W:
    P=D[i]["chain_people"] if i in D else []
    if not 0<a==len(P)-1 or P[a].get("p") or not P[a-1].get("p") or (i,a) in done: continue
    f=F[(P[a-1]["p"],nz(P[a]["t"]))]; top=f.most_common(1)
    if top and top[0][1]>=5 and len(f)==1 and top[0][0] in SL: auto.append((i,a,top[0][0],0))
skip=[x for x in pickle.load(open("isnad_skip.pkl","rb"))[0] if x[0]!=u2+"330"]; fixed=dict.fromkeys(h[0] for h in H+auto)
bor={i:[] for i,d in D.items() if any(r.get("entry") in fixed or any(r.get("entry")==s[1] for s in skip if s[0]==i) for r in d.get("chain_supplied") or [])}
ids=sorted(set(fixed)|set(bor)|{s[0] for s in skip}|{s[2][-1] for s in skip}|{u2+"330"})
FD="arabic,english,chain_people,chain_links,chain_links_en,chain_shape,chain_supplied,notes,notes_ar"
ask=lambda b:json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes="+FD,json.dumps({"ids":b}).encode(),{"Content-Type":"application/json"}),timeout=60))["docs"]
with ThreadPoolExecutor(3) as ex: S={d["_id"]:d["_source"] for r in ex.map(ask,[ids[a:a+200] for a in range(0,len(ids),200)]) for d in r}
N=json.loads(json.dumps(S)); c=Counter(); log=[]; was_t={}
for i,a,p,say in H+auto:
    n=N[i]; q=n["chain_people"][a]; 
    if q.get("p"): log.append((i,a,"already",q["p"])); continue
    for k in("c","rf","r","rn"): q.pop(k,None)
    q.update(p=p,g=SL[p],k="imam",o="chosen"); n["chain_links"]=sorted([x for x in n.get("chain_links") or [] if x["s"]!=q["s"]]+[{"p":p,"s":q["s"],"t":q["t"],"e":q["e"],"g":SL[p]}],key=lambda x:x["s"])
    c["by hand" if (i,a,p,say) in H else "by the man before him"]+=1
    if say:
        e,r=NM[p]; w=q["t"]
        n["notes"]=(n.get("notes") or "")+wrap("slip",f'<b>A slip in this chain</b>: the Arabic prints «{w}» where {e} (a.s.) is meant, as the published translation has it.')
        n["notes_ar"]=(n.get("notes_ar") or "")+wrap("slip",f'<b>سهو في هذا السند</b>: في المطبوع «{w}»، والمراد {r} عليه السلام، كما في الترجمة المنشورة.')
L="Al-Amali-Saduq:349"
for f,t in(("notes","<b>A slip in this chain</b>: the Arabic prints «أَبِيهِ مُحَمَّدٍ» between Imam Mūsā al-Kāẓim and Imam Muḥammad al-Bāqir (a.s.). Imam Jaʿfar al-Ṣādiq (a.s.) is meant."),("notes_ar","<b>سهو في هذا السند</b>: في المطبوع «أبيه محمد» بين الإمام الكاظم والإمام الباقر عليهما السلام، والمراد الإمام جعفر الصادق عليه السلام.")): N[u2+"279"][f]=(N[u2+"279"].get(f) or "")+wrap("slip",t)
N[u2+"214"]["notes"]=(N[u2+"214"].get("notes") or "")+wrap("slip",f'<b>Slips in this chain</b>: the Arabic prints al-Ḥusayn ibn ʿAlī twice. The first is Imam ʿAlī ibn al-Ḥusayn (a.s.). It also leaves out Imam Jaʿfar al-Ṣādiq (a.s.) between his son and his father, and al-Tamīmī’s father between him and Imam al-Riḍā (a.s.). The same chain is given in full in <a href="/hadith/{L}">al-Amālī, hadith 349</a>.')
N[u2+"214"]["notes_ar"]=(N[u2+"214"].get("notes_ar") or "")+wrap("slip",f'<b>سهو في هذا السند</b>: تكرّر في المطبوع «الحسين بن علي»، والمراد بالأول الإمام علي بن الحسين عليه السلام. وسقط منه الإمام جعفر الصادق عليه السلام بين ابنه وأبيه، ووالد التميمي بينه وبين الإمام الرضا عليه السلام. والسند تامّ في <a href="/ar/hadith/{L}">الأمالي، الحديث ٣٤٩</a>.')
step=lambda q:{k:q[k] for k in("p","t","g","k","c","rf") if k in q}
AR=str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩")
num=lambda p:int(p["p"][1:]) if re.match(r"i\d\d$",p.get("p") or "") else None
for i,old,mid in skip:
    src=mid[-1]; n=N[i]; r=next(x for x in n["chain_supplied"] if x["list"]=="before"); s=N[src]; P=s["chain_people"]; sh=s.get("chain_shape"); to=sh["to"] if sh else [[a+1] if a+1<len(P) else [] for a in range(len(P))]
    x=n["chain_people"][r["at"]] if r["at"]<len(n["chain_people"]) else None; k=len(P)
    if x:                                       # what the earlier chain says of this Imam and of those before him is left out
        xn=num(x)
        while k and num(P[k-1]) is not None and (xn is None or num(P[k-1])<=xn or num(P[k-1])==13 or src.endswith("Kulayni:582")): k-=1
    r.update(entry=src,number=src.rsplit(":",1)[1],people=[step(q) for q in P[:k]],to=[sorted({min(y,k) for y in z}) or [k] for z in to[:k]])
    for f in("notes","notes_ar"):
        o,nn=old.rsplit(":",1)[1],src.rsplit(":",1)[1]; t=n[f].replace(old+'"',src+'"').replace(f">hadith {o}<",f">hadith {nn}<").replace(f"الحديث {o.translate(AR)}<",f"الحديث {nn.translate(AR)}<"); assert t!=n[f],i; n[f]=t
    for q in n["chain_people"]:
        if q.get("k")=="backref_chain": q["r"],q["rn"]=src,src.rsplit(":",1)[1]
    c["sent to the nearer chain"]+=1; log.append((i,src,[pl(q["t"])[:14] for q in P[:k]],"->",x and pl(x["t"])))
n=N[u2+"330"]; n["chain_supplied"]=[]; n["notes"]=re.sub(r'<p class="aid" data-aid="before">.*?</p>',"",n["notes"]); n["notes_ar"]=re.sub(r'<p class="aid" data-aid="before">.*?</p>',"",n["notes_ar"]); c["left vague again"]+=1
new={i:{q["t"]:(q["p"],q["g"]) for q in N[i]["chain_people"] if any(h[0]==i and N[i]["chain_people"][h[1]] is q for h in H+auto)} for i in fixed}
for i in bor:
    for r in N[i]["chain_supplied"] or []:
        for q in r.get("people") or []:
            w=new.get(r.get("entry"),{}).get(q["t"])
            if w and not q.get("p"): q.update(p=w[0],g=w[1],k="imam"); q.pop("c",None); c["Imam linked in a borrowed chain"]+=1
# the English: «Muhammad ibn Ali (a.s.)» left plain though the Arabic step is settled
E={"i03":r"Al-Huss?[ae]yi?n ibn Ali(?! ibn)","i04":r"Ali ibn Al-Huss?[ae]yi?n","i05":r"Muhammad ibn Ali(?! ibn)","i06":r"Ja.far ibn Muhammad(?! ibn)","i07":r"Musa ibn Ja.far(?! ibn)","i08":r"Ali ibn Musa(?: A[lr]-Ridha.?)?(?! ibn)"}
for i,n in N.items():
    if "Uyun" not in i: continue
    T=n.get("english") or ""; K=list(n.get("chain_links_en") or []); have={x["p"] for x in K}; ps=Counter(q.get("p") for q in n["chain_people"])
    for p,pat in E.items():
        if ps[p]!=1 or p in have or (p=="i05" and ps["i09"]) or (p=="i08" and False): continue
        m=[z for z in re.finditer(pat,T[:1100]) if re.match(r"\s*(\([^)]{1,14}\)\s*){0,2}\((a\.?s\.?|s|MGB)\)",T[z.end():]) or True]
        if len(m)==1 and all(z["e"]<=m[0].start() or z["s"]>=m[0].end() for z in K): K.append({"p":p,"s":m[0].start(),"t":m[0][0],"e":m[0].end(),"g":SL[p]}); c["English name linked"]+=1
    if len(K)!=len(n.get("chain_links_en") or []): n["chain_links_en"]=sorted(K,key=lambda x:x["s"])
for q in N["Tahdhib-al-Ahkam-Volume-2-Tusi:1267"]["chain_supplied"][0]["people"]:
    if pl(q["t"])=="عنه": q["t"]="محمد بن علي بن محبوب"; q["k"]="name"
ch=[i for i in N if N[i]!=S[i]]
for f,X in(("imam_want.jsonl",N),("imam_was.jsonl",S)): open(f,"w").write("".join(json.dumps({"id":i,**{k:v for k,v in X[i].items() if k not in("arabic","english")}},ensure_ascii=False)+"\n" for i in ch))
print(dict(c),"hadith",len(ch),"auto",len(auto)); print(*[l for l in log if l[1]!=u2+"279" or l[0].endswith(":280")],sep="\n"); import random; random.seed(1)
for i,a,p,_ in random.sample(auto,min(12,len(auto))): P=D[i]["chain_people"]; print(i,pl(P[a-1]["t"]),"<",pl(P[a]["t"]),"=",p,dict(F[(P[a-1]["p"],nz(P[a]["t"]))]))
