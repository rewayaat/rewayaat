"""The Imams in the chains: named and not linked, linked as another man, or «his grandfather» counted one too far -> all_final.im.jsonl"""
import json,re,copy
from collections import Counter,defaultdict
import imams_rules as R
from state_now import T,f,P,parts,to_of
S0=copy.deepcopy(T); n=Counter(); LOG=defaultdict(list); G={}
for d in T.values():
    for l in d.get("chain_links") or []:
        if l["p"][0]=="i": G[l["p"]]=l["g"]
def steps(i,c=0): return T[i]["chain_people"] if c==0 else T[i]["chain_more"][c-1]["people"]
def put(i,x,pid,why,c=0,want=None):
    p=steps(i,c)[x]; old=p.get("p") or ""
    if want: assert re.search(want,f(p["t"])),(i,x,f(p["t"]))
    if old==pid: return
    g=G[pid] if pid[0]=="i" else P[pid]["slug"]; d=T[i]
    p.update(p=pid,g=g,o="chosen"); p.pop("c",None); p.pop("a",None)
    if p.get("k")!="relative": p["k"]="imam" if pid[0]=="i" else "name"
    L=[l for l in d.get("chain_links") or [] if l["s"]!=p["s"]]; assert not any(l["s"]<p["e"] and p["s"]<l["e"] for l in L),(i,p)
    d["chain_links"]=sorted(L+[{"p":pid,"s":p["s"],"t":p["t"],"e":p["e"],"g":g}],key=lambda l:l["s"]); n[why+(" (was another)" if old else "")]+=1; LOG[i].append([p["t"],old,pid,why])
def drop(i,x,why,c=0):
    p=steps(i,c)[x]; T[i]["chain_links"]=[l for l in T[i]["chain_links"] if l["s"]!=p["s"]]; LOG[i].append([p["t"],p["p"],"",why]); p.update(p="",g="",o="none"); n[why]+=1
