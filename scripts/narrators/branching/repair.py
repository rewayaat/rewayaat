"""merged.jsonl -> repaired.jsonl, changes.jsonl. Local files only."""
from settle import *
import sys
sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/narrators")
import chain_links_en as en
L=defaultdict(Counter)
for r,i,p,t,up,dn in rows:
    if p.get("p"): L[t][p["p"]]+=1
vocab=Counter(w for t,c in L.items() for w in t.split() for _ in range(sum(c.values())))
SP=json.load(open("spellings.json")); SW={}
def bare(w): return re.sub("^ال","",w).replace("ا","")
def bears(p,t):
    """his page carries every word of the printed name"""
    if p not in SP: return p.startswith("i")
    if p not in SW: SW[p]={bare(w) for x in SP[p] for w in N(x).split()}
    return all(bare(w) in SW[p] for w in t.split() if w not in("بن","ابن","ابي","ابو"))
def who(t): return L[t].most_common(1)[0][0] if L[t] else None
slug={}
for r in R:
    for p in r["people"]:
        if p.get("p") and p.get("g"): slug[p["p"]]=p["g"]
        for c in p.get("c") or []: slug.setdefault(c["p"],c["g"])
slug.setdefault("n010176","uqba-ibn-qays"); slug.setdefault("n000669","abd-al-salam-ibn-salih-abu-al-salt-al-harawi"); slug.setdefault("n000670","abd-al-salam-ibn-salim-al-bajali"); slug.setdefault("n001535","salman-al-farsi")
IM={"محمد بن علي":"i05","علي بن الحسين":"i04","الحسين بن علي":"i03","الحسين بن علي بن ابي طالب":"i03","علي بن ابي طالب":"i01","امير المؤمنين علي بن ابي طالب":"i01","جعفر بن محمد":"i06","موسي بن جعفر":"i07","علي بن موسي":"i08","جعفر":"i06","محمد":"i05"}
SON={"i05":"i06","i04":"i05","i03":"i04","i01":"i03","i06":"i07","i07":"i08","i08":"i09"}
SALMAN={(x["id"],x["t"]) for x in json.load(open("salman_links.json"))}
hs=who("الحسن بن سعيد"); mah=who("علي بن مهزيار")
B={ # (name, the man he told): the man, the book's words
 ("الحسن","n067140","n000520"):None,
}
TOP={"النبي":"i00","رسول الله":"i00","امير المومنين":"i01","الصادق":"i06","الرضا":"i08","الصادق جعفر بن محمد":"i06"}
def hand(r,t,up,dn,p):
    d=next(iter(dn),""); 
    if (r["id"],p["t"]) in SALMAN: return "n001535","he hears the Prophet, or is blessed as Salman"
    if t=="عقبه" and "n000556" in dn: return "n010176","Tusi: «عقبة بن قيس، والد صالح بن عقبة»; Najashi: «روى صالح عن أبيه»"
    if t=="اخيه الحسين" and any("يقطين" in slugar(x) for x in dn): return "n006680","Khoei: «الحسين بن علي بن يقطين… روى عنه أخوه الحسن»"
    if t in("اخيه ابي الحسن","اخيه موسي","اخيه موسي بن جعفر") and "n000688" in dn: return "i07","Fihrist: «علي بن جعفر… ومسائل لأخيه موسى الكاظم»"
    if t=="علي بن جعفر" and up&{"i07","~اخيه","~اخيه موسي","~اخيه موسي بن جعفر","~اخيه ابي الحسن"}: return "n000688","Fihrist: «علي بن جعفر… ومسائل لأخيه موسى الكاظم»"
    if t=="اخيه علي" and any("ibrahim-ibn-mahziyar" in slug.get(x,"") for x in dn): return mah,"Najashi: «وروى كتب علي بن مهزيار أخوه إبراهيم»"
    if t in("اخيه الحسن","اخيه الحسن بن سعيد") and "n067140" in dn and hs: return hs,"al-Husayn b. Sa'id's brother al-Hasan; the name is linked so in full elsewhere"
    if t=="الحسن" and "n067140" in dn and any("zura" in slug.get(x,"") for x in up) and hs: return hs,"the same chain is printed «الحسين بن سعيد عن أخيه الحسن عن زرعة»"
    if t=="جعفر" and dn&{"n000574","n000581"} and "~ابيه" in up|{""} or t=="جعفر" and dn&{"n000574","n000581"}: return "i06","Najashi: «طلحة بن زيد… روى عن جعفر بن محمد عليه السلام»; the same of Ibn Maymun"
    if t in("ابي الصباح",) and any("muhammad-ibn-fudayl" in slug.get(x,"") or "fudayl" in slug.get(x,"") for x in dn): return "n000040","Fihrist: «إبراهيم بن نعيم… محمد بن الفضيل عنه»"
    if t in("عبد السلام بن صالح الهروي","ابي الصلت عبد السلام بن صالح الهروي","عبد السلام بن صالح ابو الصلت الهروي","عبد السلام بن صالح ابي الصلت الهروي"): return "n000669","Najashi: «عبد السلام بن صالح أبو الصلت الهروي»"
    if t=="عبد السلام بن سالم" : return "n000670","Najashi: «عبد السلام بن سالم البجلي»"
    if t=="الوشا" and any("mualla" in slug.get(x,"") or "mu-alla" in slug.get(x,"") for x in dn): return "n000093","Khoei: «الوشاء… روى عنه معلى بن محمد»"
    if t=="اسماعيل بن مسلم" and "i06" in up: return "n000063","Tusi: «إسماعيل بن مسلم، وهو ابن أبي زياد السكوني»"
    if t in("ابي علي بن راشد","ابو علي بن راشد"): return "n002348","Tusi: «الحسن بن راشد، يكنى أبا علي… بغدادي، ثقة»; Khoei has «أبو علي بن راشد» as the same man"
    if not up and t in TOP: return TOP[t],"the Prophet or the Imam by his own title, at the head of the chain"
    if t in("ابي","حدثنا ابي") and "Saduq" in r["id"] and (not dn or dn=={"n000920"} or dn=={"~الكتاب"}): return "n000710","al-Saduq's own «my father», at the start of his chain"
    if t=="علي بن الحسين السعدابادي": return "n002800","Tusi: «علي بن الحسين السعد آبادي»"
    if t=="علي" and "~ابيه" in up|{"~"+N(x) for x in ()} and (dn=={"n001052"} or not dn) and (r["id"].startswith("Al-Kafi") or dn): return "n000706","al-Kulayni's teacher Ali b. Ibrahim, from his father: Najashi and Khoei list his narrations from Ibrahim b. Hashim"
    return None
