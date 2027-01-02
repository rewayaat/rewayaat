"""isnad_back.pkl -> release_isnad.jsonl, was_isnad.jsonl: the served fields with the steps and footnote added"""
import json,pickle,re,urllib.request as u,html,sys
from collections import Counter
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/notes")
from reading_aids import wrap
OUT,ex,_=pickle.load(open("isnad_back.pkl","rb"))
N=("chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied","notes","notes_ar")
BY={"Kulayni":("al-Kulaynī","الكليني"),"Saduq":("al-Ṣadūq","الصدوق"),"Tusi":("al-Ṭūsī","الطوسي"),"Mufid":("al-Mufīd","المفيد"),"Numani":("al-Nuʿmānī","النعماني"),"Qummi":("Ibn Qūlawayh","ابن قولويه"),"Ahwazi":("al-Ḥusayn b. Saʿīd al-Ahwāzī","الحسين بن سعيد الأهوازي")}
IND=str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩"); MK="[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]*"
OP=re.compile(r"(?:و"+MK+r"\s*)?(?:قال"+MK+r"\s*)?"+r"".join(c+MK for c in "ب")+r"[^\s]*?(?:\s*[^\s]+){0,1}?\s*"+"")
lo=lambda w:MK.join(w)+MK
A="[اإأ]"
PH=re.compile(r"(?:و"+MK+r"\s*)?ب"+MK+"(?:"+lo("هذا")+r"\s*ا"+MK+"ل"+MK+"|"+"ا"+MK+"ل"+MK+"|"+")"+A+MK+lo("سناد")+"(?:ه"+MK+")?")
def note(R,i):
    en,ar=BY[i.rsplit(":",1)[0].rsplit("-",1)[1]]; n=R["number"]
    what=("“by this chain” (<i>bi-hādhā al-isnād</i>)","«بهذا الإسناد»") 
    return (f'<b>The start of this chain</b>: {en} says only “by this chain”, which means the chain he had just given in <a href="/hadith/{R["entry"]}">hadith {n}</a>. The Rijāl tab shows the full chain.',
            f'<b>أول هذا السند</b>: اكتفى {ar} بقوله «بهذا الإسناد»، ومراده السند الذي ذكره قبل ذلك في <a href="/ar/hadith/{R["entry"]}">الحديث {n.translate(IND)}</a>. والسند كاملًا في تبويب الرجال.')
# the kind of each step, and the candidates of an undecided one, as the narrations that print them have it
K={}; src=sorted({R["entry"] for R in OUT.values()}|{x for z in pickle.load(open("isnad_from.pkl","rb")).values() for x in z})
for a in range(0,len(src),300):
    for d in json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes=chain_people",json.dumps({"ids":src[a:a+300]}).encode(),{"Content-Type":"application/json"}),timeout=60))["docs"]:
        for q in (d.get("_source") or {}).get("chain_people") or []: K.setdefault((q.get("p") or "",q["t"]),q)
GLUE=re.compile(r"\s*"+"ع"+MK+"ل"+MK+"ي"+MK+"ه"+MK+"("+"م"+MK+"ا?"+MK+")?$")
live=pickle.load(open("live_all.pkl","rb")); pl=lambda t:re.sub(MK[:-1]+"+","",t)
PTR=re.compile("^(و ?)?عنه$"); BYV={}
for i in live: BYV.setdefault(i.rsplit(":",1)[0],[]).append(i)
def named(p,i):
    """how the book itself last named him before this narration"""
    v,n=i.rsplit(":",1); n=int(re.match(r"\d+",n)[0]); best=(0,None)
    for j in BYV[v]:
        k=int(re.match(r"\d+",j.rsplit(":",1)[1])[0])
        if best[0]<k<n:
            for q in live[j]["chain_people"]:
                if q.get("p")==p and not PTR.match(pl(q["t"])) and len(pl(q["t"]).split())>1: best=(k,q["t"])
    return best[1]