K="Al-Kafi-Volume-";A="Al-Amali-Saduq:";B="Al-Amali-Mufid:";H="Al-Khisal-Saduq:";M="Maani-al-Akhbar-Saduq:";U1="Uyun-akhbar-al-Rida-Volume-1-Saduq:";U2="Uyun-akhbar-al-Rida-Volume-2-Saduq:";TW="Al-Tawhid-Saduq:";TH="Tahdhib-al-Ahkam-Volume-";Q3="Man-La-Yahduruh-al-Faqih-Volume-";I="Al-Istibsar-Volume-"
LEAVE={M+"564",M+"566",M+"567",M+"568",M+"569",H+"1117",U2+"382",K+"8-Kulayni:344",TH+"2-Tusi:195",I+"1-Tusi:1118"}     # not sure, or done by hand below
HAND={ # hadith: {step: imam}, each read in its text
 M+"566":{4:"i09",5:"i08"},M+"567":{1:"i09"},M+"568":{1:"i10"},M+"569":{1:"i11"},M+"747":{4:"i10",5:"i09",7:"i02"},
 H+"1117":{7:"i01"},H+"1092":{4:"i11",5:"i10",6:"i09",7:"i08",8:"i07",9:"i06",10:"i05",11:"i04",12:"i03",13:"i01"},H+"982":{11:"i07",12:"i06",13:"i04",14:"i03"},H+"109":{9:"i02"},H+"754":{7:"i06",8:"i05",9:"i04"},H+"797":{7:"i06"},H+"955":{8:"i06"},H+"914":{6:"i05"},H+"994":{9:"i01"},
 B+"199":{5:"i06",6:"i05",7:"i04"},B+"263":{9:"i05",10:"i04",11:"i03"},B+"286":{6:"i01"},B+"317":{7:"i01"},B+"272":{6:"i06"},B+"80":{6:"i05"},
 A+"887":{7:"i06",8:"i05",9:"i04"},A+"921":{7:"i06",8:"i05"},A+"289":{6:"i06",7:"i05",8:"i04"},A+"37":{6:"i05"},A+"518":{5:"i07",6:"i06",7:"i05"},A+"478":{8:"i04",9:"i03",10:"i01"},A+"451":{9:"i02"},A+"274":{13:"i02"},A+"844":{11:"i02"},A+"154":{9:"i02"},A+"199":{9:"i03"},A+"529":{9:"i01"},A+"272":{5:"i11",6:"i10"},
 "Fadail-al-Shia-Saduq:23":{6:"i05"},"Fadail-al-Shia-Saduq:2":{4:"i07",5:"i06",6:"i05",7:"i04",8:"i03",9:"i01"},"Sifat-al-Shia-Saduq:71":{4:"i11",5:"i10"},
 "Mishkat-al-Anwar-Tabrisi:4":{0:"i06",1:"i05"},"Mishkat-al-Anwar-Tabrisi:471":{2:"i04",3:"i03",4:"i01"},"Mishkat-al-Anwar-Tabrisi:463":{1:"i04"},
 "Kitab-al-Ghayba-Numani:260":{5:"i06",6:"i05",7:"i04"},"Kitab-al-Ghayba-Numani:152":{7:"i01"},"Kamil-al-Ziyarat-Qummi:359":{12:"i04"},"Mujam-al-Ahadith-al-Mutabara-Muhsini:396":{3:"i09"},
 TW+"265":{6:"i06",7:"i05",8:"i04"},TW+"482":{4:"i06",5:"i05",6:"i04"},TW+"45":{4:"i11",5:"i10",6:"i09"},
 M+"71":{4:"i08",5:"i07",6:"i06",7:"i05"},M+"331":{9:"i04",10:"i03"},Q3+"4-Saduq:879":{9:"i04",10:"i03"},M+"614":{9:"i04",10:"i03"},M+"570":{0:"i11",1:"i10",2:"i09"},M+"781":{5:"i10"},
 TH+"3-Tusi:345":{4:"i06",5:"i05"},TH+"3-Tusi:816":{4:"n000688",5:"i07"},TH+"5-Tusi:1613":{3:"i06"},TH+"2-Tusi:1310":{7:"i02"},I+"4-Tusi:152":{4:"i06",5:"i05"},
 K+"1-Kulayni:1156":{6:"i06",7:"i05",8:"i04"},K+"8-Kulayni:270":{6:"i06",7:"i05",8:"i04"},K+"6-Kulayni:402":{5:"i07",6:"i06"},K+"5-Kulayni:1322":{5:"i06"},K+"6-Kulayni:1750":{5:"i06"},Q3+"4-Saduq:532":{2:"i07",3:"i06"},
 "Thawab-al-Amal-wa-iqab-al-Amal-Saduq:630":{7:"i06",8:"i05"},
 U1+"234":{4:"i09"},U1+"236":{6:"i06"},U1+"171":{8:"i04"},U1+"186":{7:"i08"},U1+"240":{4:"i09"},U1+"207":{5:"i10",6:"i09"},U1+"238":{6:"i09",8:"i07",9:"i06",11:"i04",12:"i03"},U1+"251":{4:"i09",5:"i08"},U1+"262":{9:"i06"},U1+"263":{13:"i02"},U1+"152":{6:"i05"},U1+"290":{5:"i07",6:"i06"},U1+"180":{5:"i07"},U1+"265":{4:"i08"},U1+"250":{5:"i08",6:"i07"},U1+"172":{4:"i08",5:"i07"},U1+"174":{5:"i08"},
 U2+"340":{6:"i04",7:"i03",8:"i01"},U2+"279":{5:"i06",6:"i05",7:"i04",8:"i03"},U2+"171":{1:"i04",2:"i03"},U2+"214":{4:"i05",6:"i03",7:"i01"},U2+"452":{3:"i08"},U2+"401":{4:"i09"},U2+"402":{2:"i05"},U2+"324":{6:"i06",7:"i05",8:"i04"}}
for i,v in HAND.items():
    for x,pid in v.items(): put(i,x,pid,"read in its text")
for (i,c,x),(pid,why) in R.OUT.items():
    if i in LEAVE: continue
    if i in HAND and steps(i,c)[x].get("p"): 
        if c==0: assert steps(i,c)[x]["p"]==pid or x in HAND[i],(i,x,pid); continue
    put(i,x,pid,why,c)
for i,d in T.items():
    for c,Q,sh in parts(d):
        for x,p in enumerate(Q):
            t=f(p["t"])
            if not p.get("p"):
                for pid,r in (("i04","سيد العابدين علي بن الحسين"),("i03","(سيد الشهداء|سيد شباب اهل الجنه) الحسين"),("i01","(سيد الاوصياء|سيد الوصيين) ")):
                    if re.match(r,t): put(i,x,pid,"his title and name",c)
            if p.get("p")=="i09" and t=="الجواد" and "أخبرني عن" in re.sub(r"[\u064b-\u0652\u0670]","",d["arabic"][max(0,p["s"]-40):p["s"]]).replace("اخبر","أخبر"): LOG[i].append([x,c]); n["«the generous man», linked as Imam al-Jawad"]+=1