def slugar(x): return "يقطين" if "yaqt" in slug.get(x,"") else ""
NOT=re.compile(r"^(?:و?خبر اخر|نص اخر|و?قد|اله|و?اله|عبد|كل|حج|لو|حر|خص|ص|قا|بي|الا|بالاسناد الاول)$")
def fathers(r,i,t,dn,P,stu):
    if not t.startswith("ابيه "): return None
    k=IM.get(re.sub(r" (?:عليه|عليهم|عليهما|السلام|الباقر|الصادق|الكاظم|الرضا|زين العابدين|السجاد|الشهيد|سيد العابدين)\b.*","",t[5:]).strip()); 
    if not k or len(stu)!=1: return None
    q=P[stu[0]]; 
    return (k,"father of the Imam before him in the chain") if q.get("p")==SON.get(k) or (k=="i01" and q.get("p") in("i02","i03")) else None
OPEN={"ابي بصير","الحلبي","محمد بن قيس"}
def line_of_imams(P,to):
    """«جعفر بن محمد عن أبيه محمد بن علي عن أبيه علي بن الحسين»: three or more, son from father, in order"""
    def k(p):
        t=re.sub(r"^(?:ابيه|سيدي|ابي|مولاي|الامام|حدثني)\s+","",N(p["t"])); t=re.sub(r"^(?:ابي عبد الله|ابي جعفر|ابي الحسن)\s+(?=\S+ بن)","",t)
        t=re.sub(r"\s+(?:عليه|عليهم|عليهما|السلام|الباقر|الصادق|الكاظم|الرضا|زين العابدين|السجاد|الشهيد|سيد العابدين).*$","",t)
        m=re.match(r"علي بن موسي(?: بن جعفر)?$",t); 
        return p["p"] if (p.get("p") or "").startswith("i") else ("i08" if m else IM.get(t) if len(t.split())>2 else None)
    out=set()
    for a in range(len(P)):
        run=[a]
        while len(to[run[-1]])==1 and k(P[run[-1]]) and k(P[to[run[-1]][0]]) and SON.get(k(P[to[run[-1]][0]]))==k(P[run[-1]]): run.append(to[run[-1]][0])
        if len(run)>=3: out|={(j,k(P[j])) for j in run}
    return [(j,m) for j,m in out if not P[j].get("p")]
