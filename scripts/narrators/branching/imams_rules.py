"""Imams named, or plainly the father of the Imam before, and not linked -> imams.json [hadith, chain, step, id, why]"""
from imams_scan import T,parts,to_of,f,UP,W,re,json
from collections import Counter,defaultdict
strip=lambda s:re.sub(r"[\u064b-\u0652\u0670]","",s)
H=re.compile(r"^[\s،,\-–)(]*(صلوات الله|عليه|ع[\s،.)]|\(ع|سلام الله|رضوان الله)")
# a name only one of them bears, whole, a title or "his father" before it allowed
LEAD=r"^(?:(?:ابيه|ابي|ابي|ابا|ابو|سيدي|جده|جدك|اخيه|سيد العابدين|سيد الاوصياء|سيد الوصيين|سيد الشهداء|زين العابدين|الصادق|امير المؤمنين|الرضا) )*"
FULL=[("i08",LEAD+r"(?:ابي الحسن )?علي بن ?موسي(?: بن جعفر(?: بن محمد)?)?(?: الرضا(?:عليه(?:ما)?)?)?$"),("i07",LEAD+r"(?:ابي الحسن )?موسي بن جعفر$"),
 ("i06",LEAD+r"(?:ابي عبد ?الله |ابي عبد ?هالله )?(?:الصادق )?جعفر ?ا?بن ?محمد(?: الصادق)?$"),("i05",LEAD+r"(?:ابي جعفر |ابو جعفر |ابي جعفر الباقر )?محمد ا?بن علي(?: بن الحسين)?(?: الباقر)?$"),
 ("i09",LEAD+r"(?:ابي جعفر )?محمد بن علي الرضا$"),("i04",LEAD+r"علي بن الحسين(?: بن علي بن ابي طالب)?$"),("i03",LEAD+r"الحسين ا?بن علي(?: بن ابي طالب)?$"),("i02",LEAD+r"الحسن بن علي(?: بن ابي طالب)?$"),
 ("i01",LEAD+r"(?:علي بن ابي طالب|امير المؤمنين)$"),("i11",r"^الحسن بن علي بن محمد بن علي (?:بن موسي ا?بن جعفر.*|الرضا)$"),("i10",r"^علي بن محمد بن علي بن موسي بن جعفر.*$")]
OUT={}; WHY=Counter()
def add(k,pid,why):
    if k in OUT: assert OUT[k][0]==pid,(k,OUT[k],pid); return
    OUT[k]=(pid,why); WHY[why]+=1
REST=[]
for i,d in T.items():
    for c,Q,sh in parts(d):
        to=to_of(Q,sh); back=defaultdict(list)
        for a,v in enumerate(to):
            for b in v: back[b].append(a)
        cur={x:(p.get("p") or "") for x,p in enumerate(Q)}
        for x,p in enumerate(Q):
            if cur[x] and not(cur[x]=="n002396"): continue
            t=f(p["t"]); hon=bool(H.match(strip(d["arabic"][p["e"]:p["e"]+40]).replace("ی","ي").replace("ى","ي")))
            pv=back[x][0] if len(back[x])==1 else None; prev=cur.get(pv,"")
            one=pv is not None and to[pv]==[x]
            m=re.match(r"(ابيه|ابي|والده)(?: (.*))?$",t)
            if prev in UP and one and m and m[1]:
                u=UP[prev]; rest=m[2] or ""
                n={"i10":"علي","i09":"محمد","i08":"علي|الرضا","i07":"موسي","i06":"جعفر|الصادق|عبد","i05":"محمد|الباقر|جعفر","i04":"علي|زين|سيد","i03":"الحسين|سيد|الشهيد","i01":"علي|امير|سيد"}[u]
                if not rest or re.match(n,rest): cur[x]=u; add((i,c,x),u,"the father of the Imam before him"); continue
            if cur[x]: REST.append((i,c,x)) if cur[x]=="n002396" and prev in UP else None; continue
            if re.match(r"(ابي|ابا|ابو|اب) ?عبد ?(الله|اله)$",t) and hon and not prev.startswith("i") and not(pv is not None and re.match("ابي جعفر|احدهما",f(Q[pv]["t"]))): cur[x]="i06"; add((i,c,x),"i06","«أبو عبد الله» with the blessing"); continue
            TT=[("i06",r"(?:ابي )?(?:ابي|ابا) عبد ?(?:الله|لله)$"),("i06",r"جعفر(?: الصادق بن محمد الباقر)?$"),("i07",r"(?:ال)?عبد (?:ال)?صالح$|ابي الحسن الاول موسي$|ابي ابراهيم موسي$"),("i11",r"ابي محمد الحسن(?: بن علي)?$"),("i10",r"الصادق ابي الحسن الثالث$|ابي الحسن صاحب العسكر$|صاحب العسكر$|ابي الحسن الاخير$"),("i05",r"الباقر$"),("i04",r"زين العابدين$"),("i08",r"الرضاء?$|ابي ?(?:ال)?حسن (?:موسي )?الرضا$|ابيالحسن الرضا$|ابي الحسن علي ابن موسي الرضا$")]
            nb=x+1<len(Q) and to[x]==[x+1] and re.match("ابائه|ابيه",f(Q[x+1]["t"])) and H.match(strip(d["arabic"][Q[x+1]["e"]:Q[x+1]["e"]+40]).replace("ی","ي"))
            g=[pid for pid,r in TT if re.match(r,t)]
            if (hon or nb) and g and not prev.startswith("i"): cur[x]=g[0]; add((i,c,x),g[0],"a title or name only he bears here"); continue
            if hon or (x+1<len(Q) and re.match("ابائه|ابيه|جده",f(Q[x+1]["t"])) and (to[x]==[x+1]) and H.match(strip(d["arabic"][Q[x+1]["e"]:Q[x+1]["e"]+40]).replace("ی","ي"))):
                g=[pid for pid,r in FULL if re.match(r,t)]
                if prev not in UP and len(g)==1 and not(pv is not None and re.match("ابيه محمد$",f(Q[pv]["t"]))): cur[x]=g[0]; add((i,c,x),g[0],"his full name"+(" with the blessing" if hon else ", blessed with his fathers")); continue
                if re.match(r"(الحسن|محمد|علي|موسي|جعفر|الحسين|زين|الصادق|الباقر|الرضا|ابي|ابا|ابيه|اخيه|سيد|عبد صالح|العبد|فاطمه|صاحب|الصاحب)",t) and not re.match("ابي? ?(جعفر|الحسن|محمد|ابراهيم)$|ابا (جعفر|الحسن)$|ابي ذر|ابائه|.*(خادم|مولي|صاحب ابي|صاحب موسي)",t): REST.append((i,c,x))
if __name__=="__main__":
    print(len(OUT),WHY); print(Counter(v[0] for v in OUT.values()))
    def line(k):
        i,c,x=k; Q=dict((a,b) for a,b,_ in parts(T[i]))[c]; return f"{i} {c} {x} | "+" < ".join(("*" if z==x else "")+f(Q[z]["t"])[:44]+"="+(OUT.get((i,c,z),[""])[0] and "→"+OUT[i,c,z][0] or Q[z].get("p") or "-") for z in range(max(0,x-2),min(len(Q),x+3)))
    print("--- rest",len(REST)); [print(line(k)) for k in REST]
    print("--- taken, other than Abu Abd Allah and plain fathers"); [print(OUT[k][0],line(k)) for k in OUT if "full" in OUT[k][1]]
    print("--- fathers"); [print(OUT[k][0],line(k)) for k in OUT if "father of" in OUT[k][1]]