SURAH={i for i in ex["surah"] if i in OUT}
ids=sorted(OUT); c=Counter(); skip=[]
with open("release_isnad.jsonl","w") as f, open("was_isnad.jsonl","w") as w:
    for a in range(0,len(ids),300):
        r=json.load(u.urlopen(u.Request("http://localhost:9301/rewayaat_hadith/_mget?_source_includes=arabic,english,"+",".join(N),json.dumps({"ids":ids[a:a+300]}).encode(),{"Content-Type":"application/json"}),timeout=60))
        for d in r["docs"]:
            i=d["_id"]; s=d["_source"]; P=s.get("chain_people") or []; R=dict(OUT[i])
            if s.get("chain_supplied"): c["supplied already"]+=1; continue
            R["again"]=True; end=R.pop("end",False); m=len(R["people"])
            for q in R["people"]:
                if "]" in q["t"] and "[" not in q["t"]: q["t"]=q["t"].split("]",1)[1].strip(); c["name cleaned"]+=1
                k=K.get((q.get("p") or "",q["t"]))
                if k is None: c["kind unknown"]+=1; q["k"]="imam" if re.match(r"i\d",q.get("p") or "") else "name"
                else: q.update({x:k[x] for x in("k","c","rf") if k.get(x)})
                if GLUE.search(q["t"]): q["t"]=GLUE.sub("",q["t"]).strip(); c["honorific off the name"]+=1
            bad=False
            for q in R["people"]:
                if PTR.match(pl(q["t"])):
                    t=named(q["p"],i) if q.get("p") else None
                    if t: q["t"]=t; q["k"]="name"; c["«عنه» named"]+=1
                    else: bad=True
            if bad: c["left: «عنه» nobody settled"]+=1; continue
            w.write(json.dumps({"id":i,**s},ensure_ascii=False)+"\n")
            if not P:
                x=PH.search(s["arabic"][:120])
                if not x: skip.append(i); c["phrase not found"]+=1; continue
                P=[{"p":"","r":R["entry"],"s":x.start(),"e":x.end(),"t":x[0],"g":"","k":"backref_chain","rn":R["number"],"o":"backref_chain"}]; c["phrase made a step"]+=1
            if i in SURAH:
                P=json.loads(json.dumps(P)); L=json.loads(json.dumps(s.get("chain_links") or []))
                for at,who in((R["at"],("n000086","al-hasan-ibn-ali-ibn-abi-hamza")),(R["at"]+1,("n015164","ali-ibn-abi-hamza-al-bataini"))):
                    if at>=len(P) or (at>R["at"] and pl(P[at]["t"]) not in("أبيه","أبیه")) or P[at].get("p")==who[0]: continue
                    c["relinked" if P[at].get("p") else "linked"]+=1; q=P[at]; q.pop("c",None); q.pop("rf",None); q.update(p=who[0],g=who[1],o="chosen")
                    L=sorted([x for x in L if x["s"]!=q["s"]]+[{"p":who[0],"s":q["s"],"t":q["t"],"e":q["e"],"g":who[1]}],key=lambda x:x["s"])
                s={**s,"chain_links":L}
            assert all(q["t"] in s["arabic"][max(0,q["s"]-3):q["e"]+3] for q in P if i in SURAH or not s.get("chain_people")), i
            assert R["at"]<len(P) and len(R["to"])==m, i
            new={"id":i,**{k:s.get(k) for k in N},"chain_people":P,"chain_supplied":[R]}
            if 'data-aid="before"' not in (s.get("notes") or ""):
                e,ar=note(R,i); new["notes"]=(s.get("notes") or "")+wrap("before",e); new["notes_ar"]=(s.get("notes_ar") or "")+wrap("before",ar)
            f.write(json.dumps(new,ensure_ascii=False)+"\n"); c["written"]+=1; c["whole chain" if end else "start"]+=1; c["has links to add"]+=0
print(dict(c),skip[:10])