NOBODY=set(json.load(open("nobody.json")))
GENERIC={"غيره","غيرهما","غيرهم","غير واحد","ابيه","اخيه","رجل","جماعه"}
def main():
    chg=open("changes.jsonl","w"); out=open("repaired.jsonl","w"); n=Counter(); kinds=Counter()
    for r in R:
        P=r["people"];to=r["to"] or []; 
        # 1. words that are nobody
        gone=set()
        for i,p in enumerate(P):
            t=N(p["t"]); after=[k for k,x in enumerate(to) if i in x]
            if p.get("p") or p.get("k") not in("name","imam",None) or p.get("k")=="imam" and t not in NOBODY: continue
            if NOT.match(t) or t in NOBODY and not p.get("c") or (after and all(P[k].get("k")=="imam" and P[k].get("p") for k in after) and not to[i] and not p.get("c")
                    and not any(vocab[w]>=2 for w in t.split() if w not in("بن","ابن","عبد","ابي","الله"))): gone.add(i)
        if gone:
            for i in sorted(gone): chg.write(json.dumps({"id":r["id"],"what":"not a man","t":P[i]["t"]},ensure_ascii=False)+"\n"); n["not a man"]+=1
            def past(j,seen=()):
                return [j] if j not in gone else [y for z in to[j] if z not in seen for y in past(z,seen+(j,))]
            keep=[i for i in range(len(P)) if i not in gone]; at={i:k for k,i in enumerate(keep)}
            to=[sorted({at[y] for z in to[i] for y in past(z)}) for i in keep]; P=[P[i] for i in keep]
            for key in("alt","same","unclear"):
                v=r.get(key)
                if v: r[key]=[[at[y] for y in x if y in at] if isinstance(x,list) else at[x] for x in v if isinstance(x,list) or x in at]
        r["people"],r["to"]=P,to
        # 2. who he is; from the Prophet's end, so that a father is known before his father
        for j,m in line_of_imams(P,to):
            chg.write(json.dumps({"id":r["id"],"what":"named","t":P[j]["t"],"to":m,"g":slug.get(m,""),"why":"the Imams, son from father, three or more in order","rule":"line of Imams","was":[c["p"] for c in P[j].get("c") or []]},ensure_ascii=False)+"\n")
            n["named: line of Imams"]+=1; P[j].update(p=m,g=slug.get(m,""),o="one",k="imam"); P[j].pop("c",None)
        for again in range(6):
            moved=False; up,dn=ends(r)
            for i,p in enumerate(P):
                if p.get("p") or p.get("k") in("collective","backref_chain"): continue
                t=N(p["t"]); stu=[k for k,x in enumerate(to) if i in x]
                U2={x for x in up[i] if not x.startswith("i")}
                g=hand(r,t,up[i],dn[i],p) or fathers(r,i,t,dn[i],P,stu)
                why="book"
                if not g and p.get("k") in("name",None) and t not in("ابيه","عنه","وعنه","جده","اخيه","ابي","عمه","احدهما","غيره"):
                    solid=lambda X:{x for x in X if not x.startswith("~")}
                    D2=solid(dn[i]); U2=solid(U2)
                    if t in OPEN: continue
                    s=rule(t,U2 if not any(x.startswith("i") for x in up[i]) else set(),D2)
                    if not s and any(x.startswith("i") for x in up[i]):
                        s=rule(t,solid(up[i]),D2); s=None if s and s[0]=="his teacher" else s
                    # an Imam's shared name is not settled by who heard it
                    if s and s[1].startswith("i") and t in("ابي جعفر","ابي الحسن","ابي الحسن الاول") and not(s[0]=="both sides" or s[0]=="his student" and s[2]>=25): s=None
                    if s and t=="احمد بن محمد" and any(P[k].get("k")=="collective" or "عده" in N(P[k]["t"]) for k in stu): s=None
                    if s: g=(s[1],f"{s[0]}: the same name stands there for him {s[2]} other times, and for no one else"); why=s[0]
                if not g and p.get("from") and L[t] and len(L[t])==1 and sum(L[t].values())>=3 and len(t.split())>=2:
                    g=(who(t),f"the full name is only ever his, {sum(L[t].values())} times"); why="full name"
                if g and any(k!=i and P[k].get("p")==g[0] and any(k in x and i in x for x in to) for k in range(len(P))): g=None   # not the man beside him
                if not g and p.get("from") and not p.get("p"):
                    # the link the shared box had stays with the one it was made for
                    f=next((x for x in p["from"] if x.get("p")),None)
                    if f:
                        kin=[k for k in range(len(P)) if any(x.get("p")==f["p"] and x["t"]==f["t"] for x in P[k].get("from") or [])]
                        man=[k for k in kin if not P[k].get("p") and P[k].get("k")!="collective" and N(P[k]["t"]) not in GENERIC and not re.match(r"ابي (?:عبد الله|جعفر|الحسن|ابراهيم)",N(P[k]["t"]))]
                        man=[k for k in man if bears(f["p"],N(P[k]["t"]))]; fits=[k for k in man if L[N(P[k]["t"])][f["p"]]>0]
                        if i in (fits if len(fits)==1 else man if len(man)==1 else []): g=(f["p"],"the link the shared box had"); why="kept"
                if g and g[0]:
                    chg.write(json.dumps({"id":r["id"],"what":"named","t":p["t"],"to":g[0],"g":slug.get(g[0],""),"why":g[1],"rule":why,"was":[c["p"] for c in p.get("c") or []],"from":p.get("from")},ensure_ascii=False)+"\n")
                    n["named: "+why]+=1; p.update(p=g[0],g=slug.get(g[0],""),o="one"); p.pop("c",None); p.pop("rf",None); moved=True
                    if g[0].startswith("i"): p["k"]="imam"
            if not moved: break
        if r["id"] in("Tahdhib-al-Ahkam-Volume-2-Tusi:70","Tahdhib-al-Ahkam-Volume-2-Tusi:82"):
            for p in P:
                if N(p["t"])=="داود بن ابي يزيد":
                    chg.write(json.dumps({"id":r["id"],"what":"named","t":p["t"],"to":"n035968","g":slug.get("n035968",""),"why":"the chain's own words: «داود بن أبي يزيد وهو داود بن فرقد» (it links to another page now)","rule":"book","was":[p.get("p","")]},ensure_ascii=False)+"\n")
                    p.update(p="n035968",g=slug.get("n035968","")); n["the chain says who he is"]+=1
        for i,p in enumerate(P):
            if N(p["t"])=="احمد بن محمد" and not p.get("p") and r["id"].startswith("Al-Kafi") and any(i in x and (P[k].get("k")=="collective" or "عده من اصحابنا" in N(P[k]["t"])) for k,x in enumerate(to)):
                was=[c["p"] for c in p.get("c") or []]
                p.update(c=[{"p":"n000220","g":slug["n000220"],"h":"الأشعري","n":"أحمد بن محمد بن عيسى الأشعري"},{"p":"n000205","g":slug["n000205"],"h":"البرقي","n":"أحمد بن محمد بن خالد البرقي"}],o="several",p="",g=""); n["list put right: the two Ahmads"]+=1
                chg.write(json.dumps({"id":r["id"],"what":"list","t":p["t"],"was":was},ensure_ascii=False)+"\n")
        for p in P:
            f=p.pop("from",None)
            if f: n["boxes cut out of a shared one"]+=1; p.setdefault("p",""); p.setdefault("g",""); r["cut"]=True
        out.write(json.dumps(r,ensure_ascii=False)+"\n")
    for k,v in n.most_common(): print(v,k)
if __name__=="__main__":
    print("al-Hasan b. Sa'id",hs,slug.get(hs),L["الحسن بن سعيد"].most_common(3)); main()
