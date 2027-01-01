from state_now import *
import re
from collections import Counter,defaultdict
W="|".join
NAMES={"i11":W(["الحسن بن علي بن محمد","الحسن العسكري"]),"i10":W(["علي بن محمد بن علي","علي بن محمد"]),"i09":W(["محمد بن علي بن موسي","محمد بن علي"]),"i08":W(["علي بن موسي","الرضا"]),"i07":W(["موسي بن جعفر","الكاظم","موسي"]),"i06":W(["جعفر بن محمد","الصادق","جعفر"]),"i05":W(["محمد بن علي","الباقر","محمد"]),"i04":W(["علي بن الحسين","زين العابدين","سيد العابدين","علي"]),"i03":W(["الحسين بن علي","الحسين","سيد الشهداء"]),"i01":W(["علي بن ابي طالب","امير المؤمنين","علي"])}
UP={"i11":"i10","i10":"i09","i09":"i08","i08":"i07","i07":"i06","i06":"i05","i05":"i04","i04":"i03","i03":"i01","i02":"i01"}
S=defaultdict(list)
for i,d in T.items():
    for c,Q,sh in parts(d):
        to=to_of(Q,sh); back=defaultdict(list)
        for a,v in enumerate(to):
            for b in v: back[b].append(a)
        for x,p in enumerate(Q):
            t=f(p["t"]); pid=p.get("p") or ""
            prev=Q[back[x][0]].get("p") if len(back[x])==1 else None
            nx=Q[to[x][0]].get("p") if len(to[x])==1 else None
            m=re.match(r"(ابيه|ابي|والده|جده) ?(.*)",t)
            if prev in UP and m and m[1]!="جده" and pid!=UP[prev]: S["after an Imam, his father is "+(pid or "unlinked")].append((i,c,x))
            elif not pid and re.search(W(["علي بن موسي الرضا","موسي بن جعفر بن محمد","جعفر بن محمد الصادق","الصادق جعفر بن محمد","علي بن ابي طالب","زين العابدين","محمد بن علي الباقر","ابي جعفر محمد بن علي","ابي عبد الله جعفر بن محمد","الحسن بن علي بن محمد بن علي","امير المؤمنين","فاطمه بنت رسول","اخيه الحسن بن علي","موسي بن جعفر$","^جعفر بن محمد$","^علي بن موسي$","^محمد بن علي$","^علي بن الحسين$","^(ابيه|ابي|جده) (موسي|جعفر|محمد|علي|الحسين|الحسن)( بن (جعفر|محمد|علي|الحسين|موسي))?$"]),t): S["Imam's name, unlinked: "+re.sub("^(ابيه|ابي|جده) ","his father ",t)[:44]].append((i,c,x))
if __name__=="__main__":
    for k,v in sorted(S.items(),key=lambda z:-len(z[1])): print(len(v),k,v[:2])