JAWAD=[(i,z) for i,v in LOG.items() for z in v if len(z)==2]
for i,z in JAWAD:
    LOG[i].remove(z); x,c=z; Q=steps(i,c); assert c==0 and x==len(Q)-1,(i,x,len(Q)); p=Q.pop(); T[i]["chain_links"]=[l for l in T[i]["chain_links"] if l["s"]!=p["s"]]; LOG[i].append([p["t"],"i09","not a man","«the generous man»"])
    sh=T[i].get("chain_shape")
    if sh: print("shape on",i,sh)
for i in(K+"1-Kulayni:1156",K+"8-Kulayni:270",K+"1-Kulayni:756"): assert steps(i)[5]["p"]=="n000220"; drop(i,5,"Ahmad b. Isa who hears al-Sadiq, linked as al-Ashari, now unlinked")
UP=dict(R.UP)
for i,d in T.items():                       # «from his father, from his grandfather»: his own, as al-Kafi 1:155 and every chain that goes on to say
    for c,Q,sh in parts(d):
        to=to_of(Q,sh); back=defaultdict(list)
        for a,v in enumerate(to):
            for b in v: back[b].append(a)
        for x,p in enumerate(Q):
            if not re.match("(جده|جدي)$",f(p["t"])) or len(back[x])!=1: continue
            y=back[x][0]
            if len(back[y])!=1 or not re.match("ابيه|ابي",f(Q[y]["t"])): continue
            o=Q[back[y][0]].get("p") or ""
            if o in UP and UP[o] in UP and Q[y].get("p")==UP[o]: put(i,x,UP[UP[o]],"his own grandfather",c)
for i in [i for i,d in T.items() if i in LOG or any(d['arabic'][l['s']:l['e']]!=l['t'] for l in d.get('chain_links') or [])]:                  # positions off by one on the live record
    d=T[i]; Q=d["chain_people"]
    if Q and d["arabic"][Q[0]["s"]:Q[0]["e"]]!=Q[0]["t"]:
        by=next((k for k in(1,-1,2,-2,3,-3) if d["arabic"][Q[0]["s"]+k:Q[0]["e"]+k]==Q[0]["t"]),None)
        if by is None: print("position unclear",i); continue
        for p in Q+d["chain_links"]:
            if d["arabic"][p["s"]:p["e"]]!=p["t"]: p["s"]+=by; p["e"]+=by
        if d.get("chain_shape"): d["chain_shape"]["at"]=[p["s"] for p in Q]
        LOG[i].append(["positions off by one","","",""])
AGAIN=set(json.load(open("en_misplaced.json")))&{json.loads(l)["id"] for p in("release.jsonl","release2.jsonl") for l in open(p)}; print("again for the English",len(AGAIN))
out=0; F=Counter(); KEYS=("chain_people","chain_links","chain_shape","chain_more")
with open("all_final.im.jsonl","w") as w:
    for i,d in T.items():
        if all(d.get(k)==S0[i].get(k) for k in KEYS) and i not in AGAIN: continue
        out+=1; L={l["s"]:l["p"] for l in d["chain_links"]}
        for c,Q,sh in parts(d):
            if sh and sh["at"]!=[p["s"] for p in Q]: F["shape"]+=1
            for p in Q:
                if d["arabic"][p["s"]:p["e"]]!=p["t"]: F["text"]+=1; print("text",i)
                if (p.get("p") or None)!=L.get(p["s"]): F["link"]+=1; print("link",i,p)
            # a run of Imams must go back in time
            to=to_of(Q,sh)
            for x,v in enumerate(to):
                for y in v:
                    a,b=Q[x].get("p") or "",Q[y].get("p") or ""
                    if a[:1]==b[:1]=="i" and a!="i00" and b!="i00" and a<=b and not(a=="i03" and b=="i02"): F["order"]+=1; print("order",i,x,a,b,f(Q[x]["t"]),"<",f(Q[y]["t"]),"(was so)" if not any(z[0] in(Q[x]["t"],Q[y]["t"]) for z in LOG[i]) else "")
        w.write(json.dumps({"id":i,**{k:d.get(k) for k in KEYS}},ensure_ascii=False)+"\n")
json.dump(LOG,open("im_log.json","w"),ensure_ascii=False); print(out,"hadith"); [print("  ",v,k) for k,v in n.most_common()]; print("faults",F)
